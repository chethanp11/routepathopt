import unittest, tempfile, time, threading, json
from copy import deepcopy
from urllib.request import Request, urlopen
from urllib.error import HTTPError
from owner_app import Owner, run, scope, endpoint
from routing_optimizer import rank, assignments, digest, nominate, validate
from routing_optimizer.nomination import attempt_cost
from routing_optimizer.local import Source, server
from routing_optimizer.jobs import Workspace


class Technical(unittest.TestCase):
    def setUp(self):
        self.d = run()
        self.s = self.d["scope"]

    def freeze(self):
        self.d["frozen"] = digest(rank(self.s, self.d["selection"]))

    def test_slots(self):
        self.s["stages"]["shared"] = self.s["stages"]["draft"].copy()
        maps = list(assignments(self.s, 100))
        self.assertEqual(len(maps), 4)
        for m in maps:
            for row in m.values():
                self.assertEqual(set(row), {"planner", "draft"})
                self.assertEqual(row["planner"], "rules@1")
        for k, bad in [
            ("sql", dict(kind="tool", eligible=["X@1"])),
            ("shared", dict(kind="model", current="rules@1", binding="draft")),
            ("draft", dict(self.s["stages"]["draft"], signal="final_answer")),
        ]:
            s = deepcopy(self.s)
            s["stages"][k] = bad
            with self.assertRaises(ValueError):
                list(assignments(s, 3))

    def test_selection_and_signoff(self):
        p = nominate(self.d)
        self.assertEqual(validate(p), p)
        r = p["result"]
        self.assertEqual(r["status"], "qualified")
        self.assertEqual(r["candidate"], "mixed")
        self.assertFalse(r["search"]["complete"])
        self.assertEqual(r["fixed"], "current")
        self.assertAlmostEqual(r["validation"]["mixed"]["usd_per_accepted"], 0.011)
        self.assertAlmostEqual(r["experiment"]["total_usd"], 0.36)
        for change in ["critical", "score", "coverage", "missing", "grade"]:
            d = deepcopy(self.d)
            v = next(r for r in d["holdout"] if r["plan"] == "mixed")
            if change == "critical":
                v["checks"]["reconciles"] = False
            if change == "score":
                v["score"] = 0.5
            if change == "coverage":
                d["holdout"].pop()
            if change == "missing":
                v["attempts"][0]["usd"] = None
            if change == "grade":
                v["evaluation_usd"] = None
            self.assertEqual(nominate(d)["result"]["status"], "blocked")

    def test_equal_pass_rate(self):
        for v in self.s["protocol"]["rules"].values():
            v["min_score"] = 0
        self.freeze()
        self.d["holdout"][1]["score"] = 0.99
        self.assertIn(
            "final quality below", " ".join(nominate(self.d)["result"]["reasons"])
        )

    def test_tie_and_fixed(self):
        for r in self.d["selection"]:
            if r["plan"] == "mixed":
                r["attempts"][-1]["usd"] = 0.02
        self.assertEqual(rank(self.s, self.d["selection"])["candidate"], "current")
        for r in self.d["selection"]:
            if r["plan"] == "small":
                r.update(accepted=True, score=1, checks={"reconciles": True})
        self.assertEqual(rank(self.s, self.d["selection"])["candidate"], "small")

    def test_identity_and_units(self):
        p = nominate(self.d)
        for path in ("schema", "result", "id", "ledger", "scope"):
            bad = deepcopy(p)
            if path == "result":
                bad["result"]["unit"] = "USD/month"
            elif path == "ledger":
                bad["evidence"]["selection"][0]["attempts"][0]["usd"] = 10
            elif path == "scope":
                bad["evidence"]["scope"]["revision"] = "changed"
            else:
                bad[path] = "different"
            with self.assertRaises(ValueError):
                validate(bad)
        self.d["holdout"][0]["attempts"][0]["id"] = self.d["selection"][0]["attempts"][
            0
        ]["id"]
        with self.assertRaises(ValueError):
            nominate(self.d)

    def test_unknown_usage_and_provenance(self):
        a = self.d["selection"][0]["attempts"][0]
        a.pop("usd")
        self.assertIsNone(attempt_cost(a))
        a.update(
            input_tokens=20, output_tokens=5, input_per_million=2, output_per_million=4
        )
        self.assertAlmostEqual(attempt_cost(a), 0.00006)
        a["usd"] = 0
        with self.assertRaises(ValueError):
            attempt_cost(a)
        for v in ["synthetic", "prompt", "answer", "api_key"]:
            with self.assertRaises(ValueError):
                nominate(dict(self.d, **{v: "excluded"}))

    def test_no_change(self):
        self.s["plans"] = {"current": self.s["plans"]["current"]}
        for k in ("selection", "holdout"):
            self.d[k] = [r for r in self.d[k] if r["plan"] == "current"]
        self.freeze()
        self.assertIn("Baseline only", " ".join(nominate(self.d)["result"]["reasons"]))


