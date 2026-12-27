# How Routing Optimizer selects paths

[Current workspace and handoff](WORKSPACE.md) · Use `nominate` to compare measured execution alone. The scenario and profile APIs below remain separate.

[Documentation](../README.md#documentation) · [Worked example](WALKTHROUGH.md) · [Architecture](ARCHITECTURE.md) · [Input reference](CONFIGURATION.md) · [Implementation](../src/routing_optimizer/optimise.py)

## Choose a search method

| Method | When to use it | What the result supports |
|---|---|---|
| Exact | The eligible space fits the [limits](#limits) | The cheapest feasible mapping under the supplied assumptions |
| Beam | You need to explore a larger space with a budget | A candidate among the mappings searched. Inspect [evidence status](CONFIGURATION.md#reading-incomplete-searches) before comparing it with a baseline. |
| Stage lock | You want to remove a model choice | The cost of fixing one stage while allowing all others to change |

A **path** is an ordered sequence of assignments. A **policy** maps every observable request group to a path. A **baseline** is a competing policy evaluated under the same constraints.

[See the measured cost of fixing analysis](VISUALS.md#where-does-model-choice-help) in the worked example.

## Search

The exact sequential solver follows these steps.

1. Read ordered stages and prequalified models. Apply per-cohort restrictions and known outages. A declared reserve enters only after all allowed primaries for that stage are unavailable.
2. Enumerate the Cartesian product within each cohort. Use a whole-path outcome override if one exists, otherwise use the cohort default. Add stage durations and expected extra delay. Remove paths missing any service limit or producing zero accepted answers.
3. Enumerate one passing path for each cohort. Enforce the cap using the [selected path basis](CONFIGURATION.md#graph-path-accounting-and-migration). A single path shared across cohorts is a fixed assignment. A fixed path repeating one model is also a single-model baseline.
4. Keep the cheapest policy overall, per path count, by baseline family and with each individual stage locked to one model across all groups. A locked search is free to change the other stages. No greedy pruning or independence assumption is needed.
5. Rank by exact cost per accepted answer, then fewer paths, fewer variable stages, fewer stage assignments, fewer distinct handoffs and finally lexical model IDs in sorted cohort order. Export a proposal with its diagnostics.

## Accounting

For a monthly volume N, cohort shares w, full path inference costs c, expected rework r and acceptance fractions a, use the following quantities.

```text
accepted = N × sum(w × a)
variable cost = N × (sum(w × (c + r)) + router_per_request when routing)
monthly cost = variable cost + incremental monthly charges
score = monthly cost / accepted
```

A fixed assignment incurs no routing fee. Every selective policy incurs that fee once per request. All mandatory per-request costs should be represented in calls or rework. The four monthly charges are incremental to one maintained path.

| Rate | Quantity multiplied by this rate |
|---|---|
| extra_path | Number of distinct paths minus one |
| extra_assignment | Distinct (stage, model) pairs minus stage count |
| extra_handoff | Distinct (stage index, upstream model, downstream model) triples minus the number of adjacent stage boundaries |
| variable_stage | Number of stages using more than one model |

The cost of a shared check appears once even if many paths use it. Only reuse a check when its model, prompt, contract and relevant context really match. Split a model ID by version or configuration when required. Allocate a release cost over the chosen months before entry. Never charge the same testing effort as both path upkeep and assignment cost. Common fixed platform overhead is excluded, which can matter when acceptance differs. All cost inputs are USD.

**Stage penalty** is the best locked score less the unrestricted winner's score under the same path cap. For a null penalty, read the lock evidence before drawing a conclusion. A zero penalty can indicate an equally good alternative. Penalties interact and cannot be added.

**Break-even** compares the selected best fixed and best routed policies for this volume. For each, write cost per accepted outcome as v + f/N where v is variable cost per accepted answer and f is monthly overhead divided by the acceptance fraction. Divide the difference in f by the saving in v. If the saving is non-positive, the routed policy has no volume advantage. At equality prefer fixed. Because the best routed policy itself can change with volume, always rerun both searches at the proposed volume. This is a pairwise threshold.

## Limits

With S stages, C cohorts, at most P paths per cohort and M surviving candidate mappings before the cap, evaluation needs O(CPS + MCS) arithmetic operations excluding ranking ties and exact-number arithmetic. For graphs, comparing partial routing choices adds up to O(MC²S) work. Storage is O(CPS) plus the retained winners. The module refuses more than 4,096 stage combinations or 100,000 passing cohort mappings before the cap. Reduce candidates or cohort granularity explicitly. Decimal JSON numbers become rational values for ranking. Reports round for display to 12 decimal places.

Exactness is conditional on the discrete choices and the input evidence. A new model, inaccurate request labels, changed correction rates or a missing interaction can reverse the result.

## Workflows and bounded search

### Parallel work

Run `cp examples/parallel.json graph.json` and `routing-optimizer optimise --config graph.json`.
In schema `routing-optimizer/2`, each node names its prerequisites in `after`.
Use type `model` with a model pool, or `rule` or `tool` with fixed USD and ms.
Optional `when` lists the executing cohorts. All required parents must run.
A join waits for the slowest parent. There is no resource contention in this
model. In the example both checks cost money, with 500 ms of latency.

```mermaid
flowchart LR
  P[Plan 100 ms] --> B[Breakdown 350 ms]
  P --> R[Rule 200 ms]
  B --> D[Draft 50 ms]
  R --> D
```

Read the canonical order in the report. In paths, @ identifies a fixed operation
and a dash denotes a skipped stage. Graph caps count routing choices by default. See the
[legacy accounting option](CONFIGURATION.md#graph-path-accounting-and-migration). Only changing an active model makes a stage variable. A replan
on a node such as `{"limit":1,"failures":{"complex":1}}` repeats that operation
until the first success or exhaustion. Arbitrary loops are rejected. Review
limited rejection examples and the blocking stages per cohort. At the first exhausted retry, the failed trace records all completions
at that instant before dispatching further work. A launched attempt costs
its full price even if still in flight. Its finish time is scheduled, not
observed. Pending retries and blocked descendants cost nothing. Zero-time
work runs in dispatch waves. Simultaneous failures appear in `failed_nodes`
with the first ID retained in `failed_node` for compatibility.

### Failed branch

In `examples/parallel.json`, give breakdown a zero retry limit and one
complex failure. Under complex rejections, the CLI and Studio show $0.04
at 450 ms. The planner ($0.01), parallel rule ($0.01) and failed tool
($0.02) all ran. Drafting never started.

```mermaid
flowchart LR
  P["Plan · 100 ms"] --> B["Breakdown fails · 450 ms"]
  P --> R["Rule completes · 300 ms"]
  B --> L["Stop and charge launched attempts"]
  R --> L
  L --> A{Failure allowance supplied?}
  A -->|Yes| T["Show projected total · $0.09 and 700 ms"]
  A -->|No| U["Show dispatch only · $0.04 and 450 ms"]
  L --> D["Draft skipped"]
```

Graph proposals are simulation results only.

For large inputs try `--mode beam --width 16 --budget 500 --refine`.
The width bounds candidates per prefix, first by call cost then by summed
per-group cost per acceptance. The budget counts distinct complete policies
scored including swaps. It excludes local path construction. Refinement
replaces one path and considers feasible reassignments. Inspect evaluated
counts, truncation and initial and final costs. The result may miss valid
paths, fixed alternatives and better policies. Inconclusive exits 2.
A fully explored search proves optimality or infeasibility within the inputs. Reproduce comparisons
with `routing_optimizer.search.compare_suite([case], width=2)`. See the seeded
oracle and counterexample at 2,000 requests in tests/test_search.py.

Combine `--max-variable` and `--max-upkeep` (monthly incremental USD)
with the scenario path cap. Relaxations identify individually sufficient
constraint removals among evaluated candidates. Frontier points minimise
cost per accepted answer, distinct paths and switches. The caps table shows
monthly deltas after upkeep and changed cohort/stage indices. Check both
deltas when acceptance varies. With bounded search, every comparison,
including stage locks, is conditional on the sampled set.

### Conditional graph preflight

On graph workflows, search.paths and raw_mappings describe theoretical Cartesian sizes. The 4,096 path limit applies independently to each reachable cohort after branch, outage, reserve and eligibility filtering. The product of those counts is reachable_mappings. The second guard allows up to 100,000 mappings after quality checks. If either limit is exceeded, choose bounded beam search and inspect truncation before using the result. Sequential v1 retains its original preflight.

---

[All guides](../README.md#documentation) · [Visual guide](VISUALS.md) · [Troubleshooting](REFERENCE.md#troubleshooting)
