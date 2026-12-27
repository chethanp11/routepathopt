import unittest
from routing_optimizer.classification import classify


def case(i=1):
    base = dict(grade=True,critical=False,delivered=True,usd=.1,ms=100)
    return dict(id=f"c{i}",truth="investigation",prediction="investigation",split="held_out",
                before=dict(channel="web"),fixed=base,candidate=dict(base,usd=.06),
                charges={k:dict(usd=0,ms=0) for k in ("classifier","retry","correction")},
                review_minutes=0,hourly_usd=None)


def run(rows, source="held_out"):
    return classify(rows, routes=dict(investigation="deep",routine="fast"),
                    features=["channel"],source=source)


class Prediction(unittest.TestCase):
    def test_measured_reversal(self):
        r = case()
        self.assertAlmostEqual(run([r])["overall"]["saving_usd"],.04)
        r.update(prediction="routine",review_minutes=.1,hourly_usd=30)
        r["candidate"].update(grade=False,usd=.01)
        for key in r["charges"]:
            r["charges"][key] = dict(usd=.02,ms=50)
        v = run([r])
        self.assertEqual(v["confusion"],{"investigation":{"routine":1}})
        self.assertEqual(v["pairs"][0]["candidate"]["ms"],6250)
        self.assertEqual(v["cohorts"]["investigation"]["correction_usd"],.02)
        self.assertLess(v["overall"]["saving_usd"],0)
        self.assertEqual(v["overall"]["accepted"],0)
        r["hourly_usd"] = None
        self.assertIsNone(run([r])["overall"]["saving_usd"])

    def test_unknown_and_features(self):
        r = case()
        r.update(prediction=None,candidate=None)
        self.assertIsNone(run([r])["pairs"][0]["route"])
        r["before"]["grade"] = True
        with self.assertRaises(ValueError):
            run([r])
        r = case()
        r["count"] = 7
        del r["split"]
        self.assertEqual(run([r],"scenario")["overall"]["count"],7)
        with self.assertRaises(ValueError):
            run([r])
