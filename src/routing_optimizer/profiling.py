"""Selection-only prefix profiling. No prompt text, automatic pricing or provider SDK."""
from collections import Counter, defaultdict
from copy import deepcopy
from itertools import product
import json
from statistics import mean

from .assessment import fingerprint
from .graph import compile_graph
from .metering import label, day, meter
from .simulation import choices, eligible_pools, fields, name, number
from .trial import trial


def inventory(profile):
    w = profile["workflow"]
    catalogue = {name(k): {f:label(v[f]) for f in ("provider","deployment","revision")}
                 for k,v in w["models"].items()}
    models = dict(catalogue)
    if w["schema"] == "routing-optimizer/2":
        stages, plans = compile_graph(w, models)
    elif w["schema"] == "routing-optimizer/1":
        stages = {name(s["id"]):choices(s["models"],models) for s in w["stages"]}
        plans = {}
    else:
        raise ValueError("Unknown workflow version")
    if len(stages)!=len(w["stages"]) or not 1 <= len(stages) <= 32:
        raise ValueError("Invalid stage list")
    pools = {name(g):eligible_pools(row,stages,models,plans.get(g))[0]
             for g,row in w["cohorts"].items()}
    return catalogue, list(stages), plans, pools


def binding(profile):
    return fingerprint({k:profile[k] for k in ("workflow","as_of","evidence_revision","split")}
                       | {"tariffs":profile.get("tariffs",{})})


def profile_plan(profile, cases, *, prompts, caps=None, max_calls=None, max_usd=None):
    """Each case names its cohort and split. Supply caps only for a controlled trial."""
    if profile["split"]!="selection" or not cases:
        raise ValueError("Profile only selection cases")
    catalogue, stages, plans, pools = inventory(profile)
    fields(prompts,stages)
    for v in prompts.values():
        label(v)
    cells, jobs, calls, ids = {}, {}, [], set()
    for g, options in pools.items():
        for path in product(*options):
            for i,(stage,m) in enumerate(zip(stages,path)):
                if m.startswith(("@","-")):
                    continue
                cell = dict(cohort=g,stage=stage,model=m,revision=catalogue[m]["revision"],
                            upstream=list(path[:i]))
                cells[fingerprint(cell)] = cell
    for case in cases:
        fields(case,["id","cohort","split"])
        key = label(case["id"])
        if case["split"]!="selection" or key in ids or case["cohort"] not in pools:
            raise ValueError("Unknown, duplicate or held-out case")
        ids.add(key)
        for cid,cell in cells.items():
            if cell["cohort"]!=case["cohort"]:
                continue
            stage,m = cell["stage"],cell["model"]
            attempts = plans.get(cell["cohort"],{}).get(stage,([],1,False))[1]
            for attempt in range(1,attempts+1):
                job = dict(case=key,cell=cid,attempt=attempt)
                token = fingerprint(job)
                jobs[token] = job
                if len(jobs)>100000:
                    raise ValueError("Split this profiling batch")
                if caps is not None:
                    limit = caps[m]
                    fields(limit,["tariff","input_cap","output_cap","other_cap"])
                    calls.append(dict(id=token,stage=stage,model=m,kind="model",
                                      revision=cell["revision"],**limit))
    context = dict(workflow_pin=binding(profile),prompts=prompts,cases=cases,cells=cells,jobs=jobs)
    plan = dict(context,plan_id=fingerprint(context),trial=None)
    if calls:
        batch = dict(dataset=plan["plan_id"],synthetic=profile.get("synthetic",False),
                     as_of=profile["as_of"],calls=calls,tariffs=profile.get("tariffs",{}),
                     max_calls=max_calls,max_usd=max_usd)
        plan.update(batch=batch,trial=trial(batch))
    return plan


def _stats(values):
    xs = [float(v) for v in values if v is not None]
    return dict(n=len(xs),missing=len(values)-len(xs),mean=mean(xs) if xs else None,
                samples=xs)


