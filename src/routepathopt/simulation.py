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


def _outcome(data):
    fields(data, OUTCOMES)
    a, c, e, cost, delay = (number(data[k], rate=i < 3) for i, k in enumerate(OUTCOMES))
    if a > c or a + e > 1:
        raise ValueError("Acceptance exceeds coverage or overlaps critical errors")
    return a, c, e, cost, delay


def _evaluate(group, stages, models):
    fields(group, ["weight", "allowed", "limits", "default"], ["overrides", "outages", "reserves"])
    positive(group["weight"])
    limits = group["limits"]
    fields(limits, ["min_acceptance", "min_coverage", "max_critical_error", "max_ms"])
    minimum = number(limits["min_acceptance"], rate=True)
    coverage = number(limits["min_coverage"], rate=True)
    critical = number(limits["max_critical_error"], rate=True)
    deadline = number(limits["max_ms"])
    allowed = group["allowed"]
    fields(allowed, [], stages)
    outages = group.get("outages", [])
    if outages != []:
        choices(outages, models)
    reserves = group.get("reserves", {})
    fields(reserves, [], stages)
    pools, used = [], {}
    for k in stages:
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
    if prod(map(len, pools)) > MAX_PATHS:
        raise ValueError("Too many paths")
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
    for path in product(*pools):
        a, c, e, rework, extra = overrides.get(path, base)
        latency = sum(models[m][1] for m in path) + extra
        failures = {"acceptance": a < minimum or not a, "coverage": c < coverage,
                    "critical_error": e > critical, "latency": latency > deadline}
        if any(failures.values()):
            for reason, failed in failures.items():
                if failed:
                    rejects[reason] = rejects.get(reason, 0) + 1
        else:
            valid.append(Run(path, sum(models[m][0] for m in path), rework, latency, a, c, e))
    return valid, {"eligible": prod(map(len, pools)), "passing": len(valid),
                   "failed_checks": rejects, "reserves_used": used}


def simulate(config):
    fields(config, ["schema", "volume", "models", "stages", "cohorts", "costs"], ["max_paths"])
    if config["schema"] != "routepathopt/1":
        raise ValueError("Unknown scenario schema")
    positive(config["volume"])
    positive(config.get("max_paths", 1))
    fields(config["costs"], COSTS)
    costs = {k: number(config["costs"][k]) for k in COSTS}
    for key in ("models", "cohorts"):
        if not isinstance(config[key], dict) or not 1 <= len(config[key]) <= 64:
            raise ValueError(f"Expected 1–64 entries for {key}")
    models = {}
    for key, row in config["models"].items():
        fields(row, ["usd", "ms"])
        models[name(key)] = number(row["usd"]), number(row["ms"])
    stages = {}
    if not isinstance(config["stages"], list) or not 1 <= len(config["stages"]) <= 32:
        raise ValueError("Provide 1–32 ordered stages")
    for stage in config["stages"]:
        fields(stage, ["id", "models"])
        key = name(stage["id"])
        if key in stages:
            raise ValueError(f"Duplicate stage {key}")
        stages[key] = choices(stage["models"], models)
    count = prod(map(len, stages.values()))
    if count > MAX_PATHS:
        raise ValueError(f"{count} paths exceed exact search limit {MAX_PATHS}")
    cohorts = config["cohorts"]
    runs, audit = {}, {}
    for key in sorted(cohorts):
        runs[name(key)], audit[key] = _evaluate(cohorts[key], stages, models)
    count_policies = prod(map(len, runs.values()))
    if count_policies > MAX_POLICIES:
        raise ValueError(f"{count_policies} policies exceed exact search limit {MAX_POLICIES}")
    weights = [cohorts[k]["weight"] for k in runs]
    shares = [Fraction(w, sum(weights)) for w in weights]
    return tuple(stages), costs, shares, runs, {
        "paths": count, "raw_mappings": count ** len(runs),
        "cohorts": audit, "mappings_to_score": count_policies}
