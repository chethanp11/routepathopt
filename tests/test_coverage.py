import unittest
from routing_optimizer.coverage import coverage
from test_history import record, ingest


def matrix(rows):
    return coverage(ingest(rows),workflow="w1",split="held_out",cohorts=["routine"],
                    paths={"base":"v1","cheap":"v2"},baseline="base")


def alt(**changes):
    return record(**dict(dict(path="cheap",policy="v2",billed_usd=.02),**changes))


class Support(unittest.TestCase):
    def test_fixed_logs(self):
        r = matrix([record()])
        self.assertEqual(r["needs_replay"][0]["path"],"cheap")
        self.assertEqual(r["matrix"][1]["origins"],{"unsupported":0})
        self.assertIsNone(r["matrix"][1]["measured_saving_usd_per_case"])

    def test_support(self):
        r = matrix([record(),alt()])["matrix"][1]
        self.assertAlmostEqual(r["measured_saving_usd_per_case"],.03)
        self.assertEqual(r["period"],["2026-12-01"]*2)
        for edit in (dict(context="different"),dict(grade=None),dict(origin="simulated"),
                     dict(origin="replayed"),dict(review_minutes=1),dict(billed_usd=None,flat_usd=.01)):
            self.assertIsNone(matrix([record(),alt(**edit)])["matrix"][1]["measured_saving_usd_per_case"])

    def test_sources(self):
        row = alt(billed_usd=None,flat_usd=.02,grade=None,end_ms=None,review_minutes=None)
        m = matrix([record(),row])["matrix"][1]["metrics"]
        self.assertEqual(m["charges"],{"user":1})
        self.assertEqual(m["usage"],{"observed":1})
        for key in ("timing","quality","human","full_cost"):
            self.assertEqual(m[key],{"missing":1})
        with self.assertRaises(ValueError):
            matrix([record(),alt(split="selection")])
