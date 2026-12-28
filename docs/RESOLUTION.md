# Resolve a reviewed path locally

> **Historical teaching exercise.** Run only from a source checkout. These modules are excluded from the installed package. The application owner controls release, execution and rollback.

[Documentation](../README.md#documentation) · [Example](../scripts/check_resolution.py) · [Rollback](LIFECYCLE.md#failure-sequence)

## Start with the outcome

Run `python scripts/check_resolution.py` for synthetic timing and fault checks. The resolver returns instructions in memory. The surrounding application owns any dispatch.

| Result | Meaning | Caller action |
|---|---|---|
| `resolved` | The approved policy, revisions and inputs match | Inspect the ordered assignments and version |
| `fallback` | A reserve is permitted for the specified stage | Enforce the returned ceiling, deadline and attempt number |
| `review` | Trust, availability, input or budget checks failed | Hold the request and inspect `reason`. No assignment is returned. |

## Verify the policy

Use [Resolver](../teaching/resolver.py) with a resolution/1 JSON policy and a separate approval/1 record. See the [synthetic example](../tests/test_resolver.py). Resolution requires exact version, input pin and policy digest, approved status, independent approver ID, a half-open validity interval and the expected digest of the approval. Obtain the expected digest, version and input pin from an independently trusted registry. Never compute your trust anchor from an incoming request. Canonical JSON hashes detect changes. They do not authenticate the issuer. The fixture creates both sides only to simulate that boundary.

The caller supplies an ordered list of stages, approved assignments per cohort, a deployment key to revision and eligible stages mapping, and an explicit max_usd or null for no cost check. A mandatory check needs a ceiling for every selected stage. No prices, shares or performance values are inferred. Call resolve with current time and current deployment revisions. Only resolved returns ordered assignments. Every review response has an empty list. No method runs an optimiser, executes inference, activates a policy or authorises spending. Use a separate external approval process. A proposed routing_optimizer-policy document is incompatible.

## Feature rules

When features is present, use the [before/1 example](../tests/test_features.py). The reviewed contract fixes exact cohort matches and pre-dispatch field names, types, allowed values and maximum age in milliseconds. Supply each value and observed_ms using the same epoch clock as now and approval validity. A caller cannot inject a cohort to bypass feature checks. Reject future, stale, unknown, mistyped or extra fields. A missing field goes to review unless the policy explicitly names a missing-input route. A reserve deployment for an outage is a separate rule. A cohort-only policy expects a trusted upstream classifier. Keep the decision status, reason, version and assignments for audit without storing original feature values.

## Bounded recovery

Use [recover](../tests/test_recovery.py) for an unavailable primary before dispatch or an approved failure after dispatch. Supply the same validated request with updated time, unavailable deployments, measured elapsed milliseconds against the stage deadline, remaining policy context, the original request budget and spend or reservations for other work as prior_usd. Supply all dispatched stage attempts in order starting at 1. A pre-dispatch outage has no attempted charge. A timeout counts once, using actual spend or its approved ceiling when unknown. Both unknown means review. A non-repeatable operation can never be retried after dispatch.

Only fallback returns one bounded reserve instruction. The caller must enforce that instruction's ceiling, deadline and idempotency, retain the ledger across retries and invoke review if no eligible recovery remains. Resolution and recovery never send a request.

## Measure local overhead

Run `python scripts/check_resolution.py` after installation. The [fixture](../scripts/check_resolution.py) measures one cold construction, repeated warm resolution and a constant-path function over the same requests. Times are wall-clock milliseconds. Throughput counts completed lookups per elapsed second. A separate tracemalloc pass measures peak Python allocation during construction and lookup. Memory is unknown if tracing already belongs to another caller. One fault sweep records four review outcomes, one reserve instruction and expected versus invalid routes. These timings exclude inference, remote services and logging. Pass your agreed p95 `target_ms` to `overhead.benchmark_lookup`. Missing timing or an unspecified target leaves regression null. Compare only equivalent environments and workloads.

```mermaid
flowchart TD
  A[Trusted approval and policy] --> B{Pins and validity match?}
  B -->|No| R[Review without dispatch]
  B -->|Yes| C{Approved inputs available?}
  C -->|Invalid| R
  C -->|Valid or approved default| D[Return ordered assignments]
  D --> E{Caller reports failure?}
  E -->|Before dispatch| F[Check outage rule]
  E -->|After dispatch| G[Count charge or reservation]
  G --> H{Repeat safe?}
  H -->|No| R
  H -->|Yes| I{Reserve within limits?}
  F --> I
  I -->|No| R
  I -->|Yes| J[Return one bounded instruction]
```

---

[All guides](../README.md#documentation) · [Visual guide](VISUALS.md) · [Troubleshooting](REFERENCE.md#troubleshooting)
