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
