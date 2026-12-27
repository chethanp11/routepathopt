import unittest

from routing_optimizer import assess
from test_profiling import sample,recorded,plan
from routing_optimizer.profiling import collect


class Measured(unittest.TestCase):
    def test_two_prices(self):
        p=sample()
        p["measurements"]=recorded(p,lambda c:dict(ms=12,billed_usd=.1 if c["upstream"] else .01))
        r=assess(p)["recommendation"]
        self.assertEqual(r["monthly_usd"],1100)
        self.assertEqual(r["execution"]["routine"]["steps"]["summarise"]["usd"],.1)
        p["workflow"]["volume"]+=1
        with self.assertRaises(ValueError): assess(p)

    def test_context_reversal_and_missing(self):
        p=sample()
        w=p["workflow"]
        w["models"]["B"]=dict(w["models"]["A"],deployment="beta")
        w["stages"][0]["models"].append("B")
        def prices(c):
            price = {("extract","A"):.01,("extract","B"):.03}.get((c["stage"],c["model"]))
            return dict(ms=10,billed_usd=price or (.15 if c["upstream"]==["A"] else .01))
        p["measurements"]=recorded(p,prices)
        r=assess(p)["recommendation"]
        self.assertEqual(r["mapping"]["routine"],["B","A"])
        self.assertEqual(r["monthly_usd"],400)
        p["measurements"]=collect(p,plan(p),recordings={})
        self.assertIsNone(assess(p)["policy"])

    def test_parallel_retry(self):
        p=sample()
        w=p["workflow"]
        w["schema"]="routing-optimizer/2"
        for s in w["stages"]: s.update(type="model",after=[])
        w["stages"][0]["replan"]=dict(limit=1,failures={"routine":1})
        w["stages"].append(dict(id="tool",type="tool",after=[],usd=.01,ms=14))
        q=plan(p)
        records={k:dict(date=p["as_of"],revision="r1",ms=10,billed_usd=.02,
                        status="failed" if not q["cells"][v["cell"]]["stage"]=="summarise"
                        and v["attempt"]==1 else "ok") for k,v in q["jobs"].items()}
        p["measurements"]=collect(p,q,recordings=records)
        r=assess(p)["recommendation"]
        self.assertEqual(r["monthly_usd"],700)
        self.assertEqual(r["outcomes"]["routine"]["latency"],20)
