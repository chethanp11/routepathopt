import runpy
import unittest
from copy import deepcopy
from routing_optimizer.release import Release

demo = runpy.run_path("scripts/check_lifecycle.py")
step = demo["step"]


class History(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = demo["inputs"]()

    def test_independent(self):
        r = Release(**self.data)
        for override in (dict(actor="builder"),dict(reason=""),dict(event="proposal"),
                         dict(pin="wrong"),dict(evidence=None),dict(expected="approved")):
            with self.assertRaises(ValueError):
                step(r,"reviewed",20,**override)
        step(r,"reviewed",20)
        for actor in ("builder","reviewer"):
            with self.assertRaises(ValueError):
                step(r,"approved",25,actor=actor)
        for now in (19,10000):
            with self.assertRaises(ValueError):
                step(r,"approved",now)
        step(r,"approved",25)
        with self.assertRaises(ValueError):
            step(r,"trial",40)
        r.history[1]["actor"] = "builder"
        self.assertEqual(r.history[1]["actor"],"reviewer")

    def test_changes(self):
        initial = Release(**self.data)
        for key in ("limits","candidate","terms","report","trust"):
            data = deepcopy(self.data)
            if key == "limits":
                data[key]["calls"] += 1
            elif key == "candidate":
                data[key]["models"]["B"]["ceiling_usd"] = .01
            elif key == "terms":
                data[key]["hourly_usd"] += 1
            elif key == "report":
                data[key]["net_usd"] += 1
            else:
                data[key]["trusted_digest"] = "wrong"
            with self.assertRaises(ValueError):
                step(Release(**data),"reviewed",20,pin=initial.pin)
