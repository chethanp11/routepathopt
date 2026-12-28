"""Synthetic sandbox exercise with supplied limits. No network, tools or credentials."""
from pathlib import Path
import sys

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import runpy


def example(**kwargs):
    return runpy.run_path(str(Path(__file__).with_name("check_selection.py")))["example"](**kwargs)


def terms():
    return dict(scope="all-in", months=3, minimum_usd=10, excluded=[], retire_path=None,
                migration_usd=50, test_usd=10, hours=2, hourly_usd=20)


def policy(report, side):
    return dict(schema="resolution/1",version="v1" if side=="incumbent" else "v2",
                input_pin=report["input_pin"],stages=report["stages"],max_usd=.20,
                models={"A":dict(eligible=["extract","verify","summarise"],revision="r1",ceiling_usd=.02),
                        "B":dict(eligible=["verify","explain"],revision="r2",ceiling_usd=.05),
                        "R":dict(eligible=["verify","explain"],revision="r3",ceiling_usd=.04,deadline_ms=80)},
                routes={k:dict(zip(report["stages"],v))
                        for k,v in report["comparison"]["designs"][side].items()},
                recovery={stage:dict(reserve="R",repeatable=True,max_attempts=2,
                                         deadline_ms=100,failures=["outage","timeout"]) for stage in ("verify","explain")})


def inputs():
    from teaching.reassessment import _historical_review as reassess
    from routing_optimizer.nomination import digest
    from routing_optimizer.comparison import freeze_comparison
    profile, t = example(), terms()
    report = reassess(profile,t)
    previous = policy(report,"incumbent")
    approval = dict(schema="approval/1",status="approved",version="v1",input_pin=previous["input_pin"],
                    policy_digest=digest(previous),approved_by="controller",valid_from=0,valid_until=12000)
    replay = example()
    c = replay.pop("comparison")
    for case in c["spec"]["cases"]:
        case["id"] = "new-"+case["id"]
    results = {"new-"+k:v for k,v in c["recordings"]["results"].items()}
    replay["comparison"] = dict(spec=c["spec"],recordings=dict(results=results,
                                 pin=freeze_comparison(replay,**c["spec"])["pin"]))
    limits = dict(cohorts={g:dict(max_usd=.08,max_losses=0) for g in previous["routes"]},
                  calls=70,spend_usd=2,duration_ms=6000,exposure=3,seed="study1",percent=50,
                  grader_usd=.01,recovery_ms=1000)
    return dict(profile=profile,terms=t,report=report,previous=previous,
                trust=dict(approval=approval,trusted_digest=digest(approval),version="v1",
                           input_pin=previous["input_pin"]),candidate=policy(report,"candidate"),
                author="builder",now=10,until=10000,reason="matched",limits=limits,replay=replay)


def step(r,state,now,**override):
    role = {"reviewed":"reviewer","retired":"operator"}.get(state,"approver")
    args = dict(expected=r.state,event=state,actor=role,role=role,now=now,reason="checked",
                pin=r.pin,evidence=r.evidence)
    r.advance(state,**dict(args,**override))


def approved(data):
    from teaching.release import Release
    r = Release(**data)
    step(r,"reviewed",20)
    step(r,"approved",30)
    return r


def trial(data):
    from teaching.sandbox import Trial
    r = approved(data)
    if not r.replay(now=35,pin=r.pin)["passed"]:
        raise ValueError("Trial blocked by evidence or missing limits")
    step(r,"trial",40)
    return r,Trial(r)


revisions = {"A":"r1","B":"r2","R":"r3"}


def traffic(tr,key,now,*,passed=True,unknown=False):
    started = tr.begin(key,"standard",now=now,revisions=revisions)
    values = {k:{"grading":.005,"incumbent":.072,"shadow":.048,"canary":.048}[k]
              for k in started["reserved"]}
    if unknown:
        values["grading"] = None
    return tr.finish(key,now=now+1,passed=passed,charges=values,
                     outputs={k:k for k in values if k!="grading"})


def incident(r,*,outage=False,**override):
    from time import perf_counter_ns
    args = dict(incident="failure",actor="oncall",now=80,reason="outage" if outage else "quality",
                revisions=revisions,unavailable=["B"] if outage else [],
                observed_ns=perf_counter_ns(),clock=perf_counter_ns)
    return r.rollback(**dict(args,**override))


