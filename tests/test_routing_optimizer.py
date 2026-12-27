import copy
import json
import random
import subprocess
import sys
import tempfile
import unittest
from itertools import product
from pathlib import Path

from routing_optimizer import load_config, optimise

EXAMPLE = Path("examples/card_portfolio.json")


class SearchTests(unittest.TestCase):
    def setUp(self):
        self.c = json.loads(EXAMPLE.read_text())
        self.routine = self.c["cohorts"]["routine"]
        self.complex = self.c["cohorts"]["complex"]
        self.fees = self.c["costs"]

    def solve(self, n=None):
        return optimise(self.c, volume=n)

    def test_fixture(self):
        result = self.solve()
        self.assertEqual(result["search"]["raw_mappings"], 64)
        self.assertEqual(result["search"]["feasible_policies"], 8)
        self.assertEqual(result["recommendation"]["monthly_usd"], 740)
        self.assertEqual(result["baselines"]["single"]["monthly_usd"], 1200)
        self.assertEqual(result["baselines"]["fixed"]["monthly_usd"], 900)
        self.assertEqual(result["recommendation"]["variable_stages"], ["analyse"])
        self.assertEqual(result["stage_analysis"]["analyse"]["penalty_if_locked"], .016)
        self.assertEqual(result["policy"]["routes"]["routine"], ["Capable","Small","Small"])
        self.assertEqual(result["policy"]["routes"]["complex"], ["Capable","Capable","Small"])
        self.assertEqual(result["policy"]["status"], "proposed")

    def test_volume_and_crossing(self):
        result = self.solve(2000)
        self.assertEqual(result["decision"], "fixed")
        self.assertEqual(result["recommendation"]["monthly_usd"], 180)
        self.assertEqual(result["baselines"]["routed"]["monthly_usd"], 212)
        self.assertEqual(result["break_even"]["first_cheaper_integer"], 3334)
        self.assertEqual(self.solve(3333)["decision"], "fixed")
        self.assertEqual(self.solve(3334)["decision"], "selective")

    def test_exact_tie(self):
        self.fees["extra_path"] = 240
        self.assertEqual(self.solve()["decision"], "fixed")

    def test_shared_checks(self):
        self.fees.update(extra_assignment=5, extra_handoff=2, variable_stage=6,
                         router_per_request=.001)
        rec = self.solve()["recommendation"]
        self.assertEqual(rec["counts"], {"paths": 2, "handoffs": 4, "assignments": 4})
        self.assertEqual(rec["monthly_usd"], 765)

    def test_more_expensive_routing(self):
        self.fees["router_per_request"] = .05
        self.assertEqual(self.solve()["break_even"]["status"], "no_volume_advantage")
        self.assertEqual(self.solve()["decision"], "fixed")

    def test_single_possible_path(self):
        for stage in self.c["stages"]:
            stage["models"] = ["Capable"]
        result = self.solve()
        self.assertEqual(result["search"]["raw_mappings"], 1)
        self.assertIsNone(result["baselines"]["routed"])
        self.assertEqual(result["decision"], "fixed")

    def test_required_variation(self):
        self.routine["allowed"]["analyse"] = ["Small"]
        result = self.solve()
        self.assertIsNone(result["baselines"]["fixed"])
        self.assertIsNone(result["stage_analysis"]["analyse"]["penalty_if_locked"])
        self.c["max_paths"] = 1
        self.assertEqual(self.solve()["decision"], "infeasible")

    def test_approved_reserve_then_exhaustion(self):
        self.c["models"]["Backup"] = {"usd": .06, "ms": 300}
        self.complex["outages"] = ["Capable"]
        self.complex["reserves"] = {"plan":"Backup", "analyse":"Backup"}
        result = self.solve()
        self.assertEqual(result["policy"]["routes"]["complex"], ["Backup","Backup","Small"])
        self.assertEqual(result["search"]["cohorts"]["complex"]["reserves_used"],
                         self.complex["reserves"])
        self.complex["outages"].append("Backup")
        self.assertIsNone(self.solve()["policy"])

    def test_reserve_cannot_compete_with_available_primary(self):
        self.c["models"]["Backup"] = {"usd": 0, "ms": 0}
        self.complex["reserves"] = {"plan":"Backup"}
        self.assertEqual(self.solve()["policy"]["routes"]["complex"][0],"Capable")

    def test_two_stage_interaction(self):
        # Either single swap fails. Changing both stages together saves money.
        self.routine["allowed"] = {}
        bad = dict(self.routine["default"], acceptance=.6)
        self.routine["overrides"] = [
            {"path": [a,b,d], "outcome":bad}
            for a,b in [("Capable","Small"),("Small","Capable")]
            for d in ("Small","Capable")]
        self.assertEqual(self.solve()["recommendation"]["variable_stages"],["plan","analyse"])

    def test_adding_optional_model_cannot_hurt(self):
        cost = self.solve()["recommendation"]["monthly_usd"]
        self.c["models"]["Other"] = {"usd": .02, "ms": 40}
        self.c["stages"][2]["models"].append("Other")
        self.assertLessEqual(self.solve()["recommendation"]["monthly_usd"],cost)

    def test_no_hidden_rejection(self):
        for key, value in (("coverage", .97), ("critical_error", .01),
                           ("acceptance", .96), ("extra_ms", 2000)):
            with self.subTest(key=key):
                self.complex["limits"]["min_acceptance"] = .98
                self.complex["default"].update(acceptance=.99, coverage=1, critical_error=0, extra_ms=0)
                if key == "coverage":
                    self.complex["default"]["acceptance"] = .97
                    self.complex["limits"]["min_acceptance"] = .95
                self.complex["default"][key] = value
                result = self.solve()
                self.assertIsNone(result["policy"])
                self.assertIn("complex", result["reason"])

    def test_downstream_interaction(self):
        self.routine["overrides"] = [{"path": ["Capable","Small","Small"],
                                      "outcome": dict(self.routine["default"], rework=.10)}]
        self.assertEqual(self.solve()["decision"], "fixed")

    def test_acceptance_adjustment(self):
        self.routine["default"]["acceptance"] = .98
        r = self.solve()["recommendation"]
        self.assertEqual(r["expected_accepted"], 9840)
        self.assertAlmostEqual(r["usd_per_accepted"], 740/9840)

    def test_cheapest_month_can_lose(self):
        self.routine["limits"]["min_acceptance"] = .5
        self.routine["overrides"] = [{"path": ["Capable","Small","Small"],
                                      "outcome": dict(self.routine["default"], acceptance=.6)}]
        self.assertEqual(self.solve()["decision"], "fixed")

    def test_no_mutation_or_order_dependence(self):
        before = copy.deepcopy(self.c)
        r = self.solve()
        self.assertEqual(self.c, before)
        self.c["cohorts"] = dict(reversed(self.c["cohorts"].items()))
        self.assertEqual(r, self.solve())

    def test_invalid(self):
        for key, val in [("volume", True), ("volume", 0), ("volume", -1),
                         ("schema","x"), ("stages", []), ("max_paths", 0),
                         ("costs", {"extra_path": 1}), ("typo", 1), ("cohorts", {})]:
            with self.subTest(key=key), self.assertRaises(ValueError):
                optimise(dict(self.c, **{key:val}))
        for x in [-.1, True, float("nan"), float("inf"), "0"]:
            self.fees["extra_path"] = x
            with self.assertRaises(ValueError):
                self.solve()

    def test_duplicate_json(self):
        with tempfile.TemporaryDirectory() as tmp:
            file = Path(tmp)/"bad.json"
            file.write_text('{"volume":10,"volume":20}')
            with self.assertRaisesRegex(ValueError, "Duplicate"):
                load_config(file)

    def test_ineligible_model(self):
        self.routine["allowed"]["plan"] = ["Fake"]
        with self.assertRaisesRegex(ValueError, "Ineligible"):
            self.solve()

    def test_invalid_outcome(self):
        self.routine["default"]["coverage"] = .9
        with self.assertRaisesRegex(ValueError, "Acceptance"):
            self.solve()

    def test_path_budget(self):
        self.c["stages"] = [dict(self.c["stages"][0], id=f"s{i}") for i in range(13)]
        with self.assertRaisesRegex(ValueError, "4096"):
            self.solve()

    def test_policy_budget(self):
        self.c["cohorts"] = {f"group{i}": self.routine for i in range(9)}
        with self.assertRaisesRegex(ValueError, "100000"):
            self.solve()

    def test_oracle_and_monotonicity(self):
        # Independent integer-cent oracle over all 64 mappings before filtering.
        rng = random.Random(19)
        for _ in range(40):
            s, c, fee = rng.randint(1,8), rng.randint(3,16), rng.randint(0,300)
            self.c["models"]["Small"]["usd"] = s/100
            self.c["models"]["Capable"]["usd"] = c/100
            self.fees["extra_path"] = fee
            price = [s,c]
            totals = []
            for a,b,d,x,y,z in product(range(2), repeat=6):
                if a == x == y == 1:
                    calls = 8000*(c+price[b]+price[d])+2000*(2*c+price[z])
                    totals.append(calls + 100*fee*((a,b,d) != (x,y,z)))
            cost = self.solve()["recommendation"]["monthly_usd"]
            self.assertEqual(cost, min(totals)/100)
            self.fees["extra_path"] += 10
            self.assertGreaterEqual(self.solve()["recommendation"]["monthly_usd"], cost)
            self.c["max_paths"] = 1
            self.assertGreaterEqual(self.solve()["recommendation"]["monthly_usd"], cost)
            self.c.pop("max_paths")


