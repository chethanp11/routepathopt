import json
import unittest
from copy import deepcopy
from tempfile import TemporaryDirectory
from pathlib import Path
from runpy import run_path

from entry_app import EntryApp
from routing_optimizer import Recorder
from routing_optimizer.jobs import Workspace

otel = run_path(str(Path(__file__).resolve().parents[1] / "examples/integrations/otel.py"))


def sample():
    app = EntryApp()
    row = app.execute("selection1", "current")
    trace, root = "1" * 32, "2" * 16
    spans = [dict(traceId=trace, spanId=root, name="private", attributes=[])]
    payload = dict(resourceSpans=[dict(scopeSpans=[dict(spans=spans)])])
    mapping = {}
    for i, a in enumerate(row["attempts"], 3):
        span = str(i) * 16
        spans.append(dict(traceId=trace, spanId=span, parentSpanId=root,
                          status=dict(code=1), startTimeUnixNano="1", endTimeUnixNano="1000001",
                          attributes=[dict(key="api_key", value=dict(stringValue="private")),
                                      dict(key="gen_ai.usage.input_tokens", value=dict(intValue="8"))]))
        mapping[trace + "/" + span] = {k: a[k] for k in ("id","kind","stage","deployment","usd")}
    return app, row, payload, mapping, spans


class Spans(unittest.TestCase):
    def test_unknowns_and_grade(self):
        app, row, payload, mapping, spans = sample()
        view = otel["project"](payload, mapping)
        self.assertNotIn("private", json.dumps(view))
        row["attempts"] = otel["attempts"](view)
        rec = Recorder(app.s)
        self.assertEqual(rec.observe(**row)["execution_usd"], sum(a["usd"] for a in row["attempts"]))
        spans[1].pop("status")
        spans.pop(0)
        view = otel["project"](payload, mapping)
        self.assertFalse(view["complete_parentage"])
        with self.assertRaises(ValueError):
            otel["attempts"](view)
        summary = otel["snapshot"](view, source="owner", revision="r1", as_of=app.s["as_of"])
        self.assertIsNone(summary["baseline"]["output_tokens"])
        self.assertNotIn("usd", summary["baseline"])
        with TemporaryDirectory() as root:
            p = Workspace(root).action(dict(op="import", data=summary, title="check"))
            self.assertEqual(p["data"]["state"], "aggregate")

    def test_deduplication(self):
        _, _, payload, mapping, spans = sample()
        a, b, *_ = mapping
        for case in ("wrapper", "duplicate", "alias", "unpriced"):
            m, s = deepcopy(mapping), deepcopy(spans)
            if case == "wrapper":
                m["1"*32 + "/" + "2"*16] = dict(m[a], id="wrapper")
            elif case == "duplicate":
                s.append(s[-1])
            elif case == "alias":
                m[b]["id"] = m[a]["id"]
            else:
                del m[a]["usd"]
                self.assertIsNone(otel["project"](payload, m)["spans"][0]["amount"])
                continue
            with self.assertRaises(ValueError):
                otel["project"](dict(resourceSpans=[dict(scopeSpans=[dict(spans=s)])]), m)
