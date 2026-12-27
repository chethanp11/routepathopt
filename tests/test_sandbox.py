import runpy
import unittest
from copy import deepcopy

d = runpy.run_path("scripts/check_lifecycle.py")


class TrialTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = d["inputs"]()

    def test_staged(self):
        data = deepcopy(self.data)
        data["limits"].update(percent=100,exposure=1)
        r,t = d["trial"](data)
        with self.assertRaises(ValueError):
            d["step"](r,"canary",41)
        first = d["traffic"](t,"s",42)
        self.assertEqual(first["served"],"incumbent")
        self.assertFalse(first["equal"])
        with self.assertRaises(ValueError):
            d["traffic"](t,"s",45)
        d["step"](r,"canary",50)
        self.assertEqual(d["traffic"](t,"c",51)["served"],"canary")
        self.assertEqual(d["traffic"](t,"d",53)["served"],"incumbent")
        self.assertEqual(t.snapshot()["ledger"],dict(incumbent=.144,shadow=.048,canary=.048,grading=.015))
        d["step"](r,"active",60)
        self.assertEqual(r.resolve("standard",now=61,revisions=d["revisions"])["version"],"v2")
        d["step"](r,"retired",70)
        self.assertEqual([e["state"] for e in r.history],
                         ["proposed","reviewed","approved","trial","canary","active","retired"])

    def test_limits(self):
        for key,value in (("calls",8),("spend_usd",.2),("duration_ms",1),("unpriced",None)):
            data = deepcopy(self.data)
            if key=="unpriced":
                data["candidate"]["models"]["B"].pop("ceiling_usd")
            else:
                data["limits"][key] = value
            r,t = d["trial"](data)
            out = t.begin("a","standard",now=42,revisions=d["revisions"])
            self.assertEqual(out["status"],"paused" if key=="unpriced" else "stopped")
            self.assertEqual(t.snapshot()["calls"],0)
            self.assertEqual(r.resolve("standard",now=44,revisions=d["revisions"])["version"],"v1")
        data = deepcopy(self.data)
        del data["limits"]["calls"]
        with self.assertRaises(ValueError):
            d["trial"](data)

    def test_pause_and_stop(self):
        for unknown in (True,False):
            r,t = d["trial"](self.data)
            d["traffic"](t,"one",50,passed=unknown,unknown=unknown)
            self.assertEqual(t.snapshot()["status"],"paused" if unknown else "stopped")
            if unknown:
                self.assertEqual(t.snapshot()["ledger"]["grading"],.01)
            with self.assertRaises(ValueError):
                d["step"](r,"canary",55)
