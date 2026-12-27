"""Synthetic sandbox exercise with supplied limits. No network, tools or credentials."""
from pathlib import Path
import runpy


def example(**kwargs):
    return runpy.run_path(str(Path(__file__).with_name("check_selection.py")))["example"](**kwargs)


def terms():
    return dict(scope="all-in", months=3, minimum_usd=10, excluded=[], retire_path=None,
                migration_usd=50, test_usd=10, hours=2, hourly_usd=20)


def policy(report, side):
    return dict(schema="resolution/1",version="v1" if side=="incumbent" else "v2",
                input_pin=report["input_pin"],stages=report["stages"],max_usd=.20,
                models={"A":dict(eligible=["extract","verify","summarise"],revision="r1",ceiling_usd=.02),
                        "B":dict(eligible=["verify","explain"],revision="r2",ceiling_usd=.05),
                        "R":dict(eligible=["explain"],revision="r3",ceiling_usd=.04,deadline_ms=80)},
                routes={k:dict(zip(report["stages"],v))
                        for k,v in report["comparison"]["designs"][side].items()},
                recovery={"explain":dict(reserve="R",repeatable=True,max_attempts=2,
                                         deadline_ms=100,failures=["outage","timeout"])})
