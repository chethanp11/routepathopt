"""Cross-component regressions from the clean install rehearsal."""
from copy import deepcopy
import runpy
import unittest

from routing_optimizer.reassessment import _historical_review as reassess
from routing_optimizer.resolver import digest
from routing_optimizer.bridge import reconcile

d = runpy.run_path("scripts/check_lifecycle.py")


class Lifecycle(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = d["inputs"]()

    def test_reference(self):
        evidence = d["exercise"]()
        self.assertEqual(evidence["net_usd"],98)
        self.assertEqual(evidence["states"][-1],"rolled_back")
        self.assertAlmostEqual(sum(evidence["ledger"].values()),.258)

    def test_replay_must_still_clear_migration(self):
        data = deepcopy(self.data)
        for key,pair in data["replay"]["comparison"]["recordings"]["results"].items():
            if "standard" in key:
                pair["candidate"]["charges"]["dispatch"] = .063
        r = d["approved"](data)
        self.assertFalse(r.replay(now=34,pin=r.pin)["passed"])

    def test_separate_economics_must_be_reconciled(self):
        from routing_optimizer.comparison import freeze_comparison
        profile = deepcopy(self.data["profile"])
        comparison = profile.pop("comparison")
        profile["economics"] = dict(lines=[dict(id="human",side="routed",category="review",
                                                 basis="monthly",hours=6,role="reviewer")])
        comparison["recordings"]["pin"] = freeze_comparison(profile,**comparison["spec"])["pin"]
        profile["comparison"] = comparison
        self.assertIsNone(reassess(profile,self.data["terms"])["proposal"])

    def test_partial_approval(self):
        data = deepcopy(self.data)
        del data["limits"]["calls"]
        r = d["approved"](data)
        verdict = r.replay(now=31,pin=r.pin)
        self.assertFalse(verdict["passed"])
        self.assertEqual(r.state,"approved")

    def test_clock_and_caps(self):
        r,t = d["trial"](self.data)
        d["traffic"](t,"s",50)
        d["step"](r,"canary",60)
        with self.assertRaises(ValueError):
            t.begin("past","standard",now=59,revisions=d["revisions"])
        with self.assertRaises(ValueError):
            d["incident"](r,now=49)
        d["incident"](r)
        with self.assertRaises(ValueError):
            d["step"](r,"active",90)

    def test_bridge_category(self):
        p,l,s = runpy.run_path("scripts/check_bridge.py")["sample"]()
        p["summary"] = ["Elm"]
        l["policy_pin"] = digest(p)
        with self.assertRaises(ValueError):
            reconcile(p,l,scope=s)

    def test_assignment_replay_and_inflight_budget(self):
        recorded = []
        for _ in range(2):
            r,t = d["trial"](self.data)
            d["traffic"](t,"shadow",51)
            d["step"](r,"canary",55)
            recorded.append([d["traffic"](t,"test"+str(i),56+2*i)["served"] for i in range(8)])
            self.assertLessEqual(t.snapshot()["exposure"],self.data["limits"]["exposure"])
        self.assertEqual(recorded[0],recorded[1])
        self.assertIn("canary",recorded[0])
        data = deepcopy(self.data)
        data["limits"]["spend_usd"] = .27
        r,t = d["trial"](data)
        t.begin("first","standard",now=51,revisions=d["revisions"])
        self.assertEqual(t.begin("second","standard",now=52,revisions=d["revisions"])["status"],"stopped")
        self.assertEqual(t.snapshot()["calls"],9)

    def test_missing_clock_does_not_imply_recovery_target(self):
        r,t = d["trial"](self.data)
        a = d["incident"](r,observed_ns=0,clock=iter([5,10,2000000000]).__next__)
        self.assertIs(a["met"],False)
        self.assertTrue(a["ready"])
        self.assertEqual(t.snapshot()["calls"],0)

    def test_unsettled_and_stale_trial_evidence(self):
        r,t = d["trial"](self.data)
        stale = r.evidence
        d["traffic"](t,"one",45)
        with self.assertRaises(ValueError):
            d["step"](r,"canary",50,evidence=stale)
        t.begin("work","standard",now=52,revisions=d["revisions"])
        with self.assertRaises(ValueError):
            d["step"](r,"canary",56)
