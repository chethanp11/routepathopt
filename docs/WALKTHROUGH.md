# One stage changes the decision

[Measured application walkthrough](ENTRY.md#measured-portfolio-run) · [Investment decision](https://github.com/chethanp11/routing-decider/blob/main/docs/HANDOFF.md#when-the-cheaper-plan-loses)

The older source examples below illustrate individual calculations. For the 0.8.0 installed workflow, start with measured evidence in Routing Optimizer and send the same nomination to Routing Decider.

[Current workspace and handoff](WORKSPACE.md) · Use `nominate` to compare measured execution alone. The scenario and profile APIs below remain separate.

[Documentation](../README.md#documentation) · [Scenario](../examples/card_portfolio.json) · [Costs and search](ALGORITHM.md)

## Run the decision

```sh
routing-optimizer optimise --config examples/card_portfolio.json --compare 2000
```

Compare `recommendation.mapping` to the table below. Then check `comparison.decision` for the lower volume. This example isolates the economics of routing. It uses synthetic model names and assumes every eligible response passes.

The unit is a monthly request, already labelled routine or complex. Compare a monthly card spending total with a breakdown of how much each group contributed. Models receive the required evidence. The example does not infer a cause from a contribution.

| Stage | Routine | Complex | Why |
|---|---|---|---|
| Plan | Capable | Capable | Required for both |
| Analyse | Small | Capable | Investigations require Capable |
| Draft | Small | Small | Both qualify and Small costs less |

## Count the possibilities

Two choices at each of three stages give eight paths. A policy chooses one path for each of two groups. Of 64 possible mappings before eligibility checks, four routine choices times two complex choices leave eight policies. Two are fixed. Six vary.

```mermaid
flowchart TD
  A["8 complete paths"] --> B["4 routine paths"]
  A --> C["2 complex paths"]
  B --> D["8 eligible mappings"]
  C --> D
  D --> E["2 fixed policies"]
  D --> F["6 variable policies"]
  E --> G["Compare cost per accepted answer"]
  F --> G
```

## Reconcile the bill

A Small call costs $0.01. Capable costs $0.04.

| Requests | Fixed execution | Optimized Routing | Execution reduction |
|---:|---:|---:|---:|
| 10,000 | $900 | $660 | $240 |
| 2,000 | $180 | $132 | $48 |

At the larger volume 8,000 routine requests cost $0.06 each and 2,000 investigations cost $0.09 each. The old example included $80 monthly upkeep. Only Routing Decider considers future costs. A forecast alone cannot qualify for that decision.

[Inspect the chart and test the boundary in Python](VISUALS.md#check-the-break-even-point).

## Challenge the recommendation

1. Try `--volume 3333 --compare 3334`.
2. Set `router_per_request` to 0.024. The technical tie favours fixed. Changing only the historical `extra_path` charge cannot change either result.
3. Try [the interaction fixture](../examples/handoff.json). A ten-cent expected correction on one complete routine path reverses the decision. Compare the best two-path mapping with the original.
4. Run the [600 ms failure](../examples/no_coverage.json). The fastest eligible complex sequence needs 700 ms. The report identifies the cohort without returning a partial policy.

## Move from simulation to evidence

Use [profiling and matched evaluation](PROFILING.md) for your own workflow. A real pilot should replay identical cases, including misclassified requests, measure actual costs, and record lost as well as gained answers. Never use reference labels unavailable to the dispatcher.

---

[All guides](../README.md#documentation) · [Visual guide](VISUALS.md) · [Troubleshooting](REFERENCE.md#troubleshooting)
