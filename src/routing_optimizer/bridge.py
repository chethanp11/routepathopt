"""Map one explicit, matched two-stage ledger. No implicit quality conversion."""
from .simulation import fields, number, positive, _outcome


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


def reconcile(policy, ledger, *, scope):
    """Reconcile a named Routing Decider policy to a monthly request ledger."""
    from copy import deepcopy
    from .metering import day, label
    from .resolver import digest

    fields(scope, ["as_of", "months", "volume", "shares", "unit", "excluded"])
    months = positive(scope["months"])
    positive(scope["volume"])
    day(scope["as_of"])
    if (scope["unit"] != "USD/request" or not scope["shares"] or
            sum(map(number, scope["shares"].values())) != 1):
        raise ValueError("Require a common request denominator and workload")
    fields(ledger, ["policy_pin", "scope", "attempts", "fixed", "source"])
    if (ledger["policy_pin"] != digest(policy) or digest(scope) != digest(ledger["scope"])
            or ledger["source"] not in ("user", "measured")):
        raise ValueError("Refresh policy, scope or evidence")
    routes, reserves = policy["routes"], policy["reserves"]
    fields(routes, ("plan", "draft", "check"))
    fields(reserves, (), routes)
    models = {label(m["id"]): m for m in policy["models"]}
    if len(models) != len(policy["models"]) or not ledger["attempts"]:
        raise ValueError("Require unique models and explicit attempts")
    identities = {}
    for stage, pool in routes.items():
        if not pool or type(pool) is not list or len(pool) != len(set(pool)):
            raise ValueError("Missing or duplicate role")
        for key in pool + ([reserves[stage]] if stage in reserves else []):
            m = models.get(key, {})
            identities[key] = {k: label(m.get(k)) for k in ("provider", "deployment", "revision")}
    for group in scope["shares"]:
        if group not in ("summary", "breakdown") or not policy.get(group) or not set(policy[group]) <= set(routes["draft"]):
            raise ValueError("Supply the eligible draft pool for each workload")
    lines, seen, groups, inference = [], set(), set(), 0
    for row in ledger["attempts"]:
        fields(row, ["id", "stage", "model", "kind", "group", "calls", "source"],
               ["input", "output", "usd"])
        stage, key = row["stage"], row["model"]
        role = row["kind"]
        if (label(row["id"]) in seen or row["source"] not in ("measured", "user")
                or row["group"] not in scope["shares"] or stage not in routes
                or role not in ("primary", "repeat", "reserve")
                or key not in identities or (key != reserves.get(stage) if role == "reserve"
                                             else key not in routes[stage])
                or (stage == "draft" and role != "reserve" and key not in policy[row["group"]])):
            raise ValueError("Unmapped or repeated attempt")
        seen.add(row["id"])
        groups.add(row["group"])
        calls = positive(row["calls"])
        if "usd" in row:
            if {"input", "output"} & row.keys():
                raise ValueError("Choose one price basis")
            price = number(row["usd"])
            rates = None
        else:
            rates = {k: models[key].get(k+"_price_per_1m") for k in ("input", "output")}
            if any(type(row.get(k)) is not int for k in rates):
                raise ValueError("Supply usage per call")
            price = sum(number(row[k])*number(rates[k]) for k in rates)/1000000
        inference += calls*price
        lines.append(dict(row, rates=rates, monthly_usd=float(calls*price)))
    if groups != scope["shares"].keys():
        raise ValueError("Missing workload evidence")
    fixed = ledger["fixed"]
    fields(fixed, ["build", "releases", "per_release", "upkeep", "review", "correction", "routing"])
    fields(scope["excluded"], (), ["review", "correction", "upkeep", "routing"])
    for key, reason in scope["excluded"].items():
        if fixed[key] is not None or not label(reason):
            raise ValueError("Exclude common charges explicitly")
    fees = {k: number(v) for k, v in fixed.items() if k not in scope["excluded"]}
    charges = dict(build=fees.pop("build")/months,
                   release=fees.pop("per_release")*fees.pop("releases"), **fees)
    monthly = sum(charges.values()) + inference
    return deepcopy(dict(schema="reconciliation/1", policy_pin=digest(policy), pin=digest(ledger),
                         version=label(policy["version"]), routes=routes, reserves=reserves,
                         catalogue=identities, scope=scope, attempts=lines, source=ledger["source"],
                         fixed=fixed, monthly_charges={k: float(v) for k,v in charges.items()},
                         monthly_usd=float(monthly), usd_per_request=float(monthly/scope["volume"]),
                         unmapped={"grades":"acceptance", "latency":"stage deadlines",
                                   "effort":"activity cost", "case IDs":"paired recommendation"}))
