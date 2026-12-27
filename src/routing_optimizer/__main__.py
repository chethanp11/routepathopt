"""Local commands. No application adapter or execution credentials required."""
import argparse
import sys
import json
from pathlib import Path

from . import load_config, optimise


def main():
    parser = argparse.ArgumentParser(prog="routing-optimizer", description=__doc__,
        epilog="Use assess --config PROFILE for your data or benchmark for the synthetic card example.")
    if sys.argv[1:2] == ["assess"]:
        from . import assess
        parser.add_argument("command")
        parser.add_argument("--config", type=Path, required=True, help="Your offline assessment JSON")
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
    if sys.argv[1:2] == ["benchmark"]:
        from .benchmark import main as benchmark_main
        return benchmark_main(sys.argv[2:])
    if sys.argv[1:] == ["studio"]:
        from .studio import launch
        return launch()
    if sys.argv[1:2] == ["example"]:
        samples = Path(__file__).parent / "samples"
        parser.add_argument("command")
        parser.add_argument("name", choices=sorted(p.stem for p in samples.glob("*.json")))
        parser.add_argument("destination", type=Path)
        args = parser.parse_args()
        try:
            print("Synthetic example only", file=sys.stderr)
            content = (samples / (args.name + ".json")).read_bytes()
            with args.destination.open("xb") as f:
                f.write(content)
        except OSError as error:
            parser.error(str(error))
        return 0
    parser.add_argument("command", choices=["simulate", "optimise"])
    parser.add_argument("--mode",choices=["exact","beam"],default="exact")
    parser.add_argument("--budget",type=int,default=1000)
    parser.add_argument("--width",type=int,default=16)
    parser.add_argument("--refine",action="store_true")
    parser.add_argument("--max-variable",type=int)
    parser.add_argument("--max-upkeep",type=float)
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
        if (len(set(outputs)) != len(outputs) or
                any(a.samefile(b) for i, a in enumerate(outputs) for b in outputs[:i]
                    if a.exists() and b.exists())):
            raise ValueError("Use distinct input and output paths")
        config = load_config(args.config)
        params={k:vars(args)[k] for k in ("mode","budget","width","refine","max_variable","max_upkeep")}
        result = optimise(config, volume=args.volume,**params)
        if args.compare is not None:
            result["comparison"] = optimise(config, volume=args.compare,**params)
        if args.command == "simulate":
            if args.policy:
                raise ValueError("Policy export requires optimise")
            for item in [result] + ([result["comparison"]] if "comparison" in result else []):
                for key in ("policy", "recommendation", "stage_analysis", "by_path_count"):
                    item.pop(key, None)
        payload = json.dumps(result, indent=2, allow_nan=False) + "\n"
        if args.output:
            args.output.write_text(payload, encoding="utf8")
        else:
            print(payload, end="")
        if args.policy:
            if not result["policy"]:
                parser.exit(2, "No eligible proposal. No policy written. Discard previous exports.\n")
            with args.policy.open("x", encoding="utf8") as f:
                json.dump(result["policy"], f, indent=2)
                f.write("\n")
        return 2 if result["decision"] in ("infeasible","inconclusive","gather_evidence") else 0
    except (OSError, ValueError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    raise SystemExit(main())
