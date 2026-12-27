# From a routing decision to a rollback rehearsal

[Current workspace and handoff](WORKSPACE.md) · Use `nominate` to compare measured execution alone. The scenario and profile APIs below remain separate.

[Documentation](../README.md#documentation) · [Run](#run-from-a-clean-checkout) · [Authority](#decision-and-authority) · [Recovery](#failure-sequence) · [Compatibility](#compatibility-and-troubleshooting)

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

## Read the rehearsal output

| JSON field | Expected observation | Why it matters |
|---|---|---|
| `empty`, `missing_people`, `fallback` | Missing fields, an absent hourly rate and a projected price | Distinguishes missing evidence from a known zero |
| `decision`, `net_usd` | Replace, with $98 net over three months | Includes the cost of changing the policy |
| `blocked` | A separate replay fails on the standard cohort score | Tests the rejection path alongside the successful run |
| `states` | Proposed through active, then rolled back | Verifies independent decisions and reversal |
| `ledger` | Separate incumbent, shadow, canary, grading and recovery amounts | Allows each charge to be reconciled once |
| `incidents` | Measured local timing for outage and quality loss | Compare runs only in equivalent environments |

## What to inspect

1. Start empty with `assess({"schema":"routing-optimizer-assessment/1"})`. Missing deployments, date, revision, split, stages and cohorts prevent a decision. [Supply a workflow](ASSESSMENT.md). The [example](assessment.json) uses explicit example inputs, including zero rework.
2. [Profile](PROFILING.md) selection cases. [The script](../scripts/check_selection.py) removes preset prices and timings, then collects recorded token counts, billed USD and elapsed time for each stage and upstream path. In an actual study supply your own measurements or rates. A missing value with an enabled illustrative fallback is projected. Compare the result without that fallback. It cannot clear the approval check.
3. Freeze the no-routing workflow and shortlist. Score the same held-out cases on both designs. The example changes **verify** from B to A for standard cases only. A one-point score loss blocks the saving even with unchanged pass rates. Inspect per-cohort support, gains, losses, paired lower bounds and failures.
4. [Reassess](../src/routing_optimizer/reassessment.py) on a common price and demand snapshot. The synthetic matched totals are $324 and $258 a month for 4,500 requests. Three months at $66 less, minus $50 migration, $10 test fees and two hours at $20, leave **$98**. A $10 minimum clears. Missing hourly cost withholds a proposal. Explicit zero yields $138. These are simulated USD, with no implied provider rates.
5. Run the read-only job twice. Compare its byte-identical outputs and pinned input versions. Change the labour rate and try the earlier report. The release must refuse it. Review [affected tests](RETEST.md) before regenerating evidence.
6. [Review and approve](../src/routing_optimizer/release.py) a separate resolution policy. Replay disjoint cases, authorise shadow work, inspect the ledger, approve a capped canary, then explicitly approve sandbox activation. Inspect the [dry-run resolver](RESOLUTION.md) assignments. Inject an outage after activation and a separate quality failure during shadow work. Verify the return to v1.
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

| Interface | Authority | Evidence to preserve |
|---|---|---|
| `reassess` | Propose a change | Matched cases, constraints, scope and transition costs |
| `write_review` | Write one new report | Input digests, active version and proposal |
| `Release` | Record a separate reviewer and approver | Actor, role, timestamp, reason, prior state and evidence digest |
| `Release.replay` | Block or clear the next decision | Disjoint cases and cohort results |
| `sandbox.Trial` | Simulate explicitly approved exposure | Reservations, settled charges and output hashes |
| `Release.rollback` | Stop exposure and check recovery | Original incident receipt and latest settlement ledger |

### Reassessment and report files

- **Compare full costs.** For `reassess(profile, terms)`, use `all-in` paired charges for dispatch, repeats, correction, review and routing. Declare recurring fees for each side. Supply additional test fees, hours, hourly cost, migration, horizon and minimum gain once.
- **Read the decision.** Keep on a tie or regression. Replace only above the minimum. To retire a route, set `retire_path` to an incumbent sequence absent from every proposed cohort. Unresolved costs, exclusions, projections or inconclusive quality require more evidence.
- **Preserve the incumbent.** For `write_review(active, request, output, ...)`, supply canonical JSON digests and an input object with version, profile and terms. Use read-only inputs and a separate trusted reports directory with hard-link support. Existing names and aliases fail. After an interruption check the destination against the pins and rerun to a fresh name. A staging file is never a report.

### Independent decisions

1. **Freeze the proposal.** The release recomputes the review and verifies both routes and prior approval. Terms, evidence versions, expiry, replay and limits are fixed. The author proposes, another actor reviews and a third approves. Each transition checks the expected state, unique event and exact pin. Inspect `history` for the decision chain.
2. **Replay the candidate.** Use disjoint IDs with the original protocol, selection, prices, prompts and rubric. Freeze cohort limits including mean candidate USD per request and maximum lost cases. Inspect critical errors, coverage, p95 latency, paired scores, acceptance and net value. A passing gate leaves the version approved.
3. **Control exposure.** After trial approval, `begin` reserves model calls and one grading call. `finish` settles each unique ID once. Shadow serves the incumbent. Canary assignment uses a seed and case ID within percentage and absolute caps. Expansion and activation each need approval after healthy, fully settled evidence. An operator can retire the active version.
4. **Contain failures.** An operator can stop exposure even after expiry. Repeating an incident returns its original receipt. Inspect the current trial snapshot for later completions. Use the trusted prior policy or priced, compatible reserves within the remaining limits. Hold the request if no safe route exists.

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

For a complete example, [run both packages on one workload](https://github.com/chethanp11/routing-decider/blob/main/docs/HANDOFF.md#run-both-packages). The walkthrough shows which stage varies, then holds the candidate when its final score drops.

For a new nomination, follow the [Routing Decider exchange](https://github.com/chethanp11/routing-decider/blob/main/docs/HANDOFF.md). Freeze scope before searching. Reprice the nominated design with observed charges, then compare the same held-out cases against the original alternatives. The narrower ledger check below is useful when a discrepancy needs investigation.

Use [check_bridge.py](../scripts/check_bridge.py) with both packages installed. Pass an explicit Routing Decider policy enriched with provider, deployment and revision per ID to `bridge.reconcile(policy, ledger, scope=scope)`. Bind the complete enriched policy with `resolver.digest`. Include exact planner, draft, check and reserve assignments. Each workload uses its own permitted drafters. Specify the same date, months, request volume, shares, USD/request basis and common exclusions for both sides.

Each unique attempt row declares the workload, stage, model, kind, source and monthly calls. Use a per-call USD amount or per-call input and output tokens with rates per million. Supply repeats and reserve use separately. Do not multiply actual counts by shares again. The ledger source applies to fixed charges. Build is amortised over the horizon. Multiply monthly releases by the per-release fee once. Add monthly upkeep, review, correction and routing once. A known zero is numeric. A common excluded fee is null with a reason in scope. A missing required charge blocks reconciliation.

This cross-check reconciles costs only. The companion's aggregate report cannot establish activity effort, acceptance, matched cases or elapsed time. Collect these separately. Keep additional lifecycle lines out of the paired snapshot until you have explicitly assigned them to the appropriate recurring, case or transition charge. Never add the bridge total on top of those charges. For historical example arithmetic only, pass `legacy_example=True` to [from_routing_decider](CONFIGURATION.md#routing-decider-bridge). The new API has no dependency on the companion at import time.

## Compatibility and troubleshooting

| Boundary | Supported | If blocked |
|---|---|---|
| Python | CI 3.10 and 3.12 on Linux | Run from the checkout after installing the wheel. Use the same interpreter for pip and tests. |
| Assessment | routing-optimizer-assessment/1, measurements/1, comparison/1 | Recollect after material changes. Supply costs or measurements for both sides. Re-freeze cases before replay. |
| Sandbox | proposal/1 with resolution/1 and approval/1 | Supply a complete ordered sequence per known cohort. Branch skips and feature-rule dispatch need separate adapters. A shortlist alone has no authority. |
| Companion | Routing Decider 0.1.0 at [the CI pin](https://github.com/chethanp11/routing-decider/commit/3ea42f956eefcf2cf5bf1a08b12da75658bfbab7) | Refresh policy pin and scope together. Supply missing identities, charges and eligible roles. |
| Trial limits | Positive duration, call and exposure caps, seed, percent, explicit budget and grading ceiling | Check the full worst-case reservation. No automatic budget increase or retry. |
| Recovery | Prior approved policy and compatible revisions | Supply outage IDs and restore telemetry. Missing clock or target leaves met null. An unpriced reserve goes to review. |

### Local measurement

A clean Linux x86-64 CPython 3.12.16 wheel rehearsal measured 0.026 ms p95 across 2,000 single-stage local lookups. The independent score regression blocked the change. From injected fault to checked assignments, the provider outage took 1.82 ms and the quality failure 0.39 ms. These are individual local timings including Python bookkeeping. They exclude provider, network, detection infrastructure and traffic restoration time. The fixture's 1,000 ms target is illustrative. See [CI logs](https://github.com/chethanp11/routing-optimizer/actions/workflows/test.yml) under “Rehearse both packages without publishing” for each run's JSON.

---

[All guides](../README.md#documentation) · [Visual guide](VISUALS.md) · [Troubleshooting](REFERENCE.md#troubleshooting)
