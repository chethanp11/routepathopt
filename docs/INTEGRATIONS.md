# Optional integrations and verification

Use the [generic owner contract](WORKSPACE.md#versioned-application-interface) for new applications. These checkout-only adapters and observations are examples of evidence boundaries. They are outside both installed products.

## OpenTelemetry

Load [the offline OTLP JSON mapper](../examples/integrations/otel.py) from a trusted checkout. It reads exported resourceSpans, scopeSpans and spans. It needs no collector, provider library or network access.

1. Select one billable leaf for each physical attempt. Map each traceId/spanId pair in lower-case hex to an owner-approved opaque id, stage, kind and effective deployment@revision. Use null deployment for a tool. Reuse the same attempt ID across duplicate instrumentation. Give a genuine retry its own ID. Send only approved aliases in the mapping.
2. Call `project(payload, mapping)`. Only observed input and output counts, duration, status and mapped fields survive. Identities are hashed. Duplicate spans, repeated business IDs, ancestor overlap and model conflicts fail. Missing ancestors or unset status limit the result to inspection. The owner must exclude sibling wrappers, verify trace completeness and confirm that the selected spans belong to one request.
3. For inspection use `snapshot(view, source=..., revision=..., as_of=...)`. Import that object in either Studio. Coverage reflects selected calls only. No grade, dollar total or recommendation is inferred.
4. For evaluation use `attempts(view)` with [Recorder](WORKSPACE.md#versioned-application-interface). Supply a direct usd amount or both input_per_million and output_per_million on each mapping. Missing charges stay unknown. Supply final grades, the application’s entry observation, effective bindings and evaluation cost separately. Never derive a grade from a successful span.

[Executable checks](../tests/test_otel.py) cover a local recording projected into OTLP JSON. They do not establish compatibility with every collector.

### Princeton HAL

Use the publisher’s [archive instructions](https://hal.cs.princeton.edu/#traces) on a trusted machine. Keep the decoded [SciCode](https://hal.cs.princeton.edu/scicode) JSON outside the repository and Studio. From a repository checkout with Routing Optimizer installed, run the [optional converter](../examples/integrations/hal_scicode.py). It moved out of the installed package in 0.5.0. Replace the old module command with the following command.

```sh
python examples/integrations/hal_scicode.py decoded-scicode.json > summary.json
```

Only single-model SciCode runs with flat, completed chat calls are supported. The reader checks task membership, response and span uniqueness, model identity and both token sums against the archive. Nested spans, missing response counters and unreconciled totals stop conversion. The summary retains a digest of the decoded file and the latest recorded call end. It drops prompts, outputs, user IDs, task IDs and reported prices. Timing coverage counts available records. The adapter never adds overlapping call durations to estimate workflow time.

### What we verified locally

| Application | Actual observation | Interpretation |
|---|---|---|
| [Langflow](https://github.com/langflow-ai/langflow) via LFX 1.14.1 | Same text input, language model and text output graph. Qwen2.5 0.5B and SmolLM2 360M each answered four integer addition requests. | The exact integer check passed 4/4 and 0/4 respectively. A strict format failure can also fail this check. This tiny test gives no general model ranking. |
| [Open Deep Research](https://github.com/langchain-ai/open_deep_research/tree/1b7d2e80db9faa586165c60e09096dbbfd483a64) | Two runs with search and clarification disabled. Three calls per run. Changing only the report model to SmolLM2 hit the output limit. | The graph reached report generation both times. No grade or bill was supplied. Studio flags the reported truncation. |
| [HAL SciCode](https://huggingface.co/datasets/agent-evals/hal_traces) | Zero-shot archives ending in `1745456160_UPLOAD.zip` and `1745429794_UPLOAD.zip`. 288 and 284 distinct calls. | Both token totals reconciled. The second archive covers 64 of 65 graded tasks. Published costs are excluded. |

For a separate matched check, we took the first two Langflow cases per model, froze selection, then ran two **fresh** cases on the retained incumbent. One passed. We used verified local Q4_K_M weights with llama-cpp-python 0.3.38 and captured usage at the loopback inference server. An external adapter translated the structured-output schema and token limit for Open Deep Research. The application graphs remained unchanged. These were local runs with application-side instrumentation, not built-in live connectors.

The matched recording failed quality and lacked prices and evaluation spend. Studio disabled direct transfer. The diagnostic file opened in Routing Decider with no investment comparison. To qualify a plan, repeat with representative matched cases, a confirmed quality rubric, genuine execution charges or supplied tariffs and evaluation costs. A local model has no automatic dollar price.

## Prepare a local projection

1. Remove prompt and output content, credentials and error strings. Allow only the columns in the table below and the linked fixtures. Extra columns fail validation.
2. Supply a dictionary with `schema` and `rows`. The suffix `/1` identifies the Routing Optimizer projection format. There is no SDK or remote connection.
3. Call [map_export](../src/routing_optimizer/exports.py) with `mapping`, `catalogue`, `tariffs`, `approved` and `as_of`. Map each leaf ID to approved native IDs, stage and deployment revisions, split, origin, status, attempt and charge source.
4. Inspect missing evidence and cost differences before combining windows. Keep the original export and private mapping outside the repository.

| Field | Langfuse | LangSmith |
|---|---|---|
| Schema | `langfuse-observations-v2/1` | `langsmith-runs/1` |
| Trace, parent and row | `traceId`, `parentObservationId`, `id` | `trace_id`, `parent_run_id`, `id` |
| Container and chargeable leaves | `SPAN` with `GENERATION` or `TOOL` | `chain` with `llm` or `tool` |
| Deployment | `providedModelName` | `model_name` |
| Start, first token and end | `startTime`, `completionStartTime`, `endTime` | `start_time`, `first_token_time`, `end_time` |
| Charge in USD | `costDetails.total` or `totalCost` | `total_cost` |
| Failure | `level` | Boolean `error` |

Use one root per trace. Parent containers carry no charge. Supply offset-aware ISO timestamps. The importer converts them to UTC milliseconds relative to the root. Generation speed needs explicit stream information, first-token timing and last-token evidence.

Use `bill` for authoritative charges, `estimate` for a projection and `unknown` when unsupported. Never add a reported total to the calculated tariff. Inspect the difference separately. Preserve missing usage, time, costs and grades as null. Supply observed grades and human effort separately when required.

## Langfuse

Follow the [tested projection](../tests/test_langfuse.py) of [ObservationV2](https://js.reference.langfuse.com/%2F/interfaces/_langfuse_core.ObservationV2.html). Normalise `usageDetails.input` to gross input including disjoint `cache_read_input_tokens` and `cache_creation_input_tokens`. Supply `output` and `other` only where known.

## LangSmith

Use the [tested local subset](../tests/test_langsmith.py) of [run records](https://docs.langchain.com/langsmith/smith-api/run/read-run). Supply gross `prompt_tokens`, `completion_tokens` and `prompt_tokens_details` with `cache_read` and `cache_creation`. Supply `other_units` in the mapping only where known.

A single binary `feedback_stats.accepted` observation with `n=1` and `avg` of 0 or 1 can supply the final grade. Missing or aggregated feedback stays unknown unless independently mapped.

## Compare traffic windows

Pass two complete imports to [drift](../src/routing_optimizer/drift.py). Supply the workflow, split, two ordered inclusive UTC date windows, minimum cases per cohort and absolute thresholds for every metric. Select one observed deployment per case. Count only whole cases within a window.

| Question | Evidence to inspect |
|---|---|
| Did the workload change? | Requests per calendar day and cohort share |
| Did a group perform differently? | Within-cohort acceptance, dispatch and review cost per case, p95 latency, gross tokens per case and mean measured decode speed |
| Did the operating assumptions change? | Tariff fingerprints, stage versions and deployment revisions |

Sparse groups and unknown measurements cannot support a delta. Observed unavailability is an event signal. Missing prices cannot explain a spending change. Review the [drift tests](../tests/test_drift.py) before starting a [reassessment](WORKSPACE.md#review-and-retest).

---

[All guides](../README.md#documentation) · [Visual guide](VISUALS.md) · [Troubleshooting](REFERENCE.md#troubleshooting)

## Local trace projection v1

Use [import_traces](../src/routing_optimizer/history.py) with local text (a JSON array or a CSV with headers and lowercase JSON booleans), a trusted independent approved ID registry, a versioned model catalogue, dated tariffs and as_of. See [equivalence and privacy tests](../tests/test_history.py). Never derive the approval registry from real input rows. Remove prompts, personal data and credentials before export. Unexpected fields or unapproved IDs reject the batch without printing their values.

- Approved opaque IDs are workflow, case, cohort, path, policy, stage, stage_revision and context (a frozen pre-decision attribute key). Optional snapshot identifies a sanitised recorded response. Case IDs must stay stable across alternatives.
- Require split (train, selection or held_out), origin (observed, replayed or simulated), model key, revision, kind, status, attempt starting at 1, date, currency USD, clock relative_ms and unit count. Use a common relative clock per execution.
- Optional start_ms, first_ms, last_ms, end_ms, stream, gross input, read, write, output, other and one of billed_usd, flat_usd or tariff follow [metering rules](../src/routing_optimizer/metering.py). Each rate specifies its own divisor. Empty CSV cells and JSON null are unknown. Record workflow grade, critical and delivered flags on the final event. Supply review_minutes per event and hourly_usd when applicable.
- Duplicate workflow/case/path/policy/stage/attempt keys collapse if identical. Conflicts are quarantined. Summary missing_grade counts rows, not failed cases. Invalid measurements or conflicts make the batch incomplete. Correct the export before using it for comparisons.

## Evidence coverage

[coverage](../src/routing_optimizer/coverage.py) takes a validated history, one workflow and split, the required cohorts, a path-to-policy-version mapping and the baseline key. It counts cases, not attempts. Metrics count sources separately, including missing observations. For parallel calls charge every attempt once and span earliest start to last end. Record human minutes once and explicit zero elsewhere. Mixed rate estimates remain separate from measured quality.

An untried alternative is unsupported. The replay list prioritises missing matches, simulations and gaps in grading. Only complete one-to-one observed case and context matches with direct bills, confirmed zero additional effort and grades can report a measured per-case spending difference. That difference covers recorded dispatch only. Named cost scopes, statistical checks and upkeep still matter for any decision. See [coverage tests](../tests/test_coverage.py).

## Matched frozen replay

[matched_replay](../src/routing_optimizer/historical_replay.py) accepts an expected history pin, frozen snapshots and a separately reviewed operation list per path and case. Match the same workflow, case, pre-decision cohort and context. Filter to held_out before joining. Use the union of cases on the two selected policy versions as denominator. Report excluded cases by reason. A missing response, unexpected operation or simulated alternative cannot establish a result.

Each expected list is ordered by stage ID then attempt and contains stage, stage revision, attempt number, kind, model and revision. Each snapshot supplies the pinned event fingerprint, status and an opaque response ID on success. Use unique IDs per response. The [offline test](../tests/test_historical_replay.py) constructs synthetic snapshots and fails on file or socket access. Supply independently frozen evidence for real comparisons. This runner verifies recorded responses and grades. It cannot generate a counterfactual or recompute output quality.

Historical observations remain in pairs for paired_review. Repricing uses separate dated assessment-format tariffs keyed by model and an explicit hourly_usd or null. Compare pricing_pin between runs. Unknown quantities or prices leave the hypothetical amount blank. There are no provider calls. Local compute expense remains unknown and replay_wall_ms never replaces original latency.
