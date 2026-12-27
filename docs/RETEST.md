# Review changes before switching

Use [changes.changes](../src/routepathopt/changes.py) on assumptions/1 snapshots. Supply the external approved fingerprint, comparable windows, source, configuration ID, shares summing to one, and deployment identities with versioned USD tariffs. Each tariff needs explicit selection, inclusive validity and a revision matching the deployment. Each of uncached, read, write, output and other has its own version, price and per (1, 1000 or 1000000). See [examples](../tests/test_changes.py). Keep the snapshots private.

Use absolute share and USD per single unit thresholds. New groups and changed configurations, deployments or revisions are material. A billing divisor change with identical unit price is visible in the snapshots but generates no event by itself. Missing or stale evidence is reported separately and is never copied forward. Save each returned event_id externally and pass processed IDs in seen to suppress duplicates. No approval, scheduling or mutation occurs.

## Impact and cost

Pass a change report, two versioned policies and an explicit validation plan to [retest.retest](../src/routepathopt/retest.py). Each path is an ordered sequence. A check ID represents a distinct test of the entire prefix, including assignment, revision, prompt, qualification and handoff. Reuse that ID across identical prefixes only. Changing an upstream dependency invalidates downstream checks. A price-only change can leave all functional checks reusable.

For each added, changed or retired check supply once. For every existing or proposed check supply current or proposal monthly validation work respectively. Each record requires runs and either direct fee_usd per run or hours by role per run times explicitly supplied rates. See [shared checks and cost reversal](../tests/test_retest.py). Use zero only if confirmed. Direct fees imply no estimate of hours. A missing rate can leave effort visible. Missing costs, snapshot gaps or an unknown allocation horizon withhold net savings.

Provide workflow monthly_usd excluding these checks and upkeep, non-overlapping upkeep_usd and expected accepted answers for each design at the same workload. Add recurring checks to both designs, then one-time validation divided by months to the proposal. Divide each by its own accepted count. Positive current minus proposed cost per accepted answer favours the proposal economically. Recheck quality before recommending a change. No policy is modified.
