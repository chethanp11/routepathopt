"""Selection on development evidence, followed by matched held-out accounting."""
from fractions import Fraction

from .optimise import optimise
from .simulation import simulate

TARGET = Fraction(95, 100)


def select(config):
    """Optimise variable savings separately from the upkeep-aware proposal."""
    priced = optimise(config)
    variable = optimise(dict(config, costs=dict(config["costs"], extra_path=0)))
    # Derive each stage's feasible options, then ignore cross-stage economics.
    stages, _, _, groups, _ = simulate(config)
    independent = {}
    for group, runs in groups.items():
        if not runs:
            return {}, {}
        chosen = [min(options, key=lambda m: (config["models"][m]["usd"], m))
                  for options in zip(*(r.path for r in runs))]
        if tuple(chosen) not in {r.path for r in runs}:
            # Never repair an incompatible independent choice using held-out results.
            return {}, {}
        independent[group] = chosen
    policies = dict(fixed=priced["baselines"]["fixed"],
                    selective=priced["baselines"]["routed"],
                    single=priced["baselines"]["single"],
                    independent={"mapping": independent},
                    unrestricted=variable.get("recommendation"))
    effort = dict(stages=list(stages), selected_on_development=priced["decision"],
                  reference="approximate" if
                  variable["search"].get("truncated") else "exact",
                  feasible_paths={k: len(v) for k, v in groups.items()},
                  priced_mappings=priced["search"]["evaluated_policies"],
                  variable_mappings=variable["search"]["evaluated_policies"])
    # Prefix minima over exact sizes implement "at most K", including ties.
    previous = None
    for cap in range(1, len(groups) + 1):
        candidate = variable.get("by_path_count", {}).get(str(cap))
        if candidate and (not previous or
                          candidate["usd_per_accepted"] < previous["usd_per_accepted"]):
            previous = candidate
        policies[f"cap_{cap}"] = previous
    return policies, effort


def capture(fixed, capped, unrestricted, *, comparable, reference):
    if not comparable or reference != "exact" or fixed <= unrestricted:
        return None
    return Fraction(fixed - capped) / Fraction(fixed - unrestricted)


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
