import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from routing_optimizer import load_config, optimise


def cli(*args):
    return subprocess.run([sys.executable, "-m", "routing_optimizer", *args],
                          text=True, capture_output=True)


class Examples(unittest.TestCase):
    def test_installed(self):
        with tempfile.TemporaryDirectory() as root:
            for original in Path("tests/inputs").glob("*.json"):
                dest = Path(root) / original.name
                self.assertEqual(cli("example", original.stem, dest).returncode, 2)
                self.assertFalse(dest.exists())

    def test_compatibility(self):
        for f in Path("tests/fixtures").glob("*.json"):
            path = Path("tests/inputs") / f.name
            ref = json.loads(f.read_text())
            result = optimise(load_config(path))
            self.assertEqual(result["stages"],ref["stages"])
            self.assertEqual(result["monthly_requests"],ref["monthly_requests"])
            self.assertEqual(result["cost_scope"],"execution_only")
            self.assertEqual(result["policy"] is None,ref["policy"] is None)
            self.assertEqual(json.loads(f.read_text()),ref)
            cmd = cli("optimise", "--config", path, "--compare", "2000")
            self.assertEqual(cmd.returncode, 2 if not ref["policy"] else 0)
            report = json.loads(cmd.stdout)
            self.assertEqual(report.pop("comparison"),optimise(load_config(path),volume=2000))
            self.assertEqual(report,result)

    def test_invalid(self):
        with tempfile.TemporaryDirectory() as d:
            for data in ('{"schema":"routing-optimizer/999"}', '{'):
                p = Path(d)/"input.json"
                p.write_text(data)
                error = cli("optimise", "--config", p)
                self.assertEqual(error.returncode, 2)
                self.assertNotIn("Traceback", error.stderr)

    def test_preflight(self):
        with tempfile.TemporaryDirectory() as root:
            source, report, policy = [Path(root)/x for x in ("in", "report", "proposal")]
            original = Path("tests/inputs/card_portfolio.json").read_bytes()
            source.write_bytes(original)
            report.write_text("previous")
            policy.write_text("old")
            args = ("optimise", "--config", source, "--output", report, "--policy", policy)
            self.assertEqual(cli(*args).returncode, 2)
            self.assertEqual((report.read_text(), policy.read_text()), ("previous", "old"))
            report.unlink()
            report.hardlink_to(source)
            self.assertEqual(cli(*args[:-2]).returncode, 2)
            self.assertEqual(source.read_bytes(), original)
