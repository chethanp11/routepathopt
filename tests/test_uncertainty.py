import unittest
from routing_optimizer.uncertainty import paired_review


def cases(n):
    fixed = dict(grade=True,delivered=True,critical=False,usd=.05,ms=100)
    return [dict(id=f"c{i}",cohort="standard",split="held_out",fixed=fixed.copy(),
                 candidate=dict(fixed,usd=.03,ms=80)) for i in range(n)]


def review(rows, **extra):
    rules = dict(min_acceptance=.7,min_coverage=.7,max_critical_error=.3,max_delta_usd=0,max_ms=120)
    return paired_review(rows,limits={"standard":rules,**extra},minimum=10,confidence=.95,
                         draws=200,seed=11)


class Intervals(unittest.TestCase):
    def test_zero_errors_and_rare(self):
        r = review(cases(50))
        self.assertEqual(r["decision"],"supported")
        g = r["cohorts"]["standard"]
        self.assertGreater(g["metrics"]["critical"]["candidate_bounds"][1],0)
        self.assertEqual(g["metrics"]["ms"]["interval"],[-20,-20])
        self.assertEqual(review(cases(10))["decision"],"gather_evidence")
        self.assertEqual(review(cases(50),rare=r["limits"]["standard"])["decision"],"gather_evidence")

    def test_unpriced_and_ungraded(self):
        rows = cases(50)
        for i,r in enumerate(rows):
            r["candidate"].update(ms=i,usd=None)
        g = review(rows)["cohorts"]["standard"]
        self.assertEqual(g["gaps"],["usd"])
        self.assertIsNone(g["metrics"]["usd"]["delta"])
        self.assertEqual(g["metrics"]["ms"]["candidate"],47)
        rows[0]["candidate"]["grade"] = None
        rows[1]["candidate"]["grade"] = False
        rows[2]["fixed"]["grade"] = False
        rows[3]["candidate"]["grade"] = rows[3]["fixed"]["grade"] = False
        self.assertEqual(review(rows)["cohorts"]["standard"]["counts"],
                         dict(gain=1,loss=1,ungraded=1,both_fail=1,both_pass=46))

    def test_cohort_veto(self):
        rows = cases(100)
        for r in rows[50:]:
            r["cohort"] = "rare"
            r["candidate"]["critical"] = True
            r["candidate"]["grade"] = False
        rule = review([])["limits"]["standard"]
        self.assertEqual(review(rows,rare=rule)["decision"],"keep_fixed")
        rows[0]["split"] = "train"
        with self.assertRaises(ValueError):
            review(rows,rare=rule)
