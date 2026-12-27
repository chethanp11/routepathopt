"""Version pins for an offline decision. Store identifiers, never raw data."""
from dataclasses import asdict, dataclass, fields

from .evidence import VERSION, identifier


class Mismatch(ValueError):
    """Only field names, never values from the recording, appear in messages."""


@dataclass(frozen=True)
class Manifest:
    dataset: str
    scenario: str
    prompt: str
    models: tuple[tuple[str, str], ...]
    tools: tuple[tuple[str, str], ...]
    grader: str
    prices: str
    splits: tuple[str, ...]
    seed: int
    contract: str = VERSION
    schema: str = "experiment/1"

    def __post_init__(self):
        for value in (self.dataset, self.scenario, self.prompt, self.grader, self.prices):
            identifier(value)
        if self.schema != "experiment/1" or self.contract != VERSION:
            raise ValueError("Unsupported manifest schema or contract")
        if type(self.seed) is not int:
            raise ValueError("Expected integer seed")
        if not isinstance(self.splits, tuple) or not self.splits:
            raise ValueError("Missing split IDs")
        for split in self.splits:
            identifier(split)
        if len(set(self.splits)) != len(self.splits):
            raise ValueError("Duplicate split ID")
        if not self.models:
            raise ValueError("Missing model versions")
        for pins in (self.models, self.tools):
            if not isinstance(pins, tuple):
                raise ValueError("Expected immutable version pairs")
            for pair in pins:
                if not isinstance(pair, tuple) or len(pair) != 2:
                    raise ValueError("Invalid version pair")
                for value in pair:
                    identifier(value)
            if len(set(pins)) != len(pins):
                raise ValueError("Duplicate version pair")

    def check(self, run):
        for event in run.events:
            req = event.request
            pins = self.models if req.kind == "model" else self.tools
            if (req.model, req.revision) not in pins:
                raise Mismatch("Unpinned " + req.kind + " revision")

    def record(self):
        data = asdict(self)
        for key in ("models", "tools"):
            data[key] = [list(pair) for pair in sorted(data[key])]
        data["splits"] = sorted(self.splits)
        return data

    def verify(self, record):
        if not isinstance(record, dict):
            raise Mismatch("Missing experiment manifest")
        expected = self.record()
        changed = [f.name for f in fields(self)
                   if type(record.get(f.name)) is not type(expected[f.name])
                   or record.get(f.name) != expected[f.name]]
        if record.keys() - expected.keys():
            changed.append("unexpected fields")
        if changed:
            raise Mismatch("Recompute after change to " + ", ".join(changed))
