"""Compatibility checks for the legacy path-cap calculation."""
from fractions import Fraction
import unittest

from routing_optimizer import load_config, optimise
from routing_optimizer.portfolio import capture, select


class Portfolio(unittest.TestCase):
    def test_limits(self):
        for fixed, cap, ref, valid, kind in [(9, 6, 9, True, "exact"), (6, 6, 9, True, "exact"),
                                            (9, 7, 6, False, "exact"), (9, 7, 6, True, "approximate")]:
            self.assertIsNone(capture(fixed, cap, ref, comparable=valid, reference=kind))
        self.assertEqual(capture(100, 5, 0, comparable=True, reference="exact"), Fraction(95, 100))

    def test_path_caps(self):
        data = load_config("tests/inputs/card_portfolio.json")
        policies, effort = select(data)
        self.assertEqual(effort["reference"], "exact")
        self.assertEqual(policies["cap_1"]["monthly_usd"], 900)
        self.assertEqual(policies["cap_2"]["monthly_usd"], 660)
        self.assertEqual(policies["unrestricted"], optimise(data)["recommendation"])
