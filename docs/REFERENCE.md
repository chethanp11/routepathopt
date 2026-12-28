# Command line and Python reference

[Measured application walkthrough](ENTRY.md#measured-portfolio-run) · [Investment decision](https://github.com/chethanp11/routing-decider/blob/main/docs/HANDOFF.md#when-the-cheaper-plan-loses)

**Selection API** · `from routing_optimizer import selection_report, assignments`. Use `selection_report(scope, selection)` for measured plans, or `routing-optimizer rank --config selection.json` with the same two keys. Optional frozen and holdout fields are ignored. Exit 0 means a selection candidate exists, 2 means no eligible candidate or invalid input. Inspect status before drawing conclusions. [Read the shortlist](WORKSPACE.md#read-the-shortlist).

[Current workspace and handoff](WORKSPACE.md) · Use `nominate` to compare measured execution alone. The scenario and profile APIs below remain separate.

[Documentation](../README.md#documentation) · [Quick start](../README.md#quick-start) · [Troubleshooting](#troubleshooting)

## Application interface

Use `OwnerAdapter`, `OWNER_CONTRACT`, `inspect_capabilities`, `discover`, `receipt` and `Recorder` from `routing_optimizer`. See [recording, live permissions and version compatibility](WORKSPACE.md#versioned-application-interface).

## Choose an entry point

| Your input | Interface | Return value |
|---|---|---|
| Workflow, deployments, prices and measurements | `assess` | Evidence, missing inputs, proposed paths and optional matched comparison |
| A simulation with known model costs and outcomes | `optimise` | Recommended assignment, alternatives, stage costs and execution savings |
| A scenario for baseline comparison only | `simulate` | Baselines and diagnostics without a proposed policy |
| Measured recordings | `nominate --config RUN --output PLAN` | Independently validated nomination or diagnostic packet |
| New assessment | `studio` | Local assessment workspace |
| A reproducible research question | `python -m teaching.benchmark` | Source checkout only |

Commands below run from the checkout after [installation](../README.md#quick-start). Use separate destinations for each run.

### Choose the right report

| Question | Inspect | Common mistake |
| --- | --- | --- |
| Which model runs where? | `recommendation.mapping` and the stage order in the optimisation report | Treating a single group’s sequence as a policy for every request |
| Can a stage stay fixed? | `stage_analysis`, its lock penalty and evidence status | Treating an unknown penalty as zero |
| What if demand changes? | `comparison.decision` after `optimise --compare` | Reading a second-volume simulation as a quality comparison |
| Did the final answer hold up? | `comparison.validated_savings_usd` in an assessment with matched evidence | Reporting a simulated saving as a validated one |

The [visual walkthrough](VISUALS.md) connects these fields to the example outputs.

## CLI

### Assess a profile

```sh
routing-optimizer assess --config docs/assessment.json
```

The [sample profile](assessment.json) has two model aliases and four stages. Replace all example evidence before assessing a real workflow. Pass `--expected-run-id ID` to reject changed inputs on a rerun. Use `--output FILE` to save a fresh JSON report instead of printing it.

### Simulate or optimise

```sh
routing-optimizer simulate --config examples/card_portfolio.json
routing-optimizer optimise --config examples/card_portfolio.json --volume 3333 --compare 3334
routing-optimizer optimise --config examples/parallel.json
```

| Option | Meaning |
|---|---|
| `--config FILE` | Required [scenario](CONFIGURATION.md) in sequence or graph format |
| `--volume N`, `--compare N` | Override monthly demand or solve a second volume independently |
| `--max-variable N` | Limit variable stages. The investment cap `--max-upkeep` is retired |
| `--mode exact` | Default. Search the eligible space within [size limits](ALGORITHM.md#limits) |
| `--mode beam --width N --budget N` | Limit search breadth and evaluation work. Defaults are 16 and 1,000. Inspect [incomplete results](CONFIGURATION.md#reading-incomplete-searches). |
| `--refine` | Request local refinement in bounded search |
| `--output FILE` | Save the full report. For these two commands an existing report can be overwritten. |
| `--policy FILE` | Optimise only. Save the primary proposal to a new file. The second volume never supplies this export. |

### Use built-in cases

The following cases now live in the source checkout only.

```sh
cp examples/card_portfolio.json case.json
routing-optimizer optimise --config case.json
python -m teaching.benchmark
python -m teaching.benchmark --scenario counterexample
```

Run these teaching commands only from the source checkout. Benchmark scenarios are `base`, `handoff` and `counterexample`. Set `--max-usd`, `--max-calls`, `--volume` and `--upkeep-usd` to explore the recorded benchmark. These demonstration budgets cannot authorise external spending. Benchmark output requires a fresh path.

For visual editing, install [Studio](CONFIGURATION.md#local-workflow-studio) and run `routing-optimizer studio` without additional arguments.

## Python API

See [measured nominations](WORKSPACE.md) for the current API. Use a file path or dictionary with `assess`. Use `load_config` to parse scenario JSON before passing it to `optimise`.

```python
from routing_optimizer import assess, load_config, optimise

selection = assess("docs/assessment.json")
assert selection["validation"] == "selection_only"
assert selection["recommendation"]["mapping"]["standard"] == ["A", "A", "B", "A"]
assert assess("docs/assessment.json", expected_run_id=selection["run_id"]) == selection

scenario = load_config("examples/card_portfolio.json")
assert optimise(scenario, volume=3333)["decision"] == "optimized_routing"
assert optimise(scenario, volume=3334)["decision"] == "optimized_routing"
```

### Read reports defensively

| Field | Check before using it |
|---|---|
| `decision`, `reason`, `policy` | A null policy means there is no proposal to export. Check the primary and comparison decisions independently. |
| `recommendation.mapping` | Read the model sequence in stage order for each observable request group. |
| `stage_analysis` | Inspect the penalty and evidence when fixing one stage. Penalties interact. |
| `inputs`, `missing`, `projected` | In an assessment, distinguish user assertions, measurements and scenario adjustments. |
| `comparison` | In optimise this holds a second volume. In assess it holds the independent quality comparison when supplied. |
| `comparison.validated_savings_usd` | Only the matched assessment can provide this field. A null value withholds the claim. |
| `economics` | Read-only historical costs and test spend. Calculate investment separately in Routing Decider. |

For advanced workflows, follow the [profiling example](../scripts/check_selection.py), [evidence replay](../scripts/review_evidence.py), [resolver example](../scripts/check_resolution.py) and [sandbox integration](../scripts/check_lifecycle.py). These scripts use synthetic data and named module APIs.

## Troubleshooting

| Symptom | What to do |
|---|---|
| Command missing | Activate the environment used by pip or run `python -m routing_optimizer` with the same arguments. |
| Exit 2 with JSON | Inspect the reason, input gaps and constraints. An assessment can validly withhold a proposal. A benchmark may be incomplete. |
| Exit 2 with stderr | Check schema, paths and flags. Policy export may also fail after a report was written. Use a fresh directory. |
| No saving despite a cheaper path | Inspect quality failures and paired uncertainty, then verify all cost fields. |
| Stale run or evidence pin | Restore the original input for reproduction or collect a new snapshot and repeat the review. |
| Unknown stage penalty | Inspect lock evidence and widen the search. Unknown is different from zero. |

Exit 0 means the command completed under its own contract. Review the report before using the result. Keep every proposal separate from an [approved resolution policy](RESOLUTION.md).

---

[All guides](../README.md#documentation) · [Visual guide](VISUALS.md) · [Troubleshooting](REFERENCE.md#troubleshooting)
