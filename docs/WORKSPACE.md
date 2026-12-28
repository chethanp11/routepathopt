# Routing Optimizer workspace

[Measured application walkthrough](ENTRY.md#measured-portfolio-run) · [Investment decision](https://github.com/chethanp11/routing-decider/blob/main/docs/HANDOFF.md#when-the-cheaper-plan-loses)

[Use one application-supplied entry class](ENTRY.md) for new class-based assessments.

[README](../README.md) · [API](REFERENCE.md) · [Routing Decider](https://github.com/chethanp11/routing-decider)

## Measured workflow

```mermaid
flowchart TD
 A[New assessment or saved draft] --> P{Evidence source}
 P -->|Summary| O[Check coverage and source]
 O --> Z[Preview only in Routing Decider]
 P -->|Recording| B[Validate unchanged workflow]
 P -->|Read permissions| Q{Authorised variants and caps?}
 Q -->|No| R[Inspect available evidence only]
 Q -->|Yes| T[Choose bindings and review exact manifest]
 T --> U{Explicit approval}
 U -->|Yes| V[Recheck permissions and reserve each request]
 V --> W{Receipts complete?}
 W -->|No| X[Stop and reconcile original receipt]
 W -->|Yes| B
 B --> C[Rank permitted assignments]
 C --> D[Freeze candidate and comparators]
 D --> E{Matched final quality passes?}
 E -->|No| F[Inspect gaps and retest on fresh cases]
 F --> B
 E -->|Yes| G{Execution cost lower?}
 G -->|No| H[Retain current or fixed assignment]
 G -->|Yes| I{Compatible local receiver?}
 I -->|Yes| J[Preview and confirm in Routing Decider]
 I -->|No| K[Save nomination for file import]
 K --> J
 J --> L{Saved receipt matches plan?}
 L -->|Yes| M[Assess investment]
 L -->|No| N[Reopen or retry the same packet]
```

Run `routing-optimizer studio` or add `--no-browser --workspace PATH`. The loopback URL is a private session. Do not share it. Close with Ctrl+C. The local SQLite file is unencrypted. Use a private folder, opaque IDs and redacted data. Remove projects from the toolbar. Preserve owner-side holdout reservation history even after local deletion.

**Offline** · Enter a short project ID, select the owner's measured recording and choose **Import recorded runs**. A snapshot never dispatches. A scope alone supports inspection. An owner must supply a compliant adapter for live tests. No fixture is selected for you.

**UAT** · Launch with `--source https://your-approved-adapter`. Set ROUTING_TOKEN through a local secret manager if required. **Test connection** reads capabilities. Review the map and uncheck unneeded alternatives. Reduce the owner limits as appropriate. **Validate configuration** previews a conservative bound. **Start benchmark** requests confirmation. **Stop** prevents further dispatch after the outstanding request. Reconnect to the same workspace and adapter to resume. An uncertain call requires its original receipt. Never repeat it manually without reconciliation.

**Read the result** · Selection uses weighted USD per accepted answer, including failed work, retries and routing. Group weights apply to the measured workload. The denominator is the weighted accepted fraction. The cheaper selection must also pass independent, disjoint holdout grades against the incumbent, best fixed and no-routing comparator in every group. Scores are higher-is-better. Coverage must be complete. Checks, correction limits and nearest-rank P95 must pass. A tie favours simpler assignments. A limited search never proves a global optimum. No labour, release or maintenance prices enter selection. Spent evaluations appear separately.

**Inspect and transfer** · Inspect the ledger, then save the nomination locally. **Open in Routing Decider** requires a compatible companion installed alongside this package. It sends a reviewed document to a local child process. Complete receipt in that browser or use a file on another machine. Diagnostic packets cannot justify a pilot. Changes require a new assessment and disjoint cases. This release reruns the permitted variants conservatively. No automatic reuse of previous grades.

**Drafts and recovery** · Choose **New assessment** to save a blank project. Attach a file or discover metadata later. Resume shows the source, latest saved time, state and next step. Saving is transactional. The last saved project has a second checksummed record in the same database. Studio can recover from damaged project JSON. Keep a separate private backup for disk or database loss. Reinstall missing assets, use a writable workspace and use the newly printed URL after a port conflict.

**Model choices** · Select a deployment by stage and group. A shared binding has one control. Only combinations already approved in the owner manifest can run. Additional checkboxes include comparison plans. The stage pool alone grants no authority. Review the exact assignments after saving. A partial recording is for inspection only.

## Inspect external evidence

**Have a summary only?** In Studio, enter a project ID, choose the redacted JSON file and click **Import recorded runs**. Check the source, date, coverage and counts. **Download read-only summary** saves a file for Routing Decider’s **Preview file**. No plan is nominated. Legacy summaries without both source and date remain local.

Use `visibility` set to `final`, an opaque `source` and `revision`, an ISO 8601 `as_of` with timezone and a `baseline` object. A summary can carry these independently observed measures.

| Fields | Meaning |
|---|---|
| `requests`, `accepted` | Graded or submitted cases and the observed number passing. Omit acceptance when ungraded. |
| `traced_requests`, `timed_requests` | Distinct cases represented in traces or timing records, each bounded by requests. |
| `calls`, `truncated_calls` | Model responses and how many hit an output limit. Finishing a graph does not prove answer quality. |
| `input_tokens`, `output_tokens` | Observed totals for the captured calls. Never scale up for missing cases. |
| `ms`, `score`, `usd` | Observed end-to-end elapsed time, supplied grade and actual execution charge. Omit unknowns. |

Set top-level `historical` to true for past benchmark data. Omit published dollar figures. These files are useful for checking instrumentation and coverage. They cannot verify an alternative model or fund a change.

See [optional integration examples](INTEGRATIONS.md) for trace mappings, tested versions and coverage limits.

## Versioned application interface

The application chooses its own stages, branches, skills, retries and evaluation rubric. It supplies opaque case IDs and observed work. Routing Optimizer can request approved model assignments for an isolated test. Routing Decider only reads the resulting evidence. Neither package needs a provider SDK or application source code.

```mermaid
flowchart TD
 A["Existing application"] --> B{"What can the owner share?"}
 B -->|Totals| C["Read-only summary"]
 B -->|Recorded runs| D["Validate observed paths"]
 B -->|Authorised test| E["Confirm bindings, prices and caps"]
 E --> F["Run one case in the application"]
 F --> G{"Receipt available?"}
 G -->|Yes| D
 G -->|Uncertain| H["Look up the original request ID"]
 H -->|Recovered| D
 H -->|Missing| I["Pause and reconcile"]
 D --> J{"Matched quality and known spend?"}
 J -->|Yes| K["Compare execution costs"]
 J -->|No| L["Keep diagnostics only"]
 K -->|Qualified| M["Review in Routing Decider"]
```

### Connect an existing application

1. When the application can provide recordings, set `scope.contract` to `routing-owner/1` before collection. Record each completed case with `Recorder.observe`. Freeze selection before collecting independent holdout cases. The contract travels inside the scope through Python, the CLI and Studio.
2. For live testing, implement the [OwnerAdapter protocol](../src/routing_optimizer/owner.py) as a callback or expose the three [HTTP operations](#owner-integration). Set both the capability and scope `contract` to `routing-owner/1`. Use `inspect_capabilities(response)` to validate metadata offline. Discovery alone never launches a benchmark.
3. Honour the approved case, deployment bindings, time and spend limits inside the application. Persist `receipt(request, observation)` by request ID before returning it from execution. Return the identical envelope on lookup. The ID, run, application, revision, scope digest, permissions digest, pricing revision, evidence ID, split, case, plan and contract must match the pending request. After an uncertain response, reconcile the original ID. Never rerun the case to manufacture a receipt.
4. Review **Inspect results** for repeated and skipped stages. Download the assessment or confirm transfer. Use the [receiver guide](https://github.com/chethanp11/routing-decider/blob/main/docs/HANDOFF.md) to check matched outcomes and investment costs.

### How to report each path

| What happened | Owner evidence | Accounting |
|---|---|---|
| A model ran | Report the executed binding in `effective` and one attempt per call with the actual deployment revision. | Use the bill or measured tokens and supplied rates. |
| A branch did not run | Declare `conditional: true` on the stage before testing. Add the stage ID and an opaque reason code to the observation’s `skipped` map. | No attempt or fee is invented. A skipped stage cannot also have attempts. |
| Two stages share a binding | Keep the binding in `effective` whenever either ran. Supply evidence for each executed stage. | A call on one stage never proves the other ran. |
| A stage repeated | Reuse the stage ID with a new globally unique attempt ID for every execution, including retries and failures. | Each bill counts once. The owner’s case time controls latency even for overlapping calls. |
| An observation is missing | Do not label unknown telemetry as a skip. Supply corrected evidence or use the summary view. | Missing required stage evidence fails validation. Unknown charges prevent qualification. |

A changed model binding must actually run during selection and holdout. A group-specific change needs observations in that group. An approved configuration alone cannot establish savings. Use the same case IDs across plans within each split. The workflow can take different observed paths. The application remains responsible for reporting every attempt, including failed work.

The [local integration test](../tests/test_owner_contract.py) exercises the owner callback, HTTP receipt recovery and both packet versions. From the repository root after installation, run `python -m unittest discover -s tests -p test_owner_contract.py`. The [test application](../tests/owner_app.py) uses explicit test rates only. Its conditional check runs once per returned segment and skips totals.

### Version compatibility

| Input | Export | Receiver |
|---|---|---|
| Existing unversioned scope and plain receipts | `routing-nomination/1` | Existing compatible readers and 0.5.0 |
| `routing-owner/1` scope with versioned live receipts or recorded observations | `routing-nomination/2` | Routing Decider 0.5.0 or a compatible reader |
| Frozen [pricing revision](ENTRY.md#verify-the-billing-handoff), including new Studio runs | `routing-nomination/4` | Routing Decider 0.6.1 or a compatible reader |
| Owner contract without a pricing revision and with [entry observations](ENTRY.md) | `routing-nomination/3` | Routing Decider 0.6.0 or a compatible reader |
| Final-only summary | Read-only summary | Preview only |

Keep original recordings unchanged. Do not add a contract to a frozen recording or strip one to force a downgrade. Unsupported versions and mismatched identities fail validation. The receiver independently verifies the frozen selection, evidence and totals. The digest detects changed contents and does not authenticate the owner.

## Owner integration

The [executable owner harness](../tests/owner_app.py) documents the Python shapes and a local SQL query with two text classifiers. Its test rates, cases and models are illustrative. The package does not ship them. The application owns orchestration, model calls, data access, side effects and all internal retries. Provide only an isolated UAT endpoint with enforced aggregate per-request cost (including evaluation) and time limits. HTTPS is required except on 127.0.0.1. No redirects.

| Operation | Required behaviour |
|---|---|
| GET /capabilities | Return revision, visibility (stages or final) and scope for stages. Test permission requires can_test, isolated and enforces_caps all true, a pricing_revision identifier, scope limits and multiple approved plans. The revision must match the scope. Opaque applications allow no override. |
| POST /execute | Resolve the opaque case on the owner's side. Verify revision, protocol, bindings, split, scope and evidence. Honour cap_usd and seconds before any call. Deduplicate by id across restarts. Return the saved receipt envelope for versioned calls or the raw observation for legacy calls. |
| GET /receipts/{id} | Return the saved response for the original request, without executing anything. |

The request also includes the run ID, application, plan and approval context. The package limits whole application requests. The harness must enforce internal call limits and reject stale credentials or unknown bindings. A snapshot is refreshed while running. The local events operation accepts a project ID and cursor for up to 100 confirmed events at a time. Only one Studio process should own a running workspace.

### Adapter migration and measurement

Older adapters without explicit test permission or a pricing revision now open read-only. Set `can_read` false to deny inspection. Optional `expires` is a timezone-aware timestamp. Field availability is a list named `fields` drawn from attempts, tokens, bills, timing, grades and stream. For final-only visibility supply an optional `baseline` with observed requests, accepted, usd, ms and score. Omit unknown fields. No stage attribution is made. Metadata must remain stable during an approved run. Changing permissions, pricing or workflow requires a fresh review.

Use `discover(adapter, timeout=15, cancel=event)` with an owner object implementing `call(path, payload=None, timeout=15)`. Cancellation discards responses. The callback must honour timeouts. Metadata reads may occur before every dispatch. The owner must enforce the approved price revision and time, aggregate spend and request caps across restarts, including retries and grading. Keep the reservation ID for receipt lookup. Never retry an uncertain execution. A changed scope needs a new run.

Capture redacted observations inside the existing owner integration. The application supplies both iterables and every cost or usage value.

```python
from routing_optimizer import Recorder, nominate

def capture(scope, selection_receipts, collect_holdout):
    record = Recorder(scope)
    for receipt in selection_receipts:
        record.observe(**receipt)
    required_plans = record.freeze()
    for receipt in collect_holdout(required_plans):
        record.observe(**receipt)
    recording = record.snapshot()
    return recording, nominate(recording)
```

Use the observation fields below. The application must collect independent holdout evidence only after freezing. Save a snapshot before freezing to inspect partial coverage. A direct bill can coexist with unavailable token counts and null attempt ms. Supply measured case latency separately. Missing charge or evaluation data blocks qualification. A recording grants no dispatch permission.

## Evidence contract

The [executable schema and validator](../src/routing_optimizer/nomination.py) define `routing-nomination/1`, `routing-nomination/2`, `routing-nomination/3` and `routing-nomination/4`. Use a separate recording per unchanged workflow. An attributed owner source is a trust boundary. Content checks detect accidental mutation, not who signed the data. Review provenance separately.

| Field | Contract |
|---|---|
| scope | application, revision, evidence revision, source, timezone-aware as_of and USD currency. Use opaque identifiers only. |
| stages | Ordered stage map. A model has a shared binding key, current deployment@revision and optional eligible list. No list means locked. Only an existing request_group signal permits different choices per group. Other stages stay locked. |
| groups, plans | Positive shares totalling one. Unique owner-approved plans map group to binding to deployment. Supply incumbent and no_routing IDs. Reuse the ID when equivalent. Unknown no_routing blocks promotion. |
| cases, protocol | Disjoint selection and holdout maps from opaque IDs to group. Supply rubric, independent scorer revision, blind flag, mandatory checks and rules for each group. Declare min_cases, min_score, min_acceptance, max_ms and max_corrections fraction. |
| limits | Live requests, usd, seconds and per_request_usd. Use explicit zero for confirmed free work. |
| selection, holdout | Each observation includes case, plan, revision, observed_at, effective bindings, score, accepted, corrected, checks, end-to-end ms, evaluation_usd and actual attempts. Include every bill once. |
| attempts | Unique id, stage, deployment (null for tools), kind (model, retry, fallback, cache, routing, tool or other), status, ms and optional start_ms. Provide usd or measured input_tokens and output_tokens with both USD rates per million. Unknown is never free. |
| frozen | Before collecting holdout observations, compute `choice = rank(scope, selection)`, persist `digest(choice)` and use only the IDs in `choice["holdout"]`. Never tune on the test split. |
| packet | schema, evidence, result and id. Recomputed by validate. Measured ledger, cohort denominators and scores, search coverage, status and exclusions travel together. No raw answers, prompts, credentials or hidden costs. |

Run `routing-optimizer nominate --config recording.json --output nomination.json` on that owner recording, or call `nominate(recording)`. Exit 2 also covers a diagnostic result. Use a fresh output path. The receiver independently rechecks the schema. A previous all-in report cannot be converted to an execution saving. Re-export from the original measurements. For the earlier Toolkit download use the pinned CLI in the guide. The illustrated benchmark moved to `python -m teaching.benchmark` in a checkout.

## Verification and limits

Run `python -m unittest discover -s tests` and `python scripts/check_studio.py` after installing the browser test extra and Chromium. The local test application executes SQL and scores held-out totals and segment answers. At 80% summaries, measured assignments with **test tariffs** give $0.023 per accepted answer for the incumbent and $0.011 for optimized drafting. Both pass four holdout cases. The cheaper fixed draft fails the breakdown. Twenty local requests include selection and validation. This is integration evidence only. It is not a customer benchmark or proof of savings. For production acceptance repeat on your own authorised test harness, verifying effective deployment IDs, billing, service limits and evaluation independence.

Each case needs at least one observed attempt. Versioned workflows require every model stage and every conditional stage to be accounted for. An unobserved branch cannot silently qualify. Use bounded batches under the 16 MB input limit. This is a local single-user tool, not a production gateway.

## Compatibility and recovery

Routing Optimizer 0.2.1 writes `routing-nomination/1`. The [validator](../src/routing_optimizer/nomination.py) defines the canonical fields. Routing Decider 0.2.0 independently recomputes the evidence digest, frozen selection, matched checks and totals. The digest detects changes, it does not authenticate the author. Verify the origin separately. Results with incomplete or failed checks are blocked. No gain means the simpler comparator matched or beat the proposal. Neither permits direct receipt.

A 0.2.0 Optimizer file with this schema can be validated unchanged. Decider 0.1.0 cannot read it. Upgrade the receiver or keep the original download. Direct transfer checks the schema over a local pipe. Confirm the same ID in the second window. After cancellation, expiry or a lost reply, check the receiver workspace and retry the unchanged packet. Saving a browser download requires checking the file locally. Never share the session URL.

Each unique attempt belongs to one plan, split and case. Its billed USD or measured token charges enter execution once. Retries and fallback are individual attempts. Evaluation is counted once in experiment spend and excluded from future operating costs. Supply future build, re-evaluation and maintenance separately downstream. Missing evidence cannot become a free charge.

For older `optimise` forecasts, `optimized_routing` replaces the former variable-path decision label. `monthly_usd` in new forecasts covers execution only. In paired historical reports use `execution_monthly_usd` for the technical comparison and retain `monthly_usd` for reconciliation. Keep prior reports unchanged. The old `--max-upkeep` limit and payback output have been retired.

## Read the shortlist

Studio derives the comparison when a measured run opens. Expand **Model assignments and charge breakdown** to check each group against the incumbent, no-routing comparator and best fixed plan. Identical roles share a row. For selection alone, supply the same run's scope and selection to `routing-optimizer rank --config selection.json`. Enumeration via `assignments(scope, limit)` only lists possibilities. Each distinct assignment needs approval and actual receipts.

The engine checks coverage, critical checks, quality, corrections and latency by group. It divides weighted spend across all attempts by weighted acceptance. Failed attempts, classification, retries and fallbacks count where billed. Grading spend is reported separately. Engineering and maintenance belong in Routing Decider. A tie favours fixed assignments, then the incumbent.

| Selection result | What to do |
|---|---|
| Best proven / best explored | All permitted choices measured / only a subset measured. Check independent holdout results before transferring. |
| No gain / no gain explored | Keep the incumbent. A limited search leaves other possibilities open. |
| Insufficient coverage | Supply missing comparators, measurements or charges. |
| Infeasible | Every permitted plan was measured and failed a gate. Review the group reasons. |

**Migration from 0.2** · Import `assignments` from `routing_optimizer`. Release, sandbox, resolver, overhead and lifecycle rehearsal helpers moved to the repository's teaching directory. Remove imports from installed integrations. Use `validate(packet)` to inspect a nomination and your application's own controls for serving, deployment and recovery. No rehearsal is required to rank or transfer evidence.

## Generate and watch a benchmark

The application supplies the workflow, existing entry observation, allowed deployments and enforced caps. It may supply either an exact plan list or a capability named `generate` with `mode` set to `eligible/1` and an integer `limit` from 1 through 500. This opt-in authorises combinations of the eligible pools only within the reviewed limits. Keep a list for interdependent choices. With generation, declare just the incumbent and the permitted single-model comparator when feasible. The owner adapter must independently check the complete `assignment`, current class bindings, rate revision and caps before execution. The per-request cap includes retries, entry work and evaluation.

```mermaid
flowchart TD
 A[Read capabilities] --> B{Explicit permission?}
 B -->|List| C[Use only approved plans]
 B -->|Generate| D[Enumerate shared bindings once]
 D --> E[Bound fixed and class assignments]
 E --> F[Review exact manifest and caps]
 C --> F
 F -->|Confirm| G[Reserve request]
 G --> H{Receipt available?}
 H -->|No| I[Reconcile by request ID]
 I --> H
 H -->|Yes| J[Record grade and charge]
 J --> K{Selection complete?}
 K -->|No| G
 K -->|Yes| L[Freeze before fresh validation]
```

Five independent bindings with three options give 243 fixed assignments. If two stages must share one binding, 81 remain. Entry classes vary only explicitly signalled bindings. Without entry evidence, generated choices are fixed globally. Classes with identical rows share one assignment. An unknown class needs an owner default for a variable plan.

Small spaces are enumerated exactly. Larger spaces interleave fixed and class-specific choices in deterministic binding order, starting with current deployments. The owner limit, request count and spend cap bound the shortlist. The runner reserves up to four distinct validation roles and checks elapsed time before each dispatch. There is no prediction of unmeasured cost or latency. Only measured selection grades and charges determine the order. Incomplete coverage means best explored. A fresh assessment requires fresh holdout cases.

**Pause live view** pauses reading only. **Stop** prevents new work after the outstanding request. Each settled event carries a sequence, run, phase, case, plan, observation time, grade and attempts. The workspace reads at most 100 receipts per page. Resume with the same project, run ID and cursor. Discard duplicate or stale pages and reopen the project after a cursor mismatch. The inspector shows up to 500 rows per table from the latest 200 runs. The saved assessment retains the complete evidence.

**After an interruption**, reconcile the outstanding ID before resuming. Keep missing spend unknown. Review the final ledger and share the dated nomination with Routing Decider. Imported snapshots generate no live progress. Test runs in CI exercise local execution and supplied test tariffs. Owner billing reconciliation remains a separate sign-off.

## Review and retest

Local browser budgets for the 23-execution SQL check are 5 seconds to open, 3 seconds to restore results, 500 ms to select a case and 2 seconds to show a progress update. Execution time depends on the application. The inspector limits each table to 500 rows. Keep the export for the full ledger.

Open **Inspect results** and select a rejected request. Compare its final checks, original label, fallback, cohort and effective deployments. The owner assigns the class once. Locked tools and shared bindings remain in place. Choose **Change models** to leave the original assessment intact.

```mermaid
flowchart TD
  A[Inspect request] --> B{Same owner and dependencies?}
  B -->|Confirmed| C[Keep unchanged selection rows]
  B -->|Unknown or changed| D[Repeat selection]
  C --> E[Review stale rows and caps]
  D --> E
  E --> F{Owner approval}
  F -->|Granted| G[Execute affected requests and freeze]
  F -->|Declined| H[Preserve original]
  G --> I[Fresh holdout]
  I -->|Qualified| J[Review Decider transfer]
  I -->|Failed| A
```

If returning from Decider, open the original project and choose **Review a reassessment request**. Check the file before changing models. Only an exact nomination and scope match is accepted. It conveys no permission. For other applications, start a separate assessment.

The owner can return the original nomination ID as `reuse_selection_from` in capabilities **only** after confirming unchanged inputs, prompts, dependencies, tariffs and grading for the same selection IDs. A matching local run, owner contract and source are required. Changes to a binding invalidate that class and plan's complete request and grade. A changed classifier, default, rubric or price invalidates selection. An unconfirmed revision gets a full retest. Keep holdout IDs and observations fresh across projects, even when the owner confirms reuse. The owner remains responsible for ensuring independent content behind new IDs.

Review the additional request and spend ceilings in **Validate configuration**. The full assessment includes prior charges and a conservative validation allowance. **Run again** requests new work. The receipt log distinguishes retained observations from new calls. Reconcile physical bill lines locally with `routing_optimizer.recording.reconcile_attempts(recording, charges)`, one opaque id and usd per attempt plus each separately billed entry. Missing, duplicate and conflicting receipts cannot pass. Evaluation spend is reported separately.

### Conversational analytics check

![Routing Optimizer 0.8.0 local comparison with the changed summary draft](diagrams/review-080.png)

The installed Studio test uses a local SQL application with trained text classifiers, a shared planner and supplied test tariffs. It asks for a portfolio total or a breakdown. The cheaper drafter drops a segment and fails reconciliation. Changing only the summary draft from bigram@1 to unigram@1 preserves all four held-out answers, with the breakdown reviewer called twice. The 80/20 test mix moves from $0.0244 to $0.0124 per accepted answer. The single-model option is unavailable because of locked stages.

The first run has 23 executions including one defaulted request. Editing the rejected alternative retains 12 selection observations, repeats three and runs eight fresh validation executions. This differs from illustrative website figures. It tests real local execution with test prices. External tariff reconciliation, a signed-off customer run and provider deployment remain unverified. A real Langflow recording without complete charges remains diagnostic only.
