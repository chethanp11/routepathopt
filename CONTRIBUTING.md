# Contributing to Routing Optimizer

[Documentation](README.md#documentation) · [Issues](https://github.com/chethanp11/routing-optimizer/issues) · [Security](SECURITY.md)

## Before you start

Search existing issues. For a bug, share a small synthetic workflow, Python version, exact command, expected result and observed result. For a change to routing logic, describe a decision that improves and a counterexample where the existing behaviour should remain.

Keep credentials, private profiles, commercial rates, prompts and raw traces out of issues and commits. Use the [security guidance](SECURITY.md) for sensitive reports.

## Development loop

Fork the repository and create a branch from `main`. From a checkout, use a virtual environment.

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -e .
python -m unittest discover -s tests -v
```

Use Python 3.10 or newer. CI checks 3.10 and 3.12. Keep the core package usable without optional integrations.

| When you change | Check locally |
|---|---|
| Search, cost or rejection rules | [Arithmetic walkthrough](docs/WALKTHROUGH.md) and the full unit suite |
| Measurement or quality | `python scripts/check_selection.py` and `python scripts/review_evidence.py` |
| Review, trial or rollback | `python scripts/check_lifecycle.py` |
| Studio | [Install Chromium](docs/CONFIGURATION.md#local-workflow-studio), then run `python scripts/check_studio.py` |
| Packaging or companion integration | [Build and rehearse both wheels](docs/ARCHITECTURE.md#release-rehearsal) |
| Guides or examples | `python -m unittest discover -s tests -p test_documentation.py -v` |

## Keep documentation maintainable

- Start a guide with the decision it supports, a link back to the [documentation index](README.md#documentation) and a runnable example or input contract.
- Link each Markdown guide directly from the README. Keep detailed schemas and calculations in one authoritative guide. Link back to it from other guides.
- Use relative links and stable headings. Use tables for comparisons and Mermaid for decisions or sequences. Keep diagrams readable on a narrow screen.
- Use a fenced `python` block only for self-contained, offline examples. The test suite runs these as code. Use a `text` fence for pseudocode.
- Label synthetic values. Show missing inputs or failure cases alongside success. Source numbers from a reproducible fixture.
- Update the [changelog](CHANGELOG.md) for user-facing changes. Document migration steps for changed schema or command behaviour.

## Pull request checklist

- [ ] Explain the user-visible decision and link the issue if applicable.
- [ ] Include a focused regression test and a failure case.
- [ ] Report the commands run, outcomes and checks skipped.
- [ ] Update affected guides, diagrams and examples.
- [ ] Check the diff for private data and unintended generated files.

Contribute only work you have the right to share under the [MIT License](LICENSE). A merged change does not publish a package or deploy a service.
