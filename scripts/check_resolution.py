"""Synthetic approval fixture and local fault rehearsal. No provider calls."""
from pathlib import Path
import sys

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import json
from teaching.overhead import benchmark_lookup
from routing_optimizer.nomination import digest


def fixture():
    policy=dict(schema="resolution/1",version="v1",input_pin="sandbox1",stages=["draft"],
        routes={"routine":{"draft":"A"}},max_usd=.1,
        models={"A":dict(revision="r1",eligible=["draft"],ceiling_usd=.06),
                "B":dict(revision="r1",eligible=["draft"],ceiling_usd=.04,deadline_ms=40)},
        recovery={"draft":dict(reserve="B",repeatable=True,max_attempts=2,
                               deadline_ms=100,failures=["outage","timeout"])})
    approved=dict(schema="approval/1",status="approved",version="v1",input_pin="sandbox1",
                  policy_digest=digest(policy),approved_by="independent",valid_from=0,valid_until=500)
    trust=dict(approval=approved,trusted_digest=digest(approved),version="v1",input_pin="sandbox1")
    request=dict(cohort="routine",now=200,revisions={"A":"r1","B":"r1"})
    recovery=dict(stage="draft",request=request,attempts=[],unavailable=["A"],elapsed_ms=0,
                  budget_usd=.1,prior_usd=0)
    faults=[dict(name="missing",request=dict(request,revisions={}),expected=[]),
            dict(name="malformed",policy={},request=request,expected=[]),
            dict(name="expired",request=dict(request,now=600),expected=[]),
            dict(name="outage",recover=recovery,expected=["B"]),
            dict(name="exhausted",recover=dict(recovery,unavailable=["A","B"]),expected=[])]
    return dict(policy=policy,trust=trust,requests=[request],fixed=["A"],faults=faults)


if __name__=="__main__":
    print(json.dumps(benchmark_lookup(**fixture(),repeats=2000),indent=2))
