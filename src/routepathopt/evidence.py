"""Offline measurement of ordered attempts. No provider dependencies."""
from dataclasses import dataclass
from typing import Protocol

from .simulation import positive

VERSION = "evaluation/1"
STATUSES = ("ok", "timeout", "refusal", "unavailable", "unmetered")


def identifier(value):
    """Only short, opaque identifiers belong in a recording."""
    import re
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,95}", value):
        raise ValueError("Expected a short identifier")


@dataclass(frozen=True)
class Request:
    case: str
    stage: str
    model: str
    revision: str
    input_id: str
    attempt: int = 1
    kind: str = "model"
    schema: str = VERSION

    def __post_init__(self):
        for value in (self.case, self.stage, self.model, self.revision, self.input_id):
            identifier(value)
        positive(self.attempt)
        if self.schema != VERSION or self.kind not in ("model", "tool"):
            raise ValueError("Unknown request schema or stage kind")


@dataclass(frozen=True)
class Outcome:
    request: Request
    status: str
    tokens: int | None
    micros: int | None
    ms: int
    output_id: str | None
    schema: str = VERSION

    def __post_init__(self):
        if not isinstance(self.request, Request) or self.schema != VERSION:
            raise ValueError("Invalid outcome contract")
        if self.status not in STATUSES:
            raise ValueError("Unknown outcome status")
        for value in (self.tokens, self.micros, self.ms):
            if value is not None and (type(value) is not int or value < 0):
                raise ValueError("Expected nonnegative integer measurements")
        if self.ms is None:
            raise ValueError("Missing latency")
        if self.status in ("ok", "unmetered"):
            identifier(self.output_id)
            if (self.status == "ok") != (None not in (self.tokens, self.micros)):
                raise ValueError("Usage and status disagree")
        elif self.output_id is not None:
            raise ValueError("Failed attempts cannot supply a response")


class Adapter(Protocol):
    def __call__(self, request: Request) -> Outcome: ...


def fake(status="ok") -> Adapter:
    """Return a deterministic synthetic adapter for one response category."""
    if status not in STATUSES:
        raise ValueError("Unknown fake status")

    def run(request):
        delivered = status in ("ok", "unmetered")
        tokens = 0 if request.kind == "tool" else 30
        if status in ("timeout", "unmetered"):
            tokens, micros = None, None
        elif status == "unavailable":
            tokens, micros = 0, 0
        else:
            micros = 100
        return Outcome(request, status, tokens, micros, 500 if status == "timeout" else 50,
                       request.stage if delivered else None)
    return run


@dataclass(frozen=True)
class Run:
    events: tuple[Outcome, ...]

    def __post_init__(self):
        if not isinstance(self.events, tuple) or not self.events:
            raise ValueError("Expected a nonempty tuple of outcomes")
        completed = set()
        prior = None
        for event in self.events:
            if not isinstance(event, Outcome):
                raise ValueError("Invalid event")
            req = event.request
            if req.case != self.events[0].request.case or req.stage in completed:
                raise ValueError("Mixed cases or repeated stage")
            if prior and prior.output_id is None:
                prev = prior.request
                if (req.stage, req.kind, req.input_id, req.attempt) != (
                        prev.stage, prev.kind, prev.input_id, prev.attempt + 1):
                    raise ValueError("Expected the next retry")
            elif req.attempt != 1:
                raise ValueError("First attempt must be one")
            if event.output_id is not None:
                completed.add(req.stage)
            prior = event

    @property
    def status(self):
        last = self.events[-1]
        if last.output_id is None:
            return last.status
        if any(e.micros is None or e.tokens is None for e in self.events):
            return "unmetered"
        return "ok"

    @property
    def micros(self):
        if all(e.micros is not None for e in self.events):
            return sum(e.micros for e in self.events)
        return None

    @property
    def ms(self):
        return sum(e.ms for e in self.events)


def evaluate(requests, adapter: Adapter) -> Run:
    """Measure an explicit ordered plan, including any declared retry attempts."""
    events = []
    for req in requests:
        if not isinstance(req, Request):
            raise ValueError("Invalid request")
        outcome = adapter(req)
        if not isinstance(outcome, Outcome) or outcome.request != req:
            raise ValueError("Mismatched adapter response")
        events.append(outcome)
    return Run(tuple(events))
