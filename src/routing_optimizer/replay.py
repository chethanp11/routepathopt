"""Replay a synthetic serial decision from immutable, ordered responses."""
import json
from dataclasses import asdict, dataclass, fields as members
from hashlib import sha256

from .evidence import Outcome, Request, Run, evaluate
from .manifest import Manifest, Mismatch
from .simulation import _unique, fields

SCHEMA = "replay/1"


@dataclass(frozen=True)
class Replay:
    run: Run | None
    grade: bool | None
    gap: str | None = None


def _decisions(run):
    actions = []
    for index, event in enumerate(run.events):
        if index == len(run.events) - 1:
            actions.append("deliver" if event.output_id is not None else "stop")
        elif event.output_id is None:
            actions.append("retry")
        else:
            if run.events[index + 1].request.input_id != event.output_id:
                raise ValueError("Broken handoff")
            actions.append("handoff")
    return actions


def freeze(manifest: Manifest, run: Run, grade: bool):
    """Encode normalised response values, without prompts or customer text."""
    manifest.check(run)
    if (grade is not None and type(grade) is not bool) or (grade and run.events[-1].output_id is None):
        raise ValueError("Expected a consistent final grade")
    record = dict(schema=SCHEMA, manifest=manifest.record(), case=run.events[0].request.case,
                  events=[asdict(e) for e in run.events], decisions=_decisions(run),
                  grade=grade, status=run.status)
    # Detect accidental edits. This is not a signature or proof of origin.
    record["checksum"] = sha256(json.dumps(record, sort_keys=True).encode()).hexdigest()
    return json.dumps(record, sort_keys=True, indent=2, allow_nan=False) + "\n"


@dataclass(frozen=True)
class _Recorded:
    events: tuple[Outcome, ...]

    def __call__(self, request):
        # No fallback, external call or mutable cursor.
        return next(event for event in self.events if event.request == request)


def _decode(entry):
    fields(entry, [f.name for f in members(Outcome)])
    fields(entry["request"], [f.name for f in members(Request)])
    return Outcome(**dict(entry, request=Request(**entry["request"])))


def replay(text, manifest: Manifest, expected) -> Replay:
    """Return a whole verified decision or an evidence gap, never a partial run."""
    try:
        data = json.loads(text, object_pairs_hook=_unique)
        fields(data, ("schema", "manifest", "checksum", "case", "events", "decisions", "grade", "status"))
        manifest.verify(data["manifest"])
        if data["schema"] != SCHEMA:
            raise ValueError
        events = tuple(_decode(row) for row in data["events"])
        requests = tuple(expected)
        if not events or tuple(e.request for e in events) != requests:
            raise ValueError
        run = evaluate(requests, _Recorded(events))
        if data != json.loads(freeze(manifest, run, data["grade"])):
            raise ValueError
        return Replay(run, data["grade"])
    except Mismatch as exc:
        return Replay(None, None, str(exc))
    except (TypeError, KeyError, ValueError, RecursionError):
        return Replay(None, None, "Missing, duplicate or incompatible recording")
