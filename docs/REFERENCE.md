# Routing Optimizer reference

## CLI

| Command | Input and outcome |
| --- | --- |
| `routing-optimizer studio [--workspace PATH] [--no-browser] [--source URL]` | Start the private local workspace. Connect only an approved owner endpoint. |
| `routing-optimizer rank --config RUN [--output FILE]` | Supply scope and selection. Optional holdout and frozen fields are ignored. Exit 0 for a selection candidate. |
| `routing-optimizer nominate --config RUN [--output FILE]` | Supply the full [recording](WORKSPACE.md#evidence-contract). Exit 0 only for a qualified plan. |

Both batch commands print JSON by default. Exit 2 can mean invalid input or a diagnostic result. Inspect stderr and the status of any output. Use a new file per run. No CLI command deploys a policy.

## Python

```python
from routing_optimizer import Recorder, selection_report, nominate, validate

def review(recording):
    selection = selection_report(recording["scope"], recording["selection"])
    packet = validate(nominate(recording))
    return selection, packet["result"]["status"], packet["id"]
```

Use `Recorder(scope)` to collect observations from your application. Call `observe` for each case and plan, `freeze()` once before validation and `snapshot()` to export. See the [class and receipt fields](ENTRY.md#owner-evidence). Use `rank(scope, selection)` and `digest` for a manually frozen shortlist. The [adapter protocol](../src/routing_optimizer/owner.py) defines discovery and receipts.

## Troubleshooting

| Symptom | Action |
| --- | --- |
| Only a summary is available | [Inspect coverage](WORKSPACE.md#inspect-external-evidence). Obtain real stage observations to nominate a plan. |
| No eligible improvement | Check per-group acceptance and failed or missing attempts before changing any constraint. |
| An acknowledgement was lost | [Check the existing receipt](ENTRY.md#verify-the-billing-handoff) before sending again. |
| Old file or reader | Check [compatibility](WORKSPACE.md#version-compatibility). Never edit a digest or downgrade a schema. |

For the older `assess`, `simulate` and `optimise` commands see [offline profile compatibility](ASSESSMENT.md).
