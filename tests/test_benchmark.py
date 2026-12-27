import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from routing_optimizer.benchmark import benchmark
from routing_optimizer.cards import fixture, grade


def cli(*args):
    return subprocess.run([sys.executable, "-m", "routing_optimizer", "benchmark", *args],
                          capture_output=True, text=True)


class Paired(unittest.TestCase):
    def test_handoff(self):
        result = benchmark("handoff")
        strategies = result["strategies"]
        alt = strategies["selective"]
        self.assertEqual(set(alt["cases"]), set(strategies["fixed"]["cases"]))
        self.assertEqual(alt["paired"]["loss"], ["b31"])
        self.assertEqual(alt["paired"]["gain"], ["r32"])
        self.assertEqual(alt["cases"]["b31"]["answer"], "total100")
        self.assertFalse(grade("total100"))
        self.assertEqual(alt["cohorts"]["routine"]["retry_usd"], .01)
        complex_cases = alt["cohorts"]["complex"]
        self.assertEqual(complex_cases["correction_usd"], .03)
        self.assertEqual(complex_cases["ungraded"], 1)
        self.assertEqual(complex_cases["timeouts"], 1)
        self.assertEqual(complex_cases["coverage"], .75)
        self.assertEqual(complex_cases["max_ms"], 800)

    def test_held_out_has_no_influence(self):
        source = fixture("base")
        before = benchmark(source=source)
        for row in source["cases"]:
            if row["id"] in before["partition"]["ids"]["held_out"]:
                row["responses"] = "MMMMMM"
        after = benchmark(source=source)
        self.assertEqual(after["partition"], before["partition"])
        for key, original in before["strategies"].items():
            self.assertEqual(original["mapping"], after["strategies"][key]["mapping"])
        self.assertNotEqual(before["strategies"], after["strategies"])

    def test_partial(self):
        for limit in (0, 1, 289):
            result = benchmark(calls=limit)
            self.assertEqual(result["status"], "partial")
            self.assertEqual(result["experiment"]["calls"], limit)
            self.assertTrue(result["untested"])
            self.assertNotIn("strategies", result)
        data = fixture("base")
        data["cases"][-1]["exclude"] = "withdrawn"
        self.assertEqual(benchmark(source=data)["status"], "insufficient")

    def test_cli(self):
        a = cli("--scenario", "handoff")
        self.assertEqual(a.returncode, 0, a.stderr)
        self.assertEqual(json.loads(a.stdout), benchmark("handoff"))
        self.assertEqual(cli("--max-usd", "0").returncode, 2)
        with tempfile.TemporaryDirectory() as root:
            out = Path(root) / "results.json"
            self.assertEqual(cli("--scenario", "handoff", "--output", str(out)).returncode, 0)
            self.assertEqual(cli("--output", str(out)).returncode, 2)
            self.assertEqual(a.stdout, out.read_text())

    def test_selection_reacts_only_to_development_changes(self):
        for day in ("1", "2"):
            data = fixture("base")
            for row in data["cases"]:
                if row["id"] == f"r{day}1":
                    row["responses"] = "MMFFFF"
            changed = benchmark(source=data)
            self.assertEqual(changed["strategies"]["unrestricted"]["mapping"]["routine"][1],
                             "Medium")
