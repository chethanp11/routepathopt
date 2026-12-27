# RoutePathOpt

**Routing Path Optimizer for agent workflows**

[![Offline checks](https://github.com/chethanp11/routepathopt/actions/workflows/test.yml/badge.svg?branch=main)](https://github.com/chethanp11/routepathopt/actions/workflows/test.yml) · **Python 3.10+** · [MIT licence](LICENSE) · [Documentation](#documentation) · [Contribute](CONTRIBUTING.md)

Which stage of a workflow needs a stronger model? When does the extra cost of routing outweigh the saving?

RoutePathOpt compares a single model, a fixed sequence of specialists and a small set of alternative paths. It shows **which model to use at each stage**, what each choice costs per accepted answer and when to stay with the current workflow.

[Try the interactive walkthrough](https://chethan-space.vercel.app/projects/routepathopt) · [Run the example](#quick-start) · [Assess your workflow](docs/ASSESSMENT.md) · [Rehearse a change](docs/LIFECYCLE.md)

## One stage changes the decision

A card portfolio team prepares routine summaries and investigates unusual changes. Both tasks need the same planning and drafting steps. Only the analysis step benefits from a different model.

```mermaid
flowchart LR
    P["Plan · Capable"] --> Q{"Request type"}
    Q -->|Routine| A["Analyse · Small"]
    Q -->|Investigation| B["Analyse · Capable"]
    A --> D["Draft · Small"]
    B --> D
```

| Monthly requests | Best fixed sequence | Two paths including upkeep | Decision |
|---:|---:|---:|---|
| 10,000 | $900 | $740 | Vary analysis and save $160 |
| 2,000 | $180 | $212 | Keep the fixed sequence and save $32 |

These figures come from the [synthetic card example](examples/card_portfolio.json). The extra path costs $80 a month to maintain. It first pays for itself at **3,334 requests** with this workload mix. [Check the arithmetic](docs/WALKTHROUGH.md#reconcile-the-bill).

> [!IMPORTANT]
> A cheaper forecast is a candidate for testing. Compare final outputs against your actual no-routing workflow on the same held-out cases. A proposal cannot activate a route or authorise spending.

## Quick start

Install from this repository with Python 3.10 or newer. The core package has no runtime dependencies. The examples run offline without API keys.

```sh
git clone https://github.com/chethanp11/routepathopt.git
cd routepathopt
python3 -m venv .venv
. .venv/bin/activate
python -m pip install .
routepathopt optimise --config examples/card_portfolio.json --compare 2000
```

On Windows, use `py -m venv .venv` and activate with `.venv\Scripts\Activate.ps1` in PowerShell. For the optional visual editor, follow the [Studio setup](docs/CONFIGURATION.md#local-workflow-studio).

### Read the result in Python

Run from the repository root after installation.

```python
from routepathopt import load_config, optimise

workflow = load_config("examples/card_portfolio.json")
report = optimise(workflow)

assert report["decision"] == "selective"
assert report["recommendation"]["monthly_usd"] == 740
assert report["recommendation"]["mapping"]["routine"] == ["Capable", "Small", "Small"]
assert report["break_even"]["first_cheaper_integer"] == 3334
assert optimise(workflow, volume=2000)["decision"] == "fixed"
```

Read `stage_analysis` to see the cost of fixing a stage. Check [search evidence](docs/CONFIGURATION.md#reading-incomplete-searches) before relying on a result from a bounded search.

## Test the recommendation

Use these independent exercises to challenge different assumptions. Each has its own synthetic inputs.

| Question | Run from the checkout | What to look for |
|---|---|---|
| Can the team meet its deadline? | `routepathopt optimise --config examples/no_coverage.json` | Exit 2 and no policy when a required cohort fails |
| Do two paths capture most of the saving? | `routepathopt benchmark --scenario counterexample` | The two-path limit captures only 80% in this case |
| Can routing mistakes reverse the result? | `python scripts/review_evidence.py` | Six misclassified investigations change the decision |
| Does output quality hold up? | `python scripts/check_selection.py` | A one-point score drop removes the $66 monthly saving from the recommendation |
| Can we reverse a change? | `python scripts/check_lifecycle.py` | Independent approval, a capped trial and two rollback exercises |

## Assess your own workflow

1. **Supply the business inputs.** Identify eligible deployments and revisions, request groups, workload shares, prices, operating costs and acceptance limits. Start with the [profile guide](docs/ASSESSMENT.md).
2. **Measure stage usage.** Collect token counts, charges and timings by stage and preceding model choices. You do not have to guess the tokens each stage will consume. See [profiling](docs/PROFILING.md).
3. **Compare like for like.** Freeze the incumbent and candidate before scoring held-out cases. Inspect quality, critical errors, coverage and latency for each group. Keep missing costs unknown and check `comparison.validated_savings_usd`.
4. **Decide whether to change.** Include migration and testing effort. [Reassess and rehearse](docs/LIFECYCLE.md) before considering any external rollout.

[RouteCostCheck](https://github.com/chethanp11/routecostcheck) helps decide whether routing warrants a pilot. RoutePathOpt evaluates the specific stage assignments. The [cost bridge](docs/LIFECYCLE.md#cost-bridge) reconciles compatible inputs across the two packages. [Read the economics article](https://chethan-space.vercel.app/insights/when-is-a-second-model-worth-it).

## Documentation

| Start here | Use it to |
|---|---|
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
| [End-to-end sandbox](docs/LIFECYCLE.md) | Rehearse independent review, shadow traffic, canary and recovery |

| Understand and maintain the project | Use it to |
|---|---|
| [Algorithm](docs/ALGORITHM.md) · [Architecture](docs/ARCHITECTURE.md) | Understand ranking, accounting, complexity and component boundaries |
| [Research and limitations](docs/RESEARCH.md) | Evaluate the hypotheses, baselines and counterexamples |
| [Delivery history](docs/BACKLOG.md) · [Changelog](CHANGELOG.md) | Trace requirements, changes and migration notes |
| [Contributing](CONTRIBUTING.md) · [Security](SECURITY.md) | Run checks, propose a change or report a concern privately |

## Contributing and licence

[Open an issue](https://github.com/chethanp11/routepathopt/issues) with a minimal synthetic example or follow the [contribution guide](CONTRIBUTING.md). Keep prompts, customer data, private traces and credentials out of public reports.

RoutePathOpt is open source under the [MIT License](LICENSE).
