import os
import tempfile
import threading
import time
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

from owner_app import Owner, run
from routing_optimizer import Recorder, discover, nominate
from routing_optimizer.jobs import Workspace
from routing_optimizer.local import server, launch
from routing_optimizer.recording import audit


class Intake(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name)
        self.owner = Owner()
        self.w = Workspace(self.path, self.owner)

    def test_offline_recovery(self):
        p = self.w.action(dict(op="new", title="first"))
        q = dict(op="connect", attach=p["id"], rev=1)
        saved = self.w.action(q)
        with self.assertRaises(ValueError):
            self.w.action(q)
        with closing(self.w.store.db()) as db:
            db.execute("update projects set data='{'")
        offline = Workspace(self.path)
        restored = offline.action(dict(op="open", id=p["id"]))
        self.assertTrue(restored["recovered"])
        self.assertEqual(restored["data"], saved["data"])
        self.assertFalse(self.owner.dispatched)
        self.w.store.path.chmod(0o400)
        with self.assertRaisesRegex(ValueError, "Read-only"):
            Workspace(self.path)

    def test_launch(self):
        with patch.object(Path, "read_bytes", side_effect=FileNotFoundError):
            with self.assertRaisesRegex(ValueError, "Reinstall"):
                server(self.w)
        with server(self.w) as a:
            with patch("http.server.ThreadingHTTPServer.serve_forever"), patch("builtins.print"):
                launch(self.w, a.server_port, True)

    def test_read_only(self):
        caps = self.owner.call("capabilities")
        caps.pop("can_test")
        caps["scope"]["stages"]["shared"] = dict(caps["scope"]["stages"]["planner"])
        with patch.object(self.owner, "call", return_value=caps):
            p = self.w.action(dict(op="connect", title="locked"))
            self.assertEqual(p["data"]["state"], "read_only")
            caps.update(expires="2020-01-01T00:00:00Z")
            with self.assertRaisesRegex(ValueError, "expired"):
                discover(self.owner)
            caps.update(can_read=False)
            with self.assertRaisesRegex(ValueError, "revoked"):
                discover(self.owner)
        with patch.object(self.owner, "call", side_effect=lambda *a, **k: time.sleep(.1)):
            with self.assertRaisesRegex(ValueError, "timed out"):
                discover(self.owner, timeout=.01)
        event = threading.Event()
        event.set()
        with self.assertRaisesRegex(ValueError, "cancelled"):
            discover(self.owner, cancel=event)
        with patch.dict(os.environ, ROUTING_TOKEN="private-test-reference"):
            with self.assertRaises(ValueError):
                self.w.action(dict(op="new", title="private-test-reference"))
        self.assertFalse(self.owner.dispatched)

    def test_owner_runs(self):
        o = self.owner
        rec = Recorder(o.s)
        for split in ("selection", "holdout"):
            plans = o.s["plans"] if split == "selection" else rec.freeze()
            for cid in o.s["cases"][split]:
                for plan in plans:
                    row = o.execute(cid, plan)
                    first = row["attempts"][0]
                    first.update(ms=None)
                    row["attempts"].insert(0, dict(first, id=first["id"] + ".retry",
                                                  kind="retry", status="failed", usd=.001))
                    result = rec.observe(**row)
                    self.assertAlmostEqual(result["execution_usd"],
                                           sum(a["usd"] for a in row["attempts"]))
        d = rec.snapshot()
        self.assertEqual(nominate(d)["result"]["status"], "qualified")
        self.assertEqual(audit(d["selection"])["unknown_timing"], 24)
        self.assertEqual(audit(d["selection"])["unknown_usage"], 36)
        row = o.execute("selection0", "small")
        row["attempts"][-1]["deployment"] = "bigram@1"
        with self.assertRaisesRegex(ValueError, "deployment"):
            Recorder(o.s).observe(**row)

    def test_partial_and_aggregate(self):
        d = run()
        p = self.w.action(dict(op="import", title="partial",
                               data=dict(scope=d["scope"], selection=d["selection"][:1])))
        self.assertEqual(p["data"]["state"], "partial")
        p = self.w.action(dict(op="import", title="totals",
                               data=dict(revision="r", visibility="final", baseline={"requests": 4})))
        self.assertIsNone(p["data"]["scope"])
        self.assertNotIn("usd", p["data"]["access"]["baseline"])
        self.assertFalse(self.owner.dispatched)

    def test_revoke_after_first_request(self):
        original = self.owner.call

        def guarded(path, *args, **kwargs):
            result = original(path, *args, **kwargs)
            if path == "capabilities" and self.owner.dispatched:
                result["can_test"] = False
            return result

        self.owner.call = guarded
        p = self.w.action(dict(op="connect", title="test"))
        q = dict(id=p["id"], rev=1)
        a = self.w.action(dict(op="estimate", **q))
        self.assertEqual(a["manifest"], self.owner.s["plans"])
        self.w.action(dict(op="start", approval=a, **q))
        for _ in range(200):
            if not self.w.jobs:
                break
            time.sleep(.01)
        self.assertEqual(len(self.owner.dispatched), 1)
        status = self.w.action(dict(op="status", **q))
        self.assertEqual(status["state"], "interrupted")
        self.assertEqual(len(status["events"]), 1)
        self.assertIsNone(status["pending"])
