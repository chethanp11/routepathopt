import runpy
import unittest
from copy import deepcopy

demo = runpy.run_path("scripts/check_lifecycle.py")


class Replay(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = demo["inputs"]()

    def test_gate(self):
        r = demo["approved"](self.data)
        a = r.replay(now=31,pin=r.pin)
        self.assertTrue(a["passed"])
        self.assertEqual(a,r.replay(now=32,pin=r.pin))
        self.assertEqual(r.state,"approved")
        with self.assertRaises(ValueError):
            r.replay(now=35,pin="stale")
        demo["step"](r,"trial",40)

    def test_blocks(self):
        for failure in ("charge","cap","loss","timing","overlap","scope","support","score","limit"):
            with self.subTest(failure=failure):
                d = deepcopy(self.data)
                c = d["replay"]["comparison"]
                rows = c["recordings"]["results"]
                row = rows["new-standard0"]["candidate"]
                rule = d["limits"]["cohorts"]["standard"]
                if failure == "charge":
                    row["charges"].pop("review")
                elif failure == "cap":
                    rule["max_usd"] = .01
                elif failure == "limit":
                    del rule["max_usd"]
                elif failure == "loss":
                    row.update(grade=False,critical=True,delivered=False)
                    for g in ("new-standard1","new-standard2"):
                        rows[g]["incumbent"]["grade"] = False
                elif failure == "timing":
                    row["ms"] = None
                elif failure == "scope":
                    c["spec"]["protocol"]["scope"] = "model"
                elif failure == "overlap":
                    d["replay"] = d["profile"]
                elif failure == "score":
                    row.update(score=30)
                else:
                    rows.pop("new-standard0")
                r = demo["approved"](d)
                gate = r.replay(now=32,pin=r.pin)
                self.assertFalse(gate["passed"])
                if failure == "loss":
                    self.assertEqual(gate["lost"],["new-standard0"])
                    self.assertIn("standard.lost",gate["blocked"])
                gate.update(passed=True)
                with self.assertRaises(ValueError):
                    demo["step"](r,"trial",40)
