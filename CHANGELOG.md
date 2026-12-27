# Changes

## Unreleased

- #64 · Graph fees and caps default to model routing choices. For previous v2 behaviour set `path_basis` to `execution`. [Migration](docs/CONFIGURATION.md#graph-path-accounting-and-migration)
- #65 · Baselines, stage locks and caps expose search evidence. Unknown cap feasibility is null. [Report interpretation](docs/CONFIGURATION.md#reading-incomplete-searches)
- #31, #32, #33 · Added a provider-neutral offline contract, serial replay and versioned experiment manifests. [Reproduction](docs/EVALUATION.md)
- Known limitation [#66](https://github.com/chethanp11/routepathopt/issues/66) · Failed parallel traces can omit a completed sibling charge. Use caution when comparing rejected runs.

## 0.1.0 · 27 December 2026

Offline MVP with a public walkthrough and a GitHub installation guide. Added sequential model assignment, cohort eligibility, known-outage reserves, complete-path outcomes, exact policy search, stage penalties, shared lifecycle charges and volume comparisons. Added a Python API, a command line interface, three synthetic cases and regression tests. See [limits](docs/ALGORITHM.md).
