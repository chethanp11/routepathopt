"""Record owner observations without dispatching or changing the application."""
from copy import deepcopy
from datetime import datetime, timezone
import threading
import time

from .owner import OWNER_CONTRACT, OwnerAdapter
from .baseline import inspect_baseline
from .nomination import (
    attempt_cost, check_row, digest, fields, key, number, rank, require,
    timestamp, validate_scope,
)


class Recorder:
    """A single-writer recorder. Persist snapshot() in the owner's own store."""

    def __init__(self, scope):
        validate_scope(scope)
        self._data = dict(scope=deepcopy(scope), selection=[], holdout=[])
        self._seen = set()
        self._pairs = set()

    def observe(self, case, plan, *, effective, observed_at, score, checks,
                accepted, corrected, ms, attempts, evaluation_usd, revision, skipped=None, choice=None):
        data = self._data
        scope = data["scope"]
        split = "holdout" if "frozen" in data else "selection"
        if split == "holdout":
            require(plan in self._shortlist, "Plan outside frozen shortlist")
        row = deepcopy(dict(
            case=case, plan=plan, revision=revision, effective=effective,
            observed_at=observed_at, score=score, checks=checks, accepted=accepted,
            corrected=corrected, ms=ms, attempts=attempts, evaluation_usd=evaluation_usd,
        ))
        if choice is not None:
            row["choice"] = deepcopy(choice)
        if skipped is not None:
            row["skipped"] = deepcopy(skipped)
        seen = self._seen.copy()
        require((case, plan) not in self._pairs, "Duplicate case and plan")
        cost = check_row(scope, row, split, seen)
        self._pairs.add((case, plan))
        self._seen = seen
        data[split].append(row)
        return dict(group=scope["cases"][split][case], execution_usd=cost,
                    evaluation_usd=evaluation_usd)

    def freeze(self):
        require("frozen" not in self._data, "Selection already frozen")
        result = rank(self._data["scope"], self._data["selection"])
        self._data["frozen"] = digest(result)
        self._shortlist = tuple(result["holdout"])
        return self._shortlist

    def snapshot(self):
        return deepcopy(self._data)


def discover(source: OwnerAdapter, *, cancel=None, timeout=15):
    """Read metadata only. Cancellation discards even a late callback response."""
    require(source is not None, "Launch Studio with --source or import a recording")
    require(0 < number(timeout) <= 60, "Choose a metadata timeout up to 60 seconds")
    cancel = cancel or threading.Event()
    done = threading.Event()
    responses = []

    def read():
        try:
            if not cancel.is_set():
                responses.append(source.call("capabilities", timeout=timeout))
        except Exception:
            pass
        finally:
            done.set()

    deadline = time.monotonic() + timeout
    threading.Thread(target=read, daemon=True).start()
    while not done.wait(0.02):
        require(not cancel.is_set(), "Discovery cancelled")
        require(time.monotonic() < deadline, "Discovery timed out")
    require(not cancel.is_set(), "Discovery cancelled")
    require(responses, "Discovery denied or timed out. Check credentials and read permission.")
    return inspect_capabilities(responses[0])


