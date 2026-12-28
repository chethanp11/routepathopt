import json
import tempfile
import time
import unittest
from copy import deepcopy

from owner_app import Owner, endpoint, run
from routing_optimizer import (
    OWNER_CONTRACT, Recorder, discover, inspect_capabilities,
    nominate, selection_report, validate,
)
from routing_optimizer.jobs import Workspace
from routing_optimizer.local import Source
from routing_optimizer.nomination import check_row


class OwnerContract(unittest.TestCase):
    def setUp(self):
        self.owner = Owner(paths=True)
        self.data = run(paths=True)
        self.scope = self.data["scope"]

    def test_versions(self):
        caps = self.owner.call("capabilities")
        self.assertEqual(discover(self.owner)["contract"], OWNER_CONTRACT)
        for value in [None, "routing-owner/2", "", False]:
            with self.assertRaises(ValueError):
                inspect_capabilities(dict(caps, contract=value))
        del caps["contract"]
        with self.assertRaises(ValueError):
            inspect_capabilities(caps)
        self.scope.pop("contract")
        with self.assertRaises(ValueError):
            Recorder(self.scope)
        self.assertEqual(validate(nominate(run()))["schema"], "routing-nomination/1")

    def test_recorder(self):
        recorder = Recorder(self.scope)
        for row in self.data["selection"]:
            recorder.observe(**row)
        recorder.freeze()
        for row in self.data["holdout"]:
            recorder.observe(**row)
        packet = nominate(recorder.snapshot())
        self.assertEqual(packet, validate(nominate(self.data)))
        self.assertEqual(packet["schema"], "routing-nomination/2")
        self.assertEqual(packet["result"]["status"], "qualified")
        self.assertAlmostEqual(packet["result"]["experiment"]["total_usd"], .378)
        with self.assertRaises(ValueError):
            validate(dict(packet, schema="routing-nomination/1"))
        row = next(r for r in self.data["holdout"] if "skipped" not in r)
        row["attempts"][-1]["usd"] = None
        self.assertEqual(nominate(self.data)["result"]["status"], "blocked")

    def test_invalid_paths(self):
        skipped = next(r for r in self.data["selection"] if "skipped" in r)
        invoked = next(r for r in self.data["selection"] if "skipped" not in r)
        for row in [
            dict(skipped, skipped={}), dict(skipped, skipped={"planner": "absent"}),
            dict(skipped, skipped={"check": "raw content"}),
            dict(skipped, effective=dict(skipped["effective"], review="bigram@1")),
            dict(invoked, skipped={"check": "off"}),
            dict(invoked, attempts=invoked["attempts"][:-2]),
            dict(invoked, attempts=invoked["attempts"] + [invoked["attempts"][-1]]),
        ]:
            with self.assertRaises(ValueError):
                check_row(self.scope, row, "selection", set())
        wrong = deepcopy(invoked)
        wrong["attempts"][-1]["deployment"] = "unapproved@1"
        with self.assertRaises(ValueError):
            check_row(self.scope, wrong, "selection", set())

    def test_attempt_cost_and_time_are_independent(self):
        row = next(r for r in self.data["holdout"] if "skipped" not in r)
        repeat = dict(row["attempts"][-1], id="again", kind="retry", status="failed",
                      ms=row["ms"] * 2, usd=.003)
        row["attempts"].append(repeat)
        before = row["ms"]
        result = nominate(self.data)["result"]
        self.assertAlmostEqual(result["experiment"]["total_usd"], .381)
        group = result["validation"][row["plan"]]["groups"]["breakdown"]
        self.assertEqual(group["p95_ms"], max(r["ms"] for r in self.data["holdout"]
                         if r["plan"] == row["plan"] and "skipped" not in r))
        self.assertEqual(row["ms"], before)
        repeat.update(kind="fallback", deployment="outside@1")
        with self.assertRaisesRegex(ValueError, "fallback"):
            nominate(self.data)

    def test_read_only_and_no_downgrade(self):
        caps = self.owner.call("capabilities")
        self.assertFalse(inspect_capabilities(dict(caps, isolated=False))["can_test"])
        with tempfile.TemporaryDirectory() as root:
            w = Workspace(root, self.owner)
            p = w.action(dict(op="import", title="read", data=caps))
            with self.assertRaises(ValueError):
                w.action(dict(op="validate", id=p["id"], rev=p["rev"]))
            p = w.action(dict(op="connect", title="live"))
            q = dict(id=p["id"], rev=p["rev"])
            approval = w.action(dict(op="validate", **q))
            self.owner.paths = False
            with self.assertRaises(ValueError):
                w.action(dict(op="start", approval=approval, **q))
            self.assertFalse(self.owner.dispatched)

    def test_shared_binding_and_optional_tool(self):
        s = self.scope
        s["stages"]["second"] = dict(s["stages"]["draft"], conditional=True)
        s["stages"]["optional"] = dict(kind="tool", conditional=True)
        row = self.data["selection"][0]
        with self.assertRaises(ValueError):
            check_row(s, row, "selection", set())
        row["skipped"].update(second="empty", optional="empty")
        self.assertIsNotNone(check_row(s, row, "selection", set()))
        del row["skipped"]["second"]
        with self.assertRaisesRegex(ValueError, "Missing stage"):
            check_row(s, row, "selection", set())

    def test_unobserved_changed_slot_is_not_a_saving(self):
        s = self.scope
        s["stages"]["check"].update(eligible=["bigram@1", "other@1"], signal="request_group")
        s["plans"]["mixed"]["summary"]["review"] = "other@1"
        result = selection_report(s, self.data["selection"])
        self.assertIsNone(next(x for x in result["plans"] if x["plan"] == "mixed")["position"])
        self.assertIn("mixed", result["coverage"]["incomplete"])

    def test_live_recovery(self):
        self.owner.fail_once = True
        with tempfile.TemporaryDirectory() as root, endpoint(self.owner) as url:
            w = Workspace(root, Source(url))
            p = w.action(dict(op="connect", title="paths"))
            def perform(op, **extras):
                return w.action(dict(op=op, id=p["id"], rev=p["rev"], **extras))
            def start():
                perform("start", approval=perform("validate"))
                for _ in range(1000):
                    if not w.jobs:
                        break
                    time.sleep(.01)
                self.assertFalse(w.jobs)
                return perform("open")

            self.assertFalse(self.owner.dispatched)
            p = start()
            self.assertEqual(p["data"]["state"], "reconcile")
            w = Workspace(root, Source(url))
            ref = p["data"]["pending"]["id"]
            original = self.owner.receipts[ref]
            for field in ("id", "scope", "revision", "plan", "run", "pricing_revision",
                          "permissions", "evidence", "contract", "application", "split", "case"):
                self.owner.receipts[ref] = dict(original, **{field: "stale"})
                with self.assertRaisesRegex(ValueError, "identity"):
                    perform("reconcile")
            self.assertEqual(len(self.owner.dispatched), 1)
            self.owner.receipts[ref] = original
            p = perform("reconcile")
            p = start()
            self.assertEqual(len(self.owner.dispatched), 20)
            self.assertEqual(p["data"]["state"], "finished")
            packet = validate(json.loads(perform("export")["text"]))
            self.assertEqual(packet["schema"], "routing-nomination/4")
            self.assertEqual(packet["result"]["candidate"], "mixed")
