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
| Execution | Only connect an approved application adapter. Enforce spending and retry limits at the owner boundary. |
| Decisions | The application owner retains control of serving and deployment. No nomination authorises a rollout. |

See [trace preparation](docs/INTEGRATIONS.md), [receipt recovery](docs/ENTRY.md#verify-the-billing-handoff) and [troubleshooting](docs/REFERENCE.md#troubleshooting).
