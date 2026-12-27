import unittest
from routing_optimizer.comparison import freeze_comparison, benchmark_frozen
from test_assessment import profile


def spec(p,n=20):
    stages = [s["id"] for s in p["workflow"]["stages"]]
    protocol = dict(rubric="accuracy",evaluator="blind-v2",scale=[0,100],direction="higher",
                    confidence=.95,minimum=10,draws=200,seed=4,window="w1",scope="full-cost",
                    monthly_usd=dict(incumbent=0,candidate=80),prompts={s:"v1" for s in stages})
    return dict(incumbent={"plan":"Capable","analyse":"Capable","draft":"Small"},
                cases=[dict(id=f"{g}{i}",split="held_out",cohort=g)
                       for g in p["workflow"]["cohorts"] for i in range(n)],
                selection_ids=["development"],protocol=protocol)


class Grader:
    offline=True
    def __call__(self,job):
        selected=job["design"]=="candidate"
        return dict(grade=True,critical=False,delivered=True,score=90,ms=450,input=80,output=20,
                    charges=dict(dispatch=.06 if selected and job["id"].startswith("routine") else .09,
                                 retry=0,review=0,correction=0,routing=0))


class Comparison(unittest.TestCase):
    def test_baselines(self):
        p=profile()
        plan=freeze_comparison(p,**spec(p))
        r=benchmark_frozen(plan,runner=Grader())
        self.assertEqual(len(r["rows"]),40)
        self.assertEqual(r["rows"][0]["results"]["incumbent"]["usd"],.09)
        self.assertEqual(r["designs"]["incumbent"],r["designs"]["fixed"])
        self.assertNotEqual(r["designs"]["single"],r["designs"]["fixed"])
        self.assertEqual(len(benchmark_frozen(plan,recordings=dict(pin=plan["pin"],results={}))["unmatched"]),160)

    def test_binding(self):
        p=profile()
        args=spec(p)
        plan=freeze_comparison(p,**args)
        args["protocol"]["evaluator"]="v3"
        with self.assertRaises(ValueError):
            benchmark_frozen(freeze_comparison(p,**args),recordings=dict(pin=plan["pin"],results={}))
        args["cases"][0]["id"]="development"
        with self.assertRaises(ValueError): freeze_comparison(p,**args)
        for bad in ({},{"plan":"no-model","analyse":"Small","draft":"Small"}):
            with self.assertRaises(ValueError): freeze_comparison(p,**dict(spec(p),incumbent=bad))

    def test_custom_and_no_single(self):
        import json
        from pathlib import Path
        p=json.loads(Path("docs/assessment.json").read_text())
        args=spec(p)
        args["incumbent"]=dict(extract="A",verify="B",explain="B",summarise="A")
        plan=freeze_comparison(p,**args)
        self.assertIsNone(plan["designs"]["single"])
        self.assertEqual(len(benchmark_frozen(plan,runner=Grader())["rows"]),40)
