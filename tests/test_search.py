import json
from pathlib import Path
import unittest

from routepathopt import optimise
from routepathopt.search import benchmark


class Search(unittest.TestCase):
    def setUp(self):
        self.c=json.loads(Path("examples/card_portfolio.json").read_text())

    def test_frontier(self):
        r=optimise(self.c)
        self.assertEqual([p["monthly_usd"] for p in r["frontier"]],[740,900])
        self.assertEqual(r["caps"][1]["saving_usd"],160)
        self.c["costs"]["extra_path"]=240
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
        self.assertEqual(result["recommendation"]["monthly_usd"],180)
        self.assertGreater(result["search"]["swap_evaluations"],0)
        self.assertLessEqual(result["search"]["evaluated_policies"],8)
        self.assertEqual(result["recommendation"]["mapping"]["complex"][1],"Capable")

    def test_benchmark(self):
        self.assertEqual(benchmark(self.c)["beam"]["gap"],0)
        self.c["costs"]["extra_path"]=240
        self.assertEqual(benchmark(self.c)["swap"]["decision"],"fixed")
        for row in self.c["models"].values(): row["usd"]=0
        self.assertIsNone(benchmark(self.c)["beam"]["relative_gap"])
        self.c["cohorts"]["complex"]["limits"]["max_ms"]=0
        self.assertIsNone(benchmark(self.c)["beam"]["hit"])

    def test_joint(self):
        self.assertEqual(optimise(self.c,max_variable=0)["decision"],"fixed")
        self.assertEqual(optimise(self.c,max_upkeep=79)["decision"],"fixed")
        self.assertIn("max_upkeep",optimise(self.c,max_upkeep=80)["recommendation"]["binding"])
        self.c["cohorts"]["routine"]["allowed"]["analyse"]=["Small"]
        r=optimise(self.c,max_variable=0)
        self.assertEqual(r["search"]["relaxations"],["max_variable"])
        self.assertFalse(r["caps"][0]["feasible"])

    def test_independent_oracle(self):
        from routepathopt.search import compare_suite
        import random, copy
        gen=random.Random(11)
        cases=[]
        for _ in range(15):
            self.c["costs"]["extra_path"]=gen.randrange(400)
            cases.append(copy.deepcopy(self.c))
        report=compare_suite(cases, width=2)
        self.assertEqual(report["feasible_hit_rate"]["swap"],1)
        for c,row in zip(cases,report["runs"]):
            fee=c["costs"]["extra_path"]
            oracle=min(8000*x/100+2000*y/100+(fee if i!=j else 0)
                       for i,x in enumerate([6,9,9,12]) for j,y in [(2,9),(3,12)])
            self.assertAlmostEqual(row["exact"]["cost"],oracle/10000)
            self.assertAlmostEqual(row["swap"]["gap"],0)
