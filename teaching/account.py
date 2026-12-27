from fractions import Fraction
from routing_optimizer.portfolio import capture, TARGET

def account(reports, held, weights, volume, upkeep, reference, max_ms):
    """Compute projected economics from each strategy's own held-out outcomes."""
    variable = {}
    eligible = {}
    for key, row in reports.items():
        cases = row["cases"]
        paths = len({tuple(path) for path in row["mapping"].values()})
        cost = accepted = 0
        supported = set(cases) == set(held)
        for cohort, weight in weights.items():
            sample = [cases[k] for k in held if held[k]["cohort"] == cohort and k in cases]
            if not sample:
                supported = False
                continue
            share = Fraction(weight, sum(weights.values()) * len(sample))
            cost += share * sum(e["attempt_micros"] + e["correction_micros"] for e in sample)
            accepted += share * sum(e["grade"] is True for e in sample)
            supported &= all(e["grade"] is True and e["delivered"] and e["ms"] <= max_ms
                             for e in sample)
        eligible[key] = supported
        recurring = (paths - 1) * upkeep
        variable[key] = cost * volume / 1000000
        total = variable[key] + recurring
        graded = all(e["grade"] is not None for e in cases.values())
        row.update(paths=paths, eligible=supported, monthly_variable_usd=float(variable[key]),
                   monthly_upkeep_usd=recurring, monthly_total_usd=float(total),
                   usd_per_accepted=float(total / (volume * accepted)) if accepted and graded else None)

    for key, row in reports.items():
        matched = eligible[key] and eligible["fixed"]
        saved = variable["fixed"] - variable[key] - row["monthly_upkeep_usd"]
        value = capture(variable["fixed"], variable[key], variable["unrestricted"],
                        comparable=matched and eligible["unrestricted"], reference=reference)
        row.update(net_monthly_saving_usd=float(saved) if matched else None,
                   variable_savings_captured=float(value) if value is not None else None,
                   meets_95_percent=value >= TARGET if value is not None else None)

    frontier = []
    previous = None
    for cap in range(1, len(weights) + 1):
        row = reports[f"cap_{cap}"]
        net = row["net_monthly_saving_usd"]
        frontier.append(dict(cap=cap, paths=row["paths"], net_monthly_saving_usd=net,
                             marginal_net_usd=round(net - previous, 10)
                             if previous is not None and net is not None else None,
                             variable_savings_captured=row["variable_savings_captured"],
                             meets_95_percent=row["meets_95_percent"]))
        previous = net
    return frontier
