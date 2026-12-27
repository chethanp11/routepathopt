"""Freeze a no-routing incumbent and a shortlist before independent testing."""
from copy import deepcopy
from .assessment import assess, fingerprint
from .metering import label
from .profiling import inventory
from .simulation import fields, number, positive

CHARGES = ("dispatch","retry","correction","review","routing")
METRICS = ("score","grade","critical","delivered","ms","input","output","charges")


def freeze_comparison(profile, *, incumbent, cases, selection_ids, protocol):
    if "comparison" in profile or profile["split"]!="selection" or not incumbent:
        raise ValueError("Require a selection profile and named incumbent")
    report = assess(profile)
    if not report.get("recommendation"):
        raise ValueError("No complete shortlist")
    catalogue, stages, _, pools = inventory(profile)
    fields(incumbent,stages)
    mapping = {}
    for group, options in pools.items():
        path = ["-" if pool==["-"] else incumbent[s] for s,pool in zip(stages,options)]
        if any(key not in pool for key,pool in zip(path,options)):
            raise ValueError("Ineligible incumbent")
        mapping[group] = path
    fields(protocol,["rubric","evaluator","scale","direction","confidence","minimum","draws",
                     "seed","window","scope","monthly_usd","prompts"],["tolerance"])
    for k in ("rubric","evaluator","scope","window"):
        label(protocol[k])
    fields(protocol["prompts"],stages)
    for v in protocol["prompts"].values():
        label(v)
    if "measurements" in profile and protocol["prompts"]!=profile["measurements"]["prompts"]:
        raise ValueError("Prompt version changed")
    if protocol["direction"] not in ("higher","lower") or type(protocol["seed"]) is not int:
        raise ValueError("Invalid score direction or seed")
    lo,hi = protocol["scale"]
    if number(lo)>=number(hi) or not 0<number(protocol["confidence"])<1:
        raise ValueError("Invalid score scale or confidence")
    positive(protocol["minimum"])
    positive(protocol["draws"])
    if "tolerance" in protocol:
        margin = protocol["tolerance"]
        fields(margin,["score","acceptance","approval","scope"])
        label(margin["approval"])
        if margin["scope"]!=protocol["scope"] or number(margin["score"])>number(hi)-number(lo):
            raise ValueError("Incompatible non-inferiority margin")
        number(margin["acceptance"],rate=True)
    fields(protocol["monthly_usd"],["incumbent","candidate"])
    for v in protocol["monthly_usd"].values():
        if v is not None:
            number(v)
    training = set(map(label,selection_ids))
    training.update(r["id"] for r in profile.get("measurements",{}).get("cases",[]))
    if not training:
        raise ValueError("Declare selection IDs")
    seen = set()
    for case in cases:
        fields(case,["id","cohort","split"])
        key = label(case["id"])
        if (key in seen or key in training or case["split"]!="held_out" or
                case["cohort"] not in pools):
            raise ValueError("Invalid held-out manifest")
        seen.add(key)
    designs = {"incumbent":mapping,"candidate":report["recommendation"]["mapping"]}
    for k in ("single","fixed"):
        baseline=report["baselines"][k]
        designs[k]=baseline["mapping"] if baseline else None
    spec = dict(incumbent=incumbent,cases=cases,selection_ids=selection_ids,protocol=protocol)
    plan = deepcopy(dict(schema="comparison/1",selection_pin=report["run_id"],spec=spec,
                         stages=stages,catalogue=catalogue,designs=designs))
    return dict(plan,pin=fingerprint(plan))


def _record(raw,protocol,routed):
    fields(raw,[],METRICS)
    result = {k:raw.get(k) for k in METRICS}
    for k in ("grade","critical","delivered"):
        if result[k] is not None and type(result[k]) is not bool:
            raise ValueError("Expected Boolean observations")
    if result["grade"] and (result["critical"] or result["delivered"] is False):
        raise ValueError("Inconsistent grade")
    for k in ("ms","input","output","score"):
        if result[k] is not None:
            number(result[k])
    lo,hi=protocol["scale"]
    if result["score"] is not None and not lo<=result["score"]<=hi:
        raise ValueError("Score outside rubric")
    charges = raw.get("charges") or {}
    fields(charges,[],CHARGES)
    if not routed and charges.get("routing") not in (None,0):
        raise ValueError("Unexpected routing charge")
    costs = [charges.get(k) for k in CHARGES if routed or k!="routing"]
    result["usd"] = None if None in costs else float(sum(map(number,costs)))
    return result


def benchmark_frozen(plan, *, recordings=None, runner=None):
    """Replay opaque recordings or invoke a caller's offline test double."""
    if plan["pin"]!=fingerprint({k:v for k,v in plan.items() if k!="pin"}):
        raise ValueError("Shortlist changed")
    if (runner is None)==(recordings is None) or (runner is not None and
                                                 getattr(runner,"offline",None) is not True):
        raise ValueError("Supply one offline runner or frozen recording")
    spec=plan["spec"]
    if recordings is not None:
        fields(recordings,["pin","results"])
        if recordings["pin"]!=plan["pin"]:
            raise ValueError("Different rubric, workload or policy")
        fields(recordings["results"],[],[r["id"] for r in spec["cases"]])
    rows, excluded = [], []
    for c in spec["cases"]:
        values = {}
        saved = recordings["results"].get(c["id"],{}) if recordings is not None else {}
        fields(saved,[],plan["designs"])
        for design, routes in plan["designs"].items():
            if routes is None:
                continue
            routed = design=="candidate" and any(len({x for x in col if x!="-"})>1
                                                 for col in zip(*routes.values()))
            job = dict(id=c["id"],pin=plan["pin"],design=design,protocol=spec["protocol"],
                       stages=plan["stages"],route=routes[c["cohort"]],catalogue=plan["catalogue"])
            value = runner(deepcopy(job)) if runner else saved.get(design)
            if value is None:
                excluded.append(dict(id=c["id"],design=design))
                continue
            values[design]=_record(value,spec["protocol"],routed)
        rows.append(dict(c,results=values))
    return dict(pin=plan["pin"],rows=rows,unmatched=excluded,designs=plan["designs"])
