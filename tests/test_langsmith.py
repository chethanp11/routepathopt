import unittest
from routing_optimizer.exports import map_export
from test_history import ingest,record
from test_langfuse import mapping


def fixture():
    root=dict(id="chain",trace_id="tr",parent_run_id=None,run_type="chain",
              start_time="2026-12-01T00:00:00Z",total_cost=.8)
    leaf=dict(root,id="g",parent_run_id="chain",run_type="llm",model_name="model-a",
              total_cost=.2,error=True,prompt_tokens=10,completion_tokens=2,
              prompt_tokens_details=dict(cache_read=3,cache_creation=0),
              end_time="2026-12-01T00:00:01Z")
    retry=dict(leaf,id="retry",start_time=leaf["end_time"],end_time="2026-12-01T00:00:02Z",
               error=False,total_cost=.5,feedback_stats={"accepted":dict(n=1,avg=1)})
    tool=dict(root,id="tool",parent_run_id="chain",run_type="tool",total_cost=.1)
    return dict(schema="langsmith-runs/1",rows=[root,leaf,retry,tool])


def opts():
    o=mapping()
    o["mapping"]["tool"]=dict(o["mapping"]["g"],stage="lookup")
    del o["mapping"]["retry"]["grade"]
    o["approved"]["stage"].add("lookup")
    return o


class Langsmith(unittest.TestCase):
    def test_native_equivalence(self):
        p=fixture()
        r=map_export(p,**opts())
        self.assertAlmostEqual(sum(x["usd"] for x in r["events"]),.8)
        self.assertEqual(r["summary"]["missing_grade"],2)
        t,a,b=r["events"]
        self.assertEqual((a["status"],b["read"],t["kind"]),("failed",3,"tool"))
        self.assertIsNone(b["tokens_per_second"])
        native=record(attempt=2,billed_usd=.5,read=3,write=0,other=None,output=2,start_ms=1000,
                      end_ms=2000,stream=False,first_ms=None,review_minutes=None,snapshot=None,
                      delivered=None,critical=None)
        self.assertEqual(ingest([native])["events"][0],b)
        p["rows"][2]["total_cost"]=None
        self.assertIsNone(map_export(p,**opts())["events"][2]["usd"])

    def test_repricing_and_invalid(self):
        p,o=fixture(),opts()
        o["mapping"]["retry"].update(tariff="a",other_units=0)
        o["tariffs"]["a"]={"model":"A","revision":"r1","from":"2026-11-01","until":"2026-12-31",
            "rates":{k:dict(usd=1,per=1000) for k in ("uncached","read","output")}}
        r=map_export(p,**o)
        self.assertEqual(r["conflicts"][0]["repriced_usd"],.012)
        self.assertEqual(r["events"][2]["usd"],.5)
        p["rows"][1]["parent_run_id"]="missing"
        with self.assertRaises(ValueError): map_export(p,**o)
        with self.assertRaises(ValueError): map_export(dict(p,schema="unknown"),**o)