def collect(profile, plan, *, recordings=None, adapter=None, approval=None, credential=None, opt_in=False):
    """Use keyed local recordings or an explicitly authorised synthetic instrumented runner."""
    context = {k:plan[k] for k in ("workflow_pin","prompts","cases","cells","jobs")}
    if binding(profile)!=plan["workflow_pin"] or fingerprint(context)!=plan["plan_id"]:
        raise ValueError("Stale profile plan")
    if recordings is not None and adapter is not None:
        raise ValueError("Select a single source")
    catalogue = inventory(profile)[0]
    trial_result = None
    if adapter is not None:
        batch = plan["batch"]
        if batch["dataset"]!=plan["plan_id"] or set(plan["jobs"])!={c["id"] for c in batch["calls"]}:
            raise ValueError("Mismatched batch")
        def invoke(call, *, credential):
            job = plan["jobs"][call["id"]]
            cell = plan["cells"][job["cell"]]
            return adapter(deepcopy(dict(call,**job,upstream=cell["upstream"],cohort=cell["cohort"],
                                         prompt=plan["prompts"][cell["stage"]])),credential=credential)
        invoke.enforces_caps = getattr(adapter,"enforces_caps",False)
        trial_result = trial(batch,adapter=invoke,approval=approval,credential=credential,opt_in=opt_in)
        observations = trial_result.pop("attempts")
    else:
        observations = []
        for token,row in (recordings or {}).items():
            if token not in plan["jobs"]:
                raise ValueError("Unexpected observation")
            job = plan["jobs"][token]
            cell = plan["cells"][job["cell"]]
            fields(row,["date","status","revision"],["billed_usd","tariff","usage","start_ms",
                                                     "end_ms","ms","first_ms","last_ms","stream"])
            event = dict(row,id=token,case=job["case"],attempt=job["attempt"],stage=cell["stage"],
                         model=cell["model"],kind="model",source="measured")
            observations.append(meter(dict(attempts=[event],tariffs=profile.get("tariffs",{})),
                                      catalogue,day(profile["as_of"]))["attempts"][token])
    groups = defaultdict(list)
    for e in observations:
        job = plan["jobs"][e["id"]]
        groups[job["cell"]].append(dict(e,case=job["case"],attempt=job["attempt"]))
    counts = Counter(j["cell"] for j in plan["jobs"].values())
    cells = []
    for cid,info in plan["cells"].items():
        events = groups[cid]
        expected = counts[cid]
        metrics = {k:_stats([e.get(k) for e in events]) for k in
                   ("elapsed_ms","ttft_ms","tokens_per_second","usd")}
        for unit in ("uncached","read","write","output","other"):
            metrics[unit] = _stats([e.get("billable",{}).get(unit) for e in events])
        cells.append(dict(info,events=events,expected=expected,metrics=metrics,
                          untested=not events,missing=expected-len(events)))
    result = json.loads(json.dumps(dict(schema="measurements/1",workflow_pin=plan["workflow_pin"],
                 plan_id=plan["plan_id"],prompts=plan["prompts"],cases=plan["cases"],
                 trial=trial_result,cells=cells),default=float,allow_nan=False))
    return dict(result,pin=fingerprint(result))


def measured_rates(profile, evidence):
    """Validate the frozen selection record and index rates by prefix and attempt."""
    payload = {k:v for k,v in evidence.items() if k!="pin"}
    if (evidence["schema"]!="measurements/1" or fingerprint(payload)!=evidence["pin"]
            or evidence["workflow_pin"]!=binding(profile)):
        raise ValueError("Stale or incompatible measurements")
    expected = profile_plan(profile,evidence["cases"],prompts=evidence["prompts"])
    if expected["plan_id"]!=evidence["plan_id"]:
        raise ValueError("Measurement context changed")
    observed, rates, gaps = set(), defaultdict(dict), []
    expected_counts = Counter(job["cell"] for job in expected["jobs"].values())
    for cell in evidence["cells"]:
        address = {k:cell[k] for k in ("stage","upstream","cohort","model","revision")}
        cid = fingerprint(address)
        if cid not in expected["cells"] or cid in observed or cell["expected"]!=expected_counts[cid]:
            raise ValueError("Unexpected or duplicate measurement cell")
        observed.add(cid)
        events = defaultdict(list)
        seen = set()
        for e in cell["events"]:
            token = e["id"]
            job = expected["jobs"].get(token)
            if not job or job != dict(case=e["case"],attempt=e["attempt"],cell=cid):
                raise ValueError("Mismatched observation")
            if token in seen:
                raise ValueError("Repeated observation")
            seen.add(token)
            events[e["attempt"]].append(e)
        by_attempt = []
        for attempt,rows in sorted(events.items()):
            if any(r.get("usd") is None or r.get("elapsed_ms") is None for r in rows):
                break
            by_attempt.append(tuple(mean(number(r[k]) for r in rows) for k in ("usd","elapsed_ms")))
        if by_attempt:
            terminal = max(events)
            if (sum(map(len,events.values()))==cell["expected"] and len(by_attempt)==terminal
                    and all(e["status"]=="ok" for e in events[terminal])):
                rates[cell["cohort"]][tuple(cell["upstream"]+[cell["model"]])] = by_attempt
                continue
        gaps.append(address)
    if set(expected["cells"])!=observed:
        raise ValueError("Missing measurement cells")
    return rates,gaps
