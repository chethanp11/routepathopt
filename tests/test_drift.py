import unittest
from routing_optimizer.drift import drift,METRICS
from test_history import record,ingest


def run(before,after,minimum=1):
    return drift(ingest(before),ingest([dict(r,date="2026-12-02") for r in after]),
                 workflow="w1",split="held_out",windows=[["2026-12-01"]*2,["2026-12-02"]*2],
                 minimum=minimum,thresholds=dict.fromkeys(METRICS,0))


class Drift(unittest.TestCase):
    def test_mix_and_version(self):
        rows=[record(),record(case="b",cohort="rare")]
        self.assertFalse(run(rows,rows)["review"])
        r=run(rows,rows+[record(case="c",stage_revision="s2"),record(case="d",cohort="new"),
                         record(case="e")])
        self.assertIn("new_cohort",r["changes"]["new"]["reasons"])
        self.assertIn("mix",r["changes"]["routine"]["reasons"])
        self.assertIn("versions",r["changes"]["routine"]["reasons"])
        self.assertNotIn("acceptance",r["changes"]["routine"]["reasons"])

    def test_gaps(self):
        a=[record()]
        b=[record(billed_usd=None,end_ms=None,input=15,status="unavailable",grade=None)]
        c=run(a,b)["changes"]["routine"]
        self.assertIn("usd",c["gaps"])
        self.assertIn("p95_ms",c["gaps"])
        self.assertIn("unavailable",c["reasons"])
        self.assertIn("tokens",c["reasons"])
        self.assertEqual(run(a,b,2)["changes"]["routine"]["deltas"],{})
