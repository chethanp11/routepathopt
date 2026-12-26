"""Local commands. No application adapter or execution credentials required."""
import argparse
import json
from pathlib import Path

from . import load_config, optimise


def main():
    parser = argparse.ArgumentParser(prog="routepathopt", description=__doc__)
    parser.add_argument("command", choices=["simulate", "optimise"])
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--volume", type=int, help="Override monthly requests")
    parser.add_argument("--compare", type=int, help="Also solve at this volume")
    parser.add_argument("--output", type=Path, help="Save a JSON report")
    parser.add_argument("--policy", type=Path, help="Save the primary proposal only")
    args = parser.parse_args()
    try:
        outputs = [p.resolve() for p in (args.config, args.output, args.policy) if p]
        if len(set(outputs)) != len(outputs):
            raise ValueError("Use distinct input and output paths")
        config = load_config(args.config)
        result = optimise(config, volume=args.volume)
        if args.compare is not None:
            result["comparison"] = optimise(config, volume=args.compare)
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
                parser.exit(2, "Infeasible. No policy written. Discard previous exports.\n")
            with args.policy.open("x", encoding="utf8") as f:
                json.dump(result["policy"], f, indent=2)
                f.write("\n")
        return 2 if result["decision"] == "infeasible" else 0
    except (OSError, ValueError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    raise SystemExit(main())
