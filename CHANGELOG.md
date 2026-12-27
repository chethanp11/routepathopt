# Changes

## Unreleased

- #64 · Graph fees and caps default to model routing choices. For previous v2 behaviour set `path_basis` to `execution`. [Migration](docs/CONFIGURATION.md#graph-path-accounting-and-migration)
- #65 · Baselines, stage locks and caps expose search evidence. Unknown cap feasibility is null. [Report interpretation](docs/CONFIGURATION.md#reading-incomplete-searches)
- #31, #32, #33 · Added a provider-neutral offline contract, serial replay and versioned experiment manifests. [Reproduction](docs/EVALUATION.md)
- #66 · Account for launched attempts on parallel failure, including simultaneous completions. [Timing rules](docs/ALGORITHM.md#workflows-and-bounded-search)
- #34, #37 · Reserve evaluation spend before dispatch and freeze disjoint groups for selection and testing.
- #35, #40 · Added the [paired offline benchmark](docs/EVALUATION.md#paired-offline-benchmark), [portfolio comparison](docs/RESEARCH.md#how-much-does-a-second-path-buy) and a counterexample. Ungraded recordings use a null grade.
- Open [#67](https://github.com/chethanp11/routepathopt/issues/67) · Rejection totals include scenario rework and extra delay. The trace lists dispatched work separately.

## 0.1.0 · 27 December 2026

Offline MVP with a public walkthrough and a GitHub installation guide. Added sequential model assignment, cohort eligibility, known-outage reserves, complete-path outcomes, exact policy search, stage penalties, shared lifecycle charges and volume comparisons. Added a Python API, a command line interface, three synthetic cases and regression tests. See [limits](docs/ALGORITHM.md).
