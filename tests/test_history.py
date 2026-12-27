import csv
import io
import json
import unittest

from routing_optimizer.history import import_traces, IDS


def record(**changes):
    row = dict(workflow="w1",case="c1",cohort="routine",path="base",policy="v1",
               stage="plan",stage_revision="s1",context="ctx1",model="A",revision="r1",
               attempt=1,kind="model",status="ok",date="2026-12-01",currency="USD",
               clock="relative_ms",unit="count",split="held_out",origin="observed",
               input=10,read=2,write=1,output=3,other=0,billed_usd=.05,start_ms=0,
               first_ms=20,end_ms=50,stream=True,grade=True,critical=False,delivered=True,
               snapshot="response1",review_minutes=0)
    return dict(row,**changes)


def settings(rows):
    return dict(approved={k:{r.get(k) for r in rows} for k in IDS+("snapshot",)},
                catalogue={"A":{"revision":"r1"}},tariffs={},as_of="2026-12-27")


def ingest(rows):
    return import_traces(json.dumps(rows),fmt="json",**settings(rows))


class Import(unittest.TestCase):
    def test_equivalent(self):
        rows = [record(),record(attempt=2,grade=None,billed_usd=0,end_ms=None)]
        stream = io.StringIO()
        out = csv.DictWriter(stream,fieldnames=list(rows[0]))
        out.writeheader()
        for r in rows:
            out.writerow({k:str(v).lower() if type(v) is bool else v for k,v in r.items()})
        r = ingest(rows)
        self.assertEqual(r,import_traces(stream.getvalue(),fmt="csv",**settings(rows)))
        self.assertEqual(r["summary"]["missing_grade"],1)
        self.assertIsNone(r["events"][0]["tokens_per_second"])
        self.assertIsNone(r["events"][1]["elapsed_ms"])
        self.assertEqual(r["events"][1]["usd"],0)

    def test_duplicates_and_rejections(self):
        a = record(billed_usd=None)
        r = ingest([a,a,record(clock="seconds"),record(end_ms=1),record(read=10),record(unit="K")])
        self.assertEqual(r["summary"]["duplicates"],1)
        self.assertEqual(r["summary"]["rejected"],4)
        self.assertEqual(r["summary"]["missing_cost"],1)
        self.assertFalse(r["complete"])
        self.assertFalse(ingest([a,record()])["events"])

    def test_privacy(self):
        for k in ("case","prompt","credential","model"):
            with self.assertRaisesRegex(ValueError,"^Trace schema or identifier rejected$"):
                import_traces(json.dumps([record(**{k:"private"})]),fmt="json",**settings([record()]))

    def test_derived(self):
        rows = [record(billed_usd=None,tariff="dec")]
        opts = settings(rows)
        opts["tariffs"]["dec"] = {"model":"A","revision":"r1","from":"2026-12-01",
            "until":"2026-12-31","rates":{k:dict(usd=1,per=1000) for k in ("uncached","read","write","output")}}
        r = import_traces(json.dumps(rows),fmt="json",**opts)["events"][0]
        self.assertEqual((r["usd"],r["cost_source"]),(.013,"derived"))
