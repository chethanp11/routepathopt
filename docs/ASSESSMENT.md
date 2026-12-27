# Assess your own workflow

[Current workspace and handoff](WORKSPACE.md) · Use `nominate` to compare measured execution alone. The scenario and profile APIs below remain separate.

[Documentation](../README.md#documentation) · [Sample profile](assessment.json) · [Field reference](CONFIGURATION.md) · [Run and verify](#run-and-verify)

## What do I need to supply?

| Input | How to obtain it |
|---|---|
| Eligible deployments, revisions, stages and request groups | Supply your own workflow and constraints. |
| Stage usage and elapsed time | [Collect measurements](PROFILING.md) or supply observed costs and durations. |
| Prices, operating effort and workload | Supply dated rates or measured bills, business volumes and applicable labour costs. |
| Quality and deadlines | Define acceptance rules before selection. Grade outputs independently on held-out cases. |

Start with an empty profile if you have no measurements yet.

```python
from routing_optimizer import assess

report = assess({"schema": "routing-optimizer-assessment/1"})
assert report["decision"] == "incomplete"
assert "models" in report["missing"]
assert report["policy"] is None
```

Use `from routing_optimizer import assess` then `report = assess(profile)`. Pass a JSON path or a dictionary. Keep raw calls, prompts, personal data and credentials outside the profile. Reports contain opaque IDs and commercial figures. Keep them private.

```mermaid
flowchart TD
  A[Workflow and catalogue] --> V[Validate identities and dates]
  B[Observed attempts and user rates] --> V
  V --> P[Pin profile and sources]
  P --> G{Selection inputs complete?}
  G -->|Missing| M[Show usable measurements and gaps]
  G -->|Held out| H[Withhold selection]
  G -->|Yes| S[Compare eligible complete paths]
  S --> R[Stage choices and workflow costs]
  R --> L{Full costs supplied?}
  L -->|Yes| N[Net benefit and payback]
  L -->|No| M
```

## Profile version 1

Set `schema` to `routing-optimizer-assessment/1`. Supply `as_of` (ISO date), `evidence_revision` (opaque dataset ID), `split` (selection or held_out) and `workflow`. Each profile covers one split. Use only selection observations to choose paths. Put validation data in a separate held_out profile. It returns evidence without selecting a policy.

To migrate a [scenario](CONFIGURATION.md), keep its entire v1 or v2 object under workflow. Confirm your own volume, weights, eligibility, outcomes, deadlines, cost components and explicit max_paths. Every model key including reserves needs provider, deployment and revision alongside `usd` per call and `ms` for flat pricing. When using [prefix measurements](PROFILING.md#search-measured-paths), omit these flat values. Use short keys in stages and paths. Real display IDs such as `tenant/deploy.v2:west` belong in deployment. No built-in catalogue applies. Legacy optimise and replay remain available separately.

A scalar denotes a user assertion effective on as_of. Numeric inputs for volume, weights, models, tools, outcomes, limits and overheads also accept records. For example:

```json
{"value":null,"unit":"USD/call","revision":"r3","fallback":0.01,"enabled":true,"reason":"test-only"}
```

| Input state | Meaning |
|---|---|
| `0` | Confirmed zero |
| `null` | Unknown. A missing required field blocks the decision. |
| `{"value":null,"source":"excluded"}` | Explicit exclusion. Required fields still block selection. |
| Enabled fallback | Scenario value. Compare the run without fallbacks before interpreting it. |

Source is user or measured. Optionally set as_of and inclusive until, unit and model revision. Rates are fractions, volume is requests/month, latencies are ms, rework and router charges are USD/request and other overheads are USD/month. Weights and paths are integers. Policy thresholds and caps cannot be replaced by adjustments. A fallback needs null, an override needs an original value. Both require a reason ID and explicit enabled flag. Disable to restore the original. Inspect projected, inputs and without_fallbacks before trusting sensitivity runs.

The inputs map gives scope, unit, date, revision and original and effective values. Missing required fields prevent a workflow decision. Independently supported observations survive. The run_id pins all submitted inputs. Keep the profile and pass expected_run_id on replay to reject edits, including a price revision under the same name. A fingerprint checks consistency, it does not authenticate the evidence. Any policy is a proposal for review.

## Attempt ledger

Add attempts to the profile. Each row extends a request and outcome with billing evidence. Unique id and (case, stage, attempt) identify a dispatch, including retries and failed calls. Use distinct stage IDs for parallel calls. Give each model, reserve, tool, classifier and grader a catalogue key and revision. Use source measured or user and status ok, failed, timeout, unavailable, refusal or unmetered. Example fragment for one observed stage with user prices:

```json
{
  "attempts":[{"id":"a1","case":"c","stage":"plan","attempt":1,"kind":"model",
    "model":"A","revision":"r1","date":"2026-12-01","status":"ok","source":"measured",
    "start_ms":5,"first_ms":25,"last_ms":125,"end_ms":135,"stream":true,
    "usage":{"input":12,"read":2,"write":1,"output":4,"other":0},"tariff":"dec"}],
  "tariffs":{"dec":{"model":"A","revision":"r1","from":"2026-12-01","until":"2026-12-31",
    "rates":{"uncached":{"usd":2,"per":1000},"read":{"usd":0.001,"per":1},
    "write":{"usd":5,"per":1000},"output":{"usd":10,"per":1000000}}}}
}
```

Gross input includes disjoint cache reads and writes. Nine uncached tokens plus the other buckets cost $0.02504 in this example. Supply explicit zeros for unused units, including other (one separately billed unit type). Each per is 1, 1000 or 1000000. Missing counts or positive units without a rate leave that attempt unpriced. Alternatively give a single billed_usd or flat_usd per attempt. Neither implies usage. A tariff calculation is derived. Unknown timeouts keep the total unknown. Known subtotals remain visible.

Use relative milliseconds on one clock per case. The example took 130 ms, including 20 ms to first token. A token-level stream delivered three intervals over 100 ms, or 30 tokens/s. Non-streaming calls, missing endpoints, one token or zero interval give no decode estimate. Case latency spans earliest start to latest end across overlapping calls. A flat ms value alone provides elapsed time only.

To deliberately model one representative successful call across eligible stages, replace both usd and ms in its model entry with "sample":"a1". Use a matching stage, key and revision. No implicit averaging or retry multiplier applies. Keep measured experiment charges separate from the forecast. The existing evaluation/1 example records remain unchanged.

## Lifecycle and experiment costs

Selection minimises workflow cost per accepted answer. An optional economics section compares cash outlay for the best eligible fixed and routed designs at the same volume. It does not rerank the paths. Check accepted counts and constraints before comparing spend.

```json
{
  "months":12,"additional_only":true,"roles":{"engineer":100,"reviewer":40},
  "lines":[
    {"id":"build","category":"development","side":"routed","basis":"once","role":"engineer","hours":2},
    {"id":"connect","category":"integration","side":"routed","basis":"once","usd":0},
    {"id":"review","category":"review","side":"common","basis":"monthly","role":"reviewer","minutes":30},
    {"id":"maintain","category":"support","side":"routed","basis":"monthly","usd":60},
    {"id":"audit","category":"human_grading","side":"common","basis":"experiment","role":"reviewer","minutes":15}
  ],
  "excluded":["correction","labelling","migration","retest","release"],
  "experiment":{"reserved_usd":2,"authorised_usd":10}
}
```

Supply complete category totals on the stated basis. Each line represents all work for that side and period, including failed checks. Use common once for work shared by both alternatives. A side-specific line applies only to that side. Add separate rows for other applicable charges. Choose direct USD or total hours (minutes divided by 60) times the supplied USD/hour role rate. Enter a confirmed zero or explicitly exclude each unused category. Use additional_only true to attest that these amounts exclude all charges already in the workflow, including retries, overheads and rework. Duplicate IDs and conflicting bases are rejected. Different IDs for the same economic work cannot be detected automatically.

Monthly savings equal fixed minus routed operating costs including additional monthly lines. Net benefit equals monthly savings times months less incremental one-time investment. Payback uses positive monthly savings and nonnegative incremental investment. Missing prices, categories, attestation, horizon or comparison block these totals. Negative net benefit favours fixed on spend even if workflow selection preferred routing.

Experiment evidence stays separate. Supply one line per shared human grading charge and one record per actual attempt, including failed grader calls. Actual covers recorded measured bills. User estimates are simulated. Measured usage priced from tariffs and effort times role rates are derived. These are subtotals of submitted records only. A missing charge blocks the recorded total. Reserves and authorisation are reported separately and never grant permission. Offline replay has no invoice. Live adapters must enforce approved ceilings and budgets for every call before dispatch. This assessment has no live dispatch.

## Run and verify

```sh
routing-optimizer assess --config docs/assessment.json
routing-optimizer assess --config my-profile.json --output new-report.json
```

The [four-stage illustration](assessment.json) sets synthetic to true. For a real run, start from a blank Studio profile and use your own data. The optional constraints object accepts max_variable and max_upkeep (USD/month). Omitted optional caps are unbounded, explicit nulls block selection. The search target is cost per accepted answer. There is no assumed savings target. Supply aggregate grades per cohort and complete path through default and overrides. Declare measured only for actual observations, never for untested alternatives. Do not mix held-out observations into selection. Each sample or grade belongs to the declared profile split.

For occurrence-based costs choose per_case with an explicit count of charged cases per month or per_release with the total number of releases over the allocation period. The former contributes to monthly cost and the latter to total investment. Each line amount or effort covers one occurrence. Use the once or monthly basis for an already aggregated amount.

Exit 0 indicates a proposed workflow. Exit 2 with a JSON report means no proposal. Validation errors go to stderr. Output paths must be fresh. Pass --expected-run-id to check a stored fingerprint. In Studio apply JSON, compare paths and export the profile and report separately. An edit invalidates the previous result. Clear returns to an empty profile. The older benchmark command is solely for replaying synthetic cards.

---

[All guides](../README.md#documentation) · [Visual guide](VISUALS.md) · [Troubleshooting](REFERENCE.md#troubleshooting)
