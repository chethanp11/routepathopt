# Exact policy selection

[Architecture](ARCHITECTURE.md) · [Input reference](CONFIGURATION.md) · [Implementation](../src/routepathopt/optimise.py)

## Search

1. Read ordered stages and prequalified models. Apply per-cohort restrictions and known outages. A declared reserve enters only after all allowed primaries for that stage are unavailable.
2. Enumerate the Cartesian product within each cohort. Use a whole-path outcome override if one exists, otherwise use the cohort default. Add stage durations and expected extra delay. Remove paths missing any service limit or producing zero accepted answers.
3. Enumerate one passing path for each cohort. Enforce the path cap on the set of distinct paths. A single path shared across cohorts is a fixed assignment. A fixed path repeating one model is also a single-model baseline.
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

**Stage penalty** is the best locked score less the unrestricted winner's score under the same path cap. Null means fixing that stage would make the policy infeasible. A zero penalty can indicate an equally good alternative. Penalties interact and cannot be added.

**Break-even** compares the selected best fixed and best routed policies for this volume. For each, write cost per accepted outcome as v + f/N where v is variable cost per accepted answer and f is monthly overhead divided by the acceptance fraction. Divide the difference in f by the saving in v. If the saving is non-positive, the routed policy has no volume advantage. At equality prefer fixed. Because the best routed policy itself can change with volume, always rerun both searches at the proposed volume. This is a pairwise threshold.

## Limits

With S stages, C cohorts, at most P paths per cohort and M surviving candidate mappings before the cap, evaluation needs O(CPS + MCS) arithmetic operations excluding ranking ties and exact-number arithmetic. Storage is O(CPS) plus the retained winners. The module refuses more than 4,096 stage combinations or 100,000 passing cohort mappings before the cap. Reduce candidates or cohort granularity explicitly. Decimal JSON numbers become rational values for ranking. Reports round for display to 12 decimal places.

Exactness is conditional on the discrete choices and the input evidence. A new model, inaccurate request labels, changed correction rates or a missing interaction can reverse the result.
