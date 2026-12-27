"""Account for actual predictions or user-defined confusion scenarios."""
from collections import defaultdict

from .metering import label
from .simulation import fields, number, positive


def _sum(values):
    return None if None in values else sum(values)


def _outcome(outcome, overhead, delay):
    fields(outcome, ["usd","ms","grade","critical","delivered"])
    if any(v is not None and type(v) is not bool for v in
           (outcome["grade"], outcome["critical"], outcome["delivered"])):
        raise ValueError("Invalid outcome flags")
    def add(key, extra):
        return _sum([number(outcome[key]) if outcome[key] is not None else None,extra])
    return dict(outcome, usd=add("usd",overhead),ms=add("ms",delay))


def classify(rows, *, routes, features, source):
    """Compare precomputed decisions. The independent truth is used only to score them."""
    if source not in ("held_out","scenario") or not routes or not rows:
        raise ValueError("Provide observed predictions or a declared scenario")
    if not features or set(features) & {"truth","grade","cost","outcome","critical","delivered","ms"}:
        raise ValueError("Only pre-dispatch features allowed")
    for k,v in routes.items():
        label(k)
        label(v)
    seen, matrix, totals, pairs = set(), defaultdict(dict), defaultdict(list), []
    for r in rows:
        fields(r, ["id","truth","prediction","before","fixed","candidate","charges","review_minutes",
                   "hourly_usd"], ["count","split"])
        before = r["before"]
        fields(before, features)
        if label(r["id"]) in seen:
            raise ValueError("Duplicate case")
        seen.add(r["id"])
        truth = label(r["truth"])
        if source=="held_out":
            if r.get("split")!="held_out" or "count" in r:
                raise ValueError("Require independent held-out predictions")
            count = 1
        else:
            count = positive(r["count"])
        predicted = r["prediction"]
        known = predicted in routes and all(v is not None for v in before.values())
        route = routes[predicted] if known else None
        column = predicted if known else "review"
        matrix[truth][column] = matrix[truth].get(column,0) + count
        fields(r["charges"],["classifier","retry","correction"])
        expenses, times = [], []
        for item in r["charges"].values():
            fields(item,["usd","ms"])
            for key, values in (("usd",expenses),("ms",times)):
                values.append(number(item[key]) if item[key] is not None else None)
        minutes,rate = r["review_minutes"],r["hourly_usd"]
        if minutes is not None:
            minutes = number(minutes)
        if rate is not None:
            rate = number(rate)
        review = (0 if minutes == 0 else None if None in (minutes,rate) else minutes*rate/60)
        expenses.append(review)
        times.append(None if minutes is None else minutes*60000)
        fixed = _outcome(r["fixed"],0,0)
        if not known and r["candidate"] is not None:
            raise ValueError("Unknown predictions require review without a candidate")
        selected = (_outcome(r["candidate"],_sum(expenses),_sum(times)) if known else
                    dict(grade=None,critical=None,delivered=None,usd=None,ms=None))
        pair = dict(id=r["id"],cohort=truth,route=route,prediction=column,count=count,
                    split=source,fixed=fixed,candidate=selected,review_usd=review,
                    correction_usd=r["charges"]["correction"]["usd"])
        pairs.append(pair)
        totals[truth].append(pair)
    def aggregate(items):
        def total(k,metric):
            return _sum([None if r[k][metric] is None else r[k][metric]*r["count"] for r in items])
        fixed, candidate = (total(k,"usd") for k in ("fixed","candidate"))
        return dict(count=sum(r["count"] for r in items),fixed_usd=fixed,candidate_usd=candidate,
                    saving_usd=None if None in (fixed,candidate) else fixed-candidate,
                    accepted=total("candidate","grade"),fixed_accepted=total("fixed","grade"),
                    correction_usd=_sum([r["correction_usd"]*r["count"] if r["correction_usd"] is not None
                                         else None for r in items]))
    def export(obj):
        if isinstance(obj,dict):
            return {k:export(v) for k,v in obj.items()}
        if isinstance(obj,list):
            return [export(v) for v in obj]
        return obj if obj is None or isinstance(obj,(int,str)) else float(obj)
    return export(dict(source=source,pairs=pairs,confusion=dict(matrix),overall=aggregate(pairs),
                       cohorts={k:aggregate(v) for k,v in totals.items()}))
