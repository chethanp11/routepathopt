"""Match pre-decision cases and replay opaque responses in memory only."""
from collections import Counter
from time import perf_counter_ns

from .assessment import fingerprint
from .coverage import executions
from .metering import _price, day, label, meter
from .simulation import fields, number


def _frozen(events, snapshots, expected):
    if not expected:
        return False
    ordered = sorted(events,key=lambda e:(e["stage"],e["attempt"]))
    actual = [[e[k] for k in ("stage","stage_revision","attempt","kind","model","revision")]
              for e in ordered]
    if actual != expected:
        return False
    for e in ordered:
        key = e["snapshot"]
        if not key or key not in snapshots:
            return False
        snap = snapshots[key]
        fields(snap,["event_pin","status","response_id"])
        if snap["event_pin"]!=fingerprint(e) or snap["status"]!=e["status"]:
            return False
        if e["status"]=="ok":
            label(snap["response_id"])
        elif snap["response_id"] is not None:
            return False
    return True


def _reprice(events, prices):
    if prices is None:
        return None
    values = []
    for e in events:
        model = e["model"]
        rate = prices["rates"].get(model)
        if rate is None:
            return None
        item = {"model":model,"revision":e["revision"],"tariff":model,"date":prices["date"]}
        amount = _price(item,e["billable"],prices["rates"])["usd"]
        minutes, wage = e["review_minutes"],prices["hourly_usd"]
        if amount is None or minutes is None or (minutes and wage is None):
            return None
        values.append(amount + (number(minutes)*number(wage)/60 if minutes else 0))
    return float(sum(values))


def matched_replay(history, *, workflow, paths, baseline, candidate, snapshots, operations,
                   expected_pin, prices=None):
    """Read already recorded attempts. There is no dispatch, delivery or write hook."""
    start = perf_counter_ns()
    if not history["complete"] or expected_pin!=history["input_pin"] or candidate==baseline:
        raise ValueError("Need distinct paths and a complete pinned history")
    runs = executions(history,workflow,"held_out")
    if prices is not None:
        fields(prices,["date","rates","hourly_usd"])
        if prices["hourly_usd"] is not None:
            number(prices["hourly_usd"])
        catalogue = {k:{"revision":r["revision"]} for k,r in prices["rates"].items()}
        meter(dict(tariffs=prices["rates"]),catalogue,day(prices["date"]))
    def choose(path):
        return {k[2]:v for k,v in runs.items() if k[:2]==(path,paths[path])}
    a,b = choose(baseline),choose(candidate)
    population = sorted(a.keys()|b.keys())
    excluded, pairs, evidence = Counter(), [], []
    for key in population:
        if key not in a or key not in b:
            excluded["missing_path"] += 1
            continue
        x,y = a[key][0],b[key][0]
        if (x["cohort"],x["context"])!=(y["cohort"],y["context"]):
            excluded["context_mismatch"] += 1
            continue
        if "simulated" in (x["origin"],y["origin"]):
            excluded["simulation"] += 1
            continue
        if not all(_frozen(events,snapshots,operations.get(path,{}).get(key))
                   for path,events in ((baseline,a[key][1]),(candidate,b[key][1]))):
            excluded["snapshot_gap"] += 1
            continue
        pairs.append(dict(id=key,cohort=x["cohort"],split="held_out",fixed=x,candidate=y))
        evidence.append(dict(id=key,fixed_usd=_reprice(a[key][1],prices),
                             candidate_usd=_reprice(b[key][1],prices)))
    n = len(population)
    return dict(schema="matched-replay/1",split="held_out",population=n,matched=len(pairs),
                overlap=len(pairs)/n if n else None,unmatched=(n-len(pairs))/n if n else None,
                excluded=dict(excluded),pairs=pairs,hypothetical=evidence,
                history_pin=expected_pin, pricing_pin=fingerprint(prices) if prices is not None else None,
                replay_pin=fingerprint([expected_pin,workflow,paths,baseline,candidate,snapshots,operations]),
                replay_wall_ms=(perf_counter_ns()-start)/1e6,replay_provider_usd=0,
                replay_compute_usd=None)

def review_replay(replay, **rules):
    """Preserve unmatched observations as a decision gap, even with a large overlap."""
    from .uncertainty import paired_review
    result = paired_review(replay["pairs"], **rules)
    result.update(replay_pin=replay["replay_pin"],excluded=replay["excluded"])
    if replay["excluded"] and result["decision"]=="supported":
        result["decision"] = "gather_evidence"
    return result
