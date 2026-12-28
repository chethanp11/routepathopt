"""Map one explicit, matched two-stage ledger. No implicit quality conversion."""
from .simulation import fields, number, positive, _outcome


def from_routing_decider(*args,**kwargs):
    raise ValueError("Example converter retired. Reconcile the original ledger or use a measured nomination.")

def reconcile(policy, ledger, *, scope):
    """Reconcile a named Routing Decider policy to a monthly request ledger."""
    from copy import deepcopy
    from .metering import day, label
    from .nomination import digest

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
