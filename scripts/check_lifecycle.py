"""Synthetic sandbox exercise with supplied limits. No network, tools or credentials."""
from pathlib import Path
import runpy


def example(**kwargs):
    return runpy.run_path(str(Path(__file__).with_name("check_selection.py")))["example"](**kwargs)


def terms():
    return dict(scope="all-in", months=3, minimum_usd=10, excluded=[], retire_path=None,
                migration_usd=50, test_usd=10, hours=2, hourly_usd=20)
