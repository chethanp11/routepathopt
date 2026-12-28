# Changelog

## 0.8.0

Inspect failures and binding differences, reconcile physical charges and [review a retest](docs/WORKSPACE.md#review-and-retest). Reuse requires owner confirmation. All validation runs use fresh cases.

## 0.7.0

Added [bounded candidate generation and resumable progress](docs/WORKSPACE.md#generate-and-watch-a-benchmark), entry policy review, an [optional OTLP mapping](docs/INTEGRATIONS.md) and independent installation checks. Existing allowlists remain authoritative.

## 0.6.1

Preserve the pricing revision and charge coverage in version 4 exports. [Review the exact packet and recover a receipt](docs/ENTRY.md#verify-the-billing-handoff). Studio includes separate entry charges in observed spend.

## 0.6.0

Added [entry evidence](docs/ENTRY.md), class and cohort checks, distinct single-model and global fixed comparators and a version 3 handoff. Historical group-only files remain available for inspection.

## 0.5.0

Added the [versioned owner interface](docs/WORKSPACE.md#versioned-application-interface) and validated skipped and repeated stages. Existing scopes retain their original packet format. The [historical trace converter](examples/integrations/hal_scicode.py) now runs from a repository checkout.

## 0.4.0

Added resumable drafts, aggregate inspection, owner recording and permission checks before each dispatch. Live adapters now require explicit test permission and a price revision. See [adapter migration](docs/WORKSPACE.md#adapter-migration-and-measurement). Automatic candidate generation remains separate.

## 0.3.0

Added selection-only ranking and coverage in Studio, CLI and Python. Existing nomination packets retain their format. Import `assignments` from `routing_optimizer`. Removed the release, resolver, sandbox and overhead modules and retired rollout helpers from reassessment. See [migration](docs/WORKSPACE.md#read-the-shortlist).

## 0.2.1

Optimized Routing ranks execution charges alone across exact, bounded and measured paths. Removed the upkeep cap and payback output. Direct transfer checks receiver compatibility before sending. See [migration and cost ownership](docs/WORKSPACE.md#compatibility-and-recovery).

## 0.2.0 · Measured nominations

Local browser workspace, authorised owner-run jobs, recorded import, held-out quality checks and versioned transfer. The installed example and teaching benchmark commands are retired. Use the source checkout and [migration guide](docs/WORKSPACE.md).

## Package rename

Install `routing-optimizer` from this repository in a fresh environment. Use `routing-optimizer` in the terminal and `routing_optimizer` for Python imports. Update saved schema identifiers and regenerate paired evidence before comparing results. The [Toolkit](https://chethan-space.vercel.app/projects/model-routing-toolkit) provides matching example inputs.

[Documentation](README.md#documentation) · [Delivery history](docs/BACKLOG.md) · [Package metadata](pyproject.toml)

## Unreleased

- Add the [two-package decision cycle](README.md#which-package-should-i-use) and a [worked return from search to assessment](https://github.com/chethanp11/routing-decider/blob/main/docs/HANDOFF.md#run-both-packages).

### Documentation and distribution

- Added the [visual guide](docs/VISUALS.md), stage and break-even charts and a worked example of checking a forecast against final-answer quality.
- The clean-install check explicitly selects the companion's example scenario so a bare command never supplies financial inputs.

- Adopted the [MIT License](LICENSE) for Routing Optimizer. Source and wheel checks verify the notice. Builds require setuptools 77.0.3 or newer.
- Added the [command and API reference](docs/REFERENCE.md), [contribution guide](CONTRIBUTING.md) and [security guidance](SECURITY.md). The test suite checks internal documentation links and runnable examples.

### Assessment and release rehearsal

- #55–61 · Add paired net reassessment, independent sandbox review, replay, metered trials, rollback and a [clean-install exercise](docs/LIFECYCLE.md).
- #72 · Reconcile versioned user policies and explicit monthly costs. Historical `from_routing_decider` calls now require `legacy_example=True`. [Migration guidance](docs/CONFIGURATION.md#routing-decider-bridge)

- #74–77 · Profile stages by prefix, freeze an explicit incumbent, and gate validated savings on matched final-output scores. A drop in forecast acceptance against the best fixed design now withholds the proposal and returns gather_evidence.
- #44, #45, #48 · Import sanitised local monitoring projections and compare declared traffic windows.
- #49–52 · Resolve externally trusted policies locally, check features and reserve limits and measure lookup overhead.
- #53, #54 · Detect material snapshot changes and estimate one-off and recurring validation effort.


### Evaluation and evidence

- #73 · Exact graph search limits now count reachable cohort paths.
- #36, #38 · Added a dry-run adapter boundary and a budgeted selection planner with a uniform comparison.
- #41, #42 · Added paired uncertainty and prediction error accounting by true cohort.
- #43, #46, #47 · Added local trace import, source coverage and frozen held-out replay. [Run the integrated example](docs/EVALUATION.md#rehearse-the-evidence-decision).

### Search and accounting

- #64 · Graph fees and caps default to model routing choices. For previous v2 behaviour set `path_basis` to `execution`. [Migration](docs/CONFIGURATION.md#graph-path-accounting-and-migration)
- #65 · Baselines, stage locks and caps expose search evidence. Unknown cap feasibility is null. [Report interpretation](docs/CONFIGURATION.md#reading-incomplete-searches)
- #31, #32, #33 · Added a provider-neutral offline contract, serial replay and versioned experiment manifests. [Reproduction](docs/EVALUATION.md)
- #66 · Account for launched attempts on parallel failure, including simultaneous completions. [Timing rules](docs/ALGORITHM.md#workflows-and-bounded-search)
- #34, #37 · Reserve evaluation spend before dispatch and freeze disjoint groups for selection and testing.
- #35, #40 · Added the [paired offline benchmark](docs/EVALUATION.md#paired-offline-benchmark), [portfolio comparison](docs/RESEARCH.md#how-much-does-a-second-path-buy) and a counterexample. Ungraded recordings use a null grade.
- #68, #69 · [Pinned profiles](docs/ASSESSMENT.md) and dated per-attempt pricing with separate wall time and streaming speed.
- #67 · Exhaustion totals require explicit failure allowances. [Migrate to the dispatch fields](docs/CONFIGURATION.md#exhausted-graph-runs) for dispatched work alone.
- #70 · Report experiment, development, review and ongoing costs independently. Missing rates suppress affected results.
- #71 · Studio opens empty. The assess command and Python API consume the same user profile. The benchmark stays a synthetic example.

## 0.1.0 · 27 December 2026

Offline MVP with a public walkthrough and a GitHub installation guide. Added sequential model assignment, cohort eligibility, known-outage reserves, complete-path outcomes, exact policy search, stage penalties, shared lifecycle charges and volume comparisons. Added a Python API, a command line interface, three synthetic cases and regression tests. See [limits](docs/ALGORITHM.md).
