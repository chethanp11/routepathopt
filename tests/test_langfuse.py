import unittest
from routing_optimizer.exports import map_export
from test_history import settings,record


def mapping():
    base=record()
    meta={k:base[k] for k in ("workflow","case","cohort","path","policy","stage","stage_revision",
                              "context","split","origin","model","revision","attempt","status")}
    meta.update(charge_source="bill")
    options=settings([base])
    options["catalogue"]["A"]["deployment"]="model-a"
    return dict(options,mapping={"g":meta,"retry":dict(meta,attempt=2,grade=True)})


def fixture():
    root=dict(id="p",traceId="t",parentObservationId=None,type="SPAN",
              startTime="2026-12-01T00:00:00Z",totalCost=.3)
    call=dict(root,id="g",parentObservationId="p",type="GENERATION",providedModelName="model-a",
              totalCost=.1,costDetails={"total":.1},endTime="2026-12-01T00:00:01Z",level="ERROR",
              usageDetails=dict(input=10,output=2,cache_read_input_tokens=4))
    return dict(schema="langfuse-observations-v2/1",rows=[root,call,
        dict(call,id="retry",level="DEFAULT",totalCost=.2,costDetails={"total":.2},
             startTime=call["endTime"],endTime="2026-12-01T00:00:02Z")])


class Langfuse(unittest.TestCase):
    def test_nested(self):
        p=fixture()
        r=map_export(p,**mapping())
        a,b=r["events"]
        self.assertAlmostEqual(a["usd"]+b["usd"],.3)
        self.assertEqual((a["status"],b["read"],b["attempt"]),("failed",4,2))
        self.assertEqual(r["ignored_parent_totals"],1)
        self.assertIsNone(b["tokens_per_second"])
        self.assertIsNone(b["ttft_ms"])
        p["rows"][2].update(totalCost=None,costDetails=None)
        self.assertIsNone(map_export(p,**mapping())["events"][1]["usd"])

    def test_rejected(self):
        for key in ("parentObservationId","input","schema"):
            p=fixture()
            (p if key=="schema" else p["rows"][1])[key]="unknown"
            with self.assertRaises(ValueError):
                map_export(p,**mapping())
