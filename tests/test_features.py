import unittest

from routing_optimizer.resolver import Resolver
from test_resolver import policy,trust


def rules():
    p=policy()
    p["features"]=dict(schema="before/1",fields=dict(channel=dict(type="string",allowed=["web","api"],
                      max_age_ms=10,phase="pre_dispatch")),groups={"routine":{"channel":"web"}},missing=None)
    return p


class Features(unittest.TestCase):
    def test_freshness(self):
        p=rules()
        r=Resolver(p,**trust(p))
        inputs=dict(now=200,revisions={"A":"r1","B":"r1"})
        good=dict(channel=dict(value="web",observed_ms=191))
        a=r.resolve(features=good,**inputs)
        self.assertEqual(a["reason"],"approved_features")
        self.assertNotIn("web",str(a))
        self.assertEqual(a,r.resolve(features=good,**inputs))
        self.assertEqual(r.resolve("routine",**inputs)["reason"],"cohort_override")
        for v,t in (("api",200),("phone",200),(1,191),("web",189),("web",201)):
            self.assertFalse(r.resolve(features={"channel":dict(value=v,observed_ms=t)},**inputs)["assignments"])
        self.assertFalse(r.resolve(features=dict(good,grade=True),**inputs)["assignments"])
        self.assertFalse(r.resolve(features=good,now=200,revisions={"A":"v2"})["assignments"])

    def test_default(self):
        p=rules()
        def lookup():
            return Resolver(p,**trust(p)).resolve(now=200,revisions={"A":"r1","B":"r1"})
        self.assertEqual(lookup()["reason"],"missing_feature")
        p["features"]["missing"]="routine"
        self.assertEqual(lookup()["reason"],"approved_default")
        p["features"]["fields"]["channel"]["phase"]="after"
        self.assertEqual(lookup()["reason"],"invalid_policy")
