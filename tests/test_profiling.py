from datetime import date
import unittest
from routing_optimizer.profiling import collect,profile_plan
from test_assessment import profile
from test_trial import batch


def sample():
    p = profile()
    p.update(as_of=date.today().isoformat(),synthetic=True)
    w=p["workflow"]
    w["models"]={"A":dict(provider="lab",deployment="alpha",revision="r1")}
    w["stages"]=[dict(id=k,models=["A"]) for k in ("extract","summarise")]
    w["cohorts"]={"routine":dict(w["cohorts"]["routine"],allowed={})}
    p["tariffs"]=batch()["tariffs"]
    return p


def plan(p,**kwargs):
    cases=[dict(cohort=k,id="c"+k,split="selection") for k in p["workflow"]["cohorts"]]
    return profile_plan(p,cases,prompts={s["id"]:"v1" for s in p["workflow"]["stages"]},**kwargs)


def recorded(p,fn):
    q=plan(p)
    return collect(p,q,recordings={t:dict(status="ok",date=p["as_of"],revision="r1",
                   **fn(q["cells"][j["cell"]])) for t,j in q["jobs"].items()})


class Runner:
    enforces_caps=True
    def __call__(self,call,*,credential):
        n=50 if call["stage"]=="extract" else 500
        return dict(status="ok",usage=dict(input=n,read=0,write=0,output=1,other=0),ms=n)


class Profiles(unittest.TestCase):
    def test_runner(self):
        p=sample()
        q=plan(p,caps={"A":dict(input_cap=600,output_cap=10,other_cap=0,tariff="price")},
               max_usd=5,max_calls=2)
        def run():
            return collect(p,q,adapter=Runner(),approval=q["trial"]["plan_id"],credential="fake",opt_in=True)
        self.assertEqual([c["metrics"]["uncached"]["mean"] for c in run()["cells"]],[50,500])
        self.assertTrue(collect(p,q,adapter=Runner())["cells"][0]["untested"])
        q["batch"]["max_calls"]=1
        with self.assertRaises(ValueError): run()
        q=plan(p,caps={"A":dict(input_cap=600,output_cap=10,other_cap=0,tariff="price")},
               max_usd=5,max_calls=1)
        self.assertEqual(run()["trial"]["status"],"budget_stop")
        self.assertTrue(run()["cells"][1]["untested"])

    def test_partial(self):
        p=sample()
        a=recorded(p,lambda _:dict(ms=8,usage={"output":2}))
        m=a["cells"][0]["metrics"]
        self.assertEqual((m["usd"]["missing"],m["elapsed_ms"]["mean"],m["output"]["mean"]),(1,8,2))
        with self.assertRaises(ValueError):
            profile_plan(p,[dict(id="c",split="held_out",cohort="routine")],
                         prompts={"extract":"p","summarise":"s"})
