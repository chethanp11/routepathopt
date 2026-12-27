"""Paired held-out observations. Missing data never become negative outcomes."""
from collections import Counter
from math import ceil, log, sqrt
from random import Random
from statistics import fmean

from .metering import label
from .simulation import number, positive, fields

METRICS = ("grade", "delivered", "critical", "usd", "ms")


def _quantile(values, q):
    return sorted(values)[max(0,ceil(q*len(values))-1)]


def _metric(rows, metric, confidence, draws, rng, minimum):
    pairs = [(r["fixed"].get(metric),r["candidate"].get(metric)) for r in rows]
    valid = [(a,b) for a,b in pairs if None not in (a,b)]
    for pair in pairs:
        for v in pair:
            if v is None:
                continue
            if metric in ("usd","ms"):
                number(v)
            elif type(v) is not bool:
                raise ValueError("Expected Boolean grade, delivery or critical flag")
    n = len(valid)
    stats = dict(paired=n, missing=len(rows)-n, fixed=None, candidate=None, delta=None,
                 interval=None, supported=n >= minimum and n == len(rows))
    if not n:
        return stats
    def summary(sample):
        if metric == "ms":
            return _quantile(sample,.95)
        return fmean(sample)
    a,b = zip(*valid)
    stats.update(fixed=summary(a),candidate=summary(b))
    stats["delta"] = stats["candidate"] - stats["fixed"]
    if n >= minimum:
        boot = []
        for _ in range(draws):
            x,y = zip(*rng.choices(valid,k=n))
            boot.append(summary(y)-summary(x))
        tail = (1-confidence)/2
        stats["interval"] = [_quantile(boot,tail), _quantile(boot,1-tail)]
        if metric in ("critical","grade","delivered"):
            radius = sqrt(log(2/(1-confidence))/(2*n))
            stats["candidate_bounds"] = [max(0,stats["candidate"]-radius),
                                         min(1,stats["candidate"]+radius)]
    return stats


def paired_review(rows, *, limits, minimum, confidence, draws, seed):
    """Review fixed and candidate outcomes after selection. Limits define expected cohorts."""
    positive(minimum)
    positive(draws)
    confidence = float(number(confidence,rate=True))
    if not 0 < confidence < 1 or type(seed) is not int or not limits:
        raise ValueError("Supply confidence, seed and cohort rules")
    seen, groups = set(), {label(k):[] for k in limits}
    for row in rows:
        if row["split"] != "held_out" or row["cohort"] not in groups or label(row["id"]) in seen:
            raise ValueError("Require unique held-out cases in declared cohorts")
        for outcome in (row["fixed"],row["candidate"]):
            if outcome.get("grade") and (outcome.get("critical") or outcome.get("delivered") is False):
                raise ValueError("Grade conflicts with delivery or critical flag")
        seen.add(row["id"])
        groups[row["cohort"]].append(row)
    result = {}
    for key, sample in groups.items():
        sample.sort(key=lambda r:r["id"])
        rules = limits[key]
        fields(rules, ["min_acceptance","min_coverage","max_critical_error","max_ms","max_delta_usd"])
        for k,v in rules.items():
            number(v,rate=k not in ("max_ms","max_delta_usd"))
        counts = Counter(dict.fromkeys(("both_pass","gain","loss","both_fail","ungraded"),0))
        for r in sample:
            a,b = r["fixed"].get("grade"),r["candidate"].get("grade")
            counts["ungraded" if None in (a,b) else "both_pass" if a and b else
                   "loss" if a else "gain" if b else "both_fail"] += 1
        metrics = {k:_metric(sample,k,confidence,draws,Random(seed),minimum) for k in METRICS}
        graded = metrics["grade"]["paired"]
        gaps, breaches = [], []
        for k, bound in (("critical","max_critical_error"),("grade","min_acceptance"),
                         ("delivered","min_coverage"),("ms","max_ms"),("usd","max_delta_usd")):
            m = metrics[k]
            if not m["supported"]:
                gaps.append(k)
                continue
            if k=="ms":
                if m["candidate"] > rules[bound]:
                    breaches.append(k)
                continue
            lo,hi = m["interval"] if k=="usd" else m["candidate_bounds"]
            ceiling = bound.startswith("max")
            if (lo > rules[bound] if ceiling else hi < rules[bound]):
                breaches.append(k)
            elif (hi > rules[bound] if ceiling else lo < rules[bound]):
                gaps.append(k)
        result[key] = dict(cases=len(sample),counts=dict(counts),metrics=metrics,
                           agreement=(counts["both_pass"]+counts["both_fail"])/graded if graded else None,
                           gaps=gaps, breaches=breaches,
                           decision="keep_fixed" if breaches else "gather_evidence" if gaps else "supported")
    decisions = {v["decision"] for v in result.values()}
    return dict(method="paired percentile bootstrap; Hoeffding binary bounds",minimum=minimum,
                confidence=confidence,draws=draws,seed=seed,limits=limits,cohorts=result,
                decision="keep_fixed" if "keep_fixed" in decisions else
                "gather_evidence" if "gather_evidence" in decisions else "supported")
