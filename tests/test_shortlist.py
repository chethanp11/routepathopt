import itertools
import time
import unittest
from tempfile import TemporaryDirectory

from entry_app import EntryApp
from owner_app import endpoint
from routing_optimizer.jobs import Workspace
from routing_optimizer.nomination import fixed, validate
from routing_optimizer.shortlist import generate
from routing_optimizer.local import Source


class Application(EntryApp):
    limit = 8

    def __init__(self):
        super().__init__(mode="callback")
        self.s["plans"] = {"current": self.s["plans"]["current"]}
        self.s["limits"].update(requests=32, usd=4)

    def call(self, path, payload=None, timeout=None):
        if path == "capabilities":
            return dict(super().call(path), generate=dict(mode="eligible/1", limit=self.limit))
        if path == "execute":
            assert payload["bindings"] == payload["assignment"][payload["entry"]["label"]]
            self.s["plans"][payload["plan"]] = payload["assignment"]
            try:
                return super().call(path, payload, timeout)
            finally:
                if payload["plan"] != "current":
                    del self.s["plans"][payload["plan"]]
        return super().call(path, payload, timeout)


class Search(unittest.TestCase):
    def test_exhaustive_and_bounds(self):
        s = Application().s
        choices = ["a@1", "b@1", "c@1"]
        s["stages"] = {str(i): dict(kind="model", current="a@1", binding=str(i),
                                   eligible=choices) for i in range(5)}
        s["plans"]["current"] = {g: dict.fromkeys(s["stages"], "a@1") for g in s["groups"]}
        s.update(no_routing="current")
        s["limits"].update(requests=1000, usd=120)
        policy = dict(mode="eligible/1", limit=300)
        result, counts = generate(s, policy)
        self.assertEqual(counts["fixed"], "243")
        self.assertEqual({tuple(v["summary"].values()) for v in result["plans"].values()},
                         set(itertools.product(choices, repeat=5)))
        s["stages"]["4"]["binding"] = "3"
        for row in s["plans"]["current"].values():
            del row["4"]
        s["limits"].update(requests=28)
        result, counts = generate(s, policy)
        self.assertEqual((counts["possible"], counts["method"], len(result["plans"])), ("81","bounded",3))
        self.assertEqual(len(s["plans"]), 1)
        s["limits"].update(usd=0)
        self.assertFalse(generate(s, policy)[1]["within_caps"])

    def test_frozen_groups(self):
        s = Application().s
        policy = dict(mode="eligible/1", limit=12)
        s["groups"] = dict(summary=.45, breakdown=.3, third=.25)
        s["protocol"]["rules"]["third"] = s["protocol"]["rules"]["summary"]
        s["plans"]["current"]["third"] = s["plans"]["current"]["summary"]
        s["limits"].update(requests=100, usd=20)
        plans = generate(s, policy)[0]["plans"]
        self.assertEqual(len(plans), 8)
        self.assertEqual(sum(map(fixed, plans.values())), 2)
        del s["entry"]
        self.assertEqual(len(generate(s, policy)[0]["plans"]), 2)
        with self.assertRaises(ValueError):
            generate(EntryApp().s, policy)

    def test_authorise_stream_and_reopen(self):
        app = Application()
        with TemporaryDirectory() as root, endpoint(app) as url:
            w = Workspace(root, Source(url))
            p = w.action(dict(op="connect", title="generated"))
            q = dict(id=p["id"], rev=p["rev"])
            review = w.action(dict(op="estimate", **q))
            self.assertEqual(len(review["manifest"]), 4)
            app.limit = 2
            with self.assertRaises(ValueError):
                w.action(dict(op="start", approval=review, **q))
            app.limit = 8
            self.assertFalse(app.dispatched)
            w.action(dict(op="start", approval=review, **q))
            with self.assertRaises(ValueError):
                w.action(dict(op="start", approval=review, **q))
            for _ in range(600):
                if not w.jobs:
                    break
                time.sleep(.01)
            w = Workspace(root)
            d = w.action(dict(op="open", **q))["data"]
            packet = validate(d["packet"])
            self.assertEqual(packet["result"]["status"], "qualified")
            page = w.action(dict(op="events", cursor=1, run=d["run"], **q))
            self.assertEqual(page["events"][0]["sequence"], 2)
            self.assertEqual(page, w.action(dict(op="events", cursor=1, **q)))
            self.assertEqual(page["confirmed"], len(app.dispatched))
            self.assertAlmostEqual(page["settled_usd"], packet["result"]["experiment"]["total_usd"])
            with self.assertRaises(ValueError):
                w.action(dict(op="events", run="expired", **q))
