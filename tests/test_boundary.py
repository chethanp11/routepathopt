import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from owner_app import run
from routing_optimizer import optimise, nominate, validate
from routing_optimizer.jobs import Workspace
from test_contract import cli


class Boundary(unittest.TestCase):
    def test_execution_only(self):
        c = json.loads(Path("tests/inputs/card_portfolio.json").read_text())
        with tempfile.TemporaryDirectory() as folder:
            p = Path(folder) / "costs.json"
            for fees in (dict(extra_path=90000), {}, dict(extra_path=0)):
                c["costs"] = dict(router_per_request=0, **fees)
                p.write_text(json.dumps(c))
                for mode in ["exact", "beam"]:
                    r = optimise(c, mode=mode)
                    self.assertEqual(r["recommendation"]["monthly_usd"], 660)
                    self.assertNotIn("break_even", r)
                self.assertEqual(
                    json.loads(cli("optimise", "--config", p).stdout)["decision"],
                    "optimized_routing",
                )
            self.assertEqual(
                cli("optimise", "--config", p, "--max-upkeep", "20").returncode, 2
            )
            c["costs"] = {"router_per_request": 0.05}
            self.assertEqual(optimise(c)["decision"], "fixed")
            del c["costs"]["router_per_request"]
            with self.assertRaises(ValueError):
                optimise(c)

    def test_contract(self):
        d = run()
        p = nominate(d)
        self.assertEqual(validate(p), p)
        for k, v in (("unit", "EUR"), ("candidate", "other")):
            bad = json.loads(json.dumps(p))
            bad["result"][k] = v
            with self.assertRaises(ValueError):
                validate(bad)
        for tag in ("teaching", "synthetic", "measured+mixed", "mixed-runs"):
            with self.assertRaises(ValueError):
                nominate(dict(d, scope=dict(d["scope"], source=tag)))
        d["holdout"][0]["attempts"][0]["id"] = d["selection"][0]["attempts"][0]["id"]
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            nominate(d)

    def test_compatibility(self):
        from entry_app import capture
        p = nominate(capture())
        with tempfile.TemporaryDirectory() as folder:
            w = Workspace(Path(folder) / "work.db")
            with self.assertRaisesRegex(ValueError, "entry observations"):
                w.transfer(nominate(run()))
            with (
                patch("importlib.util.find_spec", return_value=None),
                self.assertRaisesRegex(ValueError, "save"),
            ):
                w.transfer(p)
            with (
                patch("importlib.util.find_spec", return_value=True),
                patch("subprocess.run") as probe,
                patch("subprocess.Popen") as send,
            ):
                probe.return_value.stdout = "routing-nomination/0"
                with self.assertRaisesRegex(ValueError, "Upgrade"):
                    w.transfer(p)
                send.assert_not_called()
                self.assertEqual(w.transfers, {})
