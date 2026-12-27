"""Offline paired review. Only recommend a change after disjoint transition costs."""
from copy import deepcopy

from .assessment import assess
from .metering import label
from .resolver import digest
from .simulation import fields, number, positive


def _changes(profile):
    comparison = profile["comparison"]
    cases = comparison["spec"]["cases"]
    rows = comparison["recordings"]["results"]
    changes = {"gained": [], "lost": []}
    for case in cases:
        row = rows.get(case["id"], {})
        a, b = (row.get(k, {}).get("grade") for k in ("incumbent", "candidate"))
        if None not in (a, b) and a != b:
            changes["lost" if a else "gained"].append(case["id"])
    return changes


def reassess(profile, terms):
    """Recompute from the paired input. Costs here are additional one-time USD."""
    fields(terms, ["scope", "months", "minimum_usd", "excluded", "retire_path"],
           ["migration_usd", "test_usd", "hours", "hourly_usd"])
    months = positive(terms["months"])
    minimum = number(terms["minimum_usd"])
    if type(terms["excluded"]) is not list:
        raise ValueError("Declare exclusions")
    for key in terms["excluded"]:
        label(key)
    snapshot = dict(schema="proposal/1", input_pin=digest(dict(profile=profile, terms=terms)),
                    terms=deepcopy(terms), decision="gather_evidence", proposal=None,
                    net_usd=None, reasons=[], affected=[], gained=[], lost=[], projected=[])
    report = assess(profile)
    snapshot.update(run_id=report["run_id"], projected=report["projected"],
                    revision=profile.get("evidence_revision"), inputs=report["inputs"])
    result = report.get("comparison")
    gaps = snapshot["reasons"]
    if not result:
        gaps.extend(report["missing"] or ["paired results"])
        return snapshot
    a, b = (result["designs"][k] for k in ("incumbent","candidate"))
    snapshot.update(comparison=result, stages=report["stages"], catalogue=report["catalogue"],
                    affected=sorted(k for k in a if a[k] != b[k]), **_changes(profile))
    gaps.extend(result["gaps"])
    if (terms["scope"] != "all-in" or result["protocol"]["scope"] != terms["scope"]
            or terms["excluded"] or report["projected"]):
        gaps.append("full cost evidence required")
    costs = ("migration_usd", "test_usd", "hours", "hourly_usd")
    gaps.extend(k for k in costs if terms.get(k) is None)
    if gaps:
        return snapshot
    migration, tests, hours, rate = (number(terms[k]) for k in costs)
    transition = migration + tests + hours*rate
    saving = result["diagnostic_difference_usd"]
    net = months*(number(abs(saving)) if saving >= 0 else -number(-saving)) - transition
    snapshot.update(net_usd=float(net), transition_usd=float(transition))
    if result["failures"] or net <= minimum or not snapshot["affected"]:
        snapshot.update(decision="keep", reasons=result["failures"] or ["no incremental gain above threshold"])
    else:
        path = terms["retire_path"]
        if path is not None and (path not in a.values() or path in b.values()):
            raise ValueError("Retirement needs complete validated replacement coverage")
        snapshot.update(decision="replace" if path is None else "retire",
                        reasons=["paired quality passed and net improvement exceeds minimum"],
                        proposal=report["policy"])
    return snapshot
