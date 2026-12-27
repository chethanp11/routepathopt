"""Exact policy search with stage ablation and shared lifecycle costs."""
from dataclasses import dataclass
from fractions import Fraction
from itertools import product

from .simulation import simulate, positive
from .search import beam, swaps, pareto, options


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


def routing_count(paths, columns):
    """Ignore deterministic work and stages with a single active model.

    A partial choice already contained in a longer choice needs no extra route.
    Keep stage indices so the same model at different stages stays distinct.
    """
    switches = [i for i, col in enumerate(columns) if len(col) > 1]
    choices = {frozenset((i, path[i]) for i in switches if path[i] != "-")
               for path in paths}
    return sum(not any(choice < other for other in choices) for choice in choices)


def score(runs, stages, shares, rates, volume, path_basis=None):
    paths = {r.path for r in runs}
    columns = [set(values)-{"-"} for values in zip(*paths)]
    variable = tuple(s for s, col in zip(stages, columns) if len(col) > 1)
    assignments = sum(map(len, columns))
    edges = set()
    for run in runs:
        selected = dict(zip(stages,run.path))
        edges.update((a,b,selected[a],selected[b]) for a,b in run.edges)
    counts = dict(paths=len(paths), assignments=assignments, handoffs=len(edges))
    if path_basis:
        counts.update(execution_shapes=len(paths), routing_choices=routing_count(paths, columns))
        if path_basis == "routing":
            counts["paths"] = counts["routing_choices"]
    fixed = {"extra_path": counts["paths"]-1, "extra_assignment": assignments-sum(bool(c) for c in columns),
             "extra_handoff": len(edges)-len({e[:2] for e in edges}), "variable_stage": len(variable)}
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
            "execution": {k:r.trace for k,r in zip(groups,p.runs) if r.trace},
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


