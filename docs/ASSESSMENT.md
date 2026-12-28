# Offline profile compatibility

For new work use [Studio](WORKSPACE.md) or [rank and nominate](REFERENCE.md). Older profiles describe supplied scenarios and cannot establish a measured nomination.

| Existing input | Supported command | Python equivalent |
| --- | --- | --- |
| `routing-optimizer-assessment/1` | `routing-optimizer assess --config profile.json` | `assess(profile)` |
| Sequential or graph scenario | `routing-optimizer simulate --config scenario.json` | `load_config(path)` followed by `routing_optimizer.simulation.simulate` |
| Projected policy | `routing-optimizer optimise --config scenario.json` | `optimise(load_config(path))` |

Use command help for bounded search, comparison and output flags. Preserve the original path-count basis when comparing graph runs. Historical reports may include upkeep. Compare like-for-like execution totals only.

## Lifecycle and experiment costs

Record evaluation cost separately from future operating cost. The current technical ranking uses execution charges alone. Use [Routing Decider](https://github.com/chethanp11/routing-decider) for the investment decision. The application owns deployment, rollback and runtime classification.

[Archived scenario fields](https://github.com/chethanp11/routing-optimizer/blob/6bb67e219a73c70425cd6a7ab0a58fa7ea32a5bf/docs/CONFIGURATION.md) · [Archived profile reference](https://github.com/chethanp11/routing-optimizer/blob/6bb67e219a73c70425cd6a7ab0a58fa7ea32a5bf/docs/ASSESSMENT.md)
