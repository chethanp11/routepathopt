"""Freeze a no-routing incumbent and a shortlist before independent testing."""
from copy import deepcopy
from .assessment import assess, fingerprint
from .metering import label
from .profiling import inventory
from .simulation import fields, number, positive

CHARGES = ("dispatch","retry","correction","review","routing")
METRICS = ("score","grade","critical","delivered","ms","input","output","charges")


def freeze_comparison(profile, *, incumbent, cases, selection_ids, protocol):
    if "comparison" in profile or profile["split"]!="selection" or not incumbent or not cases:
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
                     "seed","window","scope","prompts"],["tolerance","monthly_usd"])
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
    if "monthly_usd" in protocol:
        fields(protocol["monthly_usd"],["incumbent","candidate"])
    for v in protocol.get("monthly_usd",{}).values():
        if v is not None:
            number(v)
    if type(selection_ids) is not list or type(cases) is not list:
        raise ValueError("Supply explicit selection and held-out manifests")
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
    if any(result[k] is not None and type(result[k]) is not int for k in ("input","output")):
        raise ValueError("Token counts must be integers")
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


def _bound(deltas, protocol):
    """One-sided lower percentile bound on paired improvement."""
    from random import Random
    from math import floor
    from statistics import fmean
    if not deltas or None in deltas:
        return None
    n=len(deltas)
    rng=Random(protocol["seed"])
    draws=protocol["draws"]
    samples=sorted(fmean(rng.choices(deltas,k=n)) for _ in range(draws))
    return dict(mean=fmean(deltas),lower=samples[floor((1-float(protocol["confidence"]))*draws)])


def review(profile, plan, *, recordings=None, runner=None):
    """Compare only the frozen candidate with the user's incumbent."""
    from math import ceil
    from statistics import fmean
    if freeze_comparison(profile,**plan["spec"])["pin"]!=plan["pin"]:
        raise ValueError("Selection or protocol changed")
    r=benchmark_frozen(plan,recordings=recordings,runner=runner)
    protocol=plan["spec"]["protocol"]
    report=assess(profile)
    margin=protocol.get("tolerance",dict(score=0,acceptance=0))
    direction=1 if protocol["direction"]=="higher" else -1
    cohorts={}
    gaps,failures=[],[]
    weights={}
    monthly=protocol.get("monthly_usd",dict(incumbent=None,candidate=None))
    if report["projected"]:
        gaps.append("projected_inputs")
    for group in profile["workflow"]["cohorts"]:
        prefix="cohorts."+group+"."
        weights[group]=report["inputs"][prefix+"weight"]["value"]
        rows=[v for v in r["rows"] if v["cohort"]==group]
        pairs=[(v["results"]["incumbent"],v["results"]["candidate"]) for v in rows
               if "incumbent" in v["results"] and "candidate" in v["results"]]
        n=len(pairs)
        summary=cohorts[group]=dict(matched=n,total=len(rows),gains=0,losses=0)
        if n!=len(rows) or n<protocol["minimum"]:
            gaps.append(group+".support")
        if not n:
            continue
        for a,b in pairs:
            if None not in (a["grade"],b["grade"]):
                summary["gains"]+=int(b["grade"] and not a["grade"])
                summary["losses"]+=int(a["grade"] and not b["grade"])
        for k,mult,unit in (("score",direction,"score"),("grade",1,"acceptance")):
            diffs=[None if None in (a[k],b[k]) else float((b[k]-a[k])*mult) for a,b in pairs]
            stats=summary[unit]=_bound(diffs,protocol)
            if not stats:
                gaps.append(group+"."+unit)
            elif n>=protocol["minimum"]:
                if stats["mean"] < -float(margin[unit]):
                    failures.append(group+"."+unit)
                elif stats["lower"] < -float(margin[unit]):
                    gaps.append(group+"."+unit)
        for side,index in (("incumbent",0),("candidate",1)):
            observations=summary[side]={}
            for metric in ("score","grade","critical","delivered","ms","usd"):
                values=[pair[index][metric] for pair in pairs]
                if None in values:
                    gaps.append(group+"."+side+"."+metric)
                    observations[metric]=None
                else:
                    observations[metric]=(sorted(values)[ceil(.95*n)-1] if metric=="ms"
                                          else fmean(values))
        for metric,limit,sign in (("grade","min_acceptance",1),("delivered","min_coverage",1),
                                   ("critical","max_critical_error",-1),("ms","max_ms",-1)):
            actual=summary["candidate"][metric]
            required=report["inputs"][prefix+"limits."+limit]["value"]
            if actual is not None and actual*sign < required*sign:
                failures.append(group+"."+limit)
    total={}
    technical={}
    for side in monthly:
        if (any(g.get(side,{}).get("usd") is None or
                                        g["total"]!=g["matched"] for g in cohorts.values())):
            total[side]=technical[side]=None
        else:
            cost=sum(g[side]["usd"]*weights[k] for k,g in cohorts.items())/sum(weights.values())
            technical[side]=round(cost*report["monthly_requests"],10)
            total[side]=None if monthly[side] is None else round(float(monthly[side])+technical[side],10)
    saving=None if None in total.values() else round(total["incumbent"]-total["candidate"],10)
    if plan["designs"]["candidate"]==plan["designs"]["incumbent"]:
        saving=0 if saving is not None else None
    gain=None if None in technical.values() else round(technical["incumbent"]-technical["candidate"],10)
    if plan["designs"]["candidate"]==plan["designs"]["incumbent"] and gain is not None:
        gain=0
    status=("retain_incumbent" if failures else "gather_evidence" if gaps else
            "recommend" if gain>0 else "retain_incumbent")
    return dict(pin=plan["pin"],designs=r["designs"],cohorts=cohorts,unmatched=r["unmatched"],
                status=status,quality="authorised_trade_off" if "tolerance" in protocol else "no_degradation",
                protocol=protocol,gaps=sorted(set(gaps)),failures=sorted(set(failures)),
                monthly_usd=total,diagnostic_difference_usd=saving,
                execution_monthly_usd=technical, cost_scope="execution_only",
                validated_savings_usd=gain if status=="recommend" else None)
