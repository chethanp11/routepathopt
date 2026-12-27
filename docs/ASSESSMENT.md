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