def optimise(config, *, volume=None, mode="exact", width=16, budget=1000,
             refine=False, max_variable=None, max_upkeep=None, _prices=None):
    spend = options(mode,width,budget,refine,max_variable,max_upkeep)
    bounded = mode == "beam"
    stages, rates, shares, groups, audit = simulate(config, width=width if bounded else None, prices=_prices)
    volume = config["volume"] if volume is None else positive(volume)
    limit = config.get("max_paths", len(groups))
    basis = config.get("path_basis", "routing") if config["schema"] == "routing-optimizer/2" else None
    best = {}
    audit["feasible_policies"] = 0
    audit.update(evaluated_policies=0, mode=mode, excluded={}, relaxations=[])
    if bounded:
        audit.update(budget=budget,width=width,approximate=True)
    seen=set()

    def consider(runs):
        if bounded:
            key=tuple(r.path for r in runs)
            if key in seen:
                return
            seen.add(key)
        audit["evaluated_policies"] += 1
        p = score(runs, stages, shares, rates, volume, basis)
        size = p.counts["paths"]
        violations=[]
        if size>limit:
            violations.append("max_paths")
        if max_variable is not None and len(p.variable)>max_variable:
            violations.append("max_variable")
        if spend is not None and p.fixed_cost>spend:
            violations.append("max_upkeep")
        for v in violations:
            audit["excluded"][v]=audit["excluded"].get(v,0)+1
        if len(violations)==1 and violations[0] not in audit["relaxations"]:
            audit["relaxations"].append(violations[0])
        if violations:
            return
        audit["feasible_policies"] += 1
        keys = ["winner", ("point",size,len(p.variable)), ("size", size), "routed" if p.variable else "fixed"]
        if not p.variable and len({m for r in runs for m in r.path if m[0] not in "@-"}) == 1:
            keys.append("single")
        keys.extend(("lock", s) for s in stages if s not in p.variable)
        rank = p.rank
        for key in keys:
            if key not in best or rank < best[key].rank:
                best[key] = p
    initial=beam(groups,width) if bounded else product(*groups.values())
    for runs in initial:
        if bounded and len(seen)>=budget:
            break
        consider(runs)
    if bounded:
        before=best.get("winner")
        audit["initial_evaluations"]=len(seen)
        if refine and before:
            while len(seen)<budget:
                current=best["winner"]
                # A routing cap can admit more execution shapes than model choices.
                for runs in swaps(groups, current, len(groups) if basis == "routing" else limit):
                    if len(seen)>=budget:
                        break
                    consider(runs)
                if best["winner"] is current:
                    break
        audit.update(truncated=any(g["eligible"]>g["evaluated"] for g in audit["cohorts"].values())
                     or audit["mappings_to_score"]>len(seen),
                     budget_exhausted=len(seen)>=budget,
                     initial_monthly_usd=display(before.total) if before else None,
                     swap_evaluations=len(seen)-audit["initial_evaluations"])
    # Filling the last budget slot is not proof that anything was skipped.
    causes = []
    if bounded and audit["truncated"]:
        if (any(g["eligible"] > g["evaluated"] for g in audit["cohorts"].values())
                or audit["mappings_to_score"] > max(len(initial), len(seen))):
            causes.append("prefix_pruning")
        if len(initial) > budget or (refine and len(seen) == budget and
                                    audit["mappings_to_score"] > len(seen)):
            causes.append("budget")
    blocked = [k for k, g in audit["cohorts"].items()
               if not g["passing"] and g["eligible"] == g["evaluated"]]

    def evidence(found):
        if blocked:
            return dict(status="infeasible", reasons=["no_passing_path"])
        if causes:
            return dict(status="sampled" if found else "unknown", reasons=causes)
        return (dict(status="optimal", reasons=[]) if found else
                dict(status="infeasible", reasons=["constraints"]))

    families = ("single", "fixed", "routed")
    result = {"schema": "routing-optimizer-report/1", "evidence": "synthetic",
              "monthly_requests": volume, "stages": list(stages), "search": audit,
              "max_paths": limit, "policy": None}
    if config["schema"] == "routing-optimizer/2":
        result["schema"] = "routing-optimizer-report/2"
        result["path_basis"] = basis
    result["frontier"], result["caps"] = pareto(best,limit,groups,describe)
    result["baselines"] = {k: describe(best.get(k), groups) for k in families}
    result["baseline_evidence"] = {k: evidence(k in best) for k in families}
    for row in result["caps"]:
        row["evidence"] = evidence(row["feasible"])
        if row["evidence"]["status"] == "unknown":
            row.update(feasible=None, monthly_usd=None, usd_per_accepted=None)
    if not best:
        result["stage_analysis"] = {
            stage: dict(evidence=evidence(False), best_locked_usd_per_accepted=None,
                        penalty_if_locked=None) for stage in stages}
        if causes and not blocked:
            return dict(result,decision="inconclusive",reason="Search truncated without a feasible candidate")
        failed = blocked
        return dict(result, decision="infeasible", reason=(
            "No passing path for " + ", ".join(failed) if failed else "Constraints prevent coverage: "+", ".join(audit["excluded"])))
    winner = best["winner"]
    decision = "selective" if winner.variable else "fixed"
    analysis = {}
    for i, stage in enumerate(stages):
        locked = best.get(("lock", stage))
        analysis[stage] = {
            "evidence": evidence(locked is not None),
            "choice": "vary" if stage in winner.variable else "fix",
            "models": {k: r.path[i] for k, r in zip(groups, winner.runs)},
            "best_locked_usd_per_accepted": display(locked.rank[0]) if locked else None,
            "penalty_if_locked": display(locked.rank[0] - winner.rank[0]) if locked else None}
    chosen = describe(winner, groups)
    chosen["binding"]=[key for key,v,cap in [
        ("max_paths",winner.counts["paths"],config.get("max_paths")),
        ("max_variable",len(winner.variable),max_variable),
        ("max_upkeep",winner.fixed_cost,spend)] if cap is not None and v==cap]
    audit["limits"]=dict(max_variable=max_variable,max_upkeep=display(spend) if spend is not None else None)
    if bounded:
        audit["final_monthly_usd"]=chosen["monthly_usd"]
    final = dict(result, decision=decision, recommendation=chosen,
                reason=("Best sampled candidate. Optimality is unknown." if causes else
                        "Lowest cost per accepted answer. Equal costs favour simpler policies."),
                by_path_count={str(i): describe(best[("size", i)], groups)
                               for i in range(1, len(groups)+1) if ("size", i) in best},
                stage_analysis=analysis,
                break_even=crossover(best.get("fixed"), best.get("routed")),
                policy={"schema": "routing-optimizer-policy/"+config["schema"][-1], "status": "proposed",
                        "stages": list(stages), "routes": chosen["mapping"],
                        "unknown_cohort": "review"})
    # An arithmetic winner is still only a shortlist. Preserve costs for diagnosis.
    fixed = result["baselines"]["fixed"]
    if fixed and any(row["acceptance"] < fixed["outcomes"][k]["acceptance"]
                     for k,row in chosen["outcomes"].items()):
        final.update(decision="gather_evidence",policy=None,
                     reason="Forecast acceptance falls below the fixed design")
    return final
