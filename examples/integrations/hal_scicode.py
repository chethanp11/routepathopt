"""Local, read-only summarisation of Princeton HAL SciCode flat completions."""

import hashlib
import json
import sys
from datetime import datetime
from pathlib import Path

from routing_optimizer.baseline import inspect_baseline
from routing_optimizer.local import parse
from routing_optimizer.nomination import number, require, timestamp


def scicode_summary(raw):
    """Consume publisher-decoded JSON bytes. Never return tasks or model content."""
    data = parse(raw.decode("utf-8"))
    require(data["config"]["benchmark_name"] == "scicode", "Expected SciCode")
    results = data["results"]
    passed = results["successful_tasks"]
    failed = results["failed_tasks"]
    require(isinstance(passed, list) and isinstance(failed, list), "Expected task lists")
    tasks = passed + failed
    require(tasks and all(isinstance(k, str) and k for k in tasks)
            and len(tasks) == len(set(tasks)),
            "Need unique, graded tasks")
    grades = set(tasks)
    timed = results["latencies"]
    require(isinstance(timed, dict) and timed.keys() <= grades, "Unmatched timings")
    for item in timed.values():
        number(item["total_time"])
    seen, traced, spans = set(), set(), set()
    counts = {"prompt_tokens": 0, "completion_tokens": 0}
    latest = None
    usage = data["total_usage"]
    require(isinstance(usage, dict) and len(usage) == 1, "Expected one model")
    for row in data["raw_logging_results"]:
        op = row["op_name"].split("/")[-1].split(":")[0]
        require(op == "openai.chat.completions.create" and row["parent_id"] is None
                and row["exception"] is None, "Expected flat, successful model calls")
        response = row["output"]
        require(response["model"] in usage, "Inconsistent model")
        task = row["weave_task_id"]
        require(task in grades, "Unknown task")
        traced.add(task)
        for ids, value in ((seen, response["id"]), (spans, row["id"])):
            require(isinstance(value, str) and value and value not in ids,
                    "Missing or repeated response or span ID")
            ids.add(value)
        timestamp(row["ended_at"])
        end = datetime.fromisoformat(row["ended_at"].replace("Z", "+00:00"))
        latest = end if latest is None else max(latest, end)
        for key in counts:
            value = response["usage"][key]
            require(type(value) is int, "Expected whole token counts")
            counts[key] += number(value)
    require(seen, "Expected recorded calls")
    totals = next(iter(usage.values()))
    require(all(type(totals[k]) is int and totals[k] == v for k, v in counts.items()),
            "Token counts do not reconcile")
    return inspect_baseline(dict(
        source="princeton.hal.scicode", visibility="final", historical=True,
        revision=hashlib.sha256(raw).hexdigest(), as_of=latest.isoformat(),
        baseline=dict(requests=len(tasks), accepted=len(passed), calls=len(seen),
                      timed_requests=len(timed), traced_requests=len(traced),
                      input_tokens=counts["prompt_tokens"],
                      output_tokens=counts["completion_tokens"]),
    ))


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("Usage: python examples/integrations/hal_scicode.py decoded-scicode.json")
    try:
        print(json.dumps(scicode_summary(Path(sys.argv[1]).read_bytes()), indent=2))
    except (ValueError, KeyError, OSError, AttributeError, TypeError, OverflowError):
        sys.exit("Unsupported or inconsistent SciCode trace. No evidence exported.")
