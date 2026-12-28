"""Selection diagnostics. Holdout observations never enter the technical shortlist."""
from .nomination import _eligible_order, fixed, rank


def selection_report(scope, selection):
    """Rank recorded attempts for owner-supplied or enumerated assignments alike."""
    return describe_selection(scope, rank(scope, selection))


def describe_selection(scope, result):
    plans = scope["plans"]
    base = scope["incumbent"]
    rows = result["selection"]
    order = _eligible_order(plans, base, rows)
    roles = {
        "current": base,
        "no_routing": scope["no_routing"],
        "best_fixed": result["fixed"],
        "best_variable": next((k for k in order if not fixed(plans[k])), None),
        "candidate": result["candidate"],
    }
    if "entry" in scope:
        roles["best_variable"] = result["optimized"]
        order = result["ordered"]
    observed = sum(bool(row["groups"]) for row in rows.values())
    missing = [
        k for k, row in rows.items()
        if any(e.endswith(("incomplete support", "missing charge")) or ": unobserved binding " in e
               for e in row["errors"])
    ]
    possible = result["search"]["possible"]
    complete = not missing and len(rows) == possible
    if not order:
        outcome = "infeasible" if complete else "insufficient_coverage"
    elif base not in order or result["fixed"] is None or (
        result.get("single_status") != "infeasible" and scope["no_routing"] not in order
    ):
        outcome = "insufficient_coverage"
    elif order[0] == base:
        outcome = "no_gain" if complete else "no_gain_explored"
    else:
        outcome = "best_proven" if complete else "best_explored"
    listing = []
    for index, k in enumerate(order + sorted(set(rows) - set(order))):
        listing.append(dict(
            plan=k, position=index + 1 if index < len(order) else None,
            roles=[label for label, plan in roles.items() if plan == k],
            assignments=plans[k], fixed=fixed(plans[k]), **rows[k]
        ))
    return dict(
        schema="routing-selection/1", entry="entry" in scope,
        objective="Execution USD per accepted final answer",
        cost_scope="execution_only", candidate=result["candidate"],
        status=outcome, roles=roles, plans=listing, selection_pin=result["selection_pin"],
        coverage=dict(possible=possible, supplied=len(rows), observed=observed,
                      untested=possible-observed, incomplete=missing, exhaustive=complete),
        validation="selection_only",
    )
