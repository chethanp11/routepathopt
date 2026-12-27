# From a routing decision to a rollback rehearsal

Use this exercise to decide whether a workflow change merits an independently reviewed trial. All data and roles are synthetic. The package never connects to a provider, authorises a real expense or changes production traffic.

## Run from a clean checkout

Use Python 3.10 or newer. From the repository root on Linux or macOS run the following commands.

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install .
python scripts/check_selection.py
python scripts/check_lifecycle.py
python -m unittest discover -s tests -q
```

On Windows use `.venv\Scripts\activate`. Keep the checkout for the example scripts and inputs. The installed library uses the standard library alone. For a second clean environment with both packages, build the pinned companion wheel and run [the distribution rehearsal](ARCHITECTURE.md#release-rehearsal). CI runs the same walkthrough from the installed wheel on both Python versions.

## What to inspect

1. Start empty with `assess({"schema":"routepathopt-assessment/1"})`. Missing deployments, date, revision, split, stages and cohorts prevent a decision. [Supply a workflow](ASSESSMENT.md). The [example](assessment.json) uses explicit example inputs, including zero rework.
2. [Profile](PROFILING.md) selection cases. [The script](../scripts/check_selection.py) removes preset prices and timings, then collects recorded token counts, billed USD and elapsed time for each stage and upstream path. In an actual study supply your own measurements or rates. A missing value with an enabled illustrative fallback is projected. Compare the result without that fallback. It cannot clear the approval check.
3. Freeze the no-routing workflow and shortlist. Score the same held-out cases on both designs. The example changes **verify** from B to A for standard cases only. A one-point score loss blocks the saving even with unchanged pass rates. Inspect per-cohort support, gains, losses, paired lower bounds and failures.
4. [Reassess](../src/routepathopt/reassessment.py) on a common price and demand snapshot. The synthetic matched totals are $324 and $258 a month for 4,500 requests. Three months at $66 less, minus $50 migration, $10 test fees and two hours at $20, leave **$98**. A $10 minimum clears. Missing hourly cost withholds a proposal. Explicit zero yields $138. These are simulated USD, with no implied provider rates.
5. Run the read-only job twice. Compare its byte-identical outputs and pinned input versions. Change the labour rate and try the earlier report. The release must refuse it. Review [affected tests](RETEST.md) before regenerating evidence.
6. [Review and approve](../src/routepathopt/release.py) a separate resolution policy. Replay disjoint cases, authorise shadow work, inspect the ledger, approve a capped canary, then explicitly approve sandbox activation. Inspect the [dry-run resolver](RESOLUTION.md) assignments. Inject an outage after activation and a separate quality failure during shadow work. Verify the return to v1.
7. Inspect `states`, `blocked`, `ledger` and `incidents` in the JSON output. The example has no credentials, network dispatch or side-effect callback. Roles are simulated by different IDs. Real identity verification, durable locks and a trusted approval registry belong outside this package.

## Decision and authority

```mermaid
flowchart TD
  P["Profile and frozen cases"] --> M["Matched comparison"]
  I["Approved incumbent"] --> M
  C["Prices and effort"] --> M
  M --> D{"Quality and net gain?"}
  D -->|No or uncertain| K["Keep or collect evidence"]
  D -->|Yes| R["Read-only proposal"]
  R --> V["Independent review and approval"]
  V --> E{"Fresh replay clears limits?"}
  E -->|No| K
  E -->|Yes| T["Authorised shadow trial"]
  T --> A["Approved capped canary"]
  A --> S["Explicit sandbox activation"]
  A -->|Fault| B["Restore or hold"]
  S -->|Fault| B
