"""Test application only. Classification precedes execution, tariffs are test inputs."""
import time
from owner_app import Owner, classify, now
from routing_optimizer import Recorder


class EntryApp(Owner):
    def __init__(self, basis="separate", mode="recording"):
        super().__init__(paths=True)
        self.s["no_routing"] = None  # Locked planner and reviewer have different deployments.
        observations = {}
        self.s["entry"] = dict(source="local-sql", revision="intent-1", mode=mode,
                               default=None, events=observations, fallbacks={})
        for cases in self.s["cases"].values():
            for cid in cases:
                text = "show breakdown by segment" if int(cid[-1]) % 2 else "show portfolio total"
                label = "breakdown" if classify(text, 2) else "summary"
                cases[cid] = label
                observations[cid] = dict(id="obs." + cid, label=label, reason=None, at=now(),
                                         basis=basis, usd=.001 if basis == "separate" else None)
        # Keep strict timestamp ordering even on clocks with coarse precision.
        last = max(e["at"] for e in observations.values())
        if now() <= last:
            time.sleep(.002)

    def execute(self, cid, name):
        event = self.s["entry"]["events"][cid]
        choice = dict(event=event["id"], label=event["label"], revision="intent-1", at=now())
        row = super().execute(cid, name)
        if event["basis"] == "included":
            choice["included_in"] = row["attempts"][0]["id"]
        return dict(row, choice=choice)


def capture(app=None):
    app = app or EntryApp()
    recorder = Recorder(app.s)
    names = app.s["plans"]
    for split in ("selection", "holdout"):
        for cid in app.s["cases"][split]:
            for name in names:
                recorder.observe(**app.execute(cid, name))
        if split == "selection":
            names = recorder.freeze()
    return recorder.snapshot()
