"""Paired evaluation on frozen card recordings. All charges are synthetic."""
import argparse
import json
from fractions import Fraction
from itertools import product
from pathlib import Path

from routing_optimizer.budget import Budget, measure
from .cards import CEILINGS, RATES, STAGES, fixture, observe, pins
from routing_optimizer.portfolio import select
from teaching.account import account
from routing_optimizer.simulation import positive
from routing_optimizer.partitions import split

POOLS = (["Capable"], ["Small", "Medium", "Capable"], ["Small", "Capable"])
PATHS = tuple(product(*POOLS))
WEIGHTS = {"routine": 80, "breakdown": 5, "investigation": 15}
MAX_MS = 1000


def _selection(rows, observed, ids, weights, volume, upkeep):
    """Only training and selection observations are available here."""
    cohorts = {}
    for group, weight in weights.items():
        train = [k for k in ids["train"] if rows[k]["cohort"] == group]
        selection = [k for k in ids["selection"] if rows[k]["cohort"] == group]
        overrides = []
        for index, path in enumerate(PATHS):
            qualified = all(observed[k, index]["grade"] is True and
                            observed[k, index]["ms"] <= MAX_MS for k in train)
            events = [observed[k, index] for k in selection]
            passes = qualified and all(e["grade"] is True and e["delivered"] for e in events)
            outcome = dict(acceptance=int(passes), coverage=int(all(e["delivered"] for e in events)),
                           critical_error=0, rework=0, extra_ms=0)
            if passes:
                # Price repeat attempts once, in addition to nominal stage charges.
                nominal = sum(RATES[m][0] for m in path)
                extra = sum(e["attempt_micros"] - nominal + e["correction_micros"] for e in events)
                outcome["rework"] = Fraction(extra, len(events) * 1000000)
                outcome["extra_ms"] = max(e["ms"] for e in events) - sum(RATES[m][1] for m in path)
            overrides.append(dict(path=list(path), outcome=outcome))
        cohorts[group] = dict(weight=weight, allowed={}, overrides=overrides,
                              default=overrides[0]["outcome"],
                              limits=dict(min_acceptance=1, min_coverage=1,
                                          max_critical_error=0, max_ms=MAX_MS))
    return dict(schema="routing-optimizer/1", volume=volume, cohorts=cohorts,
                stages=[dict(id=k, models=v) for k, v in zip(STAGES, POOLS)],
                models={m: dict(usd=cost / 1e6, ms=ms) for m, (cost, ms) in RATES.items()},
                costs=dict(extra_path=upkeep, extra_assignment=0, extra_handoff=0,
                           variable_stage=0, router_per_request=0))


def summary(events):
    n = len(events)
    return dict(cases=n, passed=sum(e["grade"] is True for e in events),
                failed=sum(e["grade"] is False for e in events),
                ungraded=sum(e["grade"] is None for e in events),
                coverage=sum(e["delivered"] for e in events) / n,
                max_ms=max(e["ms"] for e in events),
                timeouts=sum(e["timeouts"] for e in events),
                attempt_usd=sum(e["attempt_micros"] for e in events) / 1e6,
                retry_usd=sum(e["retry_micros"] for e in events) / 1e6,
                correction_usd=sum(e["correction_micros"] for e in events) / 1e6)


def paired(reference, events):
    result = {key: [] for key in ("both_pass", "both_fail", "gain", "loss", "ungraded")}
    for key, event in events.items():
        before, after = reference[key]["grade"], event["grade"]
        if None in (before, after):
            label = "ungraded"
        elif before == after:
            label = "both_pass" if after else "both_fail"
        else:
            label = "gain" if after else "loss"
        result[label].append(key)
    return result


def _compare(held, policies, observed):
    reports = {}
    baseline = {k: observed[k, PATHS.index(tuple(policies["fixed"]["mapping"][r["cohort"]]))]
                for k, r in held.items()}
    for key, policy in policies.items():
        paths = policy["mapping"]
        events = {k: observed[k, PATHS.index(tuple(paths[r["cohort"]]))]
                  for k, r in held.items()}
        cohorts = {}
        for label in ("routine", "complex"):
            subset = {k: e for k, e in events.items()
                      if (held[k]["cohort"] == "routine") == (label == "routine")}
            cohorts[label] = dict(summary(list(subset.values())), paired=paired(baseline, subset))
        reports[key] = dict(mapping=paths, cohorts=cohorts, cases=events,
                            paired=paired(baseline, events))
    return reports


