"""Optional OTLP JSON projection. Pass only approved span IDs and application aliases."""
import re
from hashlib import sha256

from routing_optimizer.baseline import inspect_baseline
from routing_optimizer.nomination import attempt_cost, fields, key, require


def identity(value, size):
    require(isinstance(value, str) and re.fullmatch("[0-9a-fA-F]{%d}" % size, value)
            and int(value, 16), "Invalid telemetry identifier")
    return value.lower()


def extract(payload, mapping):
    """Map selected leaves only. Unknown parents prevent certification of complete coverage."""
    nodes = {}
    for resource in payload["resourceSpans"]:
        for scope in resource["scopeSpans"]:
            for raw in scope["spans"]:
                trace = identity(raw["traceId"], 32)
                span = identity(raw["spanId"], 16)
                parent = raw.get("parentSpanId")
                if parent:
                    parent = identity(parent, 16)
                ref = trace + "/" + span
                require(ref not in nodes, "Duplicate span")
                nodes[ref] = (trace + "/" + parent if parent else None, raw)
    require(mapping and mapping.keys() <= nodes.keys(), "Missing selected span")
    rows, attempts, complete = [], set(), True
    for ref, meta in mapping.items():
        parent, raw = nodes[ref]
        visited = {ref}
        ancestor = parent
        while ancestor:
            require(ancestor not in visited and ancestor not in mapping,
                    "Cycle or overlapping wrapper charge")
            if ancestor not in nodes:
                complete = False
                break
            visited.add(ancestor)
            ancestor = nodes[ancestor][0]
        fields(meta, ["stage", "deployment", "kind", "id"],
               ["usd", "input_per_million", "output_per_million"])
        require(meta["id"] not in attempts, "Duplicate business attempt")
        attempts.add(meta["id"])
        attrs = {}
        for item in raw.get("attributes", []):
            name = item["key"]
            if name in ("gen_ai.usage.input_tokens", "gen_ai.usage.output_tokens",
                        "gen_ai.response.model"):
                require(name not in attrs, "Duplicate measurement")
                attrs[name] = item["value"]
        if meta["deployment"] is not None:
            model, sep, revision = key(meta["deployment"]).partition("@")
            require(model and sep and revision, "Supply effective deployment and revision")
            if "gen_ai.response.model" in attrs:
                require(attrs["gen_ai.response.model"]["stringValue"] in (model, meta["deployment"]),
                        "Model differs from owner mapping")
        start, end = raw.get("startTimeUnixNano"), raw.get("endTimeUnixNano")
        ms = None
        if start and end and int(end):
            ms = (int(end) - int(start)) / 1e6
        status = {1:"ok", 2:"failed", "STATUS_CODE_OK":"ok",
                  "STATUS_CODE_ERROR":"failed"}.get(raw.get("status", {}).get("code"))
        row = dict(meta, ms=ms, status=status)
        for field in ("input_tokens", "output_tokens"):
            value = attrs.get("gen_ai.usage." + field)
            if value is not None:
                count = value["intValue"]
                require(type(count) in (str, int) and str(count).isdigit(), "Invalid usage")
                row[field] = int(count)
        amount = attempt_cost(dict(row, status=status or "failed"))
        # Keep unknown status unknown. Only explicit status can enter an assessed recording.
        pin = lambda v: sha256(v.encode()).hexdigest() if v else None
        rows.append(dict(span=pin(ref), parent=pin(parent), trace=pin(ref.split("/")[0]),
                         attempt=row, amount=amount))
    return dict(complete_parentage=complete, spans=rows)


def project(payload, mapping):
    try:
        return extract(payload, mapping)
    except (KeyError, ValueError, TypeError, OverflowError, AttributeError):
        raise ValueError("Check span identity, parentage, selected leaves and owner mapping") from None


def snapshot(view, *, source, revision, as_of):
    rows = view["spans"]
    def total(values):
        return sum(values) if all(x is not None for x in values) else None
    usage = {k: total([r["attempt"].get(k) for r in rows])
             for k in ("input_tokens", "output_tokens")}
    return inspect_baseline(dict(visibility="final", source=source, revision=revision, as_of=as_of,
        baseline=dict(calls=len(rows), **usage)))


def attempts(view):
    """One owner-confirmed request. Recorder still requires effective bindings and final grades."""
    rows = view["spans"]
    require(view["complete_parentage"] and len({r["trace"] for r in rows}) == 1
            and all(r["attempt"]["status"] for r in rows), "Partial trace. Inspect as a snapshot")
    return [r["attempt"].copy() for r in rows]
