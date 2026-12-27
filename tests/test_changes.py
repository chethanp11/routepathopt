import unittest
from routing_optimizer.assessment import fingerprint
from routing_optimizer.changes import changes
from routing_optimizer.metering import BUCKETS


def snap():
    card={"version":"q1","revision":"v1","from":"2026-01-01","until":"2026-12-31",
          "currency":"USD","selected":True,
          "rates":{k:dict(version="a",usd=2,per=1000) for k in BUCKETS}}
    return dict(schema="assumptions/1",version="s1",source="measured",configuration="p1",
                window=["2026-12-01","2026-12-10"],shares=dict(standard=1),
                models={"A":dict(deployment="lab/alpha",revision="v1",tariff=card)})


def check(p,seen=()):
    return changes(snap(),p,approved_pin=fingerprint(snap()),
                   thresholds=dict(share=.05,usd_per_unit=.0001),seen=seen)


class Changes(unittest.TestCase):
    def test_dedup(self):
        p=snap()
        self.assertIsNone(check(p)["event_id"])
        rate=p["models"]["A"]["tariff"]["rates"]["read"]
        rate.update(version="b",usd=2000,per=1000000)
        self.assertFalse(check(p)["changes"])
        rate.update(usd=1000)
        r=check(p)
        self.assertEqual(r["changes"][0]["field"],["price","A","read"])
        self.assertEqual(r["changes"][0]["after"],.001)
        self.assertTrue(r["event_id"])
        self.assertIsNone(check(p,[r["event_id"]])["event_id"])

    def test_missing(self):
        p=snap()
        model=p["models"]["A"]
        model["tariff"]["until"]="2026-11-01"
        self.assertIn(["A","stale_price"],check(p)["gaps"]["current"])
        model["tariff"]=None
        self.assertIsNone(check(p)["event_id"])
        model["revision"]=None
        self.assertIn(["A","missing_revision"],check(p)["gaps"]["current"])
        model["revision"]="v2"
        p["shares"]=dict(standard=.95,new=.05)
        self.assertEqual([v["field"] for v in check(p)["changes"]],[["mix","new"],["revision","A"]])
