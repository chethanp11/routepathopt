# Architecture and design choices

[Current workspace and handoff](WORKSPACE.md) · Use `nominate` to compare measured execution alone. The scenario and profile APIs below remain separate.

[Documentation](../README.md#documentation) · [Search details](ALGORITHM.md) · [Delivery history](BACKLOG.md)

## Component map

| Decision | Modules | Contract |
|---|---|---|
| What did each stage consume? | [Profiling](../src/routing_optimizer/profiling.py), [metering](../src/routing_optimizer/metering.py) | Versioned observations by stage, deployment and preceding choices |
| What should we test? | [Assessment](../src/routing_optimizer/assessment.py), [search](../src/routing_optimizer/optimise.py) | Feasible assignments and search evidence |
| Does it beat the incumbent? | [Comparison](../src/routing_optimizer/comparison.py), [reassessment](../src/routing_optimizer/reassessment.py) | Paired quality and a read-only decision |
| Does the change merit a trial? | [Release](../src/routing_optimizer/release.py), [sandbox](../src/routing_optimizer/sandbox.py) | Independent approval, replay, capped traffic and rollback |
| Which path is approved? | [Resolver](../src/routing_optimizer/resolver.py) | Ordered instructions or a hold for review |

## Search and decision flow

```mermaid
flowchart TD
  Profile["User assessment"] --> Pin["Pin inputs, dates and attempts"]
  Pin --> G{"Complete selection evidence?"}
  G -->|No| I["Keep partial metrics and withhold proposal"]
  G -->|Yes| V
  J["Legacy simulation"] --> V["Validate IDs, units and eligibility"]
  V --> S["Simulate complete paths"]
  S --> Q{"All cohorts covered?"}
  Q -->|No| E{"Proven constraint or complete search?"}
  E -->|Yes| F["Explain infeasibility"]
  E -->|No| U["Inconclusive. Seek more evidence"]
  Q -->|Yes| M["Enumerate cohort mappings"]
  M --> N["Count execution shapes and model choices"]
  N --> K{"Any policy within caps on the selected basis?"}
  K -->|No| E
  K -->|Yes| A["Account for shared costs"]
  A --> B["Baseline and path-count winners"]
  A --> L["Re-optimise with each stage fixed"]
  L --> T["Label evidence for locks, caps and baselines"]
  B --> T
  T --> D["Decision report"]
  D --> P["Proposed policy for review"]
```

| Boundary | Responsibility |
|---|---|
| [simulation.py](../src/routing_optimizer/simulation.py) | Duplicate-safe JSON, validation, eligibility, reserves, outcome filtering and diagnostics |
| [optimise.py](../src/routing_optimizer/optimise.py) | Costs, exact search, locked-stage comparisons, crossover and proposal |
| [__main__.py](../src/routing_optimizer/__main__.py) | Local input, volume overrides and optional report or policy export |
| [evidence.py](../src/routing_optimizer/evidence.py) | Versioned attempts and a deterministic offline adapter |
| [replay.py](../src/routing_optimizer/replay.py) | Check ordered attempts and reproduce serial handoffs in memory |
| [manifest.py](../src/routing_optimizer/manifest.py) | Require compatible experiment revisions before replay |

The [paired benchmark](EVALUATION.md#paired-offline-benchmark) connects
[case partitions](../src/routing_optimizer/partitions.py), the
[experiment budget](../src/routing_optimizer/budget.py) and
[recorded card responses](../teaching/cards.py) to the optimiser.
[Portfolio accounting](../src/routing_optimizer/portfolio.py) computes the
[held-out comparison](RESEARCH.md#how-much-does-a-second-path-buy)
after selection. No external provider or runtime policy is involved.

See [the replay flow and its limits](EVALUATION.md#pin-the-experiment-before-reusing-evidence).

## Decision records

1. **Enumerate first.** A bounded exact solver gives future approximation methods a reference. Exceeding the budget fails explicitly.
2. **Use whole-path evidence.** A weak handoff can reverse the result even if both models pass standalone checks. Store an expected complete outcome per path rather than multiply individual accuracy estimates.
3. **Keep the dispatcher outside the optimiser.** An observable group is an input. The solver can model known outages. The [resolver](RESOLUTION.md) separately rehearses bounded responses to reported failures. The caller controls execution.
4. **Preserve the assessment boundary.** Keep Routing Decider and Routing Optimizer independent. Use the [cost bridge](LIFECYCLE.md#cost-bridge) to reconcile matching ledgers. Keep grading and timing evidence separate. The public walkthrough contains synthetic outputs only.
5. **Install from GitHub.** Access follows repository visibility. The release workflow only builds and checks archives. Registry publication needs a separate owner decision. Use a local checkout for your own scenarios and keep proprietary inputs out of commits and issue reports.

## Sandbox operating boundary

```mermaid
flowchart TD
  A["Approved policy"] --> B["Run one path"]
  B --> C["Sanitised metrics"]
  C --> D["Offline comparison"]
  E["Matched evaluation cases"] --> D
  D --> F{"Independent replay and approval"}
  F -->|Keep| A
  F -->|Pilot| G["Versioned canary"]
  G -->|Regression| A
  G -->|Pass| H["Promote new policy"]
```

The [lifecycle rehearsal](LIFECYCLE.md) exercises this sequence with generated traffic and independent sandbox decisions. Logged outcomes alone cannot establish how an untried path would have performed. Replay must suppress side effects.

## Release rehearsal

Use a clean checkout and Python 3.10 or 3.12. From the Routing Optimizer root, build the companion wheel in a separate directory. The [workflow](../.github/workflows/test.yml) records the companion revision used in CI.

```sh
python -m pip install 'setuptools>=77.0.3' wheel
python -m pip wheel ../routing-decider --no-deps -w ../companion-wheels
python scripts/rehearse.py ../companion-wheels/routing_decider-*.whl
```

Use one wheel in the output directory. On shells without wildcard expansion pass its exact filename.

The script builds a wheel from the source archive, checks metadata and contents,
and runs both commands from a temporary environment. See CI for the pinned
companion version. No credentials or uploads are needed.

Before any registry release, confirm ownership and availability of the normalised
name at [PyPI](https://pypi.org/project/routing-optimizer/), verify the [MIT notice](../LICENSE)
in the source and wheel, review README links and metadata against the intended tag,
and choose a new unused version. A missing project page does not reserve a name.
The rehearsal checks the wheel’s SPDX expression and the exact licence text in both archives. If checks
fail, discard the build and fix it before tagging. For a bad published build,
pin the previous known-good version, review yanking and issue a corrected
version. Never reuse a published version.


## Assessment boundaries

The API, assess command and Studio share [one input and cost flow](ASSESSMENT.md). A declared calibration sample can supply model-level elapsed time and per-call cost. Whole-path quality still needs supplied or measured cohort outcomes. Held-out results cannot train the policy. Additional lifecycle costs are compared after selection. Neither the experiment ledger nor a saved proposal can dispatch a call.

## From evidence to a review decision

```mermaid
flowchart TD
  A["Frozen partition"] --> B["Selection cases"]
  B --> C["Compare evaluation allocations"]
  C --> D{"Approved batch and enforceable limits?"}
  D -->|No| E["Dry run only"]
  D -->|Yes| F["Caller adapter with capped calls"]
  A --> H["Held-out cases"]
  H --> I["Import approved trace fields"]
  I --> J{"Same cases and frozen responses?"}
  J -->|No| K["Gather evidence"]
  J -->|Yes| L["Replay recorded outcomes"]
  L --> M["Account for predicted routes"]
  M --> N["Check each true cohort"]
  N -->|Gaps| K
  N -->|Breach| O["Retain fixed design"]
  N -->|Supported| P["Submit comparison for review"]
```

The two branches have separate entry points. Allocation cannot dispatch. The optional trial boundary never receives held-out data from the allocator. Users own the partition and must prevent overlap when building a batch. Historical replay accepts no adapter. Review results have no deployment authority.

| Entry point | Responsibility |
|---|---|
| [allocation.allocate](../src/routing_optimizer/allocation.py) | Rank selection pairs under a fixed budget and compare a uniform control |
| [trial.trial](../src/routing_optimizer/trial.py) | Preview costs and gate an independently supplied, capped adapter |
| [history.import_traces](../src/routing_optimizer/history.py) | Accept only the documented projection and approved identifiers |
| [coverage.coverage](../src/routing_optimizer/coverage.py) | Identify incomplete observations and unsupported alternatives |
| [historical_replay.matched_replay](../src/routing_optimizer/historical_replay.py) | Join equivalent cases and validate response snapshots in memory |
| [classification.classify](../src/routing_optimizer/classification.py) | Charge incorrect predictions to the independently labelled cohort |
| [uncertainty.paired_review](../src/routing_optimizer/uncertainty.py) | Quantify matched uncertainty and veto unsupported decisions |


## From a shortlist to approved lookup

[Profiling and quality comparison](PROFILING.md) feed a review decision. The [runtime resolver](RESOLUTION.md) loads a separate, externally approved artefact. Neither a successful assessment nor a proposed policy can activate runtime behaviour. Local [trace projections and window checks](EXPORTS.md) can flag missing evidence. [Change and retest planning](RETEST.md) estimates the additional work before any later decision.

---

[All guides](../README.md#documentation) · [Visual guide](VISUALS.md) · [Troubleshooting](REFERENCE.md#troubleshooting)
