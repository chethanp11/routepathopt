import unittest
from fractions import Fraction
from itertools import product

from routing_optimizer.benchmark import benchmark
from routing_optimizer.cards import fixture
from routing_optimizer.portfolio import capture


class Portfolio(unittest.TestCase):
    def test_independent_cent_oracle(self):
        # Enumerate the eligible analysis costs directly. Plan and draft cost 5c.
        for scenario, weights, expected in [("base", (80, 5, 15), .96),
                                             ("counterexample", (40, 40, 20), .80)]:
            report = benchmark(scenario)
            strategies = report["strategies"]
            self.assertEqual(report["search"]["reference"], "exact")
            self.assertEqual(report["search"]["variable_mappings"], 48)
            self.assertEqual(strategies["single"]["monthly_total_usd"], 12000)
            self.assertEqual(strategies["fixed"]["monthly_total_usd"], 9000)
            self.assertEqual(strategies["independent"]["mapping"]["breakdown"],
                             ["Capable", "Medium", "Small"])
            for cap in range(1, 4):
                result = strategies[f"cap_{cap}"]
                best = min(sum(w * (5 + c) for w, c in zip(weights, combination)) * 10
                           for combination in product((1, 2, 4), (2, 4), (4,))
                           if len(set(combination)) <= cap)
                self.assertEqual(result["monthly_variable_usd"], best)
                self.assertEqual(result["net_monthly_saving_usd"], 9000 - best - (cap-1)*80)
            self.assertEqual(report["path_caps"][1]["variable_savings_captured"], expected)
            self.assertEqual(report["path_caps"][1]["meets_95_percent"], expected >= .95)
            for row in strategies.values():
                self.assertEqual(sorted(row["cases"]), report["partition"]["ids"]["held_out"])

    def test_hypothesis_limits(self):
        for fixed, cap, ref, valid, kind in [(9, 6, 9, True, "exact"), (6, 6, 9, True, "exact"),
                                            (9, 7, 6, False, "exact"), (9, 7, 6, True, "approximate")]:
            self.assertIsNone(capture(fixed, cap, ref, comparable=valid, reference=kind))
        self.assertEqual(capture(100, 5, 0, comparable=True, reference="exact"), Fraction(95, 100))
        self.assertTrue(all(v["variable_savings_captured"] is None
                            for v in benchmark("handoff")["strategies"].values()))

    def test_fee_reversal(self):
        report = benchmark(upkeep=120)
        self.assertEqual(report["path_caps"][2]["marginal_net_usd"], -20)
        self.assertEqual(report["strategies"]["selective"]["paths"], 2)
        self.assertEqual(report["strategies"]["unrestricted"]["paths"], 3)
        self.assertEqual(report["path_caps"][1]["variable_savings_captured"], .96)
        self.assertEqual(report["experiment"]["spent_micros"], 7924000)

    def test_no_leakage_or_unsupported_claim(self):
        data = fixture("base")
        original = benchmark(source=data)
        data["cases"][-1]["responses"] = "UUUUUU"
        changed = benchmark(source=data)
        self.assertEqual(original["search"], changed["search"])
        self.assertIsNone(changed["path_caps"][1]["meets_95_percent"])
        self.assertEqual(original["experiment"]["calls"], 352)
        short = benchmark(calls=351)
        self.assertEqual(short["status"], "partial")
        self.assertEqual(len(short["untested"]), 1)
        self.assertNotIn("path_caps", short)
        exact = benchmark(calls=352, micros=7924000)
        self.assertEqual(exact["path_caps"], original["path_caps"])
        self.assertEqual(exact["experiment"]["remaining_micros"], 0)

    def test_low_volume_and_tie(self):
        low = benchmark(volume=1000)
        self.assertEqual(low["search"]["selected_on_development"], "fixed")
        self.assertEqual(low["path_caps"][1]["net_monthly_saving_usd"], -56)
        tie = benchmark(volume=80000)
        self.assertEqual(tie["strategies"]["selective"]["paths"], 2)
        self.assertEqual(tie["path_caps"][-1]["marginal_net_usd"], 0)
        self.assertFalse(benchmark("handoff")["comparison_supported"])
