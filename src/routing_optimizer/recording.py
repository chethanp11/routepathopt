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
        "fields", "baseline", "pricing_revision", "source", "as_of", "historical", "contract", "generate",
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
