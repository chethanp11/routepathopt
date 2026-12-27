"""Synthetic, fully offline demonstration. No network or application access."""
import json

from routing_optimizer.assessment import fingerprint
from routing_optimizer.benchmark import benchmark
from routing_optimizer.classification import classify
from routing_optimizer.coverage import coverage
from routing_optimizer.history import import_traces
from routing_optimizer.historical_replay import matched_replay, review_replay
from routing_optimizer.uncertainty import paired_review

PATHS = {"fixed":"p1","selective":"p2"}
GROUPS = {"routine":"economy","investigation":"specialist"}
LIMIT = dict(min_acceptance=.75,min_coverage=.75,max_critical_error=.25,max_delta_usd=0,max_ms=400)
RULES = dict(limits={k:LIMIT for k in GROUPS},confidence=.95,minimum=30,draws=250,seed=19)


def fixture():
    rows, allowed = [], dict(workflow=["summary"],case=[],cohort=list(GROUPS),path=list(PATHS),
                            policy=list(PATHS.values()),stage=["verify"],stage_revision=["s1"],
                            context=["report"],snapshot=[])
    for i in range(100):
        key = f"c{i}"
        group = "routine" if i<50 else "investigation"
        allowed["case"].append(key)
        for path,policy in PATHS.items():
            model = "specialist" if path=="fixed" else GROUPS[group]
            response = f"{key}-{policy}"
            allowed["snapshot"].append(response)
            rows.append(dict(workflow="summary",case=key,cohort=group,path=path,policy=policy,
                             stage="verify",stage_revision="s1",context="report",model=model,
                             revision="r1",attempt=1,kind="model",status="ok",date="2026-12-01",
                             currency="USD",clock="relative_ms",unit="count",split="held_out",
                             origin="observed",input=21,read=0,write=0,output=4,other=0,
                             billed_usd=.10 if path=="fixed" else .05 if group=="routine" else .09,
                             start_ms=0,end_ms=110,grade=True,delivered=True,critical=False,
                             review_minutes=0,snapshot=response))
    return rows,allowed


def replay_batch(rows,allowed,drop=None):
    history = import_traces(json.dumps(rows),fmt="json",approved=allowed,tariffs={},
                            catalogue={m:dict(revision="r1") for m in GROUPS.values()},as_of="2026-12-01")
    params = dict(workflow="summary",paths=PATHS,baseline="fixed")
    support = coverage(history,**params,split="held_out",cohorts=list(GROUPS))
    operations, snapshots = {k:{} for k in PATHS}, {}
    for r in history["events"]:
        operations[r["path"]][r["case"]] = [["verify","s1",1,"model",r["model"],"r1"]]
        if r["snapshot"]!=drop:
            snapshots[r["snapshot"]] = dict(event_pin=fingerprint(r),status="ok",response_id=r["snapshot"])
    replay = matched_replay(history,**params,candidate="selective",expected_pin=history["input_pin"],
                            snapshots=snapshots,operations=operations)
    return support,replay,review_replay(replay,**RULES)


def sensitivity(pairs, errors, upkeep):
    rows = []
    for i,p in enumerate(pairs):
        wrong = p["cohort"]=="investigation" and int(p["id"][1:]) < 50+errors
        predicted = "routine" if wrong else p["cohort"]
        outcome = {k:p["candidate"][k] for k in ("grade","critical","delivered","usd","ms")}
        if wrong:
            outcome.update(grade=False,usd=.05)
        rows.append(dict(id=p["id"],truth=p["cohort"],prediction=predicted,split="held_out",
                         before={"request_type":"report"},fixed={k:p["fixed"][k] for k in outcome},
                         candidate=outcome,review_minutes=1 if wrong else 0,hourly_usd=30,
                         charges=dict(classifier=dict(usd=.002,ms=5),retry=dict(usd=0,ms=0),
                                      correction=dict(usd=.10 if wrong else 0,ms=20 if wrong else 0))))
    result = classify(rows,routes=GROUPS,features=["request_type"],source="held_out")
    review = paired_review(result["pairs"],**RULES)
    saving = result["overall"]["saving_usd"]
    return dict(confusion=result["confusion"],decision=review["decision"],
                saving_after_upkeep_usd=round(saving-upkeep,4) if saving is not None else None)


def demo():
    rows,allowed = fixture()
    support,replay,review = replay_batch(rows,allowed)
    _,missing,check = replay_batch(rows,allowed,drop="c1-p2")
    return dict(synthetic=True,matched=replay["matched"],decision=review["decision"],
                missing_snapshot=dict(excluded=missing["excluded"],decision=check["decision"]),
                benchmark_stop=benchmark(calls=1)["status"],cells=len(support["matrix"]),
                correct_predictions=sensitivity(replay["pairs"],0,.5),
                six_wrong=sensitivity(replay["pairs"],6,.5))


if __name__=="__main__":
    print(json.dumps(demo(),indent=2))
