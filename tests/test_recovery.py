import unittest
from routing_optimizer.resolver import Resolver
from test_resolver import policy,trust


def setup():
    p=policy()
    p["models"]["A"].update(ceiling_usd=.06)
    p["models"]["B"].update(ceiling_usd=.04,deadline_ms=100)
    p["recovery"]=dict(plan=dict(reserve="B",repeatable=True,max_attempts=2,
                       deadline_ms=400,failures=["outage","timeout"]))
    req=dict(cohort="routine",now=200,revisions={"A":"r1","B":"r1"})
    return p,dict(request=req,attempts=[],unavailable=["A"],elapsed_ms=0,budget_usd=.1,prior_usd=0)


class Recovery(unittest.TestCase):
    def test_timeout(self):
        p,args=setup()
        def run(**changes):
            return Resolver(p,**trust(p)).recover("plan",**dict(args,**changes))
        self.assertEqual(run()["status"],"fallback")
        self.assertEqual(run(unavailable=["A","B"])["status"],"review")
        args.update(unavailable=[],elapsed_ms=200,attempts=[dict(attempt=1,model="A",status="timeout",usd=None)])
        r=run()
        self.assertEqual(r["spent_or_reserved_usd"],.06)
        self.assertEqual(len(r["attempted"]),1)
        self.assertEqual(run(prior_usd=.01)["reason"],"cost_limit")
        self.assertEqual(run(elapsed_ms=301)["reason"],"time_limit")
        self.assertEqual(run(attempts=args["attempts"]*2)["reason"],"attempt_limit")
        p["recovery"]["plan"]["repeatable"]=False
        self.assertEqual(run()["reason"],"unsafe_repeat")
        p["recovery"]["plan"]["repeatable"]=True
        del p["models"]["A"]["ceiling_usd"]
        self.assertEqual(run()["reason"],"unknown_prior_spend")

    def test_missing(self):
        p,args=setup()
        del p["models"]["B"]["ceiling_usd"]
        self.assertEqual(Resolver(p,**trust(p)).recover("plan",**args)["reason"],"unbounded_reserve")
        p["models"]["B"]["eligible"]=["write"]
        self.assertFalse(Resolver(p,**trust(p)).recover("plan",**args)["assignments"])
