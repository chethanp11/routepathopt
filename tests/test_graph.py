import json
from pathlib import Path
import unittest

from routing_optimizer import optimise


class Graph(unittest.TestCase):
    def setUp(self):
        self.c=json.loads(Path("examples/card_portfolio.json").read_text())
        self.c["schema"]="routing-optimizer/2"
        for g in self.c["cohorts"].values():
            g["allowed"]={}
            g["failure"]=dict(rework=0,extra_ms=0)
        self.s=self.c["stages"]=[
            dict(id="plan",type="model",models=["Small"],after=[]),
            dict(id="breakdown",type="tool",usd=.02,ms=350,after=["plan"],when=["complex"])]
        self.c["costs"]["extra_path"]=0

    def test_skip(self):
        r=optimise(self.c)["recommendation"]
        self.assertEqual(r["monthly_usd"],140)
        self.assertEqual(r["mapping"]["routine"],["Small","-"])
        for bad in ("breakdown","missing"):
            self.s[1]["after"]=[bad]
            with self.assertRaises(ValueError): optimise(self.c)

    def test_branch_cost_and_cap(self):
        self.c["costs"]["extra_path"] = 80
        self.c["max_paths"] = 1
        report = optimise(self.c)
        fixed = report["recommendation"]
        self.assertEqual(report["decision"], "fixed")
        self.assertEqual(report["path_basis"], "routing")
        self.assertEqual(fixed["counts"]["execution_shapes"], 2)
        self.assertEqual(fixed["counts"]["routing_choices"], 1)
        self.assertEqual(fixed["monthly_usd"], 140)
        self.assertEqual(fixed["costs_usd"]["extra_path"], 0)
        self.assertEqual(report["caps"][0]["monthly_usd"], 140)
        legacy = dict(self.c, path_basis="execution")
        self.assertEqual(optimise(legacy)["decision"], "infeasible")
        self.assertEqual(optimise(dict(legacy, max_paths=2))["recommendation"]["monthly_usd"], 220)
        with self.assertRaises(ValueError):
            optimise(dict(self.c, path_basis="other"))
        self.s[0]["models"].append("Capable")
        self.c["cohorts"]["complex"]["allowed"]["plan"] = ["Capable"]
        self.c["cohorts"]["routine"]["allowed"]["plan"] = ["Small"]
        self.assertEqual(optimise(self.c)["decision"], "infeasible")
        switched = optimise(dict(self.c, max_paths=2))["recommendation"]
        self.assertEqual(switched["counts"]["routing_choices"], 2)
        self.assertEqual(switched["costs_usd"]["extra_path"], 80)
        self.assertEqual(switched["monthly_usd"], 280)
        self.assertEqual(switched["costs_usd"]["inference"], 200)

    def test_forced_switch_and_optional_work(self):
        self.s[0]["models"].append("Capable")
        self.c["cohorts"]["complex"]["allowed"]["plan"] = ["Capable"]
        self.c["cohorts"]["routine"]["allowed"]["plan"] = ["Small"]
        self.c["cohorts"]["regular"] = dict(self.c["cohorts"]["complex"])
        self.c["max_paths"] = 2
        self.c["costs"]["extra_path"] = 80
        rec = optimise(self.c)["recommendation"]
        self.assertEqual(rec["counts"]["execution_shapes"], 3)
        self.assertEqual(rec["counts"]["routing_choices"], 2)
        self.assertEqual(rec["costs_usd"]["extra_path"], 80)

    def parallel(self):
        self.s[1].pop("when")
        self.s.extend([dict(id="rule",type="rule",usd=.01,ms=200,after=["plan"]),
                       dict(id="draft",type="model",models=["Small"],after=["rule","breakdown"])])
        self.c["models"]["Small"]["ms"]=100
        self.c["models"]["Writer"]=dict(ms=50,usd=.01)
        self.s[-1]["models"]=["Writer"]

    def test_join(self):
        self.parallel()
        r=optimise(self.c)
        self.assertEqual(r["recommendation"]["monthly_usd"],500)
        self.s.reverse()
        self.assertEqual(r,optimise(self.c))
        self.s[1]["when"]=["routine"]
        with self.assertRaisesRegex(ValueError,"complex/draft"): optimise(self.c)

    def test_replan(self):
        self.parallel()
        retry=self.s[1]["replan"]=dict(limit=1,failures={"complex":1})
        r=optimise(self.c)["recommendation"]
        self.assertEqual(r["monthly_usd"],540)
        self.assertEqual(r["outcomes"]["complex"]["latency"],850)
        self.assertEqual(r["execution"]["routine"]["steps"]["breakdown"]["attempts"],1)
        retry["limit"]=0
        r=optimise(self.c)
        self.assertIsNone(r["policy"])
        self.assertEqual(r["search"]["cohorts"]["complex"]["rejections"][0]["usd"],.04)
        retry["limit"]=-1
        with self.assertRaises(ValueError): optimise(self.c)

    def test_deadline(self):
        self.parallel()
        lim=self.c["cohorts"]["complex"]["limits"]
        lim["max_ms"]=500
        r=optimise(self.c)["recommendation"]
        self.assertEqual(r["outcomes"]["complex"]["latency"],500)
        self.assertEqual(r["execution"]["complex"]["critical_path"],["plan","breakdown","draft"])
        lim["max_ms"]=499
        self.assertIsNone(optimise(self.c)["policy"])

    def test_reserve(self):
        self.parallel()
        group=self.c["cohorts"]["complex"]
        group.update(outages=["Writer"],reserves={"draft":"Capable"})
        r=optimise(self.c)["recommendation"]
        self.assertEqual(r["mapping"]["complex"][-1],"Capable")
        self.assertEqual(r["outcomes"]["complex"]["latency"],750)
        group["outages"].append("Capable")
        r=optimise(self.c)
        self.assertIsNone(r["policy"])
        self.assertEqual(r["search"]["cohorts"]["complex"]["blocked_stages"],["draft"])
        self.s[-1]["when"]=["routine"]
        self.assertIsNotNone(optimise(self.c)["policy"])

    def failure(self):
        return optimise(self.c)["search"]["cohorts"]["complex"]["rejections"][0]

    def test_rename_and_reorder_failure(self):
        self.parallel()
        self.s[1]["replan"] = dict(limit=0, failures={"complex": 1})
        for key in ("breakdown", "zbreakdown"):
            self.s[1]["id"] = self.s[-1]["after"][1] = key
            r = self.failure()
            self.assertEqual((r["usd"], r["latency_ms"]), (.04, 450))
            self.assertEqual(r["trace"]["steps"]["rule"]["state"], "completed")
            self.assertNotIn("draft", r["trace"]["steps"])
            self.s.reverse()
            self.assertEqual(r, self.failure())
            self.s.reverse()

    def test_inflight_and_simultaneous(self):
        self.parallel()
        self.s[1]["replan"] = dict(limit=0, failures={"complex": 1})
        self.s[2]["replan"] = dict(limit=3, failures={"complex": 4})
        r = self.failure()
        self.assertEqual((r["usd"], r["latency_ms"]), (.05, 450))
        self.assertEqual(r["trace"]["steps"]["rule"]["attempts"], 2)
        self.assertEqual(r["trace"]["steps"]["rule"]["state"], "in_flight")
        self.s[2].update(ms=350, replan=self.s[1]["replan"])
        self.assertEqual(self.failure()["trace"]["failed_nodes"], ["breakdown", "rule"])
        self.s[2]["ms"] = 50
        r = self.failure()
        self.assertEqual((r["trace"]["failed_node"], r["latency_ms"]), ("rule", 150))

    def test_serial_zero_duration_failure(self):
        self.s[1].update(ms=0, replan=dict(limit=1, failures={"complex": 2}))
        self.s.append(dict(id="later", type="rule", ms=0, usd=1, after=["breakdown"],
                           when=["complex"]))
        r = self.failure()
        self.assertEqual((r["usd"], r["latency_ms"]), (.05, 100))
        self.assertNotIn("later", r["trace"]["steps"])

    def test_failure_allowance(self):
        self.parallel()
        group = self.c["cohorts"]["complex"]
        group["default"].update(rework=.05, extra_ms=250)
        group.pop("failure", None)
        self.assertEqual(optimise(self.c)["recommendation"]["outcomes"]["complex"]["latency"], 750)
        self.s[1]["replan"] = dict(limit=0, failures={"complex": 1})
        r = self.failure()
        self.assertIsNone(r["usd"])
        self.assertIsNone(r["latency_ms"])
        self.assertEqual(r["accounting"]["dispatched_usd"], .04)
        self.assertEqual(r["accounting"]["elapsed_ms"], 450)
        group["failure"] = {"extra_ms":250}
        self.assertEqual(self.failure()["latency_ms"], 700)
        self.assertIsNone(self.failure()["usd"])
        group["failure"]["rework"] = .05
        for key in ("rule","zrule"):
            self.s[2]["id"] = self.s[-1]["after"][0] = key
            r = self.failure()
            self.assertEqual((r["usd"], r["latency_ms"]), (.09, 700))
            self.assertEqual(r["accounting"]["rework_usd"], .05)
