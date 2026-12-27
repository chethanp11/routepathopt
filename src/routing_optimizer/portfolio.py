"""Selection on development evidence, followed by matched held-out accounting."""
from fractions import Fraction

from .optimise import optimise
from .simulation import simulate

TARGET = Fraction(95, 100)


def select(config):
    """Compare technical assignments only."""
    priced = optimise(config)
    variable = priced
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
