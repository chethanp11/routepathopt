import json
import tempfile
import unittest
from pathlib import Path

from routing_optimizer import assess


def profile():
    w = json.loads(Path("tests/inputs/card_portfolio.json").read_text())
    w["max_paths"] = 2
    for i, model in enumerate(w["models"].values()):
        model.update(provider="lab", deployment=f"lab/team.v1:model-{i}", revision="rev1")
    return dict(schema="routing-optimizer-assessment/1", as_of="2026-12-27",
                evidence_revision="data-v1", split="selection", workflow=w)


class Profile(unittest.TestCase):
    def test_file_and_reuse(self):
        p = profile()
        a = assess(p)
        self.assertEqual(a["recommendation"]["monthly_usd"], 660)
        with tempfile.TemporaryDirectory() as tmp:
            f = Path(tmp) / "input.json"
            f.write_text(json.dumps(p))
            self.assertEqual(a, assess(f, expected_run_id=a["run_id"]))
        p["workflow"]["models"]["Small"]["usd"] = .02
        with self.assertRaisesRegex(ValueError, "changed"):
            assess(p, expected_run_id=a["run_id"])
        p["split"] = "held_out"
        self.assertIsNone(assess(p)["policy"])

    def test_adjustments(self):
        p = profile()
        m = p["workflow"]["models"]["Small"]
        m["usd"] = dict(value=None, fallback=.01, enabled=False, reason="sensitivity")
        self.assertIn("models.Small.usd", assess(p)["missing"])
        m["usd"]["enabled"] = True
        a = assess(p)
        self.assertEqual(a["decision"], "optimized_routing")
        self.assertEqual(a["without_fallbacks"]["decision"], "incomplete")
        m["usd"] = dict(value=0, override=.01, enabled=True, reason="forecast", source="measured")
        self.assertEqual(assess(p)["inputs"]["models.Small.usd"]["original"], 0)
        m["usd"]["enabled"] = False
        self.assertEqual(assess(p)["inputs"]["models.Small.usd"]["value"], 0)
        m["usd"] = dict(value=None, source="excluded")
        a = assess(p)
        self.assertIsNone(a["policy"])
        self.assertEqual(a["inputs"]["models.Small.usd"]["source"], "excluded")
        self.assertEqual(a["inputs"]["models.Small.ms"]["value"], 100)

    def test_invalid(self):
        for bad in (dict(unit="minutes"), dict(revision="v2"), dict(until="2026-12-01")):
            p = profile()
            p["workflow"]["models"]["Small"]["ms"] = dict(value=1, **bad)
            with self.assertRaises(ValueError):
                assess(p)
        p = profile()
        p["workflow"]["models"]["Capable"]["deployment"] = "lab/team.v1:model-0"
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            assess(p)
        p = profile()
        p["workflow"]["stages"][0]["models"] = ["unknown"]
        with self.assertRaisesRegex(ValueError, "Undeclared"):
            assess(p)
        p = profile()
        p["workflow"]["max_paths"] = dict(value=None, fallback=2, enabled=True, reason="demo")
        with self.assertRaises(ValueError):
            assess(p)
