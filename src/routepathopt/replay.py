"""Replay a synthetic serial decision from immutable, ordered responses."""
import json
from dataclasses import asdict, dataclass, fields as members

from .evidence import Outcome, Request, Run, evaluate, identifier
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


def freeze(scenario, run, grade):
    """Encode normalised response values, without prompts or customer text."""
    identifier(scenario)
    if type(grade) is not bool or (grade and run.events[-1].output_id is None):
        raise ValueError("Expected a consistent final grade")
    record = dict(schema=SCHEMA, scenario=scenario, case=run.events[0].request.case,
                  events=[asdict(e) for e in run.events], decisions=_decisions(run),
                  grade=grade, status=run.status)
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


def replay(text, scenario, expected):
    """Return a whole verified decision or an evidence gap, never a partial run."""
    try:
        data = json.loads(text, object_pairs_hook=_unique)
        fields(data, ("schema", "scenario", "case", "events", "decisions", "grade", "status"))
        if data["schema"] != SCHEMA or scenario != data["scenario"]:
            raise ValueError
        events = tuple(_decode(row) for row in data["events"])
        requests = tuple(expected)
        if not events or tuple(e.request for e in events) != requests:
            raise ValueError
        run = evaluate(requests, _Recorded(events))
        if data != json.loads(freeze(scenario, run, data["grade"])):
            raise ValueError
        return Replay(run, data["grade"])
    except (TypeError, KeyError, ValueError, RecursionError):
        return Replay(None, None, "Missing, duplicate or incompatible recording")
