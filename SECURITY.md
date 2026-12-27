# Security and data handling

[Documentation](README.md#documentation) · [Contributing](CONTRIBUTING.md)

## Report a sensitive issue

Do not post an exploit, credentials, private data or customer examples in a public issue. Check the repository’s [Security tab](https://github.com/chethanp11/routing-optimizer/security). If **Report a vulnerability** is available, use it to contact the maintainers privately. Otherwise request a private reporting channel from the maintainer without disclosing the issue publicly.

Include the commit, Python version, affected command or module, likely impact and a minimal, sanitised reproduction. Report issues against the current main branch when possible. This repository makes no maintenance commitment for older snapshots.

## Protect assessment data

| Boundary | Practice |
|---|---|
| Inputs | Use approved, local files. Replace case and deployment identifiers with opaque IDs. Keep prompts, responses and personal data outside the profile. |
| Reports | Store profiles, model prices, labour rates, exports and approval records outside the public checkout. Review everything before sharing. |
| Evidence | Obtain the trusted digest from an independent source. Matching a digest establishes consistency only. |
| Execution | Bundled examples use recorded or synthetic work. A custom adapter is executable code. Review it separately and enforce spending and retry limits outside the optimiser. |
| Decisions | The sandbox simulates distinct roles in one process. A proposal, example approval or successful rehearsal grants no production authority. |

See [trace preparation](docs/EXPORTS.md), [approved lookup](docs/RESOLUTION.md) and [sandbox limitations](docs/LIFECYCLE.md#compatibility-and-troubleshooting).
