# Delivery history and roadmap

[Documentation](../README.md#documentation) · [Changelog](../CHANGELOG.md) · [Product backlog](https://github.com/chethanp11/routing-optimizer/issues/11)

The three delivery sprints completed 29 development stories. This page records that milestone. For current work see [open issues](https://github.com/chethanp11/routing-optimizer/issues?q=is%3Aissue+is%3Aopen).

## Delivery evidence

| Milestone | Reproduce | Verified build |
|---|---|---|
| Evidence and selection | [Evaluation](EVALUATION.md) | [Sprint 1 checks](https://github.com/chethanp11/routing-optimizer/actions/runs/52055051240) |
| Measurement and quality | [Profiling](PROFILING.md) | [Sprint 2 checks](https://github.com/chethanp11/routing-optimizer/actions/runs/52058585897) |
| Independent review and recovery | [Sandbox exercise](LIFECYCLE.md) | [Sprint 3 checks](https://github.com/chethanp11/routing-optimizer/actions/runs/52060172004) |

## Story groups

Use [GitHub Issues](https://github.com/chethanp11/routing-optimizer/issues?q=is%3Aissue) for live status, acceptance criteria and dependencies. The original ten sprint goals below remain traceable review groups. The delivery plan covers the original 25 open stories and four additional profiling and quality stories. Planning issues are counted separately.

| Delivery sprint | Stories | Exit demonstration |
|---|---|---|
| 1 · Evidence and selection | #73, #36, #38, #41, #42, #43, #46, #47 | Verify conditional search, compare spending plans, replay matched cases and expose a reversal or insufficient evidence. Review #5 and #6. |
| 2 · Matched quality and approved resolution | #74, #75, #76, #77, #44, #45, #48, #49, #50, #51, #52, #53, #54 | Measure stage usage, validate matched final quality, import two export formats, detect drift, test approved resolution and bounded recovery, then estimate retesting costs. Review #7 and #8. |
| 3 · Review and recovery | #55, #56, #57, #58, #59, #60, #61, #72 | Reassess changes without activation, rehearse independent approval and rollback in a sandbox and reconcile the Routing Optimizer side of the bridge. Review #9 and #10. |

[Run the delivery sprint 3 walkthrough](LIFECYCLE.md) to check the proposal, replay, controlled trial, rollback and cost bridge.

The bridge is limited to the existing companion contract. Changes to Routing Decider itself are separate. The delivered scope covers the package and its sandbox walkthrough. Registry publication and live rollout remain independent decisions.

## Original planning milestones

The labels below preserve the original planning sequence. Check the [package metadata](../pyproject.toml) for the actual version.

| Sprint | Planning label | Sprint goal | Review evidence |
|---|---|---|---|
| [1](https://github.com/chethanp11/routing-optimizer/issues/1) | 0.1 | Model workflows and baselines | Demonstrate the card portfolio and a coverage failure |
| [2](https://github.com/chethanp11/routing-optimizer/issues/2) | 0.1 | Find and explain the exact routing policy | Reproduce the $740 vs $900 and $212 vs $180 fixtures in clean-start tests |
| [3](https://github.com/chethanp11/routing-optimizer/issues/3) | 1.0 | Scale the search and support branches | Compare with exact answers and report approximation gaps and budget spent |
| [4](https://github.com/chethanp11/routing-optimizer/issues/4) | 1.0 | Build the interactive workflow simulator | Prove UI and CLI parity and test keyboard and mobile layouts |
| [5](https://github.com/chethanp11/routing-optimizer/issues/5) | 2.0 | Benchmark model assignments with spend limits | Demonstrate offline replay and an optional approved provider trial |
| [6](https://github.com/chethanp11/routing-optimizer/issues/6) | 2.0 | Select portfolios under uncertainty | Report intervals, losses, gains and evidence gaps by cohort |
| [7](https://github.com/chethanp11/routing-optimizer/issues/7) | 2.0 | Learn from historical application traces | Report drift, coverage gaps and release impact |
| [8](https://github.com/chethanp11/routing-optimizer/issues/8) | 3.0 | Resolve approved paths at runtime | Measure overhead and test missing evidence and unavailable models |
| [9](https://github.com/chethanp11/routing-optimizer/issues/9) | 3.0 | Recommend policy revisions | Prove the job cannot activate a policy |
| [10](https://github.com/chethanp11/routing-optimizer/issues/10) | 3.0 | Demonstrate release and rollback | Publish integration notes and resilience results |

For each sprint, demonstrate a working example and a failure, reconcile the arithmetic against an independent baseline, update diagrams and limits, and link passing checks. Use synthetic data in this repository. Review external costs and data permissions before any provider trials. Package registry publication requires a separate decision.

---

[All guides](../README.md#documentation) · [Visual guide](VISUALS.md) · [Troubleshooting](REFERENCE.md#troubleshooting)
