# Scenario and report contracts

[Documentation](../README.md#documentation) · [Complete input](../examples/card_portfolio.json) · [Full-path overrides](../examples/handoff.json)

## Choose the right file

| File | Command | Start with |
|---|---|---|
| Ordered sequence, `routing-optimizer/1` | `simulate` or `optimise` | [Card portfolio](../examples/card_portfolio.json) |
| Dependency graph, `routing-optimizer/2` | `simulate` or `optimise` | [Parallel checks](../examples/parallel.json) |
| Evidence profile, `routing-optimizer-assessment/1` | `assess` | [Assessment guide](ASSESSMENT.md) and [JSON example](assessment.json) |

See the [command reference](REFERENCE.md) for flags and file handling. A profile wraps a workflow and adds evidence and provenance. A report records a result and cannot replace either input.

## Sequential workflow

Use JSON with schema `routing-optimizer/1`. Extra keys, duplicate object keys, non-finite values, booleans in numeric fields and unknown model IDs are errors. Use simple identifiers starting with an ASCII letter, up to 64 letters, digits, underscores or hyphens. Numeric inputs are nonnegative and at most 10¹², with reduced denominators at most 10¹². Rates are fractions from 0 to 1.

| Field | Meaning |
|---|---|
| volume | Positive whole monthly requests. Override with --volume |
| models | 1–64 named models, each with usd per call and expected ms per call |
| stages | Ordered list of 1–32 unique id and models allow-lists. List only capable, permitted models |
| cohorts | 1–64 observable request groups. All groups must be served |
| max_paths | Optional positive cap on distinct paths used. Defaults to cohort count |
| costs | Five mandatory USD charges. See [accounting](ALGORITHM.md) |

## Each cohort

- **weight** is a positive integer. We divide by the sum of weights.
- **allowed** narrows the stage allow-lists. Use an empty object to inherit all stage choices.
- **limits** specifies min_acceptance, min_coverage, max_critical_error and max_ms. All boundaries are inclusive.
- **default** supplies end-to-end outcomes for every eligible sequence without a specific override. **overrides** is an optional array of unique complete path and outcome pairs. Path arrays follow stage order. Overrides must match an eligible path in this scenario.
- **outages** lists unavailable model IDs. **reserves** optionally maps a stage to a single explicitly authorised substitute for that cohort outside its primary pool. It must exist in models. With all primaries offline, use this reserve only if available. An outage is known before enumeration. A reserve never competes on price or bypasses an outcome failure. Review overrides whenever the available paths change.

A full outcome specifies **acceptance** (delivered and accepted per incoming request), **coverage** (delivered fraction), **critical_error** (critical failures per request), **rework** (expected additional USD per request including retries or review) and **extra_ms** (expected added delay). Acceptance must be positive to qualify, cannot exceed coverage and is mutually exclusive with critical error. Correct holds can reduce coverage. The tool never treats them as delivered answers. Use synthetic aggregates only.

## Reading the output

Both commands produce `routing-optimizer-report/1` for sequences or `routing-optimizer-report/2` for graphs with synthetic provenance, ordered stages, effective monthly volume, search counts, decision and diagnostics. The initial path and mapping counts precede cohort restrictions and outage substitutions. Individual failed checks can overlap. A cap may rule out every mapping even when every cohort has a passing path.

**simulate** shows the baseline comparison. **optimise** adds a winner, stage analysis, a proposal and the cheapest policy per achievable path count. A baseline is null if unavailable. A null lock penalty requires checking the evidence status. A null crossover means one side is absent. A second volume is solved independently under comparison. The primary case determines exit status. Check comparison.decision separately.

Sequence and graph proposals use `routing-optimizer-policy/1` and `routing-optimizer-policy/2` respectively, with ordered stages and cohort-to-path arrays. Unseen groups require review. Treat this as a design for a pilot. It carries neither runtime authority nor evidence of provider performance.

## Installed examples and compatibility

In an empty directory run `routing-optimizer example card_portfolio input.json`, then
`routing-optimizer optimise --config input.json --compare 2000`. Other names include
`handoff` and `no_coverage`. Existing files are protected. Invalid or infeasible
input exits 2. Consumers should ignore new report fields, preserve the declared
scenario version and reject unknown versions. Breaking changes require a new
schema identifier and an explicit migration. The v1 regression reports under
`tests/fixtures` freeze the original fields and the complete proposal contract.
An existing proposal or an input/output alias aborts preflight before the report is written. Use fresh paths for every run. Multi-file writes are not transactional on storage failure.

## Routing Decider bridge

For a supplied policy, follow [cost reconciliation](LIFECYCLE.md#cost-bridge) and [the two-package script](../scripts/check_bridge.py). Use the legacy conversion below only to reproduce the original article.

### Historical example

See [the worked input](../tests/test_bridge.py). Pass the output of
`routing_decider.compare_strategies()` to `routing_optimizer.bridge.from_routing_decider`.
Set `legacy_example=True` only for this historical example. This maps flat, one-pair B/C comparisons only.

| Source | Routing Optimizer |
|---|---|
| Monthly volume and routine percent | volume and integer cohort weights |
| Input/output prices per million | sum tokens × prices × price factor / 1M per call |
| Upkeep and incremental release effort | extra_path once. Optional setup amortisation adds hours × rate / months |
| Common review, retries, reserve | include once in supplied rework. The bridge allocates the incremental repeat and extra review premium to routine Small drafts |
| Agreement | cannot establish acceptance or coverage. Supply whole-path outcomes, durations and limits separately |

In the matched sample, common rework is $0.02 + $0.0004 + $0.00002.
B costs $8,042 before $500 common overhead. C saves $1,200 on drafting
and adds $90 repeats, $100 routing and $610 upkeep, leaving $7,642.
Add back $500 to both for $8,542 and $8,142. Amortising $4,800 over
24 months reduces the monthly advantage to $200. Both denominators here
are 99,000 accepted answers. With unequal acceptance, re-evaluate common
overhead per accepted answer. The bridge is an explicit approximation of
the B/C differential and cannot infer individual path outcomes.

## Local workflow studio

From a checkout, install `python -m pip install '.[studio]'` and run
`playwright install chromium` once. Run `routing-optimizer studio` and close
the window to quit. Python communicates over a local browser pipe. The
context is offline. There is no listening socket or provider client.
Only open trusted local scenarios. The studio supports exact-size workflows.

Studio starts empty. For your own data import an [assessment](ASSESSMENT.md) or edit the profile JSON and apply it. Compare paths to see inputs, evidence, missing fields, projected amounts and any proposed policy. Clear removes the scenario and results. Use separate profiles for different volumes.

For a legacy simulation, select a synthetic template, set model pools, use the cohort controls for eligibility
and reserves, then compare. Use JSON to add models, edit overrides or set
a path cap. Apply before switching back to form controls. The ordered list
shows stage IDs and prerequisites. Graph order is determined by dependencies.
The chart re-solves each volume, with the best feasible result for each cap.
Lock penalties are USD per accepted answer. A gap means no eligible choice.
Reports, proposals and scenarios have separate downloads. A changed input
invalidates the previous comparison. Imported JSON keeps the original text
until edited. Form edits use JavaScript number precision. Use the Python API
for unusually large or high-precision values. Run `python scripts/check_studio.py`
for keyboard, phone-width and CLI parity checks.

## Graph path accounting and migration

For `routing-optimizer/2`, the default `path_basis` is now `routing`. It uses
`counts.routing_choices` for `counts.paths`, `max_paths`, the frontier,
the tie-break and `extra_path`. Set `"path_basis": "execution"` in older
graph inputs to reproduce the previous full-path calculation using
`counts.execution_shapes`. Compare reports on the same basis. Sequential
v1 inputs are unchanged. Both graph counts appear in the Python and CLI
reports and the Studio summary. The full `mapping` retains skipped steps.

An execution shape is a distinct full tuple including model IDs, fixed
operations and skips. A routing choice keeps only active (stage, model)
pairs at stages where models vary across cohorts. A subset already covered
by a fuller choice adds no path. A fixed assignment always has one choice.
This counts distinct observed choices, without inventing combinations for
unobserved stages. Retries affect usage, not the path count.

In the [branch test](../tests/test_graph.py), 10,000 planner calls at $0.01
and 2,000 breakdowns at $0.02 cost $140. Both workflows require the tool
on complex cases. The $80 shape fee in legacy accounting is common to both
and excluded from incremental routing upkeep. A one-route cap now passes.
Force the $0.04 planner for complex cases and retain the $0.01 routine
planner. Calls and tools now cost $200, plus one $80 routing fee. A
one-route cap blocks this switch. Assignment and handoff fees still use
distinct additional assignments and edge variants, respectively.

## Reading incomplete searches

Read `baseline_evidence.fixed` (also `single` and `routed`),
`stage_analysis.<stage>.evidence` and each `caps[].evidence`.
Baseline values retain the original object or null contract.

| Status | What the comparison supports |
|---|---|
| optimal | Best feasible value in the fully explored scenario |
| sampled | Feasible observation. Other candidates could change the cost or penalty |
| unknown | No match in the sample. Costs and penalties stay null. Cap feasibility is null |
| infeasible | Exhaustive constraints exclude a match, or an entire cohort provably has no passing path |

Reasons identify prefix pruning, a policy budget, or both. These describe
search limits, without guessing which discarded path would have passed.
A full budget alone need not imply truncation. The cap flag is true for a
feasible observation and false only for proven infeasibility.

Run `routing-optimizer optimise --config examples/card_portfolio.json --mode beam --width 1 --budget 1`.
The analysis lock is unknown. Rerun without the beam options. The fixed
analysis costs $0.09 per accepted answer and the lock penalty is $0.016.
Before approving an extra model, check the fixed baseline and relevant lock
and cap evidence. Widen the search or run exact search for missing comparisons.
Never interpret a missing lock as proof that switching is necessary.

### Exhausted graph runs

For v2, an optional cohort field `"failure":{"rework":0.05,"extra_ms":250}` covers only **additional** expected work after exhaustion. Do not include attempts or delays already in the trace. Declare zero for no additional charge or delay. If omitted or null, the corresponding rejection total (usd or latency_ms) is now null. Migrate older consumers to accounting.dispatched_usd and accounting.elapsed_ms for dispatched work alone. Completion allowances remain in default and overrides. They never transfer automatically to exhaustion. A failed run stays ineligible even when its projection is unknown.

---

[All guides](../README.md#documentation) · [Visual guide](VISUALS.md) · [Troubleshooting](REFERENCE.md#troubleshooting)
