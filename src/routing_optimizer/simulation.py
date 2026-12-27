"""Validate an offline scenario and evaluate complete paths for observable cohorts."""
import json
import re
from dataclasses import dataclass
from fractions import Fraction
from itertools import product
from math import prod
from pathlib import Path

MAX_PATHS = 4096
MAX_POLICIES = 100000
COSTS = ("extra_path", "extra_assignment", "extra_handoff", "variable_stage", "router_per_request")
OUTCOMES = ("acceptance", "coverage", "critical_error", "rework", "extra_ms")


def _unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Duplicate JSON key {key}")
        result[key] = value
    return result


def load_config(path):
    return json.loads(Path(path).read_text(encoding="utf8"), object_pairs_hook=_unique,
                      parse_float=Fraction)


def fields(obj, required, optional=()):
    if not isinstance(obj, dict):
        raise ValueError("Expected JSON object")
    missing = set(required) - obj.keys()
    extra = obj.keys() - set(required) - set(optional)
    if missing or extra:
        raise ValueError(f"Missing {sorted(missing)}, unexpected {sorted(extra)}")


def number(value, *, rate=False):
    if type(value) not in (int, float, Fraction):
        raise ValueError(f"Expected numeric input, got {value!r}")
    value = Fraction(str(value))
    if value < 0 or value > (1 if rate else 10**12) or value.denominator > 10**12:
        raise ValueError(f"Invalid numeric range or precision {value}")
    return value


def positive(value):
    if type(value) is not int or not 1 <= value <= 10**12:
        raise ValueError("Expected a positive integer up to 10^12")
    return value


def name(value):
    if not isinstance(value, str) or not re.fullmatch(r"[a-zA-Z][a-zA-Z0-9_-]{0,63}", value):
        raise ValueError(f"Invalid identifier {value!r}")
    return value


def choices(ids, pool):
    if not isinstance(ids, list) or not ids:
        raise ValueError("Expected a non-empty list of models")
    for key in ids:
        if name(key) not in pool:
            raise ValueError(f"Ineligible model {key}")
    if len(ids) != len(set(ids)):
        raise ValueError("Duplicate model in stage")
    return sorted(ids)


@dataclass(frozen=True)
class Run:
    path: tuple
    inference: Fraction
    rework: Fraction
    latency: Fraction
    acceptance: Fraction
    coverage: Fraction
    critical_error: Fraction
    edges: tuple = ()
    trace: dict | None = None


def _outcome(data):
    fields(data, OUTCOMES)
    a, c, e, cost, delay = (number(data[k], rate=i < 3) for i, k in enumerate(OUTCOMES))
    if a > c or a + e > 1:
        raise ValueError("Acceptance exceeds coverage or overlaps critical errors")
    return a, c, e, cost, delay


def eligible_pools(group, stages, models, plan=None, width=None):
    allowed = group["allowed"]
    fields(allowed, [], stages)
    outages = group.get("outages", [])
    if outages != []:
        choices(outages, models)
    reserves = group.get("reserves", {})
    fields(reserves, [], stages)
    pools, used = [], {}
    for k in stages:
        if plan is not None and k not in plan:
            pools.append(["-"])
            continue
        if stages[k][0].startswith("@"):
            if k in allowed or k in reserves:
                raise ValueError(f"Cannot route a deterministic operation at {k}")
            pools.append(stages[k])
            continue
        primary = choices(allowed.get(k, stages[k]), stages[k])
        pool = [m for m in primary if m not in outages]
        if k in reserves:
            reserve = name(reserves[k])
            if reserve not in models or reserve in primary:
                raise ValueError(f"Invalid reserve at {k}")
            if not pool and reserve not in outages:
                pool = [reserve]
                used[k] = reserve
        pools.append(pool)
    if not width and prod(map(len, pools)) > MAX_PATHS:
        raise ValueError(f"Reachable paths exceed exact search limit {MAX_PATHS}. Try beam mode.")
    return pools, used


