"""Compatibility calculation API for local input files."""

import json
from pathlib import Path
from fractions import Fraction
from .simulation import _unique, positive
from . import assess, optimise
from .assessment import SCHEMA

ROOT = Path(__file__).parent


def calculate(message):
    try:
        text = message["source"]
        if len(text) > 500000:
            raise ValueError("Input exceeds 500 KB")
        case = json.loads(text, object_pairs_hook=_unique, parse_float=Fraction)
        if isinstance(case, dict) and case.get("schema") == SCHEMA:
            return {"report": assess(case), "chart": []}
        if not isinstance(case, dict) or case.get("schema") not in (
            "routing-optimizer/1",
            "routing-optimizer/2",
        ):
            raise ValueError("Expected a supported scenario, not a report or policy")
        report = optimise(case)
        chart = []
        volumes = message.get("volumes", [])
        if len(volumes) > 8:
            raise ValueError("Choose at most eight volumes")
        for v in sorted(set(volumes)):
            r = optimise(case, volume=positive(v))
            for row in r["caps"]:
                chart.append(dict(row, volume=v))
        return {"report": report, "chart": chart}
    except (TypeError, ValueError, KeyError, RecursionError, OverflowError) as error:
        return {"error": str(error)}
