"""Contract tests use minimal records. External archives stay outside the project."""
import json
import tempfile
import unittest
from pathlib import Path
from runpy import run_path

from routing_optimizer.jobs import Workspace

scicode_summary = run_path(str(Path(__file__).resolve().parents[1] / "examples" /
                                "integrations" / "hal_scicode.py"))["scicode_summary"]


def archive():
    return dict(
        config=dict(benchmark_name="scicode"),
        results=dict(successful_tasks=["a"], failed_tasks=["b"], latencies={}),
        raw_logging_results=[dict(
            id="span", op_name="openai.chat.completions.create", parent_id=None,
            exception=None, ended_at="2025-04-24T01:15:43+00:00", weave_task_id="a",
            output=dict(id="response", model="m", choices=["private"],
                        usage=dict(prompt_tokens=12, completion_tokens=3)))],
        total_usage={"m": dict(prompt_tokens=12, completion_tokens=3)},
        total_cost=1,
    )


def summary(d):
    return scicode_summary(json.dumps(d).encode())


class Baseline(unittest.TestCase):
    def test_read_only_reopen(self):
        data = summary(archive())
        self.assertTrue(data["historical"])
        self.assertEqual(data["baseline"], dict(requests=2, accepted=1, calls=1,
                         traced_requests=1, timed_requests=0, input_tokens=12, output_tokens=3))
        with tempfile.TemporaryDirectory() as t:
            w = Workspace(Path(t))
            p = w.action(dict(op="import", title="archive", data=data))
            self.assertNotIn("private", json.dumps(p))
            self.assertFalse(p["data"]["access"]["can_test"])
            w = Workspace(Path(t))
            q = dict(id=p["id"], rev=p["rev"])
            self.assertEqual(w.action(dict(q, op="baseline")), data)
            for op in ("start", "send", "export", "configure"):
                with self.assertRaisesRegex(ValueError, "Read-only"):
                    w.action(dict(q, op=op))

    def test_reject_ambiguous_usage(self):
        d = archive()
        first = d["raw_logging_results"][0]
        d["raw_logging_results"].append(dict(first, id="another"))
        with self.assertRaisesRegex(ValueError, "repeated"):
            summary(d)
        d["raw_logging_results"].pop()
        for change in (dict(parent_id="outer"), dict(exception="error"),
                       dict(weave_task_id="unknown"), dict(output=dict(first["output"], model="other"))):
            with self.assertRaises(ValueError):
                summary(dict(d, raw_logging_results=[dict(first, **change)]))
        d["total_usage"]["m"]["prompt_tokens"] += 1
        with self.assertRaisesRegex(ValueError, "reconcile"):
            summary(d)

    def test_missing_provenance_and_empty_measures(self):
        with tempfile.TemporaryDirectory() as t:
            w = Workspace(Path(t))
            data = dict(visibility="final", revision="r", baseline={"usd": None})
            self.assertIn("notice", w.action(dict(op="import", title="empty", data=data)))
            data["baseline"]["calls"] = 1
            p = w.action(dict(op="import", title="legacy", data=data))
            with self.assertRaisesRegex(ValueError, "source"):
                w.action(dict(op="baseline", id=p["id"], rev=p["rev"]))
            with self.assertRaises(ValueError):
                w.action(dict(op="import", title="bad", data=dict(data, source="only")))