def inspect_capabilities(caps):
    fields(caps, ["revision", "visibility"], [
        "scope", "isolated", "enforces_caps", "can_test", "can_read", "expires",
        "fields", "baseline", "pricing_revision", "source", "as_of", "historical", "contract", "generate", "reuse_selection_from",
    ])
    require(caps.get("can_read", True) is True, "Read permission revoked")
    if "expires" in caps:
        timestamp(caps["expires"])
        require(datetime.fromisoformat(caps["expires"].replace("Z", "+00:00"))
                > datetime.now(timezone.utc), "Permission expired")
    revision = key(caps["revision"])
    available = caps.get("fields", [])
    require(isinstance(available, list) and set(available) <= {
        "attempts", "tokens", "bills", "grades", "stream", "timing"
    }, "Unsupported telemetry fields")
    result = dict(revision=revision, visibility=caps["visibility"], fields=available,
                  can_test=False, expires=caps.get("expires"))
    if "contract" in caps:
        require(caps["contract"] == OWNER_CONTRACT, "Unsupported owner contract version")
        result["contract"] = OWNER_CONTRACT
    if caps["visibility"] == "final":
        result.update(inspect_baseline(caps, allow_empty=True))
        return result
    require(not {"source", "as_of", "historical"}.intersection(caps),
            "Provide stage provenance inside the scope")
    scope = caps.get("scope")
    require(caps["visibility"] == "stages" and scope and scope["revision"] == revision,
            "Missing scope or mismatched revision")
    validate_scope(scope)
    require(scope.get("contract") == caps.get("contract"), "Owner contract mismatch")
    if "pricing_revision" in caps:
        result["pricing_revision"] = key(caps["pricing_revision"])
        require(scope.get("pricing_revision", caps["pricing_revision"]) == caps["pricing_revision"],
                "Pricing revision mismatch. Refresh the owner scope before testing.")
    if "reuse_selection_from" in caps:
        result["reuse_selection_from"] = key(caps["reuse_selection_from"])
    if "generate" in caps:
        from .shortlist import generate
        scope, result["search"] = generate(scope, caps["generate"])
    result["can_test"] = (
        result.get("search", {}).get("within_caps", True) and
        all(caps.get(k) is True for k in ("isolated", "enforces_caps", "can_test"))
        and "limits" in scope and len(scope["plans"]) > 1
        and "pricing_revision" in caps
    )
    return dict(result, scope=deepcopy(scope))


def audit(rows):
    """Preserve unknown counters and elapsed time independently of bills."""
    attempts = [a for row in rows for a in row["attempts"]]
    return dict(
        attempts=len(attempts),
        unknown_usage=sum(
            ("input_tokens" not in a or "output_tokens" not in a)
            for a in attempts if a["deployment"] is not None
        ),
        unknown_timing=sum(a["ms"] is None for a in attempts),
        missing_charges=sum(attempt_cost(a) is None for a in attempts),
        missing_grades=sum(row["evaluation_usd"] is None for row in rows),
    )


def reconcile_attempts(recording, charges):
    """Reconcile owner receipts by exact physical ID without changing recorded prices."""
    from .nomination import nominate, entry_cost
    import math
    result = nominate(recording)["result"]
    scope = recording["scope"]
    expected, attempts = {}, {}
    for split in ("selection", "holdout"):
        for row in recording[split]:
            for a in row["attempts"]:
                expected[a["id"]] = attempt_cost(a)
                attempts[a["id"]] = a
    for event in scope.get("entry", {}).get("events", {}).values():
        if event["basis"] == "separate":
            require(event["id"] not in expected, "Entry and attempt receipt IDs overlap")
            expected[event["id"]] = entry_cost(event)
    received = {}
    counts = ("input_tokens", "output_tokens")
    conflicts, compared = [], 0
    for line in charges:
        fields(line, ["id", "usd"], counts)
        ref = key(line["id"])
        require(ref not in received, "Duplicate owner receipt")
        received[ref] = number(line["usd"])
        supplied = [k for k in counts if k in line]
        for k in supplied:
            require(type(line[k]) is int and number(line[k]) >= 0, "Invalid receipt token count")
        if ref in expected and supplied:
            if any(attempts.get(ref, {}).get(k) != line[k] for k in supplied):
                conflicts.append(ref)
            elif len(supplied) == len(counts):
                compared += 1
    missing = sorted(expected.keys() - received.keys())
    unknown = sorted(k for k,v in expected.items() if v is None)
    unmatched = sorted(received.keys() - expected.keys())
    changed = sorted(k for k in received.keys() & expected.keys() if expected[k] is not None
                     and not math.isclose(expected[k], received[k], rel_tol=1e-10, abs_tol=1e-12))
    return dict(matched=not (missing or unknown or unmatched or changed or conflicts),
                usage_conflicts=sorted(conflicts), usage_pairs_matched=compared,
                missing=missing, unknown=unknown, unmatched=unmatched, changed=changed,
                owner_usd=math.fsum(received.values()) if received else None,
                execution_usd=math.fsum(expected.values()) if not unknown else None,
                evaluation_usd={k: result["experiment"][k]["evaluation_usd"]
                                for k in ("selection", "holdout")})
