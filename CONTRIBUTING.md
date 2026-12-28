# Contributing to Routing Optimizer

Use a clean Python 3.10+ environment. Keep tokens, account identifiers, raw traces and private economics out of commits. See [security](SECURITY.md).

```sh
python -m pip install -e .
python -m unittest discover -s tests
python -m pip install '.[browser-tests]'
python -m playwright install chromium --only-shell
python scripts/check_studio.py
```

## Install and exchange checks

Use the Decider revision in [the workflow](.github/workflows/test.yml). Build its wheel with `python -m pip wheel --no-deps ../routing-decider -w /tmp/reader` in an empty destination. Run `python scripts/rehearse.py /tmp/reader/routing_decider-*.whl` with setuptools 77.0.3+ and wheel. For the independent matrix, install each project alone in a separate environment and pass the two Python paths to `python scripts/independence.py`, producer first.

The workflow and Python entry point use `jobs.py` and `local.py` for Studio. The older `studio.calculate`, `assessment`, `optimise`, `simulation` and ledger bridge remain callable for existing integrations. Their test inputs live under `tests/` and never ship. The `studio` extra is retained as an alias for users who previously installed the browser test tools.

## Guide changes

- Owner connection, setup, evidence, recovery and retests → [Workspace](docs/WORKSPACE.md).
- Entry policy, measured walkthrough and handoff → [Entry](docs/ENTRY.md).
- Evaluation, exports and measurement → [Measurement](docs/PROFILING.md) and [Integrations](docs/INTEGRATIONS.md).
- Architecture, search and compatibility → [Algorithm](docs/ALGORITHM.md) and [Reference](docs/REFERENCE.md).
- Earlier research, sandbox exercises and sprint requirements → [history](CHANGELOG.md).

Keep the installed packages independent. Changes to the nomination contract originate in Routing Optimizer. Review and copy its validator to Decider in a coordinated update. Test accepted and rejected files, preserve original digests and require explicit approval for network benchmarks. The automated suite uses local inputs.
