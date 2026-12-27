# Import local monitoring exports

[Current workspace and handoff](WORKSPACE.md) · Use `nominate` to compare measured execution alone. The scenario and profile APIs below remain separate.

[Documentation](../README.md#documentation) · [Native trace format](EVALUATION.md#local-trace-projection-v1) · [Change review](RETEST.md)

Use exported observations to see where traffic, cost or performance changed. A trace describes the route that ran. It cannot establish the outcome of an untried route.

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

Sparse groups and unknown measurements cannot support a delta. Observed unavailability is an event signal. Missing prices cannot explain a spending change. Review the [drift tests](../tests/test_drift.py) before starting a [reassessment](RETEST.md).

---

[All guides](../README.md#documentation) · [Visual guide](VISUALS.md) · [Troubleshooting](REFERENCE.md#troubleshooting)
