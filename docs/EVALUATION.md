# Reproducing the checks

[Home](../README.md) · [Tests](../tests/test_routepathopt.py) · [Example](WALKTHROUGH.md)

Run `python -m unittest discover -s tests -v` after installing the package. The offline suite requires no service accounts or keys. CI runs the installed distribution on Python 3.10 and 3.12.

| Check | Evidence expected |
|---|---|
| High and low volume | $740 and $180 winners. Break-even at 3,334 requests |
| Exact tie | The $240 fee fixture retains the fixed assignment |
| Oracle | Independent integer-cent enumeration of 64 raw mappings for each of 40 seeded price schedules |
| Cost attribution | Shared checks charged once, fees and request overhead reconciled |
| Interactions | Two jointly useful switches can survive when either alone fails |
| Constraints | Missing coverage, delay, critical errors or insufficient acceptance can block a policy |
| Outage | Use the explicitly eligible reserve and fail if it too is offline |
| Search bounds | Reject oversized enumerations without issuing a partial result |
| CLI | JSON round trip, sensitivity, malformed settings and failure status |

Keep the volume and workload weights identical across strategies. Synthetic examples validate accounting and decision logic. They do not demonstrate generalisation or production quality. Do not treat task success, coverage and acceptance as interchangeable.

## Future pilot protocol

Pre-register a quality floor per cohort, critical checks, a latency target and a spending limit. Freeze independent held-out examples and available routing signals. Replay baseline and proposed paths on the same requests with external mutations disabled. Grade blind where possible. Report a paired uncertainty interval, outcomes gained and lost, total cost of correction, tail latency, misrouting and sample sizes. Defer when data is insufficient. Log evaluation spend separately from recurring production spend.

## Measuring an offline attempt

The [adapter contract](../src/routepathopt/evidence.py) uses `evaluation/1`.
Pass an ordered list of requests and a callable returning one outcome for
each request. The default examples and fake adapter require only Python.

```python
from routepathopt.evidence import Request, evaluate, fake

step = Request("card1", "analyse", "Small", "v1", "inputs1")
run = evaluate([step], fake("refusal"))
assert (run.status, run.micros, run.ms) == ("refusal", 100, 50)
```

A request names a case, stage, model (or tool ID), revision, input ID and
one-based attempt. Each outcome includes the request, terminal category,
total tokens, integer microdollars (1,000,000 per USD), elapsed milliseconds
and an optional response ID. Use zero tokens for a metered tool. The fake
supports `ok`, `refusal`, `timeout`, `unavailable` and `unmetered`. Missing
charges stay unknown even if a later attempt succeeds. A successful final
response with incomplete usage has status `unmetered`. These serial totals
describe supplied attempts, without retry scheduling or parallel timing.
A successful call says nothing about the quality of the final answer.
