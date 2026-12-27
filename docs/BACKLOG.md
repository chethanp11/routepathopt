# Sprint backlog

Use [GitHub Issues](https://github.com/chethanp11/routepathopt/issues?q=is%3Aissue) for live status, acceptance criteria and dependencies. Plan two-week increments and revisit scope at every review. Sprints 1–2 define the offline MVP. Later releases are proposed.

| Sprint | Release | Sprint goal | Review evidence |
|---|---|---|---|
| [1](https://github.com/chethanp11/routepathopt/issues/1) | 0.1 | Model workflows and baselines | Demonstrate the card portfolio and a coverage failure |
| [2](https://github.com/chethanp11/routepathopt/issues/2) | 0.1 | Find and explain the exact routing policy | Reproduce the $740 vs $900 and $212 vs $180 fixtures in clean-start tests |
| [3](https://github.com/chethanp11/routepathopt/issues/3) | 1.0 | Scale the search and support branches | Compare with exact answers and report approximation gaps and budget spent |
| [4](https://github.com/chethanp11/routepathopt/issues/4) | 1.0 | Build the interactive workflow simulator | Prove UI and CLI parity and test keyboard and mobile layouts |
| [5](https://github.com/chethanp11/routepathopt/issues/5) | 2.0 | Benchmark model assignments with spend limits | Demonstrate offline replay and an optional approved provider trial |
| [6](https://github.com/chethanp11/routepathopt/issues/6) | 2.0 | Select portfolios under uncertainty | Report intervals, losses, gains and evidence gaps by cohort |
| [7](https://github.com/chethanp11/routepathopt/issues/7) | 2.0 | Learn from historical application traces | Report drift, coverage gaps and release impact |
| [8](https://github.com/chethanp11/routepathopt/issues/8) | 3.0 | Resolve approved paths at runtime | Measure overhead and test missing evidence and unavailable models |
| [9](https://github.com/chethanp11/routepathopt/issues/9) | 3.0 | Recommend policy revisions | Prove the job cannot activate a policy |
| [10](https://github.com/chethanp11/routepathopt/issues/10) | 3.0 | Demonstrate release and rollback | Publish integration notes and resilience results |

For each sprint, demonstrate a working example and a failure, reconcile the arithmetic against an independent baseline, update diagrams and limits, and link passing checks. Use synthetic data in this repository. Review external costs and data permissions before any provider trials. Package registry publication requires a separate decision.
