import runpy
import unittest
from routing_optimizer.reassessment import _historical_review as reassess

demo = runpy.run_path("scripts/check_lifecycle.py")


class Review(unittest.TestCase):
    def test_decisions(self):
        p,t = demo["example"](),demo["terms"]()
        r = reassess(p,t)
        self.assertEqual((r["decision"],r["net_usd"],r["affected"]),("replace",98,["standard"]))
        for changes in (dict(hourly_usd=69),dict(minimum_usd=98),dict(migration_usd=180)):
            self.assertEqual(reassess(p,dict(t,**changes))["decision"],"keep")
        for changes in (dict(hours=None),dict(hourly_usd=None),dict(scope="model"),
                        dict(excluded=["review"])):
            out = reassess(p,dict(t,**changes))
            self.assertEqual(out["decision"],"gather_evidence")
            self.assertIsNone(out["proposal"])

    def test_retire(self):
        p,t = demo["example"](consolidate=True),demo["terms"]()
        t["retire_path"] = ["A","B","B","A"]
        self.assertEqual(reassess(p,t)["decision"],"retire")

    def test_paired_inputs(self):
        p,t = demo["example"](),demo["terms"]()
        row = p["comparison"]["recordings"]["results"]["standard0"]["candidate"]
        row["charges"]["dispatch"] = 5
        self.assertEqual(reassess(p,t)["decision"],"keep")
        row["charges"]["dispatch"] = None
        self.assertEqual(reassess(p,t)["decision"],"gather_evidence")
        for pair in p["comparison"]["recordings"]["results"].values():
            pair["candidate"]["charges"]["dispatch"] = .03
            pair["candidate"]["ms"] = 1450
        self.assertIn("standard.max_ms",reassess(p,t)["reasons"])
