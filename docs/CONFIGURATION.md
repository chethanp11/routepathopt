# Scenario and report contracts

[Home](../README.md) · [Complete input](../examples/card_portfolio.json) · [Full-path overrides](../examples/handoff.json)

Use JSON with schema `routepathopt/1`. Extra keys, duplicate object keys, non-finite values, booleans in numeric fields and unknown model IDs are errors. Use simple identifiers starting with an ASCII letter, up to 64 letters, digits, underscores or hyphens. Numeric inputs are nonnegative and at most 10¹², with reduced denominators at most 10¹². Rates are fractions from 0 to 1.

| Field | Meaning |
|---|---|
| volume | Positive whole monthly requests. Override with --volume |
| models | 1–64 named models, each with usd per call and expected ms per call |
| stages | Ordered list of 1–32 unique id and models allow-lists. List only capable, permitted models |
| cohorts | 1–64 observable request groups. All groups must be served |
| max_paths | Optional positive cap on distinct paths used. Defaults to cohort count |
| costs | Five mandatory USD charges. See [accounting](ALGORITHM.md) |

## Each cohort

- **weight** is a positive integer. We divide by the sum of weights.
- **allowed** narrows the stage allow-lists. Use an empty object to inherit all stage choices.
- **limits** specifies min_acceptance, min_coverage, max_critical_error and max_ms. All boundaries are inclusive.
- **default** supplies end-to-end outcomes for every eligible sequence without a specific override. **overrides** is an optional array of unique complete path and outcome pairs. Path arrays follow stage order. Overrides must match an eligible path in this scenario.
- **outages** lists unavailable model IDs. **reserves** optionally maps a stage to a single explicitly authorised substitute for that cohort outside its primary pool. It must exist in models. With all primaries offline, use this reserve only if available. An outage is known before enumeration. A reserve never competes on price or bypasses an outcome failure. Review overrides whenever the available paths change.

A full outcome specifies **acceptance** (delivered and accepted per incoming request), **coverage** (delivered fraction), **critical_error** (critical failures per request), **rework** (expected additional USD per request including retries or review) and **extra_ms** (expected added delay). Acceptance must be positive to qualify, cannot exceed coverage and is mutually exclusive with critical error. Correct holds can reduce coverage. The tool never treats them as delivered answers. Use synthetic aggregates only.

## Reading the output

Both commands produce schema `routepathopt-report/1` with synthetic provenance, ordered stages, effective monthly volume, search counts, decision and diagnostics. The initial path and mapping counts precede cohort restrictions and outage substitutions. Individual failed checks can overlap. A cap may rule out every mapping even when every cohort has a passing path.

**simulate** shows the baseline comparison. **optimise** adds a winner, stage analysis, a proposal and the cheapest policy per achievable path count. A baseline is null if unavailable. A null lock penalty means no solution with that stage fixed. A null crossover means one side is absent. A second volume is solved independently under comparison. The primary case determines exit status. Check comparison.decision separately.

The proposal uses `routepathopt-policy/1` with ordered stages and cohort-to-path arrays. Unseen groups require review. Treat this as a design for a pilot. It carries neither runtime authority nor evidence of provider performance.
