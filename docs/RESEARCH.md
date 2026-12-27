# Research question and limits

[Documentation](../README.md#documentation) · [Run the benchmark](EVALUATION.md#paired-offline-benchmark) · [Search assumptions](ALGORITHM.md#limits)

How much value remains if we restrict variation to a small number of stages and charge for keeping those choices tested?

## How to challenge the hypothesis

| Test | Compare | What could reverse the result? |
|---|---|---|
| [Path count](#how-much-does-a-second-path-buy) | Fixed specialists, two paths and unrestricted search | The workload mix or ongoing qualification cost |
| [Uncertainty](#matched-uncertainty-review) | Candidate and incumbent on the same cases | Too little paired evidence in one cohort |
| [Classification](#classification-errors) | Reference groups and observable labels | Misrouted cases that erase the apparent saving |

These exercises use synthetic inputs. Reproduce the paired comparison with your own cases before drawing a business conclusion.

## Related work

- [LLMSelector](https://arxiv.org/abs/2502.14815) explores model assignment within compound systems.
- [AgentOpt](https://github.com/AgentOptimizer/agentopt) evaluates complete model assignments against end-to-end tasks under evaluation budgets.
- [FlowBank](https://github.com/umd-huang-lab/FlowBank) selects compact, complementary workflow portfolios and matches queries to workflows.
- [StageRoute](https://arxiv.org/abs/2506.17254) addresses model deployment and routing under resource constraints.
- [Off-policy Bandits with Deficient Support](https://arxiv.org/abs/2006.09438) explains why logs from a restricted policy leave alternative actions uncertain.

The hypothesis is that joint accounting for variable stages, shared handoffs and recurring qualification work can change which policy is worth operating. The synthetic benchmark illustrates the mechanism. It provides no claim of research priority or measured savings.

For future comparisons on measured workloads, freeze workload partitions first. Fit routing rules only to observable signals. Compare single, fixed, independent stage, unrestricted and capped policies on the same held-out requests. Include classification errors and evaluation spend. Report variable cost benefit capture only when the unrestricted policy beats fixed under common quality and coverage requirements. Treat 95% as a hypothesis. Report total net benefit and lost cases separately.

## Freeze the cases first

Use [split](../src/routing_optimizer/partitions.py) with unique observation
`id`, repeated `case` ID, related `group` ID and `cohort`. Use opaque IDs.
The optional `exclude` field is a reason code. Linked records form a
single group, including transitive links through excluded observations.
The result contains only identifiers, counts and split metadata.

By default the splitter orders groups deterministically and shuffles with
the supplied seed. With `chronological=True`, supply ISO calendar dates.
Tied or overlapping group date ranges stay in the same time block.
Reserve one third of the blocks each for selection and held-out evaluation
(round down). Earlier blocks and the remainder go to training. Fewer than
three independent blocks cannot support the split. Store the resulting
IDs with the experiment. A minimum counts independent groups per cohort,
so duplicate observations cannot supply missing support.

Run `python -m unittest discover -s tests -p test_partitions.py -v`.
Inspect `insufficient` before drawing conclusions. A missing cohort or
one below the minimum calls for more cases. Keep held-out responses
separate until the candidate assignments are frozen.

## How much does a second path buy?

The [benchmark](EVALUATION.md#paired-offline-benchmark) tests whether two
paths retain at least 95% of variable savings. These are controlled
arithmetic examples with synthetic responses. The cases do not estimate
the performance of any real model.

```sh
python -m teaching.benchmark --scenario base
python -m teaching.benchmark --scenario counterexample
python -m teaching.benchmark --scenario handoff
python -m teaching.benchmark --volume 1000
python -m teaching.benchmark --upkeep-usd 120
```

### What gets compared

Use the same eligible paths, model prices, held-out requests and grading
rule for every comparison. The plan always uses Capable. Analysis can use
Small, Medium or Capable. Drafting allows Small or Capable. A call costs
$0.01, $0.02 or $0.04 for Small, Medium or Capable respectively.
The test rates exclude a dispatcher fee. Each additional maintained path
costs $80 per month by default.

| Report key | How the path is chosen |
|---|---|
| single | One eligible model at every stage for all groups |
| fixed | One shared sequence of specialists |
| independent | Cheapest eligible model at each stage, ignoring joint upkeep. The assembled path must also qualify |
| unrestricted | Cheapest variable cost across qualifying assignments with no path cap beyond the number of groups |
| cap_1 through cap_3 | Lowest variable cost using at most that many distinct paths |
| Optimized Routing (`selective` in historical files) | Best design that actually varies a stage, including upkeep. It can cost more than fixed |

Each group must pass on training cases before its paths can qualify
on selection cases. The optimiser evaluates 4 × 2 × 6 = 48 eligible
mappings per objective. `search.selected_on_development` compares priced
optimized routing with staying fixed. The winning stage assignments are
in the corresponding strategy's `mapping`. Evaluation never reselects on
held-out grades. The independent and unrestricted designs can coincide.

```mermaid
flowchart TD
  D["Qualified assignments"] --> V["Minimise variable cost"]
  D --> P["Include monthly upkeep"]
  V --> U["Unrestricted reference"]
  V --> K["At most K paths"]
  P --> F["Fixed specialists"]
  P --> S["Best variable assignment"]
  U --> H{"Matched held-out cases pass?"}
  K --> H
  F --> H
  H -->|Yes| A["Check positive reference savings"]
  H -->|No| N["Withhold benefit ratio"]
  A -->|Positive| C["Calculate share captured"]
  A -->|Otherwise| N
  S --> L["Compare monthly spend after upkeep"]
  F --> L
```

### What the figures mean

Variable cost includes calls, billed retries and corrections. Weight each
group's mean by its declared workload share. For fixed-policy spend F, capped
cost K and unrestricted cost U, measured here as **monthly variable spend**,
the captured fraction is `(F − K) / (F − U)`. Require matched cases, passing
grades, full coverage, acceptable latency, an exact reference and F > U.
Otherwise the fraction and threshold result are null. This benchmark
uses exact enumeration. A sampled reference cannot establish 95% capture.
Net savings deduct upkeep separately. Experiment charges are reported
once in `experiment` and excluded from projected monthly spend.

At 100,000 monthly requests, the base mix is 80% routine, 5% breakdown
and 15% investigation. Fixed uses Capable → Capable → Small. Two paths
switch analysis to Small for routine cases. The third introduces Medium
for breakdowns. The counterexample changes only the mix to 40%, 40%, 20%.
With two paths it assigns Medium to both routine and breakdown cases.

| Mix | Cap | Variable USD | Upkeep USD | Total USD | Savings captured | Net saving vs fixed |
|---|---:|---:|---:|---:|---:|---:|
| Base | 1 | 9,000 | 0 | 9,000 | 0% | $0 |
| Base | 2 | 6,600 | 80 | 6,680 | 96% | $2,320 |
| Base | 3 | 6,500 | 160 | 6,660 | 100% | $2,340 |
| Counterexample | 1 | 9,000 | 0 | 9,000 | 0% | $0 |
| Counterexample | 2 | 7,400 | 80 | 7,480 | 80% | $1,520 |
| Counterexample | 3 | 7,000 | 160 | 7,160 | 100% | $1,840 |

The third path adds $20 net in the base mix and $320 in the second mix.
With $120 upkeep the third path costs $20 more than two in the base mix.
At 1,000 requests two paths still capture 96% of variable savings, yet
cost $56 more than fixed. The handoff scenario withholds the ratio when
grades or coverage are inadequate. Inspect per-case gains, losses and
missing grades before using the totals. Neither a passing arithmetic
test nor six held-out examples support a production savings claim.

## Budgeted comparison design

[allocate](../src/routing_optimizer/allocation.py) consumes a frozen partition from partitions.split and marginal estimates from measured or user inputs. A pair is one selection observation ID and one candidate path. Submit a pre-evaluation uncertainty score in [0,1], the incremental model, tool and grading USD and a defensible upper charge. With no ceiling or price the pair is excluded. Records outside selection are counted without reading their outcomes. No calls are made.

Reserve minimum observations per cohort in rounds, starting with the cheapest ceiling. Stop on a coverage gap. Beyond this floor compare material scores per expected dollar (free first) against a uniform seeded shuffle. Both use the same pool, initial shuffle, coverage floor and ceiling. Report expected, reserved and remaining budget separately. The sum of outstanding scores is a planning proxy, not a measured improvement. Replan with fresh evidence after each batch. [Tests](../tests/test_allocation.py) include a case where uniform allocation leaves less unresolved uncertainty.

## Matched uncertainty review

Freeze the confidence level, minimum independent cases per cohort, seed, resample count and limits before inspecting held-out outcomes. [paired_review](../src/routing_optimizer/uncertainty.py) takes one record per independent held-out unit. Each record has id, split, cohort and two outcomes (fixed, candidate). Grade, delivered and critical are Boolean or unknown. USD and end-to-end ms are numeric or unknown. See [runnable cases](../tests/test_uncertainty.py). Collapse related requests into independent evaluation units before use.

Report candidate minus fixed on matched observations, using means except for nearest-rank p95 latency. Percentile intervals resample whole pairs with replacement within each cohort. Agreement counts equal binary grades among graded pairs. Candidate acceptance, coverage and critical-error limits use conservative two-sided Hoeffding bounds so even zero observed errors have a positive upper bound. The latency limit checks empirical p95. Cost uses the upper paired delta against the permitted extra USD. An incomplete metric cannot satisfy its gate. Any clear breach retains fixed, otherwise unresolved thresholds request evidence. Intervals are pointwise. Bootstrap tails can be unstable for sparse samples and tied observations. This diagnostic grants no approval.

## Classification errors

Use [classify](../src/routing_optimizer/classification.py) with recorded held-out predictions or a scenario containing explicit cell counts. Supply a trusted allowlist of pre-dispatch feature names, their values under before, the frozen predicted group and an independent truth. Only the prediction indexes routes. The matrix contains counts by true group and predicted column. Missing values or unknown predictions go to review with no automatic saving. No feature values are exported. Validate upstream that the declared features existed before dispatch.

Supply the complete fixed outcome and the candidate outcome for the actual assigned route. Candidate charges exclude classifier, retry, correction and review, which are added once as incremental USD and serial ms. Human review contributes minutes × hourly USD / 60 and minutes × 60,000 ms. A confirmed zero duration requires no hourly rate. Unknown charges leave savings blank. With zero extras and correct predictions the original comparison is restored. Feed held-out pairs into paired_review to check safety independently of spend. See the [reversal test](../tests/test_classification.py). Weighted scenario rows are sensitivity inputs only.

---

[All guides](../README.md#documentation) · [Visual guide](VISUALS.md) · [Troubleshooting](REFERENCE.md#troubleshooting)
