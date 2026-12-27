"""Synthetic sandbox exercise with supplied limits. No network, tools or credentials."""
from pathlib import Path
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
    from routepathopt.reassessment import reassess
    from routepathopt.resolver import digest
    from routepathopt.comparison import freeze_comparison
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
    from routepathopt.release import Release
    r = Release(**data)
    step(r,"reviewed",20)
    step(r,"approved",30)
    return r


def trial(data):
    from routepathopt.sandbox import Trial
    r = approved(data)
    assert r.replay(now=35,pin=r.pin)["passed"]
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
