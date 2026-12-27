# Local monitoring exports

Pass a sanitised dictionary with schema and rows to routepathopt.exports.map_export. Only explicit subsets are supported. No SDK, endpoint, payload text, error strings or credentials are used. The /1 suffix identifies this package's projection, not a vendor release. Supply the registry, catalogue, tariffs and as_of from the [native importer](EVALUATION.md#local-trace-projection-v1) and an explicit mapping from each leaf ID to approved native identifiers, stage and model revisions, split, origin, status, attempt and charge_source (bill, estimate or unknown). Supply grades and human effort separately where observed. Mark bill only for authoritative bills. A tariff plus a reported charge yields one charge with any calculable difference flagged separately.

Each trace has one root. Parent containers carry no charge. Times are offset-aware ISO strings converted to UTC relative milliseconds from the root. Only explicit token_stream and last_token plus observed first-token timing can establish generation speed. Unknown counts, times, costs and grades remain null. Unsupported columns fail closed. Do not include raw prompts or output fields.

## Langfuse

Use langfuse-observations-v2/1 with the [ObservationV2](https://js.reference.langfuse.com/%2F/interfaces/_langfuse_core.ObservationV2.html) subset in [this fixture](../tests/test_langfuse.py). Join traceId, parentObservationId and id. SPAN is a container. GENERATION and TOOL are billable leaves. Match providedModelName to deployment. Map startTime, completionStartTime, endTime, level, usageDetails and costDetails.total or totalCost. Supply gross input including disjoint cache_read_input_tokens and cache_creation_input_tokens plus output and other counts. Normalise provider-specific usage semantics before import. A total is never added to component prices.

## LangSmith

Use langsmith-runs/1 with a local projection of [run records](https://docs.langchain.com/langsmith/smith-api/run/read-run). Join trace_id, parent_run_id and id. A chain contains llm and tool leaves. Map start_time, end_time, first_token_time, model_name, prompt_tokens (gross), completion_tokens, prompt_tokens_details.cache_read and cache_creation, and total_cost in USD. Supply other_units in the mapping only if known. Replace error content with a Boolean before export. A single binary feedback_stats.accepted observation (n=1, avg=0 or 1) supplies the final grade. Missing or aggregated feedback stays unknown unless independently mapped. See [equivalence and conflict tests](../tests/test_langsmith.py).
