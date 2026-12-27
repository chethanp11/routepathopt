"""Compact, synthetic serial card recordings. No network or language model."""
import json
from dataclasses import replace
from pathlib import Path

from routing_optimizer.evidence import Outcome, Request, Run
from routing_optimizer.manifest import Manifest
from routing_optimizer.replay import freeze, replay

STAGES = ("plan", "analyse", "draft")
# Per attempt (microdollars, milliseconds). Grading is experiment-only.
RATES = {"Small": (10000, 100), "Medium": (20000, 200), "Capable": (40000, 300)}
CEILINGS = {("model", k, "v1"): cost for k, (cost, _) in RATES.items()}
CEILINGS["tool", "rubric", "v1"] = 500
FULL = "total100_A60_B40"


def fixture(scenario):
    source = json.loads((Path(__file__).parent / "fixtures/cards.json").read_text())
    if scenario == "handoff":
        for row in source["cases"]:
            row["responses"] = source["handoff"].get(row["id"], row["responses"])
    return source


def pins(source, scenario, partition):
    return Manifest(source["dataset"], scenario, "cards-prompt-v1",
                    tuple((m, "v1") for m in RATES), (), "rubric-v1", "usd-v1",
                    tuple(f"{part}-{key}" for part, ids in partition["ids"].items()
                          for key in ids), partition["seed"])


def grade(answer):
    """The reviewer sees only the normalised answer. No model or path ID."""
    if answer == "pending":
        return None
    return answer == FULL


def recording(case, path, code):
    """Expand the frozen path column into attempts, preserving the handoff."""
    if code not in {"F", "M", "R", "T", "U"}:
        raise ValueError("Unknown response code")
    events = []
    value = "card"
    for stage, model in zip(STAGES, path):
        cost, ms = RATES[model]
        req = Request(case, stage, model, "v1", value)
        if stage == "analyse" and code in ("R", "T"):
            events.append(Outcome(req, "timeout", 10, cost, 500, None))
            if code == "T":
                break
            req = replace(req, attempt=2)
        if stage == "plan":
            value = "get_groups"
        elif stage == "analyse":
            value = "total100" if code == "M" else FULL
        elif code == "U":
            value = "pending"
        events.append(Outcome(req, "ok", 30, cost, ms, value))
    return Run(tuple(events))


def observe(case, path, code, manifest, budget):
    recorded = recording(case, path, code)
    # The fixture contains a recorded assessment, separate from regrading.
    known = None if code == "U" else code in ("F", "R")
    frozen = freeze(manifest, recorded, known)
    result = replay(frozen, manifest, [e.request for e in recorded.events])
    if result.gap:
        raise ValueError(result.gap)
    events = result.run.events
    for event in events:
        budget.call(event.request, lambda _: event)
    answer = events[-1].output_id
    check = Request(case, "grade", "rubric", "v1", answer or "no_answer", kind="tool")

    def reviewer(request):
        mark = grade(request.input_id)
        return Outcome(request, "ok", 0, 500, 1, str(mark))

    verdict = budget.call(check, reviewer)
    if verdict.output_id != str(result.grade):
        raise ValueError("Grade disagrees with frozen result")
    return dict(grade=result.grade, delivered=answer is not None, answer=answer,
                ms=result.run.ms, attempt_micros=result.run.micros,
                retry_micros=sum(e.micros for e in events if e.request.attempt > 1),
                correction_micros=30000 if code == "M" else 0,
                timeouts=sum(e.status == "timeout" for e in events))
