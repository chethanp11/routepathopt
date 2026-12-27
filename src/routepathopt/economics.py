"""Additional lifecycle charges and offline test spend, kept outside path search."""
from fractions import Fraction
from .simulation import fields, positive, number
from .metering import label

CATEGORIES = ("development", "integration", "review", "correction", "labelling",
              "migration", "retest", "release", "support")
SIDES = ("fixed", "routed")


def _line(row, inputs, roles):
    fields(row, ["id", "category", "basis", "side"], ["usd", "minutes", "hours", "role", "count"])
    path = "economics." + label(row["id"])
    if "usd" in row:
        if {"minutes", "hours", "role"} & row.keys():
            raise ValueError("Choose direct USD or effort")
        return inputs.read(path+".usd", row["usd"], "USD", optional=True)
    durations = {"minutes", "hours"} & row.keys()
    if len(durations) != 1:
        raise ValueError("Specify hours or minutes")
    unit = durations.pop()
    length = inputs.read(path+"."+unit, row[unit], unit, optional=True)
    role = label(row["role"])
    rate = inputs.read("roles."+role, roles.get(role), "USD/hour", optional=True)
    if length is None or rate is None:
        return None
    return number(length) * number(rate) / (60 if unit == "minutes" else 1)


def _experiment(ledger, config, grading, inputs):
    fields(config, [], ["reserved_usd", "authorised_usd"])
    result = {k: inputs.read("experiment."+k, config.get(k), "USD", policy=True, optional=True)
              for k in ("reserved_usd", "authorised_usd")}
    amounts = {"actual": {}, "simulated": {}, "derived": {}}
    events = ledger["attempts"]
    for event in events.values():
        if event["usd"] is None:
            continue
        category = event["kind"]
        group = ("actual" if event["source"] == "billed_usd" and event["observation_source"] == "measured"
                 else "simulated" if event["observation_source"] == "user" else "derived")
        bucket = amounts[group]
        bucket[category] = bucket.get(category, 0) + Fraction(str(event["usd"]))
    for group, usd in grading:
        if usd is not None:
            amounts[group]["human_grading"] = amounts[group].get("human_grading", 0) + usd
    complete = (events or grading) and not ledger["unpriced"] and all(v is not None for _,v in grading)
    known = sum(sum(v.values()) for v in amounts.values())
    return dict(result, by_kind_usd=amounts, known_usd=known,
                actual_usd=sum(amounts["actual"].values()) if amounts["actual"] else None,
                simulated_usd=sum(amounts["simulated"].values()) if amounts["simulated"] else None,
                derived_usd=sum(amounts["derived"].values()) if amounts["derived"] else None,
                recorded_total_usd=known if complete else None, unpriced=ledger["unpriced"],
                dispatch_enabled=False)


def compare(config, report, inputs):
    fields(config, [], ["months", "roles", "lines", "excluded", "additional_only", "experiment"])
    excluded = config.get("excluded", [])
    if (not isinstance(excluded, list) or len(excluded) != len(set(excluded))
            or set(excluded) - set(CATEGORIES)):
        raise ValueError("Invalid lifecycle exclusions")
    missing = []
    months = config.get("months")
    if months is None:
        missing.append("months")
    else:
        positive(months)
    if config.get("additional_only") is not True:
        missing.append("additional_only")
    costs = {side:dict(once=0, monthly=0) for side in SIDES}
    seen = set(report["metering"]["attempts"])
    categories = set(excluded)
    lines, grading = [], []
    for row in config.get("lines", []):
        amount = _line(row, inputs, config.get("roles", {}))
        key, category, side, basis = (row[k] for k in ("id","category","side","basis"))
        if key in seen:
            raise ValueError("Duplicate charge ID")
        seen.add(key)
        if amount is not None and "usd" in row:
            amount = number(amount)
        formula = ("direct" if "usd" in row else "hours * role rate" if "hours" in row
                   else "minutes / 60 * role rate")
        lines.append(dict(id=key, category=category, side=side, basis=basis, usd=amount,
                          role=row.get("role"), formula=formula))
        period = basis
        if basis in ("per_release", "per_case"):
            count = inputs.read(f"economics.{key}.count", row.get("count"),
                                "releases" if basis == "per_release" else "cases/month", optional=True)
            if count is not None and type(count) is not int:
                raise ValueError("Supply an integer event count")
            amount = amount * count if None not in (amount, count) else None
            period = "once" if basis == "per_release" else "monthly"
            lines[-1].update(count=count, extended_usd=amount)
        elif "count" in row:
            raise ValueError("A count requires a per-release or per-case basis")
        if category == "human_grading":
            if side != "common" or basis != "experiment":
                raise ValueError("Count experiment grading once")
            source = inputs.records.get("economics."+key+".usd", {}).get("source")
            grading.append(("actual" if source == "measured" else
                            "simulated" if "usd" in row else "derived", amount))
            continue
        if (category not in CATEGORIES or category in excluded or side not in (*SIDES, "common")
                or period not in ("once", "monthly")):
            raise ValueError("Invalid lifecycle line or overlap with exclusion")
        categories.add(category)
        if amount is None:
            missing.append(key)
        else:
            for target in SIDES if side == "common" else (side,):
                costs[target][period] += amount
    missing.extend(k for k in CATEGORIES if k not in categories)
    baselines = report.get("baselines", {})
    if not all(baselines.get(s) for s in SIDES):
        missing.append("comparable fixed and routed paths")
    result = dict(lines=lines, missing=missing, excluded=excluded, months=months,
                  experiment=_experiment(report["metering"], config.get("experiment", {}), grading, inputs),
                  net_benefit_usd=None, payback_months=None, monthly_savings_usd=None)
    if missing:
        return result
    for side, c in costs.items():
        c["operating_usd"] = c["monthly"] + Fraction(str(baselines[side]["monthly_usd"]))
        c["allocated_monthly_usd"] = c["operating_usd"] + c["once"]/months
    saving = costs["fixed"]["operating_usd"] - costs["routed"]["operating_usd"]
    investment = costs["routed"]["once"] - costs["fixed"]["once"]
    benefit = saving * months - investment
    result.update(costs=costs, monthly_savings_usd=saving, net_benefit_usd=benefit,
                  payback_months=max(investment, 0)/saving if saving > 0 else None,
                  lower_spend="fixed" if benefit < 0 else "routed" if benefit > 0 else "equal",
                  formula="months * (fixed operating - routed operating) - incremental setup")
    return result
