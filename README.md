# Routing Optimizer

**Compare model assignments for an existing AI workflow**

[![Offline checks](https://github.com/chethanp11/routing-optimizer/actions/workflows/test.yml/badge.svg?branch=main)](https://github.com/chethanp11/routing-optimizer/actions/workflows/test.yml)
[![Python 3.10 or newer](https://img.shields.io/badge/Python-3.10%2B-326994?logo=python&logoColor=white)](pyproject.toml)
[![MIT licence](https://img.shields.io/badge/License-MIT-08766b)](LICENSE)
[![Core runtime dependencies 0](https://img.shields.io/badge/Core_dependencies-0-475569)](pyproject.toml)
[![Visual guide](https://img.shields.io/badge/Visual_guide-Explore-5346a5)](docs/VISUALS.md)

**Step 1 of the [Model Routing Toolkit](https://chethan-space.vercel.app/projects/model-routing-toolkit#routing-optimizer).** Which assignment costs less per accepted answer while meeting your quality and latency requirements?

Your application supplies the workflow, approved deployments and observed outcomes. If it classifies a request at entry, keep that class for the whole request. Optimized Routing compares a fixed model at each stage for each class. The application retains control of every call.

## Quick start

## Start with your existing application

Install Python 3.10+ and Git. In a fresh environment run

```sh
python -m pip install git+https://github.com/chethanp11/routing-optimizer.git
routing-optimizer studio
```

1. **New assessment** saves a local draft. Connect or import an authorised test adapter or a recorded assessment. A generic application key alone cannot expose model choices.
2. **Choose deployments** by stage and group. Review and approve the allowed assignments and hard test limits. Only the application executes requests.
3. **Inspect** final quality by group and the execution cost per accepted answer. Save the evidence or open a qualified plan in [Routing Decider](https://github.com/chethanp11/routing-decider). No production changes are made.

[Workspace and data contract](docs/WORKSPACE.md) · [Routing Decision Engine](https://chethan-space.vercel.app/frameworks/routing-decision-engine) · [Investment walkthrough](https://github.com/chethanp11/routing-decider/blob/main/docs/WORKSPACE.md)

For offline automation, supply an authorised recording with disjoint selection and validation cases. Use a new output path.

```sh
routing-optimizer rank --config recording.json
routing-optimizer nominate --config recording.json --output nomination.json
```

**Rank** uses selection cases only. **Nominate** checks fresh held-out results against the frozen shortlist. Inspect the status before sharing. An incomplete or unsuccessful plan can be saved for diagnosis. A qualified plan can be reviewed for investment.

## Which package should I use?

| Question | Start here |
| --- | --- |
| Does a model change preserve quality and lower execution cost? | [Compare measured plans](docs/WORKSPACE.md#read-the-shortlist) |
| Is the saving worth the effort of building and maintaining the change? | [Open the same plan in Routing Decider](https://github.com/chethanp11/routing-decider/blob/main/docs/HANDOFF.md#run-both-packages) |

**Measured example** · The first benchmark retained Mini. On a second set, both Mini and a class-based plan passed four validation questions each. The estimated cost per accepted answer fell from $0.000711375 to $0.000487725. This small result applies to the tested mix. [Review both runs](docs/ENTRY.md#measured-portfolio-run) · [See when the investment loses money](https://github.com/chethanp11/routing-decider/blob/main/docs/HANDOFF.md#when-the-cheaper-plan-loses)

## Documentation

| Task | Guide |
| --- | --- |
| Run, inspect and recover an assessment | [Studio and owner protocol](docs/WORKSPACE.md) · [Diagrams](docs/VISUALS.md) |
| Connect data and compare answers | [Configuration](docs/CONFIGURATION.md) · [Measurement](docs/PROFILING.md) · [Trace imports](docs/INTEGRATIONS.md) |
| Understand eligibility and ranking | [Search method](docs/ALGORITHM.md) · [Entry classes and transfer](docs/ENTRY.md) |
| Automate or migrate | [CLI and Python](docs/REFERENCE.md) · [Earlier profiles](docs/ASSESSMENT.md) |
| Maintain the project | [Contributing](CONTRIBUTING.md) · [Changes](CHANGELOG.md) · [Security](SECURITY.md) · [MIT licence](LICENSE) |
