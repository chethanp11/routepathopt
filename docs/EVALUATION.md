# Reproducing the checks

[Current workspace and handoff](WORKSPACE.md) · Use `nominate` to compare measured execution alone. The scenario and profile APIs below remain separate.

[Documentation](../README.md#documentation) · [Tests](../tests/test_routing_optimizer.py) · [Example](WALKTHROUGH.md)

## Pick a check

| Question | Reproduction |
|---|---|
| Is the calculation correct? | [Baseline checks](#baseline-checks) and [paired benchmarks](#paired-offline-benchmark) |
| Did the handoff or the evidence change? | [Handoff failure](#replay-a-handoff-failure) and [experiment pins](#pin-the-experiment-before-reusing-evidence) |
| Can an evaluation exceed its budget? | [Spend limits](#bound-evaluation-spend) and [trial boundary](#optional-trial-boundary) |
| Do the observations cover both workflows? | [Trace contract](#local-trace-projection-v1), [coverage](#evidence-coverage) and [matched replay](#matched-frozen-replay) |
| Does routing still pay with incorrect labels? | [Evidence decision](#rehearse-the-evidence-decision) |
| Can a reviewer stop a bad change? | [Independent replay and recovery](LIFECYCLE.md) |

## Baseline checks

Run `python -m unittest discover -s tests -v` after installing the package. The offline suite requires no service accounts or keys. CI runs the installed distribution on Python 3.10 and 3.12.

| Check | Evidence expected |
|---|---|
| High and low volume | $660 and $132 in execution at the two volumes |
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

The [adapter contract](../src/routing_optimizer/evidence.py) uses `evaluation/1`.
Pass an ordered list of requests and a callable returning one outcome for
each request. The default examples and fake adapter require only Python.

```python
from routing_optimizer.evidence import Request, evaluate
from teaching.fixture import fake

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

## Replay a handoff failure

Run `python -m unittest discover -s tests -p test_replay.py -v` from the
checkout after installation. Inspect the [recording](../tests/recordings/card_handoff.json)
and its [independent expected plan](../tests/test_replay.py).

The breakdown tool returns groups A and B contributing 60 and 40. Analysis
refuses once. The retry passes only the total of 100 to drafting. The final
answer is delivered but fails the completeness check. The five attempts
cost 40,000 + 20,000 + 1,000 + 10,000 + 10,000 = 81,000 microdollars
($0.081) and take 910 ms in sequence. This is one synthetic execution.

The `replay/1` format stores the case, ordered attempts, handoff, retry
and terminal decisions, status and final grade (true, false or null for ungraded). Response codes
such as `A60_B40` are the complete normalised result for this fixture.
The next stage consumes that code as its input ID. Store no raw transcripts.
Replaying reads the supplied string in memory. A missing, repeated,
reordered or incompatible event gives a gap with no grade or run. A
recorded failure is a valid observation. Replay reproduces the recorded
grade and cannot independently judge the response or infer an untried path.

## Pin the experiment before reusing evidence

Each frozen run embeds an [experiment/1 manifest](../src/routing_optimizer/manifest.py).
Supply an independent expected manifest and ordered plan when reading it.
The dataset, scenario, prompt, grader and price schedule must have immutable
revision IDs. Pin every model and tool as an ID and revision pair. Include
split IDs, an integer seed and the evaluation contract. Changing the order of
the pins has no effect. Changing a revision invalidates the comparison.

```python
from dataclasses import replace
from routing_optimizer.evidence import Request, evaluate
from teaching.fixture import fake
from routing_optimizer.manifest import Manifest
from routing_optimizer.replay import freeze, replay

pins = Manifest(dataset="cards-v1", scenario="routine-v2", prompt="summary-v3",
                models=(("Small", "v1"),), tools=(), grader="rubric-v1",
                prices="usd-v1", splits=("test-1",), seed=17)
plan = [Request("card1", "draft", "Small", "v1", "case1")]
observed = evaluate(plan, fake())
recording = freeze(pins, observed, grade=True)
assert replay(recording, pins, plan).run == observed
changed = replay(recording, replace(pins, prices="usd-v2"), plan)
assert changed.run is None and "prices" in changed.gap
```

A mismatch reports only field names. Recompute with fresh inputs before
comparing. The checksum detects accidental edits. The caller must ensure
that IDs refer to immutable artefacts and use only safe, synthetic codes.
The package cannot detect a price or prompt silently edited under the same ID.
Keep credentials, customer identifiers and raw text out of all fields.

```mermaid
flowchart TD
  A["Expected plan and version pins"] --> V{"Same experiment?"}
  B["Frozen decision"] --> V
  V -->|No| G["Evidence gap"]
  V -->|Yes| C{"Complete ordered attempts?"}
  C -->|No| G
  C -->|Yes| R["Replay responses and tool results in memory"]
  R --> D{"Handoffs, status and checksum consistent?"}
  D -->|No| G
  D -->|Yes| E["Inspect cost, time and final grade"]
```

A replay is separate from the optimiser. It cannot change a policy or
trigger calls. For a new comparison, [set the spend limit](#bound-evaluation-spend) before running the [paired benchmark](#paired-offline-benchmark).

## Bound evaluation spend

Use one [Budget](../src/routing_optimizer/budget.py) across all workers. Key each
maximum charge by kind, model or tool ID and revision. Include all retries
and grading. Limits and the ledger use integer microdollars. A separate
call limit applies even to zero-cost attempts.

```python
from routing_optimizer.budget import Budget, measure
from routing_optimizer.evidence import Request
from teaching.fixture import fake

limits = Budget(100, 2, {("model", "Small", "v1"): 100})
def assess(ledger):
    return ledger.call(Request("a", "draft", "Small", "v1", "input"), fake()).status

report = measure([("first", assess), ("next", assess)], limits)
assert report["untested"] == ["next"]
assert report["experiment"]["spent_micros"] == 100
```

Dispatch requires an explicit safe upper bound within both remaining caps.
Metered outcomes release any unused reservation. Unknown charges, including
unmetered timeouts, remain reserved. A partial case and every unstarted case
are listed as untested. Make no winner claim from a partial experiment.
A ceiling is a caller guarantee. If a meter exceeds it, record the actual
charge and halt further dispatch. Use the same ledger for the entire run.
This measures experiment effort separately from recurring workflow spend.

## Paired offline benchmark

After installation, run these commands in a fresh directory.

```sh
python -m teaching.benchmark --scenario base --output base.json
python -m teaching.benchmark --scenario handoff --output failures.json
python -m teaching.benchmark --max-usd 1 --max-calls 10
```

The last command deliberately stops with exit 2. Check `status`, `reason`,
`experiment` and `untested` before reading results. If selection stops early,
the held-out case IDs are listed separately. Existing outputs are protected.
The budget covers synthetic attempts and one $0.0005 review per distinct
case and path. Identical paths on the same case share a recording.
The limits apply to simulated charges. This command cannot call a provider.

The [card matrix](../teaching/fixtures/cards.json) freezes six path
columns for each of 18 invented cases. Each day contains two routine cases,
two breakdowns and two investigations. Day one qualifies paths, day two
selects assignments and day three tests them. Each stage must use an
eligible model. Every evaluated group requires complete answers, full
coverage and a 1,000 ms deadline. The sample is deliberately small.

The compact response codes expand into ordered synthetic attempts using
[the card adapter](../teaching/cards.py). F supplies both groups.
M drops them. R retries once after a billed timeout. T ends on timeout.
U has no grade. Grading sees only the answer code. The same rule requires
the total of 100 and contributions of 60 and 40. The recorded grade and
blind regrade must agree. A missing grade remains null in the recording.

Compare `strategies.fixed` and `strategies.selective` by case ID. In
`handoff`, b31 loses the two groups and r32 gains them. i31 times out and
i32 stays ungraded. Complex combines breakdowns and investigations.
Coverage counts delivered answers. The retry amount is already part of
attempt cost. A missing breakdown adds a separate $0.03 correction charge
without converting the failed grade to a pass. Reported times are serial.
A completed benchmark can still report insufficient evidence for a claim.

```mermaid
flowchart TD
  A["Freeze case groups"] --> B["Qualify on training cases"]
  B --> C["Select on separate cases"]
  C --> D["Freeze assignments"]
  D --> E{"Budget for next attempt or grade?"}
  E -->|No| F["List untested cases and stop"]
  E -->|Yes| G["Replay a held-out case"]
  G --> H["Grade without model IDs"]
  H -->|More cases| E
  H -->|Complete| I["Compare paired gains and losses"]
```

## Offline assessment checks

Run `python -m unittest discover -s tests -v` from the checkout after installation. Run `python scripts/check_studio.py` with the Studio extra and Chromium. All example prices and grades are synthetic.

| Check | Reproduction | Expected evidence |
|---|---|---|
| #68 | test_assessment.py | Changed prices invalidate pins. Zero, missing, excluded and disabled adjustments stay distinct. |
| #69 | test_metering.py | $0.02504 derived charge, 130 ms duration, 30 tokens/s. Missing retry cost prevents totals. |
| #67 | test_graph.py | Dispatched $0.04 and 450 ms survive unknown allowances. Explicit recovery yields $0.09 and 700 ms. |
| #70 | test_economics.py | Roles, partial bills, shared grading and operating cost reversal are separate from selection. |
| #71 | test_modes.py and check_studio.py | Empty input, two deployments, edits, fallback, export and reload across Python, CLI and local Studio. |

## Optional trial boundary

Use [trial(plan)](../src/routing_optimizer/trial.py) for a dry run. The [fake adapter example](../tests/test_trial.py) builds a dated synthetic batch. Inspect data_fields, intended calls, versions, per-call bounds, batch ceiling and limits. The bound uses the highest of the three input rates times gross input cap, plus capped output and other units. Every bucket needs an explicit rate. A changed batch needs fresh independent consent to its plan_id.

Execution additionally requires opt_in=True, that exact approval, local credentials and a caller-supplied adapter that enforces all caps before billing. It receives only the listed dispatch fields and a separate credential. The caller must verify the adapter actually enforces these caps, that dataset references resolve to immutable synthetic inputs, and obtain external approval before any paid trial. A plan fingerprint is a consistency check, not authentication. No provider SDK is bundled. A timeout preserves its reservation and stops the batch. Inspect per-attempt source to distinguish computed amounts from bills.

## Local trace projection v1

Use [import_traces](../src/routing_optimizer/history.py) with local text (a JSON array or a CSV with headers and lowercase JSON booleans), a trusted independent approved ID registry, a versioned model catalogue, dated tariffs and as_of. See [equivalence and privacy tests](../tests/test_history.py). Never derive the approval registry from real input rows. Remove prompts, personal data and credentials before export. Unexpected fields or unapproved IDs reject the batch without printing their values.

- Approved opaque IDs are workflow, case, cohort, path, policy, stage, stage_revision and context (a frozen pre-decision attribute key). Optional snapshot identifies a sanitised recorded response. Case IDs must stay stable across alternatives.
- Require split (train, selection or held_out), origin (observed, replayed or simulated), model key, revision, kind, status, attempt starting at 1, date, currency USD, clock relative_ms and unit count. Use a common relative clock per execution.
- Optional start_ms, first_ms, last_ms, end_ms, stream, gross input, read, write, output, other and one of billed_usd, flat_usd or tariff follow [metering rules](ASSESSMENT.md#attempt-ledger). Each rate specifies its own divisor. Empty CSV cells and JSON null are unknown. Record workflow grade, critical and delivered flags on the final event. Supply review_minutes per event and hourly_usd when applicable.
- Duplicate workflow/case/path/policy/stage/attempt keys collapse if identical. Conflicts are quarantined. Summary missing_grade counts rows, not failed cases. Invalid measurements or conflicts make the batch incomplete. Correct the export before using it for comparisons.

## Evidence coverage

[coverage](../src/routing_optimizer/coverage.py) takes a validated history, one workflow and split, the required cohorts, a path-to-policy-version mapping and the baseline key. It counts cases, not attempts. Metrics count sources separately, including missing observations. For parallel calls charge every attempt once and span earliest start to last end. Record human minutes once and explicit zero elsewhere. Mixed rate estimates remain separate from measured quality.

An untried alternative is unsupported. The replay list prioritises missing matches, simulations and gaps in grading. Only complete one-to-one observed case and context matches with direct bills, confirmed zero additional effort and grades can report a measured per-case spending difference. That difference covers recorded dispatch only. Named cost scopes, statistical checks and upkeep still matter for any decision. See [coverage tests](../tests/test_coverage.py).

## Matched frozen replay

[matched_replay](../src/routing_optimizer/historical_replay.py) accepts an expected history pin, frozen snapshots and a separately reviewed operation list per path and case. Match the same workflow, case, pre-decision cohort and context. Filter to held_out before joining. Use the union of cases on the two selected policy versions as denominator. Report excluded cases by reason. A missing response, unexpected operation or simulated alternative cannot establish a result.

Each expected list is ordered by stage ID then attempt and contains stage, stage revision, attempt number, kind, model and revision. Each snapshot supplies the pinned event fingerprint, status and an opaque response ID on success. Use unique IDs per response. The [offline test](../tests/test_historical_replay.py) constructs synthetic snapshots and fails on file or socket access. Supply independently frozen evidence for real comparisons. This runner verifies recorded responses and grades. It cannot generate a counterfactual or recompute output quality.

Historical observations remain in pairs for paired_review. Repricing uses separate dated assessment-format tariffs keyed by model and an explicit hourly_usd or null. Compare pricing_pin between runs. Unknown quantities or prices leave the hypothetical amount blank. There are no provider calls. Local compute expense remains unknown and replay_wall_ms never replaces original latency.

## Rehearse the evidence decision

Run `python scripts/review_evidence.py` from an installed checkout. The [demonstration](../scripts/review_evidence.py) builds synthetic records with the same shape as observed logs. All outcomes, labels, amounts and limits belong to this example. No provider, credentials or network access are required.

There are 50 routine requests and 50 investigations. At $0.10 each the fixed design costs $10. The candidate costs 50 × $0.05 plus 50 × $0.09, or $7. Classification costs another $0.20 and extra upkeep is $0.50 for this batch. With correct predictions the difference is $2.30. A mislabelled investigation saves $0.04 on inference and adds $0.10 correction plus one minute at $30/hour. Six mistakes consume $3.36. The candidate now costs $1.06 more, loses six grades and breaches the cohort latency limit.

The recorded pairs are evaluated before the separate prediction sensitivity test. `review_replay` preserves exclusions as a reason to seek evidence even if the surviving pairs look good. Removing one recorded response demonstrates that safeguard. The [integration tests](../tests/test_evidence_review.py) also remove a price, vary usage, reviewer effort and tariff independently, and stop a benchmark early. These examples test arithmetic and control flow. Real performance depends on representative, independently graded evidence.

---

[All guides](../README.md#documentation) · [Visual guide](VISUALS.md) · [Troubleshooting](REFERENCE.md#troubleshooting)
