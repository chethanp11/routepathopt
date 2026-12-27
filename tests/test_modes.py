import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from routing_optimizer import assess
from routing_optimizer.studio import calculate
from test_metering import sample


class Modes(unittest.TestCase):
    def compare(self, data):
        py = assess(data)
        source = json.dumps(data)
        self.assertEqual(calculate(dict(source=source)), dict(report=py, chart=[]))
        with tempfile.TemporaryDirectory() as tmp:
            f = Path(tmp)/"profile.json"
            f.write_text(source)
            cli = subprocess.run([sys.executable, "-m", "routing_optimizer", "assess", "--config", str(f)],
                                 capture_output=True, text=True)
            self.assertEqual(cli.returncode, 0 if py["policy"] else 2, cli.stderr)
            self.assertEqual(json.loads(cli.stdout), py)
        return py

    def test_empty_and_noncard(self):
        r = self.compare(dict(schema="routing-optimizer-assessment/1"))
        self.assertIn("models", r["missing"])
        self.assertEqual(r["catalogue"], {})
        p = json.loads(Path("docs/assessment.json").read_text())
        a = self.compare(p)
        self.assertEqual(a["stage_analysis"]["verify"]["models"], {"standard":"A","exception":"B"})
        self.assertEqual(len(a["stages"]),4)
        self.assertNotIn("Small",json.dumps(a))
        p["workflow"].pop("models")
        self.assertIn("models",self.compare(p)["missing"])

    def test_observations_edits_and_reset(self):
        p = sample()
        row = p["workflow"]["models"]["Small"]
        del row["usd"], row["ms"]
        row["sample"] = "a1"
        p["workflow"]["cohorts"]["complex"]["default"]["acceptance"] = dict(source="measured",value=1)
        p["attempts"][0].pop("tariff")
        p["attempts"][0]["billed_usd"] = .01
        a = self.compare(p)
        self.assertEqual(a["metering"]["attempts"]["a1"]["source"], "billed_usd")
        p["attempts"][0]["billed_usd"] = .02
        self.assertNotEqual(a["run_id"], self.compare(p)["run_id"])
        p["split"] = "held_out"
        self.assertIsNone(self.compare(p)["policy"])
        p["split"] = "selection"
        m = p["workflow"]["models"]["Capable"]
        m["usd"] = dict(value=None,fallback=.04,enabled=True,reason="testing")
        self.assertEqual(self.compare(p)["without_fallbacks"]["decision"], "incomplete")
        m["usd"]["enabled"] = False
        self.assertIsNone(self.compare(p)["policy"])

    def test_policy_source_and_optional_costs(self):
        p = sample()
        p["workflow"]["models"]["judge"] = dict(provider="local",deployment="grade:1",revision="v1")
        p["constraints"] = dict(max_variable=0)
        a = self.compare(p)
        self.assertEqual(a["decision"], "fixed")
        p["constraints"]["max_variable"] = dict(value=1, source="measured")
        with self.assertRaises(ValueError):
            assess(p)
        p["constraints"]["max_variable"] = None
        self.assertIn("constraints.max_variable", self.compare(p)["missing"])

    def test_occurrence_basis(self):
        from test_economics import setup
        p = setup()
        lines = p["economics"]["lines"]
        lines[0].update(basis="per_release", count=2)
        lines[-1].update(basis="per_case",count=3, usd=20)
        economics = self.compare(p)["economics"]
        self.assertEqual(economics["payback_months"],4)
        self.assertEqual(economics["net_benefit_usd"],800)
        lines[0].pop("count")
        self.assertIsNone(self.compare(p)["economics"]["payback_months"])
