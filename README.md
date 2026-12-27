# RoutePathOpt – Routing Path Optimizer

**Which stage earns a second model?** RoutePathOpt is an offline Python package for choosing model assignments in small sequences and branching workflows. Exact search finds the lowest cost per accepted answer under your assumptions and shows what changes if each stage must stay fixed.

[Interactive walkthrough](https://chethan-space.vercel.app/projects/routepathopt) · [Worked example](docs/WALKTHROUGH.md) · [Input reference](docs/CONFIGURATION.md) · [Algorithm](docs/ALGORITHM.md) · [Tests](docs/EVALUATION.md) · [Sprint backlog](docs/BACKLOG.md)

## Two Python packages for model routing

| Question | Package | Result |
| --- | --- | --- |
| Is routing worth a pilot? | [RouteCostCheck](https://github.com/chethanp11/routecostcheck) (`routecostcheck`) | Compare one model, fixed specialists and selective routing on cost, quality and payback. |
| Where should models change? | **RoutePathOpt** (`routepathopt`) | Identify the lowest-cost eligible paths and the impact of keeping each stage fixed. |

## Assess your own workflow

After [installation](#run-from-a-clean-checkout), run `routepathopt assess --config my-profile.json` or call `routepathopt.assess("my-profile.json")`. Studio opens with an empty assessment. Use the [profile guide and flow diagram](docs/ASSESSMENT.md) to specify your deployments, eligibility, outcomes, workload, limits and prices. A missing rate can leave timing visible while blocking a recommendation. Policy thresholds always come from you.

Inspect **stage_analysis** for each model choice, **metering** for recorded calls and **economics** for supplemental setup and running costs. The path search compares workflow cost per accepted answer. Extra operating costs can change which design has lower total spend. A proposal never activates routing.

To try the format offline, run `routepathopt assess --config docs/assessment.json`. This [synthetic four-stage example](docs/assessment.json) uses two deployment IDs. Keep its example label until you have replaced the sample inputs. The separate benchmark command replays only the bundled synthetic cards.

## Do the savings survive a matched quality test?

You can measure token usage during a test without estimating tokens per stage. Supply your deployments, representative selection cases and prices. The [profiling guide](docs/PROFILING.md) explains how to use recorded attempts or a capped synthetic runner and how to freeze the actual no-routing workflow before testing the candidate.

Run `python scripts/check_selection.py` after installation. The same synthetic cost difference appears twice. Matching final-output scores qualify a $66 monthly saving. A one-point drop for routine work with the same pass rate retains the incumbent and withholds the saving. Use `comparison.validated_savings_usd` for a matched result. The ordinary scenario forecast is a shortlist only.

| To do this | Start here |
|---|---|
| Import approved local Langfuse or LangSmith projections and compare windows | [Trace evidence](docs/EXPORTS.md) |
| Rehearse an externally approved route or reserve | [Resolver and fault checks](docs/RESOLUTION.md) |
| Inspect tariff changes, affected tests and ongoing costs | [Retest planning](docs/RETEST.md) |
| Reassess a proposal, replay it, rehearse a trial and restore the previous policy | [End-to-end sandbox guide](docs/LIFECYCLE.md) |

## Would the selected paths survive real routing errors?

Run `python scripts/review_evidence.py` from an installed checkout. In this synthetic comparison of 100 requests, six investigations routed as routine reverse the apparent saving. Missing evidence can also change the conclusion. Use the [rehearsal and arithmetic](docs/EVALUATION.md#rehearse-the-evidence-decision), [data flow](docs/ARCHITECTURE.md#from-evidence-to-a-review-decision) and [paired review rules](docs/RESEARCH.md#matched-uncertainty-review) to inspect how it works.

The new checks are Python APIs. Use them after selecting paths. Supply your own evaluation rules, sanitised trace projection, frozen responses and prices. The [optional trial boundary](docs/EVALUATION.md#optional-trial-boundary) defaults to a dry run. The walkthrough runs entirely offline.

## One workload, two decisions

An analyst needs either a routine card spending summary or an investigation into the groups driving a change. In this example, both requests need Capable for planning. Only investigations require it for analysis. Small can draft both.

| Monthly requests | Best fixed | Best two paths, including $80 upkeep | Recommendation |
|---:|---:|---:|---|
| 10,000 | $900 | $740 | Switch only at analysis |
| 2,000 | $180 | $212 | Stay fixed |

These are synthetic arithmetic fixtures. No provider calls, model downloads or credentials are needed. The simulator assumes an observable request type. It has no evidence of real model quality.

```mermaid
flowchart LR
  P["Plan · Capable"] --> R["Routine · analyse with Small"]
  P --> C["Complex · analyse with Capable"]
  R --> D["Draft · Small"]
  C --> D
```

## How many paths are worth maintaining?

Run `routepathopt benchmark` after installation. In the bundled synthetic
workload, two paths capture 96% of the variable savings and a third saves
only another $20 per month after upkeep. Change the mix with
`routepathopt benchmark --scenario counterexample` and the same two-path
limit captures 80%. Lower the volume with `routepathopt benchmark --volume 1000`
and fixed specialists cost less. These examples test an economic hypothesis.
They use no live models and demonstrate no realised savings.

[Compare the strategies](docs/RESEARCH.md#how-much-does-a-second-path-buy)
· [Run the paired evaluation](docs/EVALUATION.md#paired-offline-benchmark)
· [Inspect the case matrix](src/routepathopt/fixtures/cards.json)

## Can I trust the comparison?

- **Check what changed.** A calculation required only for complex requests can create two execution shapes with a single model choice. [Graph caps and fees](docs/CONFIGURATION.md#graph-path-accounting-and-migration) now count routing choices by default.
- **Check what was searched.** A narrow search can miss a cheaper fixed design. Read the [evidence status](docs/CONFIGURATION.md#reading-incomplete-searches) before accepting another path.
- **Reproduce a failure.** [Replay a recorded card decision](docs/EVALUATION.md#replay-a-handoff-failure) where the total is right but the group breakdown disappears. The Python replay API checks version pins and requires no live calls.

## Run from a clean checkout

Use Python 3.10 or newer and install from this repository. PyPI publication is planned. For now, install from the checkout below.

```sh
git clone https://github.com/chethanp11/routepathopt.git
cd routepathopt
python3 -m venv .venv
. .venv/bin/activate
python -m pip install .
python -m unittest discover -s tests -v
routepathopt simulate --config examples/card_portfolio.json
mkdir -p results
routepathopt optimise --config examples/card_portfolio.json --compare 2000 \
  --output results/report.json --policy results/proposal.json
```

The build uses setuptools. If its build dependencies are already installed, use `python -m pip install --no-build-isolation --no-deps .` offline. To skip installation entirely, use `PYTHONPATH=src python3 -m routepathopt optimise --config examples/card_portfolio.json`. For Windows, activate with `.venv\Scripts\activate` and put the final command on one line.

Read `recommendation`, `stage_analysis`, `break_even` and `comparison` in the report. The policy file contains only the first scenario and must be a new file. The report can be overwritten. A proposal never activates an application.

```python
from routepathopt import load_config, optimise

case = load_config("examples/card_portfolio.json")
report = optimise(case)
assert report["recommendation"]["monthly_usd"] == 740
assert report["decision"] == "selective"
assert optimise(case, volume=2000)["decision"] == "fixed"
```

## Try a failure

```sh
routepathopt optimise --config examples/no_coverage.json
```

Expect exit 2, an infeasible decision, a null policy and failed latency checks. No compliant investigation fits in 600 ms. Invalid inputs also exit 2 with a diagnostic on stderr. Start any integration by checking the exit code.

## Where it fits

[RouteCostCheck](https://chethan-space.vercel.app/frameworks/routecostcheck) compares strategies and asks whether a pilot is worth funding. RoutePathOpt searches across multiple stages and quantifies the cost of removing each choice. The two tools use separate input formats. See [the economics article](https://chethan-space.vercel.app/insights/when-is-a-second-model-worth-it).

The MVP compares single models, fixed specialists and variable assignments. Selection is exact only inside the specified finite search. Live inference, automatic classification, production deployment and continuous learning are outside this release. See [architecture and decisions](docs/ARCHITECTURE.md) and [related work](docs/RESEARCH.md).

## Local workflow editor

Install the optional studio with `python -m pip install '.[studio]'`, then
`playwright install chromium` and `routepathopt studio`. No server is needed.
[Explore the controls and local file formats](docs/CONFIGURATION.md#local-workflow-studio).