def _simulation(budget):
    return dict(budget, simulated_micros=budget["spent_micros"], invoice_micros=None,
                mode="synthetic replay")


def benchmark(scenario="base", *, micros=100_000_000, calls=10000, source=None,
              volume=100000, upkeep=80):
    positive(volume)
    if type(upkeep) is not int or not 0 <= upkeep <= 10**12:
        raise ValueError("Expected nonnegative whole USD per extra path")
    weights = (dict(routine=40, breakdown=40, investigation=20)
               if scenario == "counterexample" else WEIGHTS)
    if scenario not in ("base", "handoff", "counterexample"):
        raise ValueError("Unknown workload")
    source = fixture(scenario) if source is None else source
    if tuple(map(tuple, source["paths"])) != PATHS:
        raise ValueError("Recording columns do not match the declared paths")
    partition = split(source["cases"], chronological=True, minimum=2)
    manifest = pins(source, scenario, partition)
    budget = Budget(micros, calls, CEILINGS)
    rows = {row["id"]: row for row in source["cases"]}
    report = dict(schema="paired/1", synthetic=True, mode="example", partition=partition, manifest=manifest.record(),
                  weights=weights, monthly_requests=volume, extra_path_usd=upkeep,
                  stage_rates={m: dict(micros=c, ms=t) for m, (c, t) in RATES.items()}, max_ms=MAX_MS)
    if (partition["insufficient"] or set(partition["counts"]["train"]) != set(WEIGHTS)
            or any(len(row["responses"]) != len(PATHS) for row in rows.values())):
        return dict(report, status="insufficient", experiment=_simulation(budget.report()))

    def collect(plan):
        def job(key, i):
            return lambda ledger: observe(key, PATHS[i], rows[key]["responses"][i], manifest, ledger)
        result = measure(((f"{k}.{i}", job(k, i)) for k, i in plan), budget)
        report.update(status=result["status"], reason=result["reason"],
                      experiment=_simulation(result["experiment"]), untested=result["untested"])
        return {(k, i): result["results"][f"{k}.{i}"] for k, i in plan
                if f"{k}.{i}" in result["results"]}

    ids = partition["ids"]
    development = {k: rows[k] for k in ids["train"] + ids["selection"]}
    observed = collect(list(product(development, range(len(PATHS)))))
    if report["status"] == "partial":
        report["held_out_pending"] = ids["held_out"]
        return report
    config = _selection(development, observed, ids, weights, volume, upkeep)
    policies, effort = select(config)
    if not policies or not all(policies.values()):
        return dict(report, status="insufficient")
    held = {k: rows[k] for k in ids["held_out"]}
    plan = sorted({(k, PATHS.index(tuple(p["mapping"][row["cohort"]])))
                   for k, row in held.items() for p in policies.values()})
    tested = collect(plan)
    if report["status"] == "complete":
        strategies = _compare(held, policies, tested)
        frontier = account(strategies, held, weights, volume, upkeep, effort["reference"], MAX_MS)
        report.update(strategies=strategies, search=effort, path_caps=frontier,
                      comparison_supported=all(strategies[k]["eligible"]
                                               for k in ("fixed", "selective", "unrestricted")),
                      held_out_replays=len(tested))
    return report


def main(args):
    parser = argparse.ArgumentParser(prog="routing-optimizer benchmark", description="Synthetic card example only. Use assess for user profiles.")
    parser.add_argument("--scenario", choices=["base", "handoff", "counterexample"], default="base")
    parser.add_argument("--max-usd", default="100")
    parser.add_argument("--max-calls", type=int, default=10000)
    parser.add_argument("--volume", type=int, default=100000)
    parser.add_argument("--upkeep-usd", type=int, default=80)
    parser.add_argument("--output", type=Path)
    opts = parser.parse_args(args)
    try:
        micros = Fraction(opts.max_usd) * 1000000
        if micros.denominator != 1:
            raise ValueError("Use whole microdollars")
        report = benchmark(opts.scenario, micros=int(micros), calls=opts.max_calls,
                           volume=opts.volume, upkeep=opts.upkeep_usd)
        text = json.dumps(report, indent=2, sort_keys=True, allow_nan=False)
        if opts.output:
            with opts.output.open("x", encoding="utf8") as dest:
                print(text, file=dest)
        else:
            print(text)
        return 0 if report["status"] == "complete" else 2
    except (ValueError, OSError, ZeroDivisionError) as error:
        parser.error(str(error))

if __name__=="__main__":
 import sys
 raise SystemExit(main(sys.argv[1:]))
