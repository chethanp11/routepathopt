import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from routing_optimizer import assess
from routing_optimizer.comparison import freeze_comparison,review
from routing_optimizer.studio import calculate
from test_comparison import spec,profile,Grader


def compare(p,args,runner):
    plan=freeze_comparison(p,**args)
    return review(p,plan,runner=runner)


def comparison_profile():
    p=profile()
    args=spec(p)
    plan=freeze_comparison(p,**args)
    results={c["id"]:{k:Grader()(dict(design=k,id=c["id"])) for k in ("candidate","incumbent")}
             for c in args["cases"]}
    p["comparison"]=dict(spec=args,recordings=dict(pin=plan["pin"],results=results))
    return p


class Quality(unittest.TestCase):
    def test_regression(self):
        p=profile()
        g=p["workflow"]["cohorts"]["routine"]
        g["overrides"]=[dict(path=["Capable","Small","Small"],outcome=dict(g["default"],acceptance=.98))]
        r=assess(p)
        self.assertEqual(r["recommendation"]["expected_accepted"],9840)
        self.assertIsNone(r["policy"])
        args=spec(p,50)
        class Worse(Grader):
            def __call__(self,job):
                v=super().__call__(job)
                if job["design"]=="candidate" and job["id"]=="routine0": v["grade"]=False
                return v
        r=compare(p,args,Worse())
        self.assertEqual(r["monthly_usd"],dict(incumbent=900,candidate=740))
        self.assertIsNone(r["validated_savings_usd"])
        self.assertIn("routine.acceptance",r["failures"])

    def test_equal_better_worse_and_tolerance(self):
        p=profile()
        class Score(Grader):
            score=91
            def __call__(self,job):
                v=super().__call__(job)
                if job["design"]=="candidate" and job["id"].startswith("complex"):
                    v["score"]=self.score
                return v
        run=Score()
        args=spec(p)
        for value,status in [(91,"recommend"),(90,"recommend"),(89,"retain_incumbent")]:
            run.score=value
            self.assertEqual(compare(p,args,run)["status"],status)
        args["protocol"]["tolerance"]=dict(score=1,acceptance=0,approval="owner-1",scope="full-cost")
        self.assertEqual(compare(p,args,run)["quality"],"authorised_trade_off")
        self.assertEqual(compare(p,args,run)["status"],"recommend")
        self.assertEqual(compare(p,spec(p,3),run)["status"],"gather_evidence")

    def test_parity_and_gaps(self):
        p=comparison_profile()
        self.assertEqual(assess(p)["comparison"]["validated_savings_usd"],240)
        p["comparison"]["recordings"]["results"]["routine0"]["candidate"]["charges"]["review"]=None
        r=assess(p)
        self.assertIsNone(r["policy"])
        self.assertEqual(calculate({"source":json.dumps(p)})["report"],r)
        with tempfile.TemporaryDirectory() as tmp:
            f=Path(tmp)/"p.json"
            f.write_text(json.dumps(p))
            cli=subprocess.run([sys.executable,"-m","routing_optimizer","assess","--config",str(f)],
                               capture_output=True,text=True)
            self.assertEqual(json.loads(cli.stdout),r)

    def test_equal_design(self):
        p=profile()
        p["workflow"]["max_paths"]=1
        r=compare(p,spec(p),Grader())
        self.assertEqual(r["diagnostic_difference_usd"],0)
        self.assertEqual(r["status"],"retain_incumbent")

    def test_lower_is_better_and_inconclusive(self):
        data=comparison_profile()
        c=data.pop("comparison")
        args=c["spec"]
        args["protocol"]["direction"]="lower"
        class Mixed(Grader):
            def __call__(self,job):
                v=super().__call__(job)
                if job["design"]=="candidate":
                    v["score"]=89 if int(job["id"][-1])%2 else 91
                return v
        self.assertEqual(compare(data,args,Mixed())["status"],"gather_evidence")
        class Better(Grader):
            def __call__(self,job):
                v=super().__call__(job)
                if job["design"]=="candidate": v["score"]=89
                return v
        self.assertEqual(compare(data,args,Better())["status"],"recommend")
