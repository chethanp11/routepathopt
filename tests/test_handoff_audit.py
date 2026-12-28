"""Only local owner runs and supplied test amounts are used here."""
from copy import deepcopy
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from entry_app import EntryApp, capture
from routing_optimizer import nominate, validate, digest, inspect_capabilities
from routing_optimizer.jobs import Workspace, saved_receipt


def priced():
    app = EntryApp()
    app.s["pricing_revision"] = "owner-test-1"
    return capture(app)


class Audit(unittest.TestCase):
    def test_redacted_frozen_comparison(self):
        d = priced()
        p = validate(nominate(d))
        self.assertEqual(p["schema"], "routing-nomination/4")
        h = p["result"]["handoff"]
        self.assertEqual(h["selection"]["direct_amounts"], 46)
        self.assertEqual(h["holdout"]["attempts"], 32)
        self.assertIsNone(h["holdout"]["input_tokens"])
        self.assertEqual(h["pricing_revision"], "owner-test-1")
        for field in ("pricing_revision", "revision"):
            other = deepcopy(d)
            other["scope"][field] = "revised"
            with self.assertRaises(ValueError):
                nominate(other)
        for k in ("ledger", "grades", "comparators"):
            other = deepcopy(p)
            other["result"]["handoff"][k] = "not-original"
            other["id"] = digest({a:b for a,b in other.items() if a != "id"})
            with self.assertRaises(ValueError):
                validate(other)
        self.assertEqual(nominate(capture())["schema"], "routing-nomination/3")

    def test_missing_and_metered(self):
        d = priced()
        row = d["holdout"][0]
        attempt = row["attempts"][0]
        attempt.pop("usd")
        attempt.update(input_tokens=100, output_tokens=50, input_per_million=10,
                       output_per_million=20)
        r = nominate(d)["result"]
        self.assertEqual(r["handoff"]["holdout"]["metered_amounts"], 1)
        self.assertEqual(r["status"], "qualified")
        row["evaluation_usd"] = None
        attempt.pop("output_tokens")
        r = nominate(d)["result"]
        self.assertEqual(r["status"], "blocked")
        self.assertEqual(r["handoff"]["holdout"]["missing_amounts"], 1)
        self.assertEqual(r["handoff"]["holdout"]["missing_evaluation"], 1)
        self.assertIsNone(r["experiment"]["total_usd"])

    def test_cli_matches_local_export(self):
        d = priced()
        with tempfile.TemporaryDirectory() as root:
            w = Workspace(root)
            p = w.action(dict(op="import",title="local",data=d))
            saved = w.action(dict(op="export",id=p["id"],rev=p["rev"]))
            source = Path(root) / "recording.json"
            source.write_text(json.dumps(d))
            out = subprocess.check_output([sys.executable, "-m","routing_optimizer","nominate",
                                           "--config", str(source)])
            self.assertEqual(validate(json.loads(out)), validate(json.loads(saved["text"])))

    def test_changed_source(self):
        caps = EntryApp().call("capabilities")
        caps["scope"]["pricing_revision"] = "stale"
        with self.assertRaisesRegex(ValueError, "Pricing revision"):
            inspect_capabilities(caps)

    def test_receipt_probe_is_bound_to_saved_plan(self):
        p = nominate(priced())
        with patch.dict(os.environ, ROUTING_TOKEN="test-private", PROVIDER_API_KEY="test-only"), patch("subprocess.run") as run:
            run.return_value.stdout = "other"
            self.assertFalse(saved_receipt(p["id"]))
            self.assertNotIn("ROUTING_TOKEN",run.call_args.kwargs["env"])
            self.assertNotIn("PROVIDER_API_KEY",run.call_args.kwargs["env"])
            self.assertNotIn(p["id"],run.call_args.args[0])
            run.return_value.stdout = p["id"]
            self.assertTrue(saved_receipt(p["id"]))
        with tempfile.TemporaryDirectory() as root:
            w = Workspace(root)
            a = w.action(dict(op="import",title="local",data=p["evidence"]))
            w.transfers[p["id"]] = dict(state="received")
            with patch("routing_optimizer.jobs.saved_receipt",return_value=False):
                result = w.action(dict(op="receipt",id=a["id"],rev=a["rev"]))
                self.assertEqual(result["state"],"unavailable")
