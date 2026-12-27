# Architecture and design choices

[Home](../README.md) · [Search details](ALGORITHM.md) · [Release plan](BACKLOG.md)

```mermaid
flowchart TD
  J["Scenario JSON"] --> V["Validate IDs, units and eligibility"]
  V --> S["Simulate complete paths"]
  S --> Q{"All cohorts covered?"}
  Q -->|No| F["Explain infeasibility"]
  Q -->|Yes| M["Enumerate cohort mappings"]
  M --> K{"Any policy within the cap?"}
  K -->|No| F
  K -->|Yes| A["Account for shared costs"]
  A --> B["Baseline and path-count winners"]
  A --> L["Re-optimise with each stage fixed"]
  L --> D["Decision report"]
  B --> D
  D --> P["Proposed policy for review"]
```

| Boundary | Responsibility |
|---|---|
| [simulation.py](../src/routepathopt/simulation.py) | Duplicate-safe JSON, validation, eligibility, reserves, outcome filtering and diagnostics |
| [optimise.py](../src/routepathopt/optimise.py) | Costs, exact search, locked-stage comparisons, crossover and proposal |
| [__main__.py](../src/routepathopt/__main__.py) | Local input, volume overrides and optional report or policy export |

## Decision records

1. **Enumerate first.** A bounded exact solver gives future approximation methods a reference. Exceeding the budget fails explicitly.
2. **Use whole-path evidence.** A weak handoff can reverse the result even if both models pass standalone checks. Store an expected complete outcome per path rather than multiply individual accuracy estimates.
3. **Keep the dispatcher outside the optimiser.** An observable group is an input. A model failure during execution needs runtime handling in a later release. The MVP models a known outage only.
4. **Preserve the assessment boundary.** Keep the assessment toolkit and simulator independent. Record assumptions manually until an exchange contract is agreed. The public walkthrough contains synthetic outputs only.
5. **Install from GitHub.** The source and example data are public. Package registry uploads are disabled in packaging metadata. Use a local checkout for your own scenarios and keep proprietary inputs out of commits and issue reports.

## Future operational boundary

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

This second diagram is a future design. Logged outcomes alone cannot establish how an untried path would have performed. Replay must suppress side effects.