def exercise():
    import json
    import tempfile
    from copy import deepcopy
    from routing_optimizer import assess
    from teaching.reassessment import _historical_review as reassess, _write_historical_review as write_review
    from routing_optimizer.nomination import digest
    from teaching.overhead import benchmark_lookup
    from teaching.release import Release

    data = inputs()
    p,t = data["profile"],data["terms"]
    empty = assess(dict(schema=p["schema"]))
    assert empty["policy"] is None and empty["missing"]
    profile = json.loads((Path(__file__).resolve().parents[1]/"docs"/"assessment.json").read_text())
    rate = profile["workflow"]["models"]["A"]["usd"] = dict(value=None,fallback=.006,
                                                         enabled=False,reason="illustration")
    assert "models.A.usd" in assess(profile)["missing"]
    rate["enabled"] = True
    scenario = assess(profile)
    assert scenario["projected"] == ["models.A.usd"]
    assert scenario["without_fallbacks"]["missing"]
    missing = reassess(p,dict(t,hourly_usd=None))
    assert missing["proposal"] is None and missing["net_usd"] is None
    assert reassess(p,dict(t,hourly_usd=0))["net_usd"]==138
    assert reassess(example(loss=True),t)["decision"]=="keep"
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        out = root/"reports"
        out.mkdir()
        active,request = root/"active",root/"inputs"
        active.write_text(json.dumps(data["previous"]))
        snapshot = dict(version="v1",profile=p,terms=t)
        request.write_text(json.dumps(snapshot))
        for i in ("first","second"):
            write_review(active,request,out/i,active_pin=digest(data["previous"]),request_pin=digest(snapshot))
        assert (out/"first").read_bytes()==(out/"second").read_bytes()
        data["report"] = json.loads((out/"first").read_text())
    changed = deepcopy(data)
    changed["terms"]["hourly_usd"] += 1
    try:
        Release(**changed)
    except ValueError:
        pass
    else:
        raise AssertionError("Stale approval accepted")
    blocked = deepcopy(data)
    blocked["replay"]["comparison"]["recordings"]["results"]["new-standard0"]["candidate"]["score"] = 75
    rejected = approved(blocked)
    gate = rejected.replay(now=32,pin=rejected.pin)
    assert not gate["passed"]
    r,tr = trial(data)
    assert traffic(tr,"s",50)["served"]=="incumbent"
    step(r,"canary",55)
    for i in range(4):
        if traffic(tr,"test"+str(i),56+i*2)["served"]=="canary":
            break
    assert tr.snapshot()["exposure"]
    step(r,"active",70)
    assert r.resolve("standard",now=71,revisions=revisions)["version"]=="v2"
    fault = incident(r,outage=True)
    assert fault["ready"] and incident(r,outage=True)==fault
    restored = tr.recover_request("recovered","standard",now=85,revisions=revisions,
                                  charges=dict(extract=.01,verify=.03,explain=.03,summarise=.01))
    assert restored["reason"]=="approved_reserve"
    q,qt = trial(data)
    traffic(qt,"loss",60,passed=False)
    regression = incident(q)
    assert regression["ready"] and qt.snapshot()["status"]=="stopped"
    fixture = runpy.run_path(str(Path(__file__).with_name("check_resolution.py")))["fixture"]
    timings = benchmark_lookup(**fixture(),repeats=2000)
    return dict(synthetic=True,platform=timings["platform"],python=timings["python"],
                empty=empty["missing"],missing_people=missing["reasons"],fallback=scenario["projected"],
                demand=data["report"]["inputs"]["volume"],scope=t["scope"],
                decision=data["report"]["decision"],net_usd=data["report"]["net_usd"],
                states=[v["state"] for v in r.history],blocked=gate["blocked"],
                lookup_p95_ms=timings["resolver"]["p95_ms"],ledger=tr.snapshot()["ledger"],
                incidents={x["reason"]:{k:x[k] for k in ("detect_ms","stop_ms","restore_ms","met")}
                           for x in (fault,regression)})


if __name__=="__main__":
    import json
    print(json.dumps(exercise(),sort_keys=True))