def _evaluate(group, stages, models, plan=None, width=None, prices=None):
    fields(group, ["weight", "allowed", "limits", "default"], ["overrides", "outages", "reserves", "failure"])
    allowance = group.get("failure", {})
    fields(allowance, [], ["rework", "extra_ms"])
    if plan is None and "failure" in group:
        raise ValueError("Failure projections require graph workflows")
    failure_cost, failure_delay = (number(allowance[k]) if allowance.get(k) is not None
                                   else None for k in ("rework", "extra_ms"))
    positive(group["weight"])
    limits = group["limits"]
    fields(limits, ["min_acceptance", "min_coverage", "max_critical_error", "max_ms"])
    minimum = number(limits["min_acceptance"], rate=True)
    coverage = number(limits["min_coverage"], rate=True)
    critical = number(limits["max_critical_error"], rate=True)
    deadline = number(limits["max_ms"])
    pools, used = eligible_pools(group, stages, models, plan, width)
    base = _outcome(group["default"])
    overrides = {}
    if not isinstance(group.get("overrides", []), list):
        raise ValueError("Expected overrides list")
    for row in group.get("overrides", []):
        fields(row, ["path", "outcome"])
        path = row["path"]
        if not isinstance(path, list) or len(path) != len(pools) or any(
                m not in pool for m, pool in zip(path, pools)):
            raise ValueError("Override must describe an eligible complete path")
        if tuple(path) in overrides:
            raise ValueError("Duplicate path override")
        overrides[tuple(path)] = _outcome(row["outcome"])

    valid, rejects = [], {}
    blocked = [k for k,pool in zip(stages,pools) if not pool]
    failures_detail = []
    if width:
        candidates = [()]
        for pool in pools:
            candidates = sorted((prefix+(m,) for prefix in candidates for m in pool),
                                key=lambda p: (sum(models[m][0] for m in p),p))[:width]
    else:
        candidates = product(*pools)
    for path in candidates:
        a, c, e, rework, extra = overrides.get(path, base)
        charges = {}
        for i,(key,model) in enumerate(zip(stages,path)):
            if model=="-":
                continue
            attempts = plan[key][1] if plan else 1
            if prices is None or model.startswith("@"):
                charges[key] = [models[model]] * attempts
            else:
                charges[key] = prices[path[:i+1]]
                if len(charges[key])!=attempts:
                    raise ValueError("Attempt count differs from graph")
        if plan is None:
            cost, latency = map(sum,zip(*(v[0] for v in charges.values())))
            edges, trace = tuple(zip(stages, list(stages)[1:])), None
            if prices is not None:
                trace = dict(steps={s:dict(usd=float(v[0][0]),ms=float(v[0][1]),attempts=1)
                                    for s,v in charges.items()})
        else:
            from .graph import timing
            cost, latency, edges, trace = timing(stages, plan, path, models, charges)
        exhausted = bool(trace and "failed_node" in trace)
        if exhausted:
            rework, extra = failure_cost, failure_delay
        elapsed = latency
        latency = elapsed + extra if extra is not None else None
        failures = {"acceptance": a < minimum or not a, "coverage": c < coverage,
                    "critical_error": e > critical, "latency": (latency if latency is not None else elapsed) > deadline}
        if exhausted:
            failures["replan_exhausted"] = True
        if any(failures.values()):
            if len(failures_detail)<20:
                failures_detail.append(dict(path=list(path), checks=[k for k,v in failures.items() if v],
                                            usd=float(cost+rework) if rework is not None else None,
                                            latency_ms=float(latency) if latency is not None else None,
                                            trace=trace, accounting=dict(
                                                applies_on="exhaustion" if exhausted else "completion",
                                                dispatched_usd=float(cost), elapsed_ms=float(elapsed),
                                                rework_usd=float(rework) if rework is not None else None,
                                                extra_ms=float(extra) if extra is not None else None)))
            for reason, failed in failures.items():
                if failed:
                    rejects[reason] = rejects.get(reason, 0) + 1
        else:
            valid.append(Run(path, cost, rework, latency, a, c, e, edges, trace))
    return valid, {"eligible": prod(map(len, pools)), "passing": len(valid),
                   "blocked_stages":blocked, "rejections":failures_detail,
                   "evaluated":min(prod(map(len,pools)),width) if width else prod(map(len,pools)),
                   "failed_checks": rejects, "reserves_used": used}


def simulate(config, *, width=None, prices=None):
    fields(config, ["schema", "volume", "models", "stages", "cohorts", "costs"], ["max_paths", "path_basis"])
    if config["schema"] not in ("routing-optimizer/1", "routing-optimizer/2"):
        raise ValueError("Unknown scenario schema")
    if "path_basis" in config and (config["schema"] != "routing-optimizer/2" or
                                   config["path_basis"] not in ("routing", "execution")):
        raise ValueError("Use routing or execution path_basis on graph scenarios only")
    positive(config["volume"])
    positive(config.get("max_paths", 1))
    fields(config["costs"], ["router_per_request"], COSTS[:-1])
    # Legacy fixed charges may be present in saved configurations. Validate
    # them for compatibility, but never pass them to the technical scorer.
    costs = {k: number(v) for k,v in config["costs"].items() if v is not None}
    if "router_per_request" not in costs:
        raise ValueError("Provide the variable routing charge, including an explicit zero")
    costs = {"router_per_request":costs["router_per_request"]}
    for key in ("models", "cohorts"):
        if not isinstance(config[key], dict) or not 1 <= len(config[key]) <= 64:
            raise ValueError(f"Expected 1–64 entries for {key}")
    models = {}
    for key, row in config["models"].items():
        fields(row, ["usd", "ms"])
        models[name(key)] = (number(row["usd"]), number(row["ms"])) if prices is None else None
    stages = {}
    if not isinstance(config["stages"], list) or not 1 <= len(config["stages"]) <= 32:
        raise ValueError("Provide 1–32 ordered stages")
    plans = {}
    if config["schema"] == "routing-optimizer/2":
        from .graph import compile_graph
        stages, plans = compile_graph(config, models)
    else:
        for stage in config["stages"]:
            fields(stage, ["id", "models"])
            key = name(stage["id"])
            if key in stages:
                raise ValueError(f"Duplicate stage {key}")
            stages[key] = choices(stage["models"], models)
    count = prod(map(len, stages.values()))
    if not plans and not width and count > MAX_PATHS:
        raise ValueError(f"{count} paths exceed exact search limit {MAX_PATHS}")
    cohorts = config["cohorts"]
    runs, audit = {}, {}
    for key in sorted(cohorts):
        runs[name(key)], audit[key] = _evaluate(cohorts[key], stages, models, plans.get(key), width, None if prices is None else prices[key])
    count_policies = prod(map(len, runs.values()))
    if not width and count_policies > MAX_POLICIES:
        raise ValueError(f"{count_policies} policies exceed exact search limit {MAX_POLICIES}")
    weights = [cohorts[k]["weight"] for k in runs]
    shares = [Fraction(w, sum(weights)) for w in weights]
    return tuple(stages), costs, shares, runs, {
        "paths": count, "raw_mappings": count ** len(runs),
        "reachable_mappings": prod(row["eligible"] for row in audit.values()),
        "cohorts": audit, "mappings_to_score": count_policies}
