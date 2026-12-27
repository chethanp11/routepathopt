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


def reassess(profile, terms=None):
    """Technical review only. Historical transition costs do not enter this decision."""
    report=assess(profile)
    return dict(decision=report["decision"], run_id=report["run_id"],
                proposal=report["policy"], comparison=report.get("comparison"),
                cost_scope="execution_only", investment_owner="Routing Decider")

def _historical_review(profile, terms):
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
    if profile.get("economics", {}).get("lines") or profile.get("economics", {}).get("excluded"):
        gaps.append("reconcile supplemental costs into paired charges and transition terms")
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
    if saving is None:
        gaps.append("historical monthly charges")
        return snapshot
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


def verify_routes(policy, report, side):
    from .resolver import _validate
    _validate(policy)
    stages = report["stages"]
    routes = {g: [items[s] for s in stages] for g, items in policy["routes"].items()}
    if (stages != policy["stages"] or routes != report["comparison"]["designs"][side]
            or any(policy["models"][model]["revision"] != report["catalogue"][model]["revision"]
                   for path in routes.values() for model in path)):
        raise ValueError("Policy differs from assessed design")


def _write_historical_review(active, request, output, *, active_pin, request_pin):
    """Publish a complete, new record atomically in an independent directory."""
    import json
    import os
    import tempfile
    from pathlib import Path
    from .simulation import _unique

    def read(path, expected):
        value = json.loads(path.read_text(encoding="utf8"), object_pairs_hook=_unique)
        if digest(value) != expected:
            raise ValueError("Snapshot changed")
        return value

    a, b = (Path(p).resolve(strict=True) for p in (active,request))
    dest = Path(output)
    if dest.parent.resolve(strict=True) in (a.parent,b.parent) or dest.is_symlink():
        raise ValueError("Use a separate reports directory")
    current = read(a,active_pin)
    inputs = read(b,request_pin)
    fields(inputs, ["profile","terms","version"])
    if label(inputs["version"]) != current["version"]:
        raise ValueError("Wrong incumbent")
    report = _historical_review(inputs["profile"],inputs["terms"])
    if "comparison" in report:
        verify_routes(current,report,"incumbent")
    result = dict(report, active_pin=active_pin, request_pin=request_pin, previous=current["version"])
    tmp = tempfile.NamedTemporaryFile(dir=dest.parent,delete=False)
    try:
        with tmp:
            tmp.write(json.dumps(result,sort_keys=True,allow_nan=False).encode())
            tmp.flush()
            os.fsync(tmp.fileno())
        read(a,active_pin)
        read(b,request_pin)
        os.link(tmp.name,dest)
    finally:
        Path(tmp.name).unlink(missing_ok=True)
    return result
