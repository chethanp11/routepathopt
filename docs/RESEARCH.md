# Research question and limits

How much value remains if we restrict variation to a small number of stages and charge for keeping those choices tested?

- [LLMSelector](https://arxiv.org/abs/2502.14815) explores model assignment within compound systems.
- [AgentOpt](https://github.com/AgentOptimizer/agentopt) evaluates complete model assignments against end-to-end tasks under evaluation budgets.
- [FlowBank](https://github.com/umd-huang-lab/FlowBank) selects compact, complementary workflow portfolios and matches queries to workflows.
- [StageRoute](https://arxiv.org/abs/2506.17254) addresses model deployment and routing under resource constraints.
- [Off-policy Bandits with Deficient Support](https://arxiv.org/abs/2006.09438) explains why logs from a restricted policy leave alternative actions uncertain.

The hypothesis is that joint accounting for variable stages, shared handoffs and recurring qualification work can change which policy is worth operating. The MVP illustrates the mechanism. It provides no claim of research priority or measured savings.

For a future empirical comparison, freeze workload partitions first. Fit routing rules only to observable signals. Compare single, fixed, independent stage, unrestricted and capped policies on the same held-out requests. Include classification errors and evaluation spend. Report variable cost benefit capture only when the unrestricted policy beats fixed under common quality and coverage requirements. Treat 95% as a hypothesis. Report total net benefit and lost cases separately.

## Freeze the cases first

Use [split](../src/routepathopt/partitions.py) with unique observation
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
