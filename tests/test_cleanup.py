"""Protect the current installed surface and compatibility paths."""
from pathlib import Path
import subprocess
import sys
import unittest

from test_handoff_audit import priced
from routing_optimizer import nominate, validate


class Installed(unittest.TestCase):
    def test_no_scenario_import_on_measured_path(self):
        code = """
import sys
import routing_optimizer as package
from routing_optimizer.jobs import Workspace
for name in ('assessment', 'simulation', 'search', 'studio', 'portfolio'):
    assert 'routing_optimizer.' + name not in sys.modules
from routing_optimizer.assessment import assess
assert package.assess is assess
assert all(callable(getattr(package, n)) for n in ('load_config','optimise','assess'))
"""
        subprocess.run([sys.executable, "-c", code], check=True)

    def test_cli_and_docs_agree(self):
        help_text = subprocess.check_output(
            [sys.executable, "-m", "routing_optimizer", "--help"], text=True)
        for name in ('studio', 'rank', 'nominate'):
            self.assertLess(help_text.index(name), help_text.index('simulate'))
        self.assertNotIn("card_portfolio.json", Path("README.md").read_text())
        self.assertIn("routing-nomination/4", Path("docs/WORKSPACE.md").read_text())

    def test_selection_is_frozen_and_quality_still_required(self):
        recording = priced()
        first = nominate(recording)
        self.assertEqual(first["result"]["status"], "qualified")
        for row in recording["holdout"]:
            if row["plan"] == first["result"]["candidate"]:
                row.update(accepted=False, score=0)
        second = validate(nominate(recording))
        self.assertEqual(first["result"]["selection"], second["result"]["selection"])
        self.assertNotEqual(second["result"]["status"], "qualified")

    def test_readme_measurement(self):
        from decimal import Decimal
        doc = Path('docs/ENTRY.md').read_text()
        for total in ('0.00284550', '0.00195090'):
            self.assertIn(str(Decimal(total)/4), doc)
