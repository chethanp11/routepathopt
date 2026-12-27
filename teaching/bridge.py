"""Map one explicit, matched two-stage ledger. No implicit quality conversion."""
from routing_optimizer.simulation import fields, number, positive, _outcome


def from_routing_decider(report, *, outcomes, limits, durations, amortise=False, legacy_example=False):
    """Translate B/C in a flat, one-pair Routing Decider portfolio assessment."""
    if legacy_example is not True:
        raise ValueError("Example only. Use reconcile for a supplied policy.")
    try:
        x = report["settings"]
        if (x["pairs"] != 1 or x["growth"] or x["decline"] or
                not 0 < x["routine"] < 100 or not report["rows"]["B"]["eligible"]
                or not report["rows"]["C"]["eligible"]):
            raise ValueError("Require two eligible strategies and a flat one-pair workload")
        models = {}
        for model in ("Capable", "Medium", "Small"):
            key = model.lower()
            cost = (x[key]*x["input"] + x[key+"Output"]*x["output"])*x["price"]/1e8
            models[model] = {"usd": round(cost, 12), "ms": durations[model]}
        fields(outcomes, ("routine", "complex"))
        cohorts = {}
        for k, share in (("routine", x["routine"]), ("complex", 100-x["routine"])):
            _outcome(outcomes[k])
            fields(limits[k], ("min_acceptance", "min_coverage", "max_critical_error", "max_ms"))
            allowed = {} if k == "routine" else {"draft": ["Medium"]}
            row = {"weight": positive(share), "allowed": allowed,
                   "limits": limits[k], "default": outcomes[k]}
            if not allowed:
                extra = (report["rows"]["C"]["first"]["ledger"]["repeat"] -
                         report["rows"]["B"]["first"]["ledger"]["repeat"] +
                         x["extraReview"]*x["reviewCost"]/100)*100/share
                row["overrides"] = [{"path": ["Capable", "Small"], "outcome":
                                     dict(outcomes[k], rework=round(outcomes[k]["rework"]+extra, 12))}]
            cohorts[k] = row
        fee = x["upkeep"] + x["releases"]*x["retest"]*(1-x["automation"]/100)
        if amortise:
            fee += x["buildHours"]*x["hourly"]/positive(x["months"])
        return {"schema": "routing-optimizer/1", "volume": positive(x["volume"]),
                "models": models, "cohorts": cohorts,
                "stages": [{"id": "plan", "models": ["Capable"]},
                           {"id": "draft", "models": ["Small", "Medium"]}],
                "costs": dict(extra_path=round(fee, 12), extra_assignment=0,
                              extra_handoff=0, variable_stage=0, router_per_request=x["route"])}
    except (KeyError, TypeError) as e:
        raise ValueError("Incomplete mapping, supply costs, limits and measured outcomes") from e
