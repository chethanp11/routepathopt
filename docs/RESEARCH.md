# Research question and limits

How much value remains if we restrict variation to a small number of stages and charge for keeping those choices tested?

- [LLMSelector](https://arxiv.org/abs/2502.14815) explores model assignment within compound systems.
- [AgentOpt](https://github.com/AgentOptimizer/agentopt) evaluates complete model assignments against end-to-end tasks under evaluation budgets.
- [FlowBank](https://github.com/umd-huang-lab/FlowBank) selects compact, complementary workflow portfolios and matches queries to workflows.
- [StageRoute](https://arxiv.org/abs/2506.17254) addresses model deployment and routing under resource constraints.
- [Off-policy Bandits with Deficient Support](https://arxiv.org/abs/2006.09438) explains why logs from a restricted policy leave alternative actions uncertain.

The hypothesis is that joint accounting for variable stages, shared handoffs and recurring qualification work can change which policy is worth operating. The MVP illustrates the mechanism. It provides no claim of research priority or measured savings.

For a future empirical comparison, freeze workload partitions first. Fit routing rules only to observable signals. Compare single, fixed, independent stage, unrestricted and capped policies on the same held-out requests. Include classification errors and evaluation spend. Report variable cost benefit capture only when the unrestricted policy beats fixed under common quality and coverage requirements. Treat 95% as a hypothesis. Report total net benefit and lost cases separately.
