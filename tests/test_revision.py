"""Retest an unchanged application. All tariffs are test inputs."""
import unittest
from entry_app import EntryApp, capture
from owner_app import now
from routing_optimizer.recording import reconcile_attempts, discover
from routing_optimizer.jobs import scope_data
from routing_optimizer.nomination import nominate, digest
from routing_optimizer.revision import impact, reference


class RevisionApp(EntryApp):
    reuse = None

    def __init__(self):
        super().__init__(mode="callback")
        self.s["entry"]["default"] = "summary"
        self.s["cases"]["selection"]["selection4"] = "summary"
        self.s["entry"]["events"]["selection4"] = dict(self.s["entry"]["events"]["selection0"], id="obs.selection4", label=None, reason="missing")
        self.s["limits"].update(requests=30)

    def call(self, path, payload=None, timeout=None):
        obj = super().call(path, payload, timeout)
        if path == "capabilities" and self.reuse:
            obj["reuse_selection_from"] = self.reuse
        return obj

    def revise(self, packet):
        self.reuse = packet["id"]
        self.s["plans"]["small"]["summary"]["draft"] = "bigram@1"
        cases = self.s["cases"]["holdout"]
        events = self.s["entry"]["events"]
        for old in list(cases):
            new = "fresh" + old[-1]
            cases[new] = cases.pop(old)
            events[new] = dict(events.pop(old), id="obs."+new, at=now())


class Revision(unittest.TestCase):
    def setUp(self):
        self.app = RevisionApp()
        self.snapshot = capture(self.app)
        self.packet = nominate(self.snapshot)
        self.app.revise(self.packet)
        self.old = dict(packet=self.packet, source_id="same", run="one")
        self.doc = dict(schema="routing-recheck/1", plan_id=self.packet["id"],
                        scope=digest(self.snapshot["scope"]), reason="deployment",
                        checks=["permissions","selection","fresh_holdout"])

    def preview(self, reason="deployment"):
        caps = discover(self.app)
        d = dict(scope_data(caps.pop("scope")), access=caps, source_id="same")
        impact(d, self.old, reference(dict(self.doc, reason=reason), self.packet))
        self.assertFalse(self.app.dispatched)
        self.assertFalse(d["holdout"])
        return d["impact"]

    def test_change_only_summary(self):
        p = self.preview()
        self.assertEqual(p["reused"], 12)
        self.assertEqual([c["case"] for c in p["rerun"]], ["selection0", "selection2", "selection4"])
        self.assertEqual(self.preview("prompt")["reused"], 0)
        self.app.s["entry"]["revision"] = "new"
        self.assertEqual(self.preview()["reused"], 0)

    def test_fail_closed(self):
        for edit in (dict(plan_id="other"),dict(command="unsupported"),dict(scope="wrong")):
            with self.assertRaises(ValueError):
                reference(dict(self.doc, **edit), self.packet)
        self.app.reuse = None
        self.assertEqual(self.preview()["reused"], 0)
        self.app.s["entry"]["events"]["fresh1"]["id"] = "obs.holdout1"
        with self.assertRaisesRegex(ValueError, "Fresh holdout"):
            self.preview()

    def test_equal_cost_does_not_hide_counter_mismatch(self):
        recording = capture(EntryApp("included"))
        items = [a for split in ("selection", "holdout") for row in recording[split] for a in row["attempts"]]
        from routing_optimizer.nomination import rank
        items[0].update(input_tokens=12, output_tokens=8)
        recording["frozen"] = digest(rank(recording["scope"], recording["selection"]))
        bills = [dict(id=a["id"], usd=a["usd"]) for a in items]
        bills[0].update(input_tokens=12, output_tokens=8)
        good = reconcile_attempts(recording, bills)
        self.assertTrue(good["matched"])
        self.assertEqual(good["usage_pairs_matched"], 1)
        bills[0].update(input_tokens=13)
        result = reconcile_attempts(recording, bills)
        self.assertFalse(result["matched"])
        self.assertEqual(result["usage_conflicts"], [items[0]["id"]])
        bills[0].update(input_tokens=True)
        with self.assertRaises(ValueError):
            reconcile_attempts(recording, bills)

    def test_bills(self):
        for basis in ("included","separate"):
            recording = capture(EntryApp(basis))
            bills = [dict(id=a["id"],usd=a["usd"]) for split in ("selection","holdout")
                     for row in recording[split] for a in row["attempts"]]
            if basis == "separate":
                bills.extend(dict(id=x["id"],usd=x["usd"]) for x in recording["scope"]["entry"]["events"].values())
            result = reconcile_attempts(recording, bills)
            self.assertTrue(result["matched"])
            self.assertEqual(result["execution_usd"], result["owner_usd"])
            with self.assertRaises(ValueError):
                reconcile_attempts(recording, bills + bills[:1])
            bills[0]["usd"] += .01
            self.assertTrue(reconcile_attempts(recording, bills)["changed"])
            self.assertTrue(reconcile_attempts(recording, bills[1:])["missing"])

    def test_fixed_only_without_entry(self):
        from owner_app import Owner
        from routing_optimizer.nomination import fixed
        app = Owner(paths=True)
        app.s["no_routing"] = None
        del app.s["plans"]["mixed"]
        result = nominate(capture(app))["result"]
        self.assertNotIn("entry", result)
        self.assertTrue(all(fixed(app.s["plans"][k]) for k in result["holdout"]))
        self.assertNotEqual(result["status"], "qualified")

    def test_cannot_relabel_old_validation(self):
        from unittest.mock import patch
        from routing_optimizer.jobs import resolve
        caps = discover(self.app)
        d = dict(scope_data(caps.pop("scope")), access=caps, source_id="same")
        impact(d, self.old)
        row = self.app.execute("fresh0", "current")
        row["attempts"][0]["id"] = self.snapshot["holdout"][0]["attempts"][0]["id"]
        d["pending"] = dict(plan="current",case="fresh0",split="holdout",cap_usd=1)
        with patch("routing_optimizer.jobs.read_receipt",return_value=row):
            with self.assertRaisesRegex(ValueError, "Prior validation receipt"):
                resolve(d, row)
        self.assertFalse(d["holdout"])

    def test_good_average_does_not_override_mandatory_failure(self):
        data = capture()
        r = next(row for row in data["holdout"] if row["plan"] == "mixed")
        r["checks"]["reconciles"] = False
        self.assertEqual(r["score"], 1)
        self.assertEqual(nominate(data)["result"]["status"], "blocked")
