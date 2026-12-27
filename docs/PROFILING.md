# Measure stage usage and compare final outputs

[Documentation](../README.md#documentation) · [Assessment inputs](ASSESSMENT.md) · [Runnable example](../scripts/check_selection.py)

## Reproduce the quality gate

```sh
python scripts/check_selection.py
```

| Synthetic run | Final score in the affected group | Forecast monthly difference | Qualified saving |
|---|---|---:|---:|
| Matching quality | 90 on both paths | $66 | $66 |
| Lower score | Incumbent 90, candidate 89 | $66 | Withheld |

Both runs have the same pass rate. Inspect the score comparison for each group before interpreting the difference in cost. The script supplies synthetic attempt records. In a real assessment, obtain observed usage and elapsed times from your test harness.

### Read the two runs

| Field printed by the script | Matching run | Regression run |
| --- | --- | --- |
| `status` | `recommend` | `retain_incumbent` |
| `failures` | Empty | `standard.score` |
| `saving` | `66.0` | `null` |

The script reports a saving only after the paired evaluation. If a group regresses, inspect its cases and revisit the candidate on selection data. Reserve a fresh holdout for the next comparison. [Follow the decision diagram](VISUALS.md#what-would-overturn-the-recommendation).

## Collect usage by stage

| Source | What it supplies |
|---|---|
| Workflow owner | Model revisions, eligible routes, prompt versions, representative cases and test limits |
| Test instrumentation | Attempt ID, status, elapsed time, observed token categories and authoritative bills when available |
| Price and grading evidence | Applicable tariffs for unbilled usage, grading rules and blinded final scores |

Start from an [assessment profile](ASSESSMENT.md). Call `routing_optimizer.profiling.profile_plan(profile, cases, prompts=versions)`. Provide opaque selection case IDs, their cohorts and split, plus prompt versions by stage. Use only preapproved data. The plan enumerates eligible prefixes in canonical workflow order. A cell includes cohort, stage, model revision and preceding choices. Prefix sharing prevents billing a common prefix for every suffix. Deterministic steps use declared per-call charges and elapsed time. The runner owns local state and prompt assembly by case and prefix. Never store content or secrets in an assessment.

For local recordings, pass `collect(profile, plan, recordings=by_job_id)`. Map each job ID to an attempt with revision, date, status and available metering fields. Preserve the job mapping when exporting measurements.

### Optional capped trial

For a synthetic trial also provide caps by model (tariff, input_cap, output_cap, other_cap), max_calls and max_usd when planning. These are safety bounds. No token estimate is needed for the forecast. Inspect plan["trial"] with its priced ceiling. Only after separate consent pass the exact trial plan ID as approval, opt_in=True, a capped adapter and local credential to collect. The adapter receives the case key, cohort, prefix, prompt revision and attempt as well as the capped call. It must enforce limits and must never auto-retry. Use the [offline example](../tests/test_profiling.py).

The output retains attempt records, empirical samples, means, missing counts and revision pins. Missing usage stays unknown. Capture provider telemetry directly. No local tokenizer is assumed. The plan covers explicitly declared graph attempts including retries. Review untested cells after any interruption.

## Search measured paths

Omit model-level usd, ms and sample when profiling. Set profile["measurements"] to the collection result, then run assess(profile) or import its JSON in Studio. Exact search uses mean per-attempt dispatch USD and elapsed ms by cohort, stage, prefix and deployment. Replans sum their separate observations. Parallel branches sum charges and use the longest dependency chain for elapsed time. The execution steps reconcile to the dispatch ledger. Rework covers additional work only. A missing, failed or unpriced terminal observation prevents a complete comparison. Flat-rate simulation remains separate.

Retain the workflow pin, evidence revision, case list and prompt versions. Recollect on changes. Pins detect accidental edits, not evidence authenticity. This is a forecast using observed prefix means. Validate complete shortlisted workflows separately, especially for correlated parallel latencies. See [the reversal and retry tests](../tests/test_measured.py).

## No-routing baseline

Use [freeze_comparison](../src/routing_optimizer/comparison.py) with a selection profile, explicit incumbent assignment by stage, selection IDs, an untouched case manifest and a protocol. Repeating one deployment across stages names a single model. A fixed sequence can also use specialists. No model or cost is substituted. The deterministic graph symbols are @stage and skipped stages are resolved automatically. The best feasible single and fixed designs are independent comparators. Null means unavailable.

Run benchmark_frozen(plan, runner=offline_double) or pass recordings with the plan pin and results indexed by case ID and design. The trusted offline harness owns the opaque cases and independently grades final outputs with the same blind rubric. It must never call a provider. No actual prompts or responses belong in the plan. The pin binds cases, eligibility, selected routes, prompt and evaluator versions, score scale, time window and costs before outcomes are inspected. [Examples](../tests/test_comparison.py) show the required fields and validation. Use disjoint IDs, group related inputs before splitting and keep the held-out set private until selection ends.

## Decide at matched quality

Use `comparison.review(profile, plan, recordings=...)` or supply comparison with spec and recordings under the assessment JSON. The assess command, API and Studio run the same check. [Runnable examples](../tests/test_quality.py) include a regression at 98.4% versus 100%. The unvalidated optimisation result remains a selection forecast. Its proposed policy cannot be consumed as a runtime approval.

Use absolute final-output rubric scores and Boolean acceptance. The default margin is zero for both. Freeze confidence, minimum independent cases, draws, seed and higher/lower direction. An optional tolerance requires approval ID, matching scope, score units and acceptance fraction. It is labelled an authorised trade-off. Users must verify the approval externally. For each true cohort, compute candidate minus incumbent paired improvements with the appropriate direction. Resample pairs with replacement using the pinned seed and take the one-sided lower percentile. A worse point estimate outside the margin retains the incumbent. A bound below the margin, incomplete data or insufficient observations cannot establish the improvement. Also check absolute acceptance, coverage, critical error and empirical p95 limits on the candidate. Bootstrap intervals are pointwise and can collapse on identical observations. Independent representative cases and adequate tail support are essential.

Supply non-overlapping per-case dispatch, retry, correction, review and applicable routing charges in USD. Include tool calls and user-priced effort in these totals. The declared monthly_usd amounts must cover all remaining operating costs and any allocated one-off work over the same scope. Record the monthly amounts even for explicit zero. This comparison uses the declared scope instead of adding the selection forecast a second time. Only `validated_savings_usd` signifies a qualified saving. Review the per-case records returned by benchmark_frozen and all exclusions. A tied spend keeps the incumbent. Never use the evaluation set to pick a different winner.

```mermaid
flowchart TD
  A[Selection cases] --> B[Measure eligible prefixes]
  B --> C{Complete pricing and timing?}
  C -->|No| D[Collect missing evidence]
  C -->|Yes| E[Optimise whole paths]
  E --> F[Freeze candidate and incumbent]
  G[Held-out cases] --> H[Blind paired grading]
  F --> H
  H --> I{Quality and safety supported?}
  I -->|Uncertain| D
  I -->|Worse| J[Retain incumbent]
  I -->|Pass| K{Lower full spend?}
  K -->|Yes| L[Recommend for review]
  K -->|No| J
```

---

[All guides](../README.md#documentation) · [Visual guide](VISUALS.md) · [Troubleshooting](REFERENCE.md#troubleshooting)
