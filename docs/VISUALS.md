# Routing Optimizer visual guide

[Measured application walkthrough](ENTRY.md#measured-portfolio-run) · [Investment decision](https://github.com/chethanp11/routing-decider/blob/main/docs/HANDOFF.md#when-the-cheaper-plan-loses)

[Verify the billing handoff](ENTRY.md#verify-the-billing-handoff)

[From classification to a tested policy](ENTRY.md#from-entry-to-a-tested-policy)

[Connect an application and verify its receipts](WORKSPACE.md#versioned-application-interface)

[Current workspace and handoff](WORKSPACE.md) · Use `nominate` to compare measured execution alone. The scenario and profile APIs below remain separate.

[All guides](../README.md#documentation) · [Run the example](../README.md#quick-start) · [CLI and API](REFERENCE.md)

[How the two packages work together](../README.md#which-package-should-i-use) · [Run the shared example](https://github.com/chethanp11/routing-decider/blob/main/docs/HANDOFF.md#run-both-packages)

## Where does model choice help?

![Planning uses Capable and drafting uses Small for both groups. Analysis uses Small for routine work and Capable for investigations.](diagrams/paths.svg)

The [card workflow](../examples/card_portfolio.json) uses synthetic prices. A routine path costs $0.06 and an investigation costs $0.09. Its fixed alternative uses Capable for all analysis and costs $0.09 per request.

What happens if we require the same model for one stage across both groups? The optimiser fixes that stage and searches the remaining assignments again.

| Stage fixed | Best cost per accepted answer | Increase at 10,000 accepted answers |
| --- | ---: | ---: |
| Plan | $0.066 | $0 |
| Analyse | $0.090 | $240 |
| Draft | $0.066 | $0 |

The increase identifies the value of keeping that choice. Never sum the penalties across stages. Each row comes from a separate search. [Read how stage locks work](ALGORITHM.md#choose-a-search-method).

## Check the break-even point

**Separate investment illustration.** Assume an owner reports $80 in added monthly costs. These costs never affect model selection.

![Savings against the fixed path reach zero between 3,333 and 3,334 requests. At 10,000 requests the monthly saving reaches $160.](diagrams/break-even.svg)

Only the 80% routine share saves $0.03 per request. Monthly saving in dollars is `0.80 × 0.03 × requests − 80`. At 3,333 requests the result is −$0.008. At 3,334 it is +$0.016. Compare before rounding. This threshold assumes a stable mix, the same quality and no other cost changes.

Verify the technical result on both sides of that investment threshold.

```python
from routing_optimizer import load_config, optimise

workflow = load_config("examples/card_portfolio.json")
report = optimise(workflow)
for stage, penalty in {"plan": 0, "analyse": 0.024, "draft": 0}.items():
    assert report["stage_analysis"][stage]["penalty_if_locked"] == penalty
assert optimise(workflow, volume=3333)["decision"] == "optimized_routing"
assert optimise(workflow, volume=3334)["decision"] == "optimized_routing"
```

[Reconcile the bill](WALKTHROUGH.md#reconcile-the-bill) · [Change the assumptions](WALKTHROUGH.md#challenge-the-recommendation)

## What would overturn the recommendation?

```mermaid
flowchart TD
  A["Freeze the incumbent and candidate"] --> B["Grade the same unseen cases"]
  B --> C{"Quality and service supported in each group?"}
  C -->|Worse| D["Keep the incumbent"]
  C -->|Uncertain| E["Collect more evidence"]
  C -->|Yes| F{"Lower comparable cost?"}
  F -->|No| D
  F -->|Yes| G["Recommend for independent review"]
```

Run `python scripts/check_selection.py` from the checkout. In this **separate example**, standard requests lose one score point in the second run. The pass rate stays the same. The proposed monthly cost remains $243 in execution ($258 including historical upkeep) against $324, but `saving` changes from `81.0` to `null`. Look for `standard.score` and `retain_incumbent`. [See the paired test](PROFILING.md#reproduce-the-quality-gate).

## Diagram index

Each link opens the diagram with its assumptions and the surrounding implementation notes.

| Follow the search | Diagrams |
| --- | --- |
| Set up an assessment | [Evidence and gaps](ASSESSMENT.md#what-do-i-need-to-supply) · [Search overview](../README.md#how-the-search-works) |
| Reduce model combinations | [Paths to policies](WALKTHROUGH.md#count-the-possibilities) · [Search and decision flow](ARCHITECTURE.md#search-and-decision-flow) |
| Model parallel stages | [Latency at a join](ALGORITHM.md#parallel-work) · [Cost of a failed branch](ALGORITHM.md#failed-branch) |

| Challenge the result | Diagrams |
| --- | --- |
| Compare outputs | [Matched-quality test](PROFILING.md#decide-at-matched-quality) · [Evidence to decision](ARCHITECTURE.md#from-evidence-to-a-review-decision) |
| Reproduce a benchmark | [Frozen evidence](EVALUATION.md#pin-the-experiment-before-reusing-evidence) · [Paired benchmark](EVALUATION.md#paired-offline-benchmark) · [Research comparison](RESEARCH.md#what-gets-compared) |
| Review a change | [Sandbox boundary](ARCHITECTURE.md#sandbox-operating-boundary) · [Approval and trial](LIFECYCLE.md#decision-and-authority) |
| Recover or hold | [Failure sequence](LIFECYCLE.md#failure-sequence) · [Local resolution](RESOLUTION.md#measure-local-overhead) |

## Which package should I use?

Start with [Routing Decider](https://github.com/chethanp11/routing-decider) to compare named alternatives and their payback. Use Routing Optimizer when the open question is which assignments to try. If using both, return one nominated candidate for a [matched assessment](https://github.com/chethanp11/routing-decider/blob/main/docs/HANDOFF.md). The [cost bridge](LIFECYCLE.md#cost-bridge) checks compatible ledgers. Adding the two forecasts together would double-count the same work.

[All guides](../README.md#documentation) · [Troubleshooting](REFERENCE.md#troubleshooting) · [Report sensitive issues](../SECURITY.md)

[Measured workflow](WORKSPACE.md#measured-workflow)

[From authorised choices to confirmed receipts](WORKSPACE.md#generate-and-watch-a-benchmark)

[Review and retest](WORKSPACE.md#review-and-retest) · Trace a failed request through independent validation.