```

Use [the runnable fixture](../scripts/check_lifecycle.py) for exact parameter shapes. All IDs must be opaque. Supply current timestamps in one millisecond time base, and monotonic nanoseconds for incident measurements. Treat pins as integrity checks. Obtain trust independently.

| Interface | Contract |
|---|---|
| `reassess(profile, terms)` | Use `all-in` paired charges for dispatch, repeats, correction, review and routing. Declare recurring fees for each side. Supply additional test fees, hours, hourly cost, migration, horizon and minimum gain once. Keep on a tie or regression. Replace only above the minimum. Set retire_path to an incumbent sequence absent from every proposed cohort to retire it. Unresolved costs, exclusions, projections or inconclusive quality require more evidence. |
| `write_review(active, request, output, ...)` | Supply canonical JSON digests and an input object with version, profile and terms. Use read-only files and a separate trusted local reports directory with hard-link support. Publication fails on an existing name or alias. On interruption, check the destination against the pins and rerun to a fresh name. A staging file is never a report. |
| `Release(...)` | Recompute the review, verify both routes and the prior trusted approval, and freeze terms, evidence versions, expiry, replay and limits. The author proposes. A different reviewer reviews. A third actor approves. Each transition requires the expected state, unique event, actor, role, time, reason, exact pin and evidence digest. Read history for the chain. |
| `Release.replay` | Use unique disjoint case IDs with the original protocol, selection, prices, prompts and rubric. Freeze limits for each cohort, including mean candidate USD/request and maximum lost cases. Inspect critical errors, coverage, p95 latency, paired scores, acceptance and net value. A passing gate leaves the version approved. |
| `sandbox.Trial` | After explicit trial approval, begin reserves model calls and one grading call. Finish settles the unique ID once and retains output hashes only. Shadow serves the incumbent. Canary assignment uses seed and case ID within a percentage and absolute cap. Approve expansion and activation separately after healthy, fully settled evidence. An operator can retire the active version. |
| `Release.rollback` | An operator stops exposure even after expiry. The same incident returns its original receipt. Inspect the current trial snapshot for later completions. New generated requests use the trusted prior policy or priced, compatible reserves within the remaining limits. A failed check holds the request. |

### Failure sequence

```mermaid
sequenceDiagram
  participant M as Monitor
  participant R as Sandbox release
  participant T as Trial ledger
  participant P as Previous resolver
  M->>R: Report quality loss or outage
  R->>T: Stop new exposure and retain reservations
  R->>P: Check approval, revisions and availability
  alt Compatible and available
    P-->>R: Prior assignments
  else Approved reserve fits all limits
    P-->>R: Bounded substitution
  else No safe route
    P-->>R: Hold for review
  end
  R-->>M: Return incident receipt and timings
  T->>T: Settle existing IDs once
  M->>R: Repeat incident
  R-->>M: Return same receipt
```

In-flight canary results are suppressed after a stop. Shadow work never serves its output. Unknown charges retain the reservation. Overruns remain in the ledger. A paused or stopped trial needs a new reviewed run. No replayed or duplicate action can expand it.

## Cost bridge

Use [check_bridge.py](../scripts/check_bridge.py) with both packages installed. Pass an explicit RouteCostCheck policy enriched with provider, deployment and revision per ID to `bridge.reconcile(policy, ledger, scope=scope)`. Bind the complete enriched policy with `resolver.digest`. Include exact planner, draft, check and reserve assignments. Each workload uses its own permitted drafters. Specify the same date, months, request volume, shares, USD/request basis and common exclusions for both sides.

Each unique attempt row declares the workload, stage, model, kind, source and monthly calls. Use a per-call USD amount or per-call input and output tokens with rates per million. Supply repeats and reserve use separately. Do not multiply actual counts by shares again. The ledger source applies to fixed charges. Build is amortised over the horizon. Multiply monthly releases by the per-release fee once. Add monthly upkeep, review, correction and routing once. A known zero is numeric. A common excluded fee is null with a reason in scope. A missing required charge blocks reconciliation.

This cross-check reconciles costs only. The companion's aggregate report cannot establish activity effort, acceptance, matched cases or elapsed time. Collect these separately. Keep additional lifecycle lines out of the paired snapshot until you have explicitly assigned them to the appropriate recurring, case or transition charge. Never add the bridge total on top of those charges. For historical example arithmetic only, pass `legacy_example=True` to [from_cost_check](CONFIGURATION.md#routecostcheck-bridge). The new API has no dependency on the companion at import time.

## Compatibility and troubleshooting

| Boundary | Supported | If blocked |
|---|---|---|
| Python | CI 3.10 and 3.12 on Linux | Run from the checkout after installing the wheel. Use the same interpreter for pip and tests. |
| Assessment | routepathopt-assessment/1, measurements/1, comparison/1 | Recollect after material changes. Supply costs or measurements for both sides. Re-freeze cases before replay. |
| Sandbox | proposal/1 with resolution/1 and approval/1 | Supply a complete ordered sequence per known cohort. Branch skips and feature-rule dispatch need separate adapters. A shortlist alone has no authority. |
| Companion | RouteCostCheck 0.1.0 at [the CI pin](https://github.com/chethanp11/routecostcheck/commit/75a3336d49f22b23285eb038901d35cdccc1b1fd) | Refresh policy pin and scope together. Supply missing identities, charges and eligible roles. |
| Trial limits | Positive duration, call and exposure caps, seed, percent, explicit budget and grading ceiling | Check the full worst-case reservation. No automatic budget increase or retry. |
| Recovery | Prior approved policy and compatible revisions | Supply outage IDs and restore telemetry. Missing clock or target leaves met null. An unpriced reserve goes to review. |

### Local measurement

A clean Linux x86-64 CPython 3.12.16 wheel rehearsal measured 0.026 ms p95 across 2,000 single-stage local lookups. The independent score regression blocked the change. From injected fault to checked assignments, the provider outage took 1.82 ms and the quality failure 0.39 ms. These are individual local timings including Python bookkeeping. They exclude provider, network, detection infrastructure and traffic restoration time. The fixture's 1,000 ms target is illustrative. See [CI logs](https://github.com/chethanp11/routepathopt/actions/workflows/test.yml) under “Rehearse both packages without publishing” for each run's JSON.
