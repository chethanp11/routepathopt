import unittest

from routing_optimizer import assess
from test_metering import sample
from routing_optimizer.benchmark import benchmark


def setup():
    p = sample()
    p["economics"] = dict(months=12, additional_only=True, roles={"dev":100, "ops":40},
                          excluded=["correction","labelling","migration","retest","release"],
                          lines=[dict(id="build", category="development", side="routed", basis="once",
                                      hours=2, role="dev"),
                                 dict(id="api", category="integration", side="routed", basis="once",usd=0),
                                 dict(id="check",category="review",side="common",basis="monthly",
                                      minutes=30,role="ops"),
                                 dict(id="run",category="support",side="routed",basis="monthly",usd=60)])
    return p


class Costs(unittest.TestCase):
    def test_reversal(self):
        p = setup()
        result = assess(p)["economics"]
        self.assertEqual(result["monthly_savings_usd"], 100)
        self.assertEqual(result["payback_months"], 2)
        self.assertEqual(result["net_benefit_usd"], 1000)
        self.assertEqual(result["costs"]["fixed"]["monthly"], 20)
        p["economics"]["lines"][-1]["usd"] = 180
        r = assess(p)
        self.assertEqual(r["decision"], "selective")
        self.assertEqual(r["economics"]["lower_spend"], "fixed")
        self.assertIsNone(r["economics"]["payback_months"])

    def test_partial(self):
        p = setup()
        del p["economics"]["roles"]["ops"]
        r = assess(p)
        self.assertIn("check", r["economics"]["missing"])
        self.assertEqual(r["inputs"]["economics.check.minutes"]["value"], 30)
        self.assertIsNone(r["economics"]["monthly_savings_usd"])
        self.assertIsNone(r["economics"]["net_benefit_usd"])
        self.assertEqual(r["metering"]["case_elapsed_ms"]["c"], 130)

    def test_failed_grade_and_shared(self):
        p = setup()
        event = dict(p["attempts"][0], kind="grader", stage="grade", status="failed", id="g", billed_usd=.1)
        del event["tariff"]
        p["attempts"].append(event)
        e = p["economics"]
        e["experiment"] = dict(reserved_usd=2, authorised_usd=10)
        e["lines"].append(dict(id="manual",category="human_grading",side="common",
                               basis="experiment",minutes=15,role="ops"))
        r = assess(p)["economics"]["experiment"]
        self.assertEqual(r["actual_usd"], .1)
        self.assertEqual(r["recorded_total_usd"], 10.12504)
        self.assertEqual(r["reserved_usd"], 2)
        self.assertEqual(r["authorised_usd"], 10)
        self.assertEqual(r["by_kind_usd"]["derived"]["human_grading"],10)
        e["lines"].append(e["lines"][-1])
        with self.assertRaises(ValueError):
            assess(p)
        e["lines"][0]["usd"] = 50
        with self.assertRaisesRegex(ValueError,"direct"):
            assess(p)

    def test_budget_stop(self):
        b = benchmark(calls=1)
        self.assertEqual(b["status"], "partial")
        self.assertIsNone(b["experiment"]["invoice_micros"])
        self.assertEqual(b["experiment"]["simulated_micros"], b["experiment"]["spent_micros"])
