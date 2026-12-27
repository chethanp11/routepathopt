"""Dated offline attempt records. Prices are supplied in USD."""
import re
from datetime import date

from .simulation import fields, name, number, positive
from .evidence import STATUSES


def label(value):
    if not isinstance(value, str) or not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9._:/-]{0,159}", value):
        raise ValueError("Expected an opaque deployment or revision ID")
    return value


def day(value):
    if not isinstance(value, str):
        raise ValueError("Expected ISO date")
    return date.fromisoformat(value)


BUCKETS = ("uncached", "read", "write", "output", "other")


def _usage(raw):
    fields(raw, [], ["input", "read", "write", "output", "other"])
    for n in raw.values():
        if n is not None and (type(n) is not int or not 0 <= n <= 10**12):
            raise ValueError("Expected nonnegative usage counts")
    units = {k: raw.get(k) for k in BUCKETS}
    if all(raw.get(k) is not None for k in ("input", "read", "write")):
        units["uncached"] = raw["input"] - raw["read"] - raw["write"]
        if units["uncached"] < 0:
            raise ValueError("Overlapping cache counts")
    return units


def _timing(row, output):
    keys = ("start_ms", "first_ms", "last_ms", "end_ms")
    times = [number(row[k]) if row.get(k) is not None else None for k in keys]
    known = [t for t in times if t is not None]
    if known != sorted(known) or type(row.get("stream", False)) is not bool:
        raise ValueError("Invalid attempt timing")
    start, first, last, end = times
    elapsed = number(row["ms"]) if row.get("ms") is not None else None
    if None not in (start, end):
        if elapsed is not None and end - start != elapsed:
            raise ValueError("Elapsed time conflicts with timestamps")
        elapsed = end - start
    rate = None
    if (row.get("stream") and output and output > 1 and
            None not in (first, last) and first < last):
        rate = (output - 1) * 1000 / (last - first)
    return dict(elapsed_ms=elapsed, tokens_per_second=rate,
                ttft_ms=first-start if None not in (start, first) else None)


def _price(row, units, tariffs):
    prices = [k for k in ("billed_usd", "flat_usd", "tariff") if row.get(k) is not None]
    if len(prices) > 1:
        raise ValueError("Choose one charge basis")
    if not prices:
        return dict(usd=None, source="missing")
    basis = prices[0]
    if basis != "tariff":
        return dict(usd=number(row[basis]), source=basis, inputs=[basis], formula="direct")
    card = tariffs[label(row[basis])]
    if (card["model"] != row["model"] or card["revision"] != row["revision"]
            or not day(card["from"]) <= day(row["date"]) <= day(card["until"])):
        raise ValueError("Tariff does not match attempt")
    parts = {}
    for key, n in units.items():
        rate = card["rates"].get(key)
        parts[key] = (0 if n == 0 else None if n is None or rate is None else
                      n * number(rate["usd"]) / rate["per"])
    total = None if None in parts.values() else sum(parts.values())
    return dict(usd=total, source="derived", parts_usd=parts, inputs=["usage", row[basis]],
                formula="sum(billable units * USD / per)")


def meter(profile, catalogue, as_of):
    tariffs = profile.get("tariffs", {})
    for key, card in tariffs.items():
        label(key)
        fields(card, ["model", "revision", "from", "until", "rates"])
        if (catalogue[card["model"]]["revision"] != card["revision"] or
                day(card["from"]) > day(card["until"])):
            raise ValueError("Invalid tariff revision or period")
        fields(card["rates"], [], BUCKETS)
        for rate in card["rates"].values():
            fields(rate, ["usd", "per"])
            number(rate["usd"])
            if positive(rate["per"]) not in (1, 1000, 1000000):
                raise ValueError("Unsupported billing unit")
    events, cases, seen = {}, {}, set()
    for r in profile.get("attempts", []):
        fields(r, ["id", "case", "stage", "attempt", "kind", "model", "revision",
                   "date", "status", "source"],
               ["usage", "billed_usd", "flat_usd", "tariff", "start_ms", "first_ms",
                "last_ms", "end_ms", "ms", "stream"])
        key, case, stage = label(r["id"]), label(r["case"]), name(r["stage"])
        logical = case, stage, positive(r["attempt"])
        if key in events or logical in seen:
            raise ValueError("Duplicate attempt")
        seen.add(logical)
        if (r["source"] not in ("user", "measured") or day(r["date"]) > as_of
                or r["status"] not in (*STATUSES, "failed")
                or r["kind"] not in ("model", "reserve", "classifier", "grader", "tool")
                or catalogue[name(r["model"])]["revision"] != r["revision"]):
            raise ValueError("Invalid attempt or revision")
        units = _usage(r.get("usage", {}))
        event = dict(r, billable=units, observation_source=r["source"],
                     **_timing(r, units["output"]), **_price(r, units, tariffs))
        events[key] = event
        cases.setdefault(case, []).append(event)
    elapsed = {}
    for case, rows in cases.items():
        complete = all(r.get(k) is not None for r in rows for k in ("start_ms", "end_ms"))
        elapsed[case] = (max(r["end_ms"] for r in rows) - min(r["start_ms"] for r in rows)
                         if complete else None)
    missing = [k for k, e in events.items() if e["usd"] is None]
    subtotal = sum(e["usd"] for e in events.values() if e["usd"] is not None)
    return dict(schema="attempts/1", tariffs=tariffs, attempts=events, case_elapsed_ms=elapsed,
                unpriced=missing, known_usd=subtotal, total_usd=None if missing or not events else subtotal,
                formulas=dict(uncached="input - read - write", elapsed_ms="end_ms - start_ms",
                              ttft_ms="first_ms - start_ms", case_elapsed_ms="max(end_ms) - min(start_ms)",
                              tokens_per_second="1000 * (output - 1) / (last_ms - first_ms)"))
