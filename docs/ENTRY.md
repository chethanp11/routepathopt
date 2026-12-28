# One classification per request

The application already classifies a request. Capture that choice once, then compare approved assignments against the same request. A classification can select a different model at each stage, but a stage has exactly one primary deployment for that request. Classes may share an assignment.

## From entry to a tested policy

```mermaid
sequenceDiagram
    participant A as Application
    participant O as Routing Optimizer
    participant D as Routing Decider
    A->>A: Record class and event before model choice
    A->>O: Approved scope and frozen observations
    loop Approved selection plans
        O->>A: Replay case with fixed bindings
        A->>O: Choice receipt, attempts and blind grade
    end
    O->>O: Freeze shortlist before holdout
    A->>O: Paired holdout receipts
    alt Quality and cost verified
        O->>D: Reviewed version 3 nomination
    else Missing evidence or no gain
        O->>A: Diagnostic file and reasons
    end
```

**Start here.** Use the [owner interface](WORKSPACE.md#versioned-application-interface) with the existing `routing-owner/1` transport. Add `scope.entry` to the approved scope before recording. Call `Recorder.observe(**row)` for each selection observation, call `freeze()` once, then record fresh holdout requests for exactly those shortlisted plans. Call `nominate(recorder.snapshot())` or import the recording in Studio. The [executable local application](../tests/entry_app.py) shows the recording flow. Its test rates are never installed.

## Owner evidence

| Field | What the application supplies |
|---|---|
| `entry.source`, `revision`, `mode` | Opaque classifier ID, classifier revision and either `recording` or `callback`. The owner attests to the original ordering. |
| `entry.events` | Exactly one event per unique case ID across the two splits. Each contains a unique `id`, observed `label`, timestamp `at` with timezone, `reason`, `basis` and `usd`. Optional `ms` is diagnostic. Report end-to-end elapsed time once in the row. |
| `entry.default` | Approved class key or null. Use a null reason for a normal observation. Use `missing` with a null label, `unknown` for an unseen label or `uncertain` for an owner-flagged known label. Never invent a threshold. |
| `scope.cases` and `scope.plans` | Map each case to its resolved class and each plan to a full class-by-binding table. Only bindings with `signal=request_group` may vary. Without a permitted default, keep a declared accounting group for fixed-only comparisons. Variable dispatch is withheld on unresolved cases. |
| `entry.current` | Optional complete owner-declared table if the incumbent already varies by class. Must match the incumbent plan exactly. Otherwise the current stage revisions apply. |
| `entry.fallbacks` | Map stage IDs to allowed failure deployments, or supply an empty object. A logged fallback requires a preceding failed or timed-out attempt at that stage. Normal retries retain the primary deployment. |
| `entry.cohorts` | Optional protected cohort IDs mapped to minimum support per split. Supply an independent `cohort` in each event when present. Optional `reference` labels support disagreement counts only. Neither controls selection of a row. |
| `entry.mixes` | Optional named, owner-validated alternative workload shares over exactly the same classes. Use positive weights summing to one. |
| `row.choice` | Echo `event` (observation ID), `label`, `revision` and the timestamp `at` of the first model choice. Require event time strictly before choice time and choice no later than `observed_at`. For an included bill, also supply `included_in` with the attempt ID. |

Use `basis=separate` for a measured or owner-priced shared entry invocation, with USD per request or null if unknown. Use `basis=included` and null USD when the named bill already includes processing. Never add the same event to a second charge. A separate event appears once in actual experiment spend across replays, and once per request in each alternative's standalone unit cost. Unknown prices block qualification. Grading spend stays outside execution.

For a callback, supply the entry events during authorised capability discovery. The execute request carries the frozen event ID, label, revision and reason beside the permitted bindings. An owner application remains responsible for internal calls, timestamp integrity, permissions and default behaviour. Validation checks consistency with the supplied record. It cannot authenticate the owner or detect concealed calls. Use opaque IDs only.

## Read the result

| Role | Meaning |
|---|---|
| Current | What the application actually used |
| Single | One deployment at every model stage. If the approved pools have no common deployment, the comparison is infeasible. If a common deployment exists but was omitted, the comparison is unmeasured and blocks qualification. |
| Fixed | Best tested assignment using the same mapping across classes |
| Optimized | Best tested assignment with different mappings by entry class |

Read `result.entry.roles` for aliases and `lookup` for each class's assignment ID. Identical rows share one entry in `assignments`. Inspect `savings_per_accepted` for single to fixed, fixed to optimized and current to candidate. Each difference stands alone. Null means a comparison is unavailable. Positive means lower execution cost.

Compare final acceptance and quality within each class and protected cohort. Failed attempts, defaults and incorrect predictions stay in the totals. A class needs direct observations even if it also handles defaults. The result includes coverage, retries, fallback counts and charges, critical failures and p95 latency. Workload-weighted execution cost divides weighted spend per request by weighted acceptance. Counts are observed counts. Ties favour fewer distinct assignments and fewer varying bindings. Recheck the simpler option when holdout savings disappear. A bounded search covers tested plans only.

Use **Save assessment** for an independent installation. With both packages installed, **Open in Routing Decider** negotiates the exact schema before sending over a local pipe. Review, then confirm. After a lost acknowledgement reopen the same file in the same workspace. The content ID identifies the original project. Version 1 and 2 files remain readable. Their historical group-based results cannot establish entry classification. For a new class-based decision record genuine entry evidence. Never relabel a frozen file.
