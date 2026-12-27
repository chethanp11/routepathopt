# Review changes before switching

[Documentation](../README.md#documentation) · [Traffic windows](EXPORTS.md#compare-traffic-windows) · [Sandbox walkthrough](LIFECYCLE.md)

A lower price can change the ranking even if every existing functional check remains valid. A prompt change early in a workflow can require new evidence for every following stage. Evaluate these effects separately.

## Compare two snapshots

Use [changes](../src/routing_optimizer/changes.py) with two `assumptions/1` records and an independently supplied approved fingerprint. The [synthetic tests](../tests/test_changes.py) show how to build the records.

| Supply | Validation |
|---|---|
| Version, configuration, source and time window | Use comparable windows. The current window cannot end before the approved one. |
| Workload mix | Supply shares as fractions summing to one. A new cohort is material. |
| Deployment and tariff | Match revisions, confirm selection and cover the full window with inclusive USD tariff dates. |
| Usage categories | Give uncached input, cache read, cache write, output and other units separate versions and prices per 1, 1,000 or 1,000,000 units. |
| Thresholds | Use absolute share and USD per single unit. A change must exceed its threshold. Equivalent prices with different divisors are unchanged. |

Inspect `changes` and `gaps` independently. Missing or stale evidence cannot be carried forward. Save each issued `event_id` outside the package. Pass processed IDs in `seen` to suppress duplicates. The function never schedules tests or changes a policy.

## Impact and cost

Use [retest](../src/routing_optimizer/retest.py) with the change report, two versioned policies, validation plan, role rates and allocation horizon. A check covers the whole path prefix, including assignment, revision, prompt, qualification and handoff. Reuse an ID only for identical dependencies.

| Work | Charge it to |
|---|---|
| Add, change or retire a check | `once` |
| Maintain an incumbent check | `current` each month |
| Maintain a proposed check | `proposal` each month |

For each entry supply `runs` and either a direct `fee_usd` per run or `hours` by role per run with explicit hourly rates. A direct fee cannot establish hours. Use zero only when confirmed. See [shared checks and cost reversal](../tests/test_retest.py).

1. Start with each design’s monthly workflow cost, excluding validation and upkeep.
2. Add its own upkeep and recurring checks once. Add one-time validation divided by the declared months to the proposal.
3. Divide each result by its own expected accepted answers at the same workload.

A positive `net_saving_per_accepted` favours switching on cost. Missing prices, incomplete snapshot evidence or an unknown horizon can leave it null. Verify [matched quality](PROFILING.md#decide-at-matched-quality) before proposing a change. Keep any costs already included in the paired comparison out of the separate transition ledger.

## Reproduce the checks

```sh
python -m unittest discover -s tests -p test_changes.py -v
python -m unittest discover -s tests -p test_retest.py -v
python -m unittest discover -s tests -p test_reassessment.py -v
```

---

[All guides](../README.md#documentation) · [Visual guide](VISUALS.md) · [Troubleshooting](REFERENCE.md#troubleshooting)
