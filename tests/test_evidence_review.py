from pathlib import Path
import runpy
import unittest

from routing_optimizer import assess
from test_economics import setup
from test_trial import batch, Fake, run_fake


class Review(unittest.TestCase):
    def test_combined(self):
        example = runpy.run_path(str(Path("scripts/review_evidence.py")))
        report = example["demo"]()
        self.assertEqual((report["matched"],report["decision"]),(100,"supported"))
        self.assertEqual(report["missing_snapshot"]["decision"],"gather_evidence")
        self.assertEqual(report["benchmark_stop"],"partial")
        self.assertEqual(report["correct_predictions"]["saving_after_upkeep_usd"],2.30)
        self.assertEqual(report["six_wrong"]["saving_after_upkeep_usd"],-1.06)
        self.assertEqual(report["six_wrong"]["decision"],"keep_fixed")
        rows,approved = example["fixture"]()
        rows[0]["billed_usd"] = None
        _,replay,review = example["replay_batch"](rows,approved)
        self.assertEqual(review["cohorts"]["routine"]["gaps"],["usd"])
        self.assertIsNone(example["sensitivity"](replay["pairs"],0,.5)["saving_after_upkeep_usd"])

    def test_demo_separation(self):
        blank = assess(dict(schema="routing-optimizer-assessment/1"))
        self.assertFalse(blank["catalogue"])
        profile = setup()
        def result():
            r = assess(profile)
            return r["metering"]["total_usd"],r["economics"]["costs"]["fixed"]["monthly"]
        self.assertEqual(result(),(.02504,20))
        profile["attempts"][0]["usage"]["input"] += 1
        self.assertEqual(result(),(.02704,20))
        profile["economics"]["lines"][2]["minutes"] *= 2
        self.assertEqual(result(),(.02704,40))
        profile["tariffs"]["card"]["rates"]["uncached"]["usd"] = 3
        self.assertEqual(result(),(.03704,40))
        del profile["economics"]["roles"]["ops"]
        self.assertIsNone(assess(profile)["economics"]["net_benefit_usd"])
        p,f = batch(),Fake()
        p["tariffs"].clear()
        with self.assertRaises(ValueError):
            run_fake(p,f)
        self.assertEqual(f.calls,0)
