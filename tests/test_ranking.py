import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from owner_app import Owner, run
from routing_optimizer import assignments, selection_report


class Selection(unittest.TestCase):
    def setUp(self):
        owner = Owner()
        self.scope = s = owner.s
        s["plans"]["reverse"] = next(
            p for p in assignments(s, 4) if p not in s["plans"].values()
        )
        self.rows = [
            owner.execute(c, k) for c in s["cases"]["selection"] for k in s["plans"]
        ]

    def report(self):
        return selection_report(self.scope, self.rows)

    def test_exact_and_bounded(self):
        s = self.scope
        costs = {}
        for plan in s["plans"]:
            trials = [r for r in self.rows if r["plan"] == plan]
            if all(r["accepted"] for r in trials):
                costs[plan] = sum(
                    s["groups"][s["cases"]["selection"][r["case"]]]
                    * sum(a["usd"] for a in r["attempts"]) / 2 for r in trials
                )
        result = self.report()
        self.assertEqual(result["status"], "best_proven")
        self.assertEqual(result["candidate"], min(costs, key=costs.get))
        self.assertAlmostEqual(result["plans"][0]["usd_per_accepted"], costs["mixed"])
        self.assertIn("breakdown: critical failure", next(
            p["errors"] for p in result["plans"] if p["plan"] == "small"
        ))
        self.assertEqual(result["plans"][1]["roles"], ["current", "no_routing", "best_fixed"])
        del s["plans"]["reverse"]
        s["limits"]["requests"] = 12
        self.rows = [r for r in self.rows if r["plan"] != "reverse"]
        bounded = self.report()
        self.assertEqual(bounded["status"], "best_explored")
        self.assertEqual(bounded["coverage"]["untested"], 1)
        self.assertEqual(bounded["candidate"], "mixed")

    def test_cost_scope_and_tie(self):
        for r in self.rows:
            if r["plan"] == "mixed":
                r["evaluation_usd"] = 1
        self.assertEqual(self.report()["candidate"], "mixed")
        for r in self.rows:
            if r["plan"] == "mixed":
                r["attempts"][-1]["usd"] = .02
        self.assertEqual(self.report()["status"], "no_gain")
        for r in self.rows:
            if r["plan"] == "small":
                r.update(score=1, accepted=True, checks={"reconciles": True})
        self.assertEqual(self.report()["candidate"], "small")

    def test_coverage_and_infeasible(self):
        for r in self.rows:
            r["ms"] += 6000
        self.assertEqual(self.report()["status"], "infeasible")
        self.rows.pop()
        self.assertEqual(self.report()["status"], "insufficient_coverage")

    def test_selection_requires_no_validation_data(self):
        data = run()
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "selection.json"
            path.write_text(json.dumps({k: data[k] for k in ("scope", "selection")}))
            output = subprocess.check_output(
                [sys.executable, "-m", "routing_optimizer", "rank", "--config", str(path)]
            )
            self.assertEqual(json.loads(output), selection_report(data["scope"], data["selection"]))
