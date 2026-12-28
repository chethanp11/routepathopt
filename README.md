# Routing Optimizer

**Compare model assignments for an existing AI workflow**

[![Offline checks](https://github.com/chethanp11/routing-optimizer/actions/workflows/test.yml/badge.svg?branch=main)](https://github.com/chethanp11/routing-optimizer/actions/workflows/test.yml)
[![Python 3.10 or newer](https://img.shields.io/badge/Python-3.10%2B-326994?logo=python&logoColor=white)](pyproject.toml)
[![MIT licence](https://img.shields.io/badge/License-MIT-08766b)](LICENSE)
[![Core runtime dependencies 0](https://img.shields.io/badge/Core_dependencies-0-475569)](pyproject.toml)
[![Visual guide](https://img.shields.io/badge/Visual_guide-Explore-5346a5)](docs/VISUALS.md)

**Step 1 of Model Routing Toolkit.** Routing Optimizer compares permitted model assignments for an existing workflow at the required final quality. The Routing Decision Engine framework calls this Optimized Routing. Step 2, Routing Decider, checks whether the execution savings justify the investment.

**Measured example** · Switching only summaries saved an estimated $0.00022365 per accepted answer on a small validation set. [Trace the four matched answers](docs/ENTRY.md#measured-portfolio-run) · [See the investment reversal](https://github.com/chethanp11/routing-decider/blob/main/docs/HANDOFF.md#when-the-cheaper-plan-loses).

[Quick start](#quick-start) · [All guides](#documentation) · [Diagrams](docs/VISUALS.md) · [Python and CLI](docs/REFERENCE.md) · [Interactive walkthrough](https://chethan-space.vercel.app/projects/model-routing-toolkit) · [Contribute](CONTRIBUTING.md)

**Classify once in your application.** Compare one model everywhere, a global assignment by stage and a fixed assignment for each entry class. See how much the extra variation saves at matched final quality. [Capture entry evidence and read the comparison](docs/ENTRY.md).
[Inspect a failed answer and rerun only affected requests](docs/WORKSPACE.md#review-and-retest). Review the new charges and fresh validation before sharing a revised nomination.


[Check billing evidence and confirm receipt](docs/ENTRY.md#verify-the-billing-handoff) before using a measured saving in an investment decision.

**Which plan won, and how much did we test?** Review one row per distinct plan in Studio, or run `routing-optimizer rank --config selection.json`. See model choices, excluded groups and execution USD per accepted answer. Proving a win on selection still requires independent validation before handoff. [Read the shortlist](docs/WORKSPACE.md#read-the-shortlist).

[Connect your application](docs/WORKSPACE.md#versioned-application-interface) · [Inspect external evidence](docs/WORKSPACE.md#inspect-external-evidence) · Check what was measured before comparing costs.

[Generate and watch a benchmark](docs/WORKSPACE.md#generate-and-watch-a-benchmark) · [Optional adapters and test evidence](docs/INTEGRATIONS.md)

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

Use measured runs in Studio. Older assessment JSON belongs to `assess`. Forecasts cannot be transferred as measured plans.

## One stage changes the decision

![Both groups plan with Capable and draft with Small. Routine requests use Small for analysis and investigations use Capable.](docs/diagrams/paths.svg)

In the [checkout exercise](docs/WALKTHROUGH.md) only analysis changes. Planning and drafting stay fixed.

| Monthly requests | Fixed execution | Optimized Routing | Execution reduction |
|---:|---:|---:|---:|
| 10,000 | $900 | $810 | $240 |
| 2,000 | $180 | $132 | $48 |

These teaching prices never appear in a new project. A smaller execution bill leaves less room to pay for integration and maintenance. Take a qualified plan to Routing Decider to check that separately.

> [!IMPORTANT]
> A cheaper forecast is a candidate for testing. Compare final outputs against your actual no-routing workflow on the same held-out cases. A proposal cannot activate a route or authorise spending.

**Choose an example.** The [Toolkit](https://chethan-space.vercel.app/projects/model-routing-toolkit) has a separate download. This quick start uses a three-stage card workflow. The shared walkthrough below uses a separate two-stage assessment. The [quality test](#why-check-the-final-answer) has its own costs and cases.

## Which package should I use?

| Your question | Start here | What to take forward |
| --- | --- | --- |
| Which model should handle each eligible stage? | [Routing Optimizer](https://github.com/chethanp11/routing-optimizer) | Compare permitted assignments at the required final quality against the current application and the best fixed alternative. |
| Is the qualified plan worth implementing? | [Routing Decider](https://github.com/chethanp11/routing-decider) | Compare the execution benefit with implementation, evaluation and support costs over the remaining application life. |

```mermaid
flowchart TD
  A["Routing Optimizer · Compare eligible models"] --> B{"Final quality and service limits met?"}
  B -->|No| C["Keep the current setup or gather evidence"]
  B -->|Yes| D["Routing Decider · Assess the investment"]
  D --> E{"Do savings cover the extra work?"}
  E -->|Missing inputs| F["Complete the evidence"]
  E -->|No| G["Retain the simpler plan"]
  E -->|Yes| H["Consider a controlled pilot"]
```

Use either package independently. [Run the two-package walkthrough](https://github.com/chethanp11/routing-decider/blob/main/docs/HANDOFF.md#run-both-packages) to see how a one-point score loss changes a pilot recommendation to a hold. The search and the assessment price overlapping work. Never add their savings together.

## Quick start

Install from this repository with Python 3.10 or newer. The core package has no runtime dependencies. The examples run offline without API keys.

```sh
git clone https://github.com/chethanp11/routing-optimizer.git
cd routing-optimizer
python3 -m venv .venv
. .venv/bin/activate
python -m pip install .
routing-optimizer optimise --config examples/card_portfolio.json --compare 2000
```

On Windows, use `py -m venv .venv` and activate with `.venv\Scripts\Activate.ps1` in PowerShell. For the optional visual editor, follow the [Studio setup](docs/CONFIGURATION.md#local-workflow-studio).

### Read the result in Python

Run from the repository root after installation.

```python
from routing_optimizer import load_config, optimise

workflow = load_config("examples/card_portfolio.json")
report = optimise(workflow)

assert report["decision"] == "optimized_routing"
assert report["recommendation"]["monthly_usd"] == 660
assert report["recommendation"]["mapping"]["routine"] == ["Capable", "Small", "Small"]
assert report["recommendation"]["mapping"]["complex"] == ["Capable", "Capable", "Small"]
assert report["stage_analysis"]["analyse"]["penalty_if_locked"] == 0.024
assert report["cost_scope"] == "execution_only"
assert optimise(workflow, volume=2000)["decision"] == "optimized_routing"
```

### Read the recommendation

| Report field | What it tells you in this example |
| --- | --- |
| `recommendation.mapping` | Which model runs at each stage, in the order given by `stages` |
| `recommendation.costs_usd` | $810 of execution charges |
| `stage_analysis.analyse.penalty_if_locked` | Fixing analysis adds $0.024 per accepted answer after re-optimising the remaining stages |
| `excluded_legacy_costs` | Historical inputs excluded from ranking |
| `comparison.decision` | The best design after re-running the search at the second volume |

[Inspect the search evidence](docs/CONFIGURATION.md#reading-incomplete-searches) before relying on a bounded search. A budget-limited result may leave better assignments unexplored.

## How the search works

```mermaid
flowchart TD
    A["Eligible models and measured costs"] --> B["Build complete paths for each group"]
    B --> C{"Every group covered within limits?"}
    C -->|No| D["Review constraints and search budget"]
    C -->|Yes| E["Compare policies under the path cap"]
    E --> F["Fix one stage at a time and re-run"]
    F --> G["Review cost, assignments and search evidence"]
```

A **path** assigns one model to each active model stage. A **policy** gives each request group a path. In this example, eight possible sequences yield four eligible paths for routine work and two for investigations. Combining them leaves eight policies to compare. Two use a fixed sequence and six vary by group.

[Exact and bounded search](docs/ALGORITHM.md) · [Parallel workflows](docs/ALGORITHM.md#workflows-and-bounded-search) · [Architecture](docs/ARCHITECTURE.md)

## When a second path pays

The [worked comparison](docs/VISUALS.md#check-the-break-even-point) shows why a technical win at two different volumes can still lead to different investment decisions.

## Test the recommendation

Use these independent exercises to challenge different assumptions. Each has its own synthetic inputs.

| Question | Run from the checkout | What to look for |
|---|---|---|
| Can the team meet its deadline? | `routing-optimizer optimise --config examples/no_coverage.json` | Exit 2 and no policy when a required cohort fails |
| Do two paths capture most of the saving? | `python -m teaching.benchmark --scenario counterexample` | The two-path limit captures only 80% in this case |
| Can routing mistakes reverse the result? | `python scripts/review_evidence.py` | Six misclassified investigations change the decision |
| Does output quality hold up? | `python scripts/check_selection.py` | A one-point score drop removes the $81 monthly saving from the recommendation |
| Study rollback in a source-only exercise | `python scripts/check_lifecycle.py` | Independent approval, a capped trial and two rollback exercises |

### Why check the final answer?

The [matched-quality example](docs/PROFILING.md) uses a separate workload. The incumbent costs $324 a month and the candidate costs $243 in execution (the historical $258 includes $15 upkeep). Both runs have the same acceptance rate.

| Final score in the affected group | Forecast gain | Result |
| --- | ---: | --- |
| 90 → 90 | $81 | The sample supports a $81 saving |
| 90 → 89 | $81 | Retain the incumbent. The saving is withheld. |

Run `python scripts/check_selection.py`. The second result names `standard.score` as the failed check. Inspect scores by group before accepting an aggregate cost result.

## Assess your own workflow

1. **Supply the business inputs.** Identify eligible deployments and revisions, request groups, workload shares, execution rates and acceptance limits. Start with the [profile guide](docs/ASSESSMENT.md).
2. **Measure stage usage.** Collect token counts, charges and timings by stage and preceding model choices. You do not have to guess the tokens each stage will consume. See [profiling](docs/PROFILING.md).
3. **Compare like for like.** Freeze the incumbent and candidate before scoring held-out cases. Inspect quality, critical errors, coverage and latency for each group. Keep missing costs unknown and check `comparison.validated_savings_usd`.
4. **Decide whether to change.** Assess migration and testing effort in Routing Decider. [Reassess and rehearse](docs/LIFECYCLE.md) before considering any external rollout.

[Routing Decider](https://github.com/chethanp11/routing-decider) helps decide whether routing warrants a pilot. Routing Optimizer evaluates the specific stage assignments. Follow the [companion exchange](https://github.com/chethanp11/routing-decider/blob/main/docs/HANDOFF.md) to return a candidate for a matched pilot. The [cost bridge](docs/LIFECYCLE.md#cost-bridge) reconciles compatible inputs across the two packages. [Read the economics article](https://chethan-space.vercel.app/insights/when-is-a-second-model-worth-it).

## Documentation

| Start here | Use it to |
|---|---|
| [Visual guide](docs/VISUALS.md) | Find every diagram, check the decision boundary and inspect the quality gate |
| [Worked example](docs/WALKTHROUGH.md) | Follow one decision from stage eligibility to break-even |
| [CLI and Python reference](docs/REFERENCE.md) | Choose a command, inspect return values and handle failures |
| [Workflow assessment](docs/ASSESSMENT.md) · [Sample profile](docs/assessment.json) | Describe deployments, evidence sources, usage and costs |
| [Scenario and report formats](docs/CONFIGURATION.md) · [Studio](docs/CONFIGURATION.md#local-workflow-studio) | Configure scenarios, graph paths and the local editor |

| Verify a decision | Use it to |
|---|---|
| [Profiling and matched quality](docs/PROFILING.md) | Measure stage demand and grade final outputs |
| [Evaluation and replay](docs/EVALUATION.md) | Reproduce experiments, failures and uncertainty checks |
| [Monitoring exports](docs/EXPORTS.md) | Map sanitised Langfuse or LangSmith records and inspect drift |
| [Change impact and retesting](docs/RETEST.md) | Identify affected tests and price a policy change |
| [Approved path resolution](docs/RESOLUTION.md) | Check version pins, eligibility and fallback limits |
| [Source-only teaching exercise](docs/LIFECYCLE.md) | Rehearse independent review, shadow traffic, canary and recovery |

| Understand and maintain the project | Use it to |
|---|---|
| [Algorithm](docs/ALGORITHM.md) · [Architecture](docs/ARCHITECTURE.md) | Understand ranking, accounting, complexity and component boundaries |
| [Research and limitations](docs/RESEARCH.md) | Evaluate the hypotheses, baselines and counterexamples |
| [Delivery history](docs/BACKLOG.md) · [Changelog](CHANGELOG.md) | Trace requirements, changes and migration notes |
| [Contributing](CONTRIBUTING.md) · [Security](SECURITY.md) | Run checks, propose a change or report a concern privately |

## Contributing

[Open an issue](https://github.com/chethanp11/routing-optimizer/issues) with a minimal synthetic example or follow the [contribution guide](CONTRIBUTING.md). Keep prompts, customer data, private traces and credentials out of public reports. See [security guidance](SECURITY.md) for sensitive concerns.

## Licence and ecosystem

**Routing Optimizer is open source under the [MIT License](LICENSE).** Include the copyright and permission notice when redistributing the software or substantial portions. The [package metadata](pyproject.toml) identifies the licence as `MIT`.

| Component | Role | Upstream terms |
| --- | --- | --- |
| [Python](https://www.python.org/) | Interpreter for the offline package, version 3.10 or newer | [PSF licence and notices](https://docs.python.org/3/license.html) |
| [Playwright for Python](https://github.com/microsoft/playwright-python) | Browser automation tests for [Studio](docs/CONFIGURATION.md#local-workflow-studio) via `.[studio]` | [Apache 2.0](https://github.com/microsoft/playwright-python/blob/main/LICENSE) |
| [FastAPI](https://fastapi.tiangolo.com/) | External reference for teams building their own web API. No server or FastAPI dependency is included. | [MIT](https://github.com/fastapi/fastapi/blob/master/LICENSE) |

These upstream terms apply to their respective projects. Check the notices for any additional components you distribute.
