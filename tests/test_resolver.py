import unittest
from unittest.mock import patch
from routing_optimizer.resolver import Resolver,digest


def policy():
    models={k:dict(revision="r1",eligible=["plan","write"]) for k in ("A","B")}
    return dict(schema="resolution/1",version="v1",input_pin="data1",stages=["plan","write"],
                routes={"routine":dict(plan="A",write="B")},models=models,max_usd=None)


def trust(p):
    approval=dict(schema="approval/1",status="approved",version="v1",input_pin="data1",
                  policy_digest=digest(p),approved_by="reviewer",valid_from=100,valid_until=500)
    return dict(approval=approval,trusted_digest=digest(approval),version="v1",input_pin="data1")


def resolve(p,**changes):
    return Resolver(p,**dict(trust(p),**changes)).resolve("routine",now=200,revisions={"A":"r1","B":"r1"})


class Local(unittest.TestCase):
    def test_pinned(self):
        p=policy()
        with patch("socket.socket",side_effect=AssertionError):
            self.assertEqual([x["model"] for x in resolve(p)["assignments"]],["A","B"])
        for edit in ({"trusted_digest":"bad"},{"version":"v2"},{"input_pin":"other"},{"approval":None}):
            self.assertEqual(resolve(p,**edit)["assignments"],[])
        p["schema"]="routing-optimizer-policy/1"
        self.assertEqual(resolve(p)["status"],"review")

    def test_price_and_mutation(self):
        p=policy()
        loaded=Resolver(p,**trust(p))
        p["routes"]["routine"]["plan"]="B"
        self.assertEqual(loaded.resolve("routine",now=200,revisions={"A":"r1","B":"r1"})["assignments"][0]["model"],"A")
        self.assertEqual(loaded.resolve("routine",now=500,revisions={})["reason"],"expired")
        p["max_usd"]=1
        self.assertEqual(resolve(p)["reason"],"missing_ceiling")
        p["models"]["B"]["ceiling_usd"]=2
        self.assertEqual(resolve(p)["reason"],"cost_limit")