class CommandTests(unittest.TestCase):
    def cli(self, *args):
        return subprocess.run([sys.executable,"-m","routing_optimizer",*args],
                              capture_output=True, text=True)

    def test_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            report, policy = Path(tmp)/"report.json", Path(tmp)/"policy.json"
            args = ["optimise","--config",str(EXAMPLE),"--compare","2000",
                    "--output",str(report),"--policy",str(policy)]
            self.assertEqual(self.cli(*args).returncode, 0)
            result = json.loads(report.read_text())
            self.assertEqual(result["policy"], json.loads(policy.read_text()))
            self.assertEqual(result["comparison"]["decision"],"fixed")
            self.assertEqual(self.cli(*args).returncode,2)

    def test_simulate(self):
        cmd = self.cli("simulate","--config",str(EXAMPLE))
        self.assertEqual(cmd.returncode, 0)
        self.assertNotIn("policy", json.loads(cmd.stdout))

    def test_failure(self):
        cmd = self.cli("optimise","--config","examples/no_coverage.json")
        self.assertEqual(cmd.returncode, 2)
        self.assertIsNone(json.loads(cmd.stdout)["policy"])

    def test_bad_volume(self):
        cmd = self.cli("optimise","--config",str(EXAMPLE),"--volume","0")
        self.assertEqual(cmd.returncode, 2)
        self.assertNotIn("Traceback",cmd.stderr)
