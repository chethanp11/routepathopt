"""Redacted, read-only observations. Never used for ranking or budgeting."""

from .nomination import fields, key, number, require, timestamp

COUNTS = ("requests", "accepted", "traced_requests", "timed_requests",
          "calls", "truncated_calls", "input_tokens", "output_tokens")


def inspect_baseline(data, *, allow_empty=False):
    baseline = data.get("baseline", {})
    fields(baseline, [], (*COUNTS, "usd", "ms", "score"))
    for name, value in baseline.items():
        if value is not None:
            number(value)
            if name in COUNTS:
                require(type(value) is int, "Counts must be whole numbers")
    total = baseline.get("requests")
    for name in ("accepted", "traced_requests", "timed_requests"):
        count = baseline.get(name)
        if count is not None:
            require(total is not None and count <= total, "Invalid count relative to requests")
    if baseline.get("truncated_calls") is not None:
        require(baseline.get("calls") is not None
                and baseline["truncated_calls"] <= baseline["calls"],
                "Invalid truncation count")
    if not allow_empty:
        require(any(v is not None for v in baseline.values()), "No measurements supplied")
    result = dict(visibility="final", revision=key(data["revision"]), baseline=dict(baseline))
    if "source" in data or "as_of" in data:
        require("source" in data and "as_of" in data, "Supply source and observation time together")
        timestamp(data["as_of"])
        result.update(source=key(data["source"]), as_of=data["as_of"])
    if "historical" in data:
        require(type(data["historical"]) is bool, "Invalid historical flag")
        result["historical"] = data["historical"]
        if data["historical"]:
            require("source" in result, "Historical evidence requires provenance")
            require(baseline.get("usd") is None, "Omit historical prices from measured charges")
    return result
