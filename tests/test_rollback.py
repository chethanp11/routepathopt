import runpy
import unittest
from copy import deepcopy
from routing_optimizer.nomination import digest

d = runpy.run_path("scripts/check_lifecycle.py")


class Recovery(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = d["inputs"]()

    def test_drain_once(self):
        r,t = d["trial"](self.data)
        t.begin("work","standard",now=45,revisions=d["revisions"])
        d["traffic"](t,"loss",55,passed=False)
        a = d["incident"](r,clock=iter([200,300,400]).__next__,observed_ns=100)
        self.assertTrue(a["met"])
        self.assertEqual(a["restore_ms"],.0003)
        args = dict(now=82,charges=dict(shadow=.05,incumbent=.07,grading=.01),
                    outputs=dict(incumbent="a",shadow="b"),passed=True)
        self.assertEqual(t.finish("work",**args)["served"],"incumbent")
        with self.assertRaises(ValueError):
            t.finish("work",**args)
        self.assertAlmostEqual(t.snapshot()["ledger"]["shadow"],.098)
        self.assertEqual(d["incident"](r),a)
        self.assertEqual(a["event"],digest(r.history[-1]))
        self.assertEqual(len(r.history),5)

    def test_restore(self):
        for fault in ("unpriced","both","expired"):
            data = deepcopy(self.data)
            if fault=="unpriced":
                data["previous"]["models"]["R"].pop("ceiling_usd")
                trust = data["trust"]
                trust["approval"]["policy_digest"] = digest(data["previous"])
                trust["trusted_digest"] = digest(trust["approval"])
            r,t = d["trial"](data)
            a = d["incident"](r,outage=True,unavailable=["B","R"] if fault=="both" else ["B"],
                              now=12001 if fault=="expired" else 80)
            self.assertEqual(a["decisions"]["standard"]["status"],"review")
            args = dict(now=a["at"],revisions=d["revisions"],
                        charges=dict(extract=.01,verify=.01,explain=.03,summarise=.01))
            self.assertEqual(t.recover_request("new","exception",**args)["status"],"review")
            self.assertNotIn("recovery",t.snapshot()["ledger"])

    def test_reserve_and_metering(self):
        data = deepcopy(self.data)
        r,t = d["trial"](data)
        a = d["incident"](r,outage=True)
        self.assertTrue(a["ready"])
        args = dict(now=82,revisions=d["revisions"],
                    charges=dict(extract=.01,verify=.03,explain=.03,summarise=.01))
        out = t.recover_request("next","standard",**args)
        self.assertEqual([x["model"] for x in out["assignments"]],["A","R","R","A"])
        self.assertEqual(t.snapshot()["ledger"]["recovery"],.08)
        with self.assertRaises(ValueError):
            t.recover_request("next","standard",**args)
        self.assertEqual(t.snapshot()["calls"],4)

    def test_unmeasured(self):
        data = deepcopy(self.data)
        data["limits"].pop("recovery_ms")
        r,_ = d["trial"](data)
        self.assertIsNone(d["incident"](r)["met"])
        r,_ = d["trial"](self.data)
        receipt = d["incident"](r,clock=None)
        self.assertIsNone(receipt["met"])
        self.assertIsNone(receipt["restore_ms"])
        self.assertTrue(receipt["ready"])
