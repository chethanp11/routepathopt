from copy import deepcopy
import tempfile
import time
import unittest

from entry_app import EntryApp, capture
from owner_app import run
from routing_optimizer import nominate, validate, digest, rank, Recorder
from routing_optimizer.jobs import Workspace


def freeze(d):
    r = rank(d["scope"], d["selection"])
    d["frozen"] = digest(r)
    d["holdout"] = [a for a in d["holdout"] if a["plan"] in r["holdout"]]
    return d


class EntryEvidence(unittest.TestCase):
    def test_entry_callback(self):
        app = EntryApp(mode="callback")
        with tempfile.TemporaryDirectory() as folder:
            w = Workspace(folder, app)
            p = w.action(dict(op="connect", title="approved"))
            q = dict(id=p["id"], rev=p["rev"])
            w.action(dict(op="start", approval=w.action(dict(op="validate", **q)), **q))
            for _ in range(500):
                if not w.jobs:
                    break
                time.sleep(.01)
            d = w.action(dict(op="open", **q))["data"]
            self.assertEqual(d["state"], "finished")
            packet = validate(d["packet"])
            self.assertEqual(packet["schema"], "routing-nomination/4")
            self.assertEqual(packet["result"]["handoff"]["pricing_revision"], "test-rates-1")
            calls = [a for row in d["selection"] for a in row["attempts"] if a["deployment"]]
            self.assertEqual(packet["result"]["handoff"]["selection"]["incomplete_usage"], len(calls))
            self.assertEqual(len({x["entry"]["event"] for x in app.dispatched}), 8)
            self.assertEqual(len(app.dispatched), 20)
            self.assertAlmostEqual(sum(x["usd"] for x in d["events"]), .386)

    def test_costs_locks_and_aliases(self):
        d = capture()
        s = d["scope"]
        p = nominate(d)
        r = p["result"]
        self.assertEqual(r["status"], "qualified")
        self.assertEqual(r["single_status"], "infeasible")
        self.assertEqual(r["fixed"], "current")
        self.assertEqual(r["optimized"], "mixed")
        self.assertAlmostEqual(r["experiment"]["total_usd"], .386)
        self.assertAlmostEqual(r["entry"]["savings_per_accepted"]["fixed_to_optimized"], .012)
        self.assertEqual(len(r["entry"]["assignments"]), 2)
        self.assertIsNone(r["entry"]["savings_per_accepted"]["single_to_fixed"])
        s["no_routing"] = "current"
        with self.assertRaisesRegex(ValueError, "Single-model"):
            rank(s, d["selection"])
        s["no_routing"] = None
        s["stages"]["planner"]["eligible"] = ["rules@1", "bigram@1"]
        r = nominate(freeze(d))["result"]
        self.assertEqual((r["status"],r["single_status"]), ("blocked","unmeasured"))
        self.assertNotIn("entry", validate(nominate(run()))["result"])

    def test_order_identity_and_fallback(self):
        d = capture()
        a = d["holdout"][0]
        for k,v in [("event","replaced"),("label","breakdown"),("revision","new"),
                    ("at",d["scope"]["entry"]["events"][a["case"]]["at"])]:
            bad = deepcopy(d)
            bad["holdout"][0]["choice"][k] = v
            with self.assertRaises(ValueError):
                nominate(bad)
        repeat = next(r for r in d["holdout"] if "skipped" not in r)
        repeat["attempts"][-1]["deployment"] = "unigram@1"
        with self.assertRaisesRegex(ValueError, "deployment"):
            nominate(d)
        repeat["attempts"][-1]["deployment"] = "bigram@1"
        last = a["attempts"][-1]
        last["status"] = "failed"
        a["attempts"].append(dict(last,id="recover",deployment="unigram@1",kind="fallback",status="ok"))
        with self.assertRaisesRegex(ValueError, "Fallback"):
            nominate(d)
        d["scope"]["entry"]["fallbacks"] = dict(draft=["unigram@1"])
        r = nominate(freeze(d))["result"]["validation"][a["plan"]]["overall"]
        self.assertEqual((r["fallbacks"],r["fallback_usd"]), (1,.02))

    def test_defaults_and_independent_labels(self):
        for label,reason in [(None,"missing"),("other","unknown"),("summary","uncertain")]:
            app = EntryApp()
            entry = app.s["entry"]
            entry["default"] = "summary"
            app.s["protocol"]["rules"]["summary"]["min_cases"] = 1
            entry["events"]["holdout0"].update(label=label,reason=reason)
            entry["events"]["selection1"]["reference"] = "summary"
            d = capture(app)
            r = nominate(d)["result"]
            self.assertEqual(r["status"],"qualified")
            self.assertEqual(r["validation"]["mixed"]["overall"]["defaulted"],1)
            self.assertGreaterEqual(r["entry"]["disagreements"],1)
            d["scope"]["entry"]["default"] = None
            d["holdout"] = [r for r in d["holdout"] if r["plan"] == "current"]
            r = nominate(freeze(d))["result"]
            self.assertEqual(r["status"],"blocked")
            self.assertIn("current",r["validation"])
            self.assertIsNone(r["optimized"])

    def test_cohort_regression_and_missing_charge(self):
        app = EntryApp()
        app.s["entry"]["cohorts"] = {"protected":1,"other":1}
        for cid,e in app.s["entry"]["events"].items():
            e["cohort"] = "protected" if cid.endswith("0") else "other"
        d = capture(app)
        for row in d["holdout"]:
            if row["plan"] == "mixed" and row["case"].endswith("0"):
                row.update(score=.9)
        r = nominate(d)["result"]
        self.assertIn("protected: final quality below current",r["reasons"])
        d = capture()
        d["scope"]["entry"]["events"]["holdout0"]["usd"] = None
        r = nominate(freeze(d))["result"]
        self.assertIsNone(r["experiment"]["total_usd"])
        self.assertEqual(r["status"],"blocked")

    def test_fixed_winner_and_tie(self):
        for amount in (.005, .02):
            d = capture()
            for row in d["selection"]:
                if row["plan"] == "small":
                    if amount == .02:
                        continue
                    row.update(accepted=True, score=1, checks={"reconciles":True})
                    row["attempts"][2]["usd"] = amount
                    other = deepcopy(row)
                    other["case"] = row["case"].replace("selection","holdout")
                    other["choice"]["event"] = "obs." + other["case"]
                    for a in other["attempts"]:
                        a["id"] += ".validation"
                    d["holdout"].append(other)
                if amount == .02 and row["plan"] == "mixed":
                    row["attempts"][2]["usd"] = amount
            r = nominate(freeze(d))["result"]
            if amount == .005:
                self.assertEqual((r["status"],r["candidate"]),("qualified","small"))
            else:
                self.assertEqual((r["status"],r["candidate"]),("no_gain","current"))

    def test_class_aware_incumbent(self):
        app = EntryApp()
        app.s["incumbent"] = "mixed"
        app.s["entry"]["current"] = deepcopy(app.s["plans"]["mixed"])
        self.assertEqual(nominate(capture(app))["result"]["status"],"no_gain")
        app.s["entry"]["current"]["summary"]["draft"] = "bigram@1"
        with self.assertRaises(ValueError):
            Recorder(app.s)

    def test_one_model_and_included_cost(self):
        app = EntryApp(basis="included")
        s = app.s
        s["stages"]["planner"]["current"] = "bigram@1"
        for plan in s["plans"].values():
            for assignment in plan.values():
                assignment["planner"] = "bigram@1"
        s["no_routing"] = "current"
        d = capture(app)
        r = nominate(d)["result"]
        self.assertEqual(r["single_status"], "measured")
        self.assertEqual(r["entry"]["savings_per_accepted"]["single_to_fixed"], 0)
        self.assertAlmostEqual(r["experiment"]["total_usd"], .378)
        d["holdout"][0]["choice"]["included_in"] = "absent"
        with self.assertRaisesRegex(ValueError, "entry charge"):
            nominate(d)
