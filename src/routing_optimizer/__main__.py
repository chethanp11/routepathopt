"""Routing Optimizer · Compare permitted model assignments for an existing workflow at required final quality. Review investment in Routing Decider."""

import argparse
import sys
import json
from pathlib import Path



def main():
    parser = argparse.ArgumentParser(
        prog="routing-optimizer",
        description=__doc__,
        epilog="Run studio for a local workspace, rank --config RUN for selection, nominate --config RUN for measured plans or assess --config PROFILE for projected execution costs. Optimized Routing uses measured evidence for transfer.",
    )
    if sys.argv[1:] in (["--help"], ["-h"]):
        print("""usage: routing-optimizer COMMAND [options]

Routing Optimizer · Optimized Routing for an existing application

  studio                      Open the local workspace
  rank --config RUN           Inspect selection evidence
  nominate --config RUN       Validate the frozen plan on held-out cases
                              Add --output FILE to save for Routing Decider

Compatibility commands for supplied scenarios or profiles
  assess, simulate, optimise  Offline projections only

Run routing-optimizer COMMAND --help for options.""")
        return 0
    if sys.argv[1:2] == ["assess"]:
        from . import assess

        parser.add_argument("command")
        parser.add_argument(
            "--config", type=Path, required=True, help="Your offline assessment JSON"
        )
        parser.add_argument("--expected-run-id")
        parser.add_argument("--output", type=Path)
        args = parser.parse_args()
        try:
            report = assess(args.config, expected_run_id=args.expected_run_id)
            payload = json.dumps(report, indent=2, allow_nan=False)
            if args.output:
                with args.output.open("x", encoding="utf8") as out:
                    print(payload, file=out)
            else:
                print(payload)
            return 0 if report["policy"] else 2
        except (ValueError, OSError) as exc:
            parser.error(str(exc))
    if sys.argv[1:2] == ["studio"]:
        from .local import launch, Source
        from .jobs import Workspace

        parser.add_argument("command")
        parser.add_argument("--source")
        parser.add_argument("--no-browser", action="store_true")
        parser.add_argument("--port", type=int, default=0)
        parser.add_argument("--workspace", default="~/.routing-optimizer")
        args = parser.parse_args()
        import sqlite3

        try:
            launch(
                Workspace(args.workspace, Source(args.source) if args.source else None),
                args.port,
                args.no_browser,
            )
        except (ValueError, OSError, sqlite3.Error, OverflowError) as e:
            parser.error(str(e))
        return 0
    if sys.argv[1:2] in (["rank"], ["nominate"]):
        from .local import parse, encode
        from .nomination import nominate, fields
        from .ranking import selection_report

        parser.add_argument("command")
        parser.add_argument("--config", type=Path, required=True)
        parser.add_argument("--output", type=Path)
        a = parser.parse_args()
        try:
            data = parse(a.config.read_bytes())
            if a.command == "rank":
                fields(data, ["scope", "selection"], ["frozen", "holdout"])
                packet = selection_report(data["scope"], data["selection"])
                success = packet["candidate"] is not None
            else:
                packet = nominate(data)
                success = packet["result"]["status"] == "qualified"
            if a.output:
                with a.output.open("x", encoding="utf8") as out:
                    print(encode(packet), file=out)
            else:
                print(encode(packet))
            return 0 if success else 2
        except (
            ValueError,
            TypeError,
            KeyError,
            OSError,
            OverflowError,
            AttributeError,
        ) as e:
            parser.error(str(e))
    if sys.argv[1:2] in (["example"], ["benchmark"]):
        parser.error(
            "Example commands retired. Use studio with your application or a recording."
        )
    from . import load_config, optimise
    parser.add_argument("command", choices=["simulate", "optimise"])
    parser.add_argument("--mode", choices=["exact", "beam"], default="exact")
    parser.add_argument("--budget", type=int, default=1000)
    parser.add_argument("--width", type=int, default=16)
    parser.add_argument("--refine", action="store_true")
    parser.add_argument("--max-variable", type=int)
    if any(x.split("=")[0]=="--max-upkeep" for x in sys.argv):
        parser.error("--max-upkeep retired. Assess implementation and upkeep in Routing Decider.")
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--volume", type=int, help="Override monthly requests")
    parser.add_argument("--compare", type=int, help="Also solve at this volume")
    parser.add_argument("--output", type=Path, help="Save a JSON report")
    parser.add_argument("--policy", type=Path, help="Save the primary proposal only")
    args = parser.parse_args()
    try:
        outputs = [p.resolve() for p in (args.config, args.output, args.policy) if p]
        if args.policy and (args.policy.exists() or args.policy.is_symlink()):
            raise ValueError("Proposal destination already exists")
        if len(set(outputs)) != len(outputs) or any(
            a.samefile(b)
            for i, a in enumerate(outputs)
            for b in outputs[:i]
            if a.exists() and b.exists()
        ):
            raise ValueError("Use distinct input and output paths")
        config = load_config(args.config)
        params = {
            k: vars(args)[k]
            for k in ("mode", "budget", "width", "refine", "max_variable")
        }
        result = optimise(config, volume=args.volume, **params)
        if args.compare is not None:
            result["comparison"] = optimise(config, volume=args.compare, **params)
        if args.command == "simulate":
            if args.policy:
                raise ValueError("Policy export requires optimise")
            for item in [result] + (
                [result["comparison"]] if "comparison" in result else []
            ):
                for key in (
                    "policy",
                    "recommendation",
                    "stage_analysis",
                    "by_path_count",
                ):
                    item.pop(key, None)
        payload = json.dumps(result, indent=2, allow_nan=False) + "\n"
        if args.output:
            args.output.write_text(payload, encoding="utf8")
        else:
            print(payload, end="")
        if args.policy:
            if not result["policy"]:
                parser.exit(
                    2,
                    "No eligible proposal. No policy written. Discard previous exports.\n",
                )
            with args.policy.open("x", encoding="utf8") as f:
                json.dump(result["policy"], f, indent=2)
                f.write("\n")
        return (
            2
            if result["decision"] in ("infeasible", "inconclusive", "gather_evidence")
            else 0
        )
    except (OSError, ValueError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    raise SystemExit(main())
