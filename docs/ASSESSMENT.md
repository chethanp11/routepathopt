# Assess your own workflow

Use `from routepathopt import assess` then `report = assess(profile)`. Pass a JSON path or a dictionary. Keep raw calls, prompts, personal data and credentials outside the profile. Reports contain opaque IDs and commercial figures. Keep them private.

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

Set `schema` to `routepathopt-assessment/1`. Supply `as_of` (ISO date), `evidence_revision` (opaque dataset ID), `split` (selection or held_out) and `workflow`. Each profile covers one split. Use only selection observations to choose paths. Put validation data in a separate held_out profile. It returns evidence without selecting a policy.

To migrate a [scenario](CONFIGURATION.md), keep its entire v1 or v2 object under workflow. Confirm your own volume, weights, eligibility, outcomes, deadlines, cost components and explicit max_paths. Every model key including reserves needs provider, deployment and revision alongside usd per call and ms. Use short keys in stages and paths. Real display IDs such as `tenant/deploy.v2:west` belong in deployment. No built-in catalogue applies. Legacy optimise and replay remain available separately.

A scalar denotes a user assertion effective on as_of. Numeric inputs for volume, weights, models, tools, outcomes, limits and overheads also accept records. For example:

```json
{"value":null,"unit":"USD/call","revision":"r3","fallback":0.01,"enabled":true,"reason":"test-only"}
```

Source is user or measured. Optionally set as_of and inclusive until, unit and model revision. Use 0 for confirmed zero, null for unknown and {"value":null,"source":"excluded"} for not applicable. Required exclusions still block selection. Rates are fractions, volume is requests/month, latencies are ms, rework and router charges are USD/request and other overheads are USD/month. Weights and paths are integers. Policy thresholds and caps cannot be replaced by adjustments. A fallback needs null, an override needs an original value. Both require a reason ID and explicit enabled flag. Disable to restore the original. Inspect projected, inputs and without_fallbacks before trusting sensitivity runs.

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
