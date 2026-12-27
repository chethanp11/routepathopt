"""Case-level evidence and support for proposed paths."""
from collections import Counter, defaultdict

from .assessment import fingerprint
from .metering import label
from .simulation import number


def _sum(values):
    return None if None in values else float(sum(number(v) for v in values))


def _case(events):
    if len({(e["cohort"], e["context"], e["origin"], e["split"]) for e in events}) != 1:
        raise ValueError("Incompatible observation metadata")
    first = events[0]
    outcome = {}
    for flag in ("grade","delivered","critical"):
        flags = {r[flag] for r in events if r[flag] is not None}
        if len(flags)>1:
            raise ValueError("Conflicting case grades")
        outcome[flag] = next(iter(flags),None)
    if outcome["grade"] and (outcome["critical"] or outcome["delivered"] is False):
        raise ValueError("Inconsistent case result")
    timed = all(e["start_ms"] is not None and e["end_ms"] is not None for e in events)
    duration = max(e["end_ms"] for e in events)-min(e["start_ms"] for e in events) if timed else None
    effort = _sum([e["review_minutes"] for e in events])
    labour = _sum([0 if e["review_minutes"]==0 else None if None in
                   (e["review_minutes"], e["hourly_usd"]) else
                   number(e["review_minutes"])*number(e["hourly_usd"])/60 for e in events])
    costs = _sum([e["usd"] for e in events])
    full = _sum([costs,labour])
    tokens = [_sum([e["input"],e["output"]]) for e in events if e["kind"]!="tool"]
    units = _sum(tokens) if tokens else None
    sources = {e["cost_source"] for e in events}
    origin = first["origin"]
    provenance = dict(quality=origin if outcome["grade"] is not None else "missing",
                      critical=origin if outcome["critical"] is not None else "missing",
                      delivery=origin if outcome["delivered"] is not None else "missing",
                      timing=origin if timed else "missing",
                      usage=origin if units is not None else "missing",
                      charges="missing" if costs is None else
                      "derived" if "derived" in sources else "user" if "flat_usd" in sources else origin,
                      human="missing" if effort is None else origin,
                      full_cost="missing" if full is None else "derived" if labour or
                      sources!={"billed_usd"} else origin)
    return dict(outcome,id=first["case"],cohort=first["cohort"],context=first["context"],
                origin=origin,split=first["split"],ms=duration,tokens=units,usd=full,
                dispatch_usd=costs,review_minutes=effort,review_usd=labour,sources=provenance,
                dates=[min(r["date"] for r in events),max(r["date"] for r in events)])


def executions(history, workflow, split):
    if history["schema"]!="history/1" or fingerprint(history["events"])!=history["input_pin"]:
        raise ValueError("Invalid history or changed evidence")
    if split not in ("train","selection","held_out"):
        raise ValueError("Unknown split")
    groups, partitions = defaultdict(list), {}
    for e in history["events"]:
        if e["workflow"]!=workflow:
            continue
        if partitions.setdefault(e["case"],e["split"]) != e["split"]:
            raise ValueError("Case spans multiple splits")
        if e["split"]==split:
            groups[e["path"],e["policy"],e["case"]].append(e)
    return {key:(_case(items),items) for key,items in groups.items()}


def coverage(history, *, workflow, split, cohorts, paths, baseline):
    """paths maps path ID to the exact policy version requested."""
    if baseline not in paths or not cohorts or not paths:
        raise ValueError("Declare cohorts and a baseline")
    runs = executions(history,workflow,split)
    matrix, replay = [], []
    for group in cohorts:
        def cases(path):
            return {k[2]:r for k,(r,_) in runs.items()
                    if k[:2]==(path,paths[path]) and r["cohort"]==group}
        fixed = cases(baseline)
        for path,version in paths.items():
            sample = cases(path)
            dates = [d for r in sample.values() for d in r["dates"]]
            counts = Counter(r["origin"] for r in sample.values())
            metrics = {k:dict(Counter(r["sources"][k] for r in sample.values()))
                       for k in ("usage","quality","critical","delivery","timing","charges","human","full_cost")}
            matched = [key for key in sample if key in fixed and
                       sample[key]["context"]==fixed[key]["context"]]
            supported = (history["complete"] and matched and len(matched)==len(fixed)==len(sample)
                         and all(r["sources"]["full_cost"]=="observed" and
                                 r["sources"]["quality"]=="observed" and not r["review_minutes"]
                                 for r in [*fixed.values(),*sample.values()]))
            saving = (sum(fixed[k]["usd"]-sample[k]["usd"] for k in matched)/len(matched)
                      if supported and path!=baseline else None)
            matrix.append(dict(cohort=label(group),path=label(path),policy=label(version),n=len(sample),
                               period=[min(dates),max(dates)] if dates else None,
                               origins=dict(counts) or {"unsupported":0}, metrics=metrics,
                               matched=len(matched),measured_saving_usd_per_case=saving))
            if path!=baseline and (not matched or len(matched)!=len(fixed) or len(matched)!=len(sample) or
                                   any(r["grade"] is None or r["origin"]=="simulated"
                                       for r in sample.values())):
                replay.append(dict(cohort=group,path=path,policy=version))
    return dict(matrix=matrix,needs_replay=replay,complete=history["complete"],split=split,
                input_pin=history["input_pin"])
