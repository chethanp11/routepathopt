"""Exact policy search with stage ablation and shared lifecycle costs."""
from dataclasses import dataclass
from fractions import Fraction
from itertools import product

from .simulation import simulate, positive


def display(x):
    return round(float(x), 12)


@dataclass(frozen=True)
class Policy:
    runs: tuple
    variable: tuple
    counts: dict
    costs: dict
    accepted: Fraction
    total: Fraction
    fixed_cost: Fraction
    volume: int

    @property
    def rank(self):
        return (self.total / self.accepted, self.counts["paths"], len(self.variable),
                self.counts["assignments"], self.counts["handoffs"],
                tuple(r.path for r in self.runs))

    @property
    def line(self):
        # Multiplying cost per accepted answer by volume gives an affine function.
        return ((self.total - self.fixed_cost) / self.accepted,
                self.fixed_cost * self.volume / self.accepted)


def score(runs, stages, shares, rates, volume):
    paths = {r.path for r in runs}
    columns = [set(values) for values in zip(*paths)]
    variable = tuple(s for s, col in zip(stages, columns) if len(col) > 1)
    assignments = sum(map(len, columns))
    edges = {(i, a, b) for p in paths for i, (a, b) in enumerate(zip(p, p[1:]))}
    counts = dict(paths=len(paths), assignments=assignments, handoffs=len(edges))
    fixed = {"extra_path": len(paths)-1, "extra_assignment": assignments-len(stages),
             "extra_handoff": len(edges)-len(stages)+1, "variable_stage": len(variable)}
    costs = {k: qty * rates[k] for k, qty in fixed.items()}
    fixed_cost = sum(costs.values())
    costs["routing"] = volume * rates["router_per_request"] if variable else 0
    for metric in ("inference", "rework", "acceptance"):
        costs[metric] = volume * sum(w * getattr(r, metric) for w, r in zip(shares, runs))
    accepted = costs.pop("acceptance")
    return Policy(runs, variable, counts, costs, accepted, sum(costs.values()), fixed_cost, volume)


def describe(p, groups):
    if p is None:
        return None
    return {"monthly_usd": display(p.total), "expected_accepted": display(p.accepted),
            "usd_per_accepted": display(p.rank[0]), "counts": p.counts,
            "variable_stages": list(p.variable),
            "costs_usd": {k: display(v) for k, v in p.costs.items()},
            "mapping": {k: list(r.path) for k, r in zip(groups, p.runs)},
            "outcomes": {k: {m: display(getattr(r, m)) for m in (
                "acceptance", "coverage", "critical_error", "latency")}
                for k, r in zip(groups, p.runs)}}


def crossover(fixed, routed):
    if not fixed or not routed:
        return None
    slope, fee = fixed.line
    other, extra = routed.line
    if slope <= other:
        return {"status": "no_volume_advantage"}
    threshold = (extra - fee) / (slope - other)
    return {"status": "pairwise", "equal_at": display(threshold),
            "first_cheaper_integer": int(threshold) + 1}


def optimise(config, *, volume=None):
    stages, rates, shares, groups, audit = simulate(config)
    volume = config["volume"] if volume is None else positive(volume)
    limit = config.get("max_paths", len(groups))
    best = {}
    audit["feasible_policies"] = 0
    for runs in product(*groups.values()):
        p = score(runs, stages, shares, rates, volume)
        size = p.counts["paths"]
        if size > limit:
            continue
        audit["feasible_policies"] += 1
        keys = ["winner", ("size", size), "routed" if p.variable else "fixed"]
        if size == 1 and len(set(runs[0].path)) == 1:
            keys.append("single")
        keys.extend(("lock", s) for s in stages if s not in p.variable)
        rank = p.rank
        for key in keys:
            if key not in best or rank < best[key].rank:
                best[key] = p
    result = {"schema": "routepathopt-report/1", "evidence": "synthetic",
              "monthly_requests": volume, "stages": list(stages), "search": audit,
              "max_paths": limit, "policy": None}
    if not best:
        failed = [k for k, v in groups.items() if not v]
        return dict(result, decision="infeasible", reason=(
            "No passing path for " + ", ".join(failed) if failed else "Path cap prevents coverage"))
    winner = best["winner"]
    decision = "selective" if winner.variable else "fixed"
    analysis = {}
    for i, stage in enumerate(stages):
        locked = best.get(("lock", stage))
        analysis[stage] = {
            "choice": "vary" if stage in winner.variable else "fix",
            "models": {k: r.path[i] for k, r in zip(groups, winner.runs)},
            "best_locked_usd_per_accepted": display(locked.rank[0]) if locked else None,
            "penalty_if_locked": display(locked.rank[0] - winner.rank[0]) if locked else None}
    chosen = describe(winner, groups)
    return dict(result, decision=decision, recommendation=chosen,
                reason="Lowest cost per accepted answer. Equal costs favour simpler policies.",
                baselines={k: describe(best.get(k), groups) for k in ("single", "fixed", "routed")},
                by_path_count={str(i): describe(best[("size", i)], groups)
                               for i in range(1, len(groups)+1) if ("size", i) in best},
                stage_analysis=analysis,
                break_even=crossover(best.get("fixed"), best.get("routed")),
                policy={"schema": "routepathopt-policy/1", "status": "proposed",
                        "stages": list(stages), "routes": chosen["mapping"],
                        "unknown_cohort": "review"})
