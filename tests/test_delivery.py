import json
import runpy
import unittest

from routing_optimizer import assess
from routing_optimizer.studio import calculate
from routing_optimizer.coverage import coverage
from routing_optimizer.historical_replay import matched_replay
from routing_optimizer.assessment import fingerprint
from routing_optimizer.exports import map_export
from routing_optimizer.drift import drift,METRICS
from test_langfuse import mapping,fixture


class Delivery(unittest.TestCase):
    def test_selection_to_verdict(self):
        example=runpy.run_path("scripts/check_selection.py")["example"]
        for loss in (True,False):
            data=example(loss=loss)
            r=assess(data)
            self.assertEqual(calculate(dict(source=json.dumps(data)))["report"],r)
            self.assertEqual(r["comparison"]["validated_savings_usd"],None if loss else 81)
            self.assertEqual(r["policy"] is None,loss)
            self.assertEqual(r["stage_analysis"]["verify"]["models"],{"standard":"A","exception":"B"})

    def test_local_trace_to_review(self):
        m=mapping()
        p=fixture()
        approved=m["approved"]
        approved["snapshot"]={"a","b"}
        for k,v in m["mapping"].items():
            v.update(snapshot="a" if k=="g" else "b",review_minutes=0)
        fixed=map_export(p,**m)
        params=dict(workflow="w1",paths={"base":"v1","alt":"v2"},baseline="base")
        c=coverage(fixed,**params,split="held_out",cohorts=["routine"])
        self.assertEqual(c["needs_replay"][0]["path"],"alt")
        approved["path"].add("alt")
        approved["policy"].add("v2")
        approved["snapshot"].update(["c","d"])
        for k,v in m["mapping"].items():
            v.update(path="alt",policy="v2",snapshot="c" if k=="g" else "d")
        alt=map_export(p,**m)
        events=fixed["events"]+alt["events"]
        h=dict(fixed,events=events,input_pin=fingerprint(events))
        operations={k:{"c1":[["plan","s1",i,"model","A","r1"] for i in (1,2)]}
                    for k in params["paths"]}
        snapshots={r["snapshot"]:dict(event_pin=fingerprint(r),status=r["status"],
                   response_id="frozen" if r["status"]=="ok" else None) for r in events}
        r=matched_replay(h,**params,candidate="alt",snapshots=snapshots,
                         operations=operations,expected_pin=h["input_pin"])
        self.assertEqual(r["matched"],1)
        self.assertAlmostEqual(r["pairs"][0]["fixed"]["usd"],.3)
        for row in p["rows"]:
            for k in ("startTime","endTime"):
                if k in row: row[k]=row[k].replace("12-01","12-02")
        p["rows"][-1].update(totalCost=None,costDetails=None,endTime=None)
        after=map_export(p,**m)
        check=drift(fixed,after,workflow="w1",split="held_out",minimum=1,
                    thresholds=dict.fromkeys(METRICS,0),windows=[["2026-12-01"]*2,["2026-12-02"]*2])
        self.assertIn("usd",check["changes"]["routine"]["gaps"])
        self.assertIn("p95_ms",check["changes"]["routine"]["gaps"])
