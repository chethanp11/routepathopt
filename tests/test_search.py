import json
from pathlib import Path
import unittest

from routing_optimizer import optimise
from routing_optimizer.search import benchmark


class Search(unittest.TestCase):
    def setUp(self):
        self.c=json.loads(Path("tests/inputs/card_portfolio.json").read_text())

    def test_frontier(self):
        r=optimise(self.c)
        self.assertEqual([p["monthly_usd"] for p in r["frontier"]],[660,900])
        self.assertEqual(r["caps"][1]["saving_usd"],240)
        self.c["costs"]["router_per_request"]=.024
        self.assertEqual(len(optimise(self.c)["frontier"]),1)
        self.assertEqual(optimise(self.c)["caps"][1]["saving_usd"],0)

    def test_beam(self):
        self.c["stages"] += [dict(id=f"x{i}",models=["Small","Capable"]) for i in range(14)]
        for g in self.c["cohorts"].values(): g["limits"]["max_ms"]=10000
        with self.assertRaises(ValueError): optimise(self.c)
        def run(): return optimise(self.c,mode="beam",budget=2,width=5)
        self.assertEqual(run(),run())
        self.assertEqual(run()["search"]["evaluated_policies"],2)
        self.c["max_paths"]=1
        self.assertEqual(run()["decision"],"inconclusive")
        self.assertIsNone(benchmark(self.c)["beam"]["gap"])

    def test_refine(self):
        self.c["volume"]=2000
        result=optimise(self.c,mode="beam",width=2,budget=8,refine=True)
        self.assertEqual(result["recommendation"]["monthly_usd"],132)
        self.assertGreater(result["search"]["swap_evaluations"],0)
        self.assertLessEqual(result["search"]["evaluated_policies"],8)
        self.assertEqual(result["recommendation"]["mapping"]["complex"][1],"Capable")

    def test_benchmark(self):
        self.assertEqual(benchmark(self.c)["beam"]["gap"],0)
        self.c["costs"]["router_per_request"]=.024
        self.assertEqual(benchmark(self.c)["swap"]["decision"],"fixed")
        for row in self.c["models"].values(): row["usd"]=0
        self.assertIsNone(benchmark(self.c)["beam"]["relative_gap"])
        self.c["cohorts"]["complex"]["limits"]["max_ms"]=0
        self.assertIsNone(benchmark(self.c)["beam"]["hit"])

    def test_joint(self):
        self.assertEqual(optimise(self.c,max_variable=0)["decision"],"fixed")
        with self.assertRaisesRegex(ValueError,"Routing Decider"): optimise(self.c,max_upkeep=79)
        self.assertNotIn("max_upkeep",optimise(self.c)["recommendation"]["binding"])
        self.c["cohorts"]["routine"]["allowed"]["analyse"]=["Small"]
        r=optimise(self.c,max_variable=0)
        self.assertEqual(r["search"]["relaxations"],["max_variable"])
        self.assertFalse(r["caps"][0]["feasible"])

    def test_independent_oracle(self):
        from routing_optimizer.search import compare_suite
        import random, copy
        gen=random.Random(11)
        cases=[]
        for _ in range(15):
            self.c["costs"]["extra_path"]=gen.randrange(400)
            cases.append(copy.deepcopy(self.c))
        report=compare_suite(cases, width=2)
        self.assertEqual(report["feasible_hit_rate"]["swap"],1)
        for c,row in zip(cases,report["runs"]):
            fee=0  # monthly costs cannot affect the oracle
            oracle=min(8000*x/100+2000*y/100+(fee if i!=j else 0)
                       for i,x in enumerate([6,9,9,12]) for j,y in [(2,9),(3,12)])
            self.assertAlmostEqual(row["exact"]["cost"],oracle/10000)
            self.assertAlmostEqual(row["swap"]["gap"],0)

    def test_missing_lock_and_cap(self):
        r = optimise(self.c, mode="beam", width=1, budget=1)
        lock = r["stage_analysis"]["analyse"]
        unknown = {"status": "unknown", "reasons": ["prefix_pruning"]}
        self.assertEqual(lock["evidence"], unknown)
        self.assertIsNone(lock["best_locked_usd_per_accepted"])
        self.assertIsNone(lock["penalty_if_locked"])
        self.assertEqual(r["baseline_evidence"]["fixed"], unknown)
        self.assertIsNone(r["baselines"]["fixed"])
        self.assertEqual(r["caps"][0]["evidence"], unknown)
        self.assertIsNone(r["caps"][0]["feasible"])
        self.assertIsNone(r["caps"][0]["usd_per_accepted"])
        self.assertEqual(r["caps"][1]["evidence"]["status"], "sampled")
        self.assertEqual(r["baseline_evidence"]["routed"]["status"], "sampled")
        budget = optimise(self.c, mode="beam", width=16, budget=1)
        self.assertEqual(budget["baseline_evidence"]["fixed"]["reasons"], ["budget"])

    def test_complete_beam_and_impossible_lock(self):
        exact = optimise(self.c)
        full = optimise(self.c, mode="beam", width=8, budget=8)
        self.assertFalse(full["search"]["truncated"])
        self.assertEqual(full["stage_analysis"], exact["stage_analysis"])
        self.assertEqual(full["caps"], exact["caps"])
        lock = full["stage_analysis"]["analyse"]
        self.assertEqual(lock["evidence"]["status"], "optimal")
        self.assertEqual(lock["best_locked_usd_per_accepted"], .09)
        self.assertEqual(lock["penalty_if_locked"], .024)
        self.c["cohorts"]["routine"]["allowed"]["analyse"] = ["Small"]
        proven = optimise(self.c)
        self.assertEqual(proven["stage_analysis"]["analyse"]["evidence"]["status"], "infeasible")
        self.assertEqual(proven["baseline_evidence"]["fixed"]["status"], "infeasible")
        self.assertIs(proven["caps"][0]["feasible"], False)

    def test_no_winner_evidence(self):
        self.c["max_paths"] = 1
        r = optimise(self.c, mode="beam", width=1, budget=1)
        self.assertEqual(r["decision"], "inconclusive")
        self.assertEqual(r["stage_analysis"]["plan"]["evidence"]["status"], "unknown")
        self.c["cohorts"]["complex"]["outages"] = ["Capable"]
        blocked = optimise(self.c, mode="beam", width=1, budget=1)
        self.assertEqual(blocked["decision"], "infeasible")
        self.assertEqual(blocked["caps"][0]["evidence"]["reasons"], ["no_passing_path"])
