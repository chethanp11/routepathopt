from copy import deepcopy
import unittest

from routing_optimizer.retest import retest
from test_changes import snap,check


def fixture():
    shared=dict(stage="plan",model="M",revision="v1",prompt="p1",qualification="q1",
                handoff="input",check="plan")
    paths={k:[shared,dict(shared,stage="write",model=k,check=k,handoff="plan")] for k in ("A","B")}
    a=dict(version="v1",paths=paths,monthly_usd=100,accepted=1000,upkeep_usd=0)
    b=dict(deepcopy(a),version="v2",monthly_usd=90)
    b["paths"]["A"][0]["revision"]="v2"
    work={k:dict(once=dict(runs=2,hours={"engineering":1,"review":.5}),
                 current=dict(runs=1,fee_usd=1),proposal=dict(runs=2,fee_usd=1))
          for k in ("plan","A","B")}
    return dict(current=a,proposal=b,change=check(snap()),work=work,rates=dict(engineering=40,review=20),months=12)


class Retest(unittest.TestCase):
    def test_downstream(self):
        args=fixture()
        result=retest(**args)
        self.assertEqual(result["usd"],{"once":300,"current":3,"proposal":6})
        self.assertEqual(result["hours"]["once"],9)
        self.assertLess(result["net_saving_per_accepted"],0)
        self.assertEqual(len(result["checks"]["plan"]["prior"]["paths"]),2)
        self.assertEqual(result["checks"]["A"]["state"],"changed")
        del args["proposal"]["paths"]["B"]
        del args["work"]["B"]["proposal"]
        result=retest(**args)
        self.assertEqual(result["checks"]["B"]["state"],"retired")
        self.assertIn(("B","v1"),result["retired_models"])

    def test_price_only_and_added(self):
        args=fixture()
        p=snap()
        p["models"]["A"]["tariff"]["rates"]["uncached"]["usd"]=1
        args["change"]=check(p)
        args["proposal"]["paths"]["A"][0]["revision"]="v1"
        for w in args["work"].values(): del w["once"]
        self.assertEqual(retest(**args)["usd"]["once"],0)
        args["proposal"]["paths"]["A"].append(dict(args["proposal"]["paths"]["A"][1],check="qa"))
        self.assertEqual(retest(**args)["checks"]["qa"]["state"],"added")
        self.assertIsNone(retest(**args)["net_saving_per_accepted"])

    def test_unknown(self):
        args=fixture()
        del args["rates"]["engineering"]
        r=retest(**args)
        self.assertEqual(r["hours"]["once"],9)
        self.assertIsNone(r["net_saving_per_accepted"])
        args["rates"]["engineering"]=0
        self.assertEqual(retest(**args)["usd"]["once"],60)
        args["months"]=None
        self.assertIsNone(retest(**args)["net_saving_per_accepted"])