class Runs(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.path = t.name
        self.owner = Owner()
        self.w = Workspace(t.name, self.owner)

    def start(self, p):
        q = dict(id=p["id"], rev=p["rev"])
        a = self.w.action(dict(op="validate", **q))
        request = dict(op="start", approval=a, **q)
        self.w.action(request)
        with self.assertRaises(ValueError):
            self.w.action(request)
        for i in range(500):
            if not self.w.jobs:
                break
            time.sleep(0.01)
        self.assertFalse(self.w.jobs)
        return self.w.action(dict(op="open", **q))

    def test_live(self):
        with endpoint(self.owner) as url:
            self.w.source = Source(url)
            self.owner.opaque = True
            self.assertIn("notice", self.w.action(dict(op="connect", title="opaque")))
            self.owner.opaque = False
            p = self.w.action(dict(op="connect", title="actual"))
            self.assertFalse(self.owner.dispatched)
            p = self.start(p)
            self.assertEqual(p["data"]["state"], "finished")
            self.assertEqual(p["data"]["packet"]["result"]["status"], "qualified")
            self.assertEqual(len(self.owner.dispatched), 20)
            self.assertEqual(len(self.owner.receipts), 20)
            restored = Workspace(self.path)
            self.assertEqual(restored.action(dict(op="open", id=p["id"])), p)
            self.assertNotIn("ranking", restored.store.get(p["id"]))

    def test_uncertain(self):
        self.owner.fail_once = True
        p = self.start(self.w.action(dict(op="connect", title="a")))
        self.assertEqual(p["data"]["state"], "reconcile")
        self.w = Workspace(self.path, self.owner)
        q = dict(id=p["id"], rev=p["rev"])
        with self.assertRaises(ValueError):
            self.w.action(dict(op="validate", **q))
        p = self.w.action(dict(op="reconcile", **q))
        self.assertEqual(self.start(p)["data"]["state"], "finished")
        self.assertEqual(len(self.owner.dispatched), 20)

    def test_cap_and_conflict(self):
        p = self.w.action(dict(op="connect", title="a"))
        q = dict(id=p["id"], rev=p["rev"])
        a = self.w.action(dict(op="validate", **q))
        a["max_usd"] = 999
        with self.assertRaises(ValueError):
            self.w.action(dict(op="start", approval=a, **q))
        args = dict(
            op="configure",
            plans=["current", "mixed"],
            limits=dict(self.owner.s["limits"], usd=0),
            **q,
        )
        self.w.action(args)
        with self.assertRaises(ValueError):
            self.w.action(args)
        with self.assertRaises(ValueError):
            self.w.action(dict(op="validate", id=p["id"], rev=2))
        self.assertFalse(self.owner.dispatched)

    def test_auth(self):
        http = server(self.w)
        threading.Thread(target=http.serve_forever, daemon=True).start()
        self.addCleanup(http.server_close)
        self.addCleanup(http.shutdown)
        with self.assertRaises(ValueError):
            server(self.w, http.server_port)
        for origin in ("https://example.org", "http://" + http.address):
            with self.assertRaises(HTTPError) as c:
                urlopen(
                    Request(
                        "http://" + http.address + "/api",
                        data=b"{}",
                        headers={"Origin": origin, "Content-Type": "application/json"},
                    )
                )
            self.assertEqual(c.exception.code, 403)

    def test_no_inline_credentials(self):
        for url in (
            "http://example.org",
            "https://x:y@localhost",
            "https://localhost?key=secret",
        ):
            with self.assertRaises(ValueError):
                Source(url)

    def test_project_isolation_interruption_and_resume(self):
        from contextlib import closing

        a = self.w.action(dict(op="connect", title="one"))
        b = self.w.action(dict(op="fork", id=a["id"], rev=1, title="two"))
        self.w.action(
            dict(op="configure", id=a["id"], rev=1, plans=["current", "mixed"])
        )
        with closing(self.w.store.db()) as db:
            db.execute("BEGIN")
            db.execute("UPDATE projects SET title='lost'")
        reopened = Workspace(self.path)
        self.assertEqual(reopened.store.get(b["id"]), b)
        self.assertEqual(reopened.store.get(a["id"])["title"], "one")
        self.assertNotIn("small", reopened.store.get(a["id"])["data"]["scope"]["plans"])
        self.assertFalse(self.owner.dispatched)

    def test_stop_and_cursor(self):
        blocked = threading.Event()
        original = self.owner.call

        def pause(path, *args, **kw):
            if path == "execute":
                blocked.wait(3)
            return original(path, *args, **kw)

        self.owner.call = pause
        p = self.w.action(dict(op="connect", title="a"))
        q = dict(id=p["id"], rev=p["rev"])
        a = self.w.action(dict(op="validate", **q))
        self.w.action(dict(op="start", approval=a, **q))
        self.w.action(dict(op="stop", **q))
        blocked.set()
        for _ in range(150):
            if not self.w.jobs:
                break
            time.sleep(0.01)
        p = self.w.action(dict(op="open", **q))
        self.assertEqual(p["data"]["state"], "stopped")
        self.assertEqual(self.start(p)["data"]["state"], "finished")
        ev = self.w.action(dict(op="events", cursor=0, **q))
        self.assertEqual(len(ev["events"]), 20)
        self.assertFalse(
            self.w.action(dict(op="events", cursor=ev["cursor"], **q))["events"]
        )
        self.assertEqual(len(self.owner.dispatched), 20)
