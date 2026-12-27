from copy import deepcopy
import unittest
from unittest.mock import patch

from routing_optimizer.assessment import fingerprint
from routing_optimizer.historical_replay import matched_replay
from test_history import ingest, record
from test_coverage import alt


def bundle(rows):
    history = ingest(rows)
    operations, snapshots = {}, {}
    for e in history["events"]:
        operations.setdefault(e["path"],{}).setdefault(e["case"],[]).append(
            [e[k] for k in ("stage","stage_revision","attempt","kind","model","revision")])
        snapshots[e["snapshot"]] = dict(event_pin=fingerprint(e),status=e["status"],response_id="frozen")
    return dict(history=history,workflow="w1",paths={"base":"v1","cheap":"v2"},baseline="base",
                candidate="cheap",snapshots=snapshots,operations=operations,
                expected_pin=history["input_pin"])


def price(date, rate):
    card = {"model":"A","revision":"r1","from":date,"until":date,
            "rates":{k:dict(usd=rate,per=1000) for k in ("uncached","read","write","output")}}
    return dict(date=date,rates={"A":card},hourly_usd=50)


class Frozen(unittest.TestCase):
    def test_snapshots_and_costs(self):
        args = bundle([record(),alt(kind="tool",snapshot="tool1")])
        original = deepcopy(args)
        with patch("builtins.open",side_effect=AssertionError), patch("socket.socket",side_effect=AssertionError):
            a = matched_replay(**args,prices=price("2026-12-02",1))
            b = matched_replay(**args,prices=price("2026-12-03",2))
            c = matched_replay(**args)
        self.assertEqual(args,original)
        self.assertEqual(a["pairs"],b["pairs"])
        self.assertEqual(a["pairs"][0]["fixed"]["ms"],50)
        self.assertEqual(a["pairs"][0]["fixed"]["usd"],.05)
        self.assertEqual(a["replay_provider_usd"],0)
        self.assertEqual([x["hypothetical"][0]["fixed_usd"] for x in (a,b,c)],[.013,.026,None])
        self.assertNotEqual(a["pricing_pin"],b["pricing_pin"])
        del args["snapshots"]["tool1"]
        self.assertEqual(matched_replay(**args)["excluded"],{"snapshot_gap":1})

    def test_overlap(self):
        args = bundle([record(),alt(snapshot="y"),record(case="c2",snapshot="z"),
                       record(case="c3",snapshot="a"),alt(case="c3",context="ctx2",snapshot="b"),
                       record(case="c4",split="selection",snapshot="s")])
        r = matched_replay(**args)
        self.assertEqual(r["excluded"],dict(context_mismatch=1,missing_path=1))
        self.assertEqual((r["population"],r["overlap"],r["unmatched"]),(3,1/3,2/3))
        args["operations"]["cheap"]["c1"] = []
        self.assertFalse(matched_replay(**args)["pairs"])
        args["history"]["events"][0]["usd"] = 0
        with self.assertRaises(ValueError):
            matched_replay(**args)
