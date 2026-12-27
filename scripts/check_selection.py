"""Synthetic prefix measurements and two independent held-out comparisons."""
import json
from pathlib import Path

from routing_optimizer import assess
from routing_optimizer.comparison import freeze_comparison
from routing_optimizer.profiling import collect,profile_plan


def example(*,loss=False,consolidate=False):
    p=json.loads((Path(__file__).resolve().parents[1]/"docs"/"assessment.json").read_text())
    w=p["workflow"]
    if consolidate:
        w["cohorts"]["exception"]["allowed"]={}
    for model in w["models"].values():
        del model["ms"],model["usd"]
    selection=[dict(id=g+"-dev",cohort=g,split="selection") for g in w["cohorts"]]
    prompts={s["id"]:"p1" for s in w["stages"]}
    plan=profile_plan(p,selection,prompts=prompts)
    recorded={}
    for key,job in plan["jobs"].items():
        cell=plan["cells"][job["cell"]]
        tokens={"extract":50,"verify":110,"explain":220,"summarise":500}[cell["stage"]]
        if cell["stage"]=="summarise" and cell["upstream"][1]=="A":
            tokens+=30
        recorded[key]=dict(date=p["as_of"],revision=cell["revision"],status="ok",
                           usage=dict(input=tokens,output=20,read=0,write=0,other=0),ms=150,
                           billed_usd=.006 if cell["model"]=="A" else .03)
    p["measurements"]=collect(p,plan,recordings=recorded)
    spec=dict(incumbent=dict(extract="A",verify="B",explain="B",summarise="A"),
              selection_ids=[r["id"] for r in selection],
              cases=[dict(id=g+str(i),split="held_out",cohort=g) for g in w["cohorts"] for i in range(20)],
              protocol=dict(prompts=prompts,rubric="final-v1",evaluator="blind-v2",scale=[0,100],
                            direction="higher",confidence=.95,minimum=15,seed=18,draws=500,
                            window="december",scope="all-in",monthly_usd=dict(incumbent=0,candidate=15)))
    frozen=freeze_comparison(p,**spec)
    cases={}
    for case in spec["cases"]:
        observations={}
        for role,routes in frozen["designs"].items():
            if routes is None:
                continue
            cheap=routes[case["cohort"]][1]=="A"
            observations[role]=dict(grade=True,critical=False,delivered=True,ms=600,
                                    score=89 if loss and cheap else 90,
                                    input=910 if cheap else 880,output=80,
                                    charges=dict(dispatch=.048 if cheap else .072,retry=0,
                                                 correction=0,review=0,routing=0))
        cases[case["id"]]=observations
    p["comparison"]=dict(spec=spec,recordings=dict(pin=frozen["pin"],results=cases))
    return p


if __name__=="__main__":
    for loss in (False,True):
        r=assess(example(loss=loss))
        c=r["comparison"]
        print(json.dumps(dict(synthetic=True,score_loss=loss,status=c["status"],
                              stages=r["stage_analysis"]["verify"]["models"],
                              monthly_usd=c["monthly_usd"],saving=c["validated_savings_usd"],
                              failures=c["failures"])))
