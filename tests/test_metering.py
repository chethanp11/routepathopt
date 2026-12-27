import unittest
from routing_optimizer import assess
from test_assessment import profile


def sample():
    p = profile()
    stage = p["workflow"]["stages"][0]["id"]
    p["attempts"] = [dict(id="a1", case="c", stage=stage, attempt=1, kind="model",
                          model="Small", revision="rev1", date=p["as_of"], status="ok",
                          source="measured", start_ms=5, first_ms=25, last_ms=125, end_ms=135,
                          stream=True, usage=dict(input=12, read=2, write=1, output=4, other=0),
                          tariff="card")]
    p["tariffs"] = {"card": {"model":"Small", "revision":"rev1", "from":"2026-12-01",
                             "until":p["as_of"], "rates":{
                                 "uncached":dict(usd=2, per=1000), "output":dict(usd=10, per=1000000),
                                 "read":dict(usd=.001, per=1), "write":dict(usd=5, per=1000)}}}
    return p


class Meter(unittest.TestCase):
    def test_pricing_and_calibration(self):
        p = sample()
        m = p["workflow"]["models"]["Small"]
        del m["ms"], m["usd"]
        m["sample"] = "a1"
        r = assess(p)
        event = r["metering"]["attempts"]["a1"]
        self.assertEqual(event["usd"], .02504)
        self.assertEqual(event["source"], "derived")
        self.assertEqual((event["tokens_per_second"], event["ttft_ms"], event["elapsed_ms"]),
                         (30,20,130))
        self.assertEqual(r["inputs"]["models.Small.usd"]["value"], .02504)
        del p["attempts"][0]["usage"]["write"]
        self.assertIn("models.Small.usd", assess(p)["missing"])

    def test_reject_inconsistent(self):
        for edit in [dict(billed_usd=0), dict(revision="v2"), dict(date="2026-11-01"),
                     dict(end_ms=1), dict(usage=dict(input=3,read=2,write=2))]:
            p = sample()
            p["attempts"][0].update(edit)
            with self.assertRaises(ValueError):
                assess(p)
        p = sample()
        p["attempts"].append(dict(p["attempts"][0], id="repeat"))
        with self.assertRaises(ValueError):
            assess(p)

    def test_no_inferred_speed(self):
        for edit in [dict(stream=False),dict(first_ms=None),dict(last_ms=25),dict(usage=dict(output=1))]:
            p = sample()
            p["attempts"][0].update(edit)
            self.assertIsNone(assess(p)["metering"]["attempts"]["a1"]["tokens_per_second"])

    def test_parallel_work_and_timeout(self):
        p = sample()
        event = dict(p["attempts"][0])
        for k in ("tariff","usage","first_ms","last_ms","stream"):
            del event[k]
        p["attempts"].extend([dict(event, id="a2", kind="tool", stage="lookup", billed_usd=0),
                              dict(event, id="a3", kind="reserve", attempt=2, status="timeout",
                                   start_ms=135, end_ms=145)])
        m = assess(p)["metering"]
        self.assertIsNone(m["total_usd"])
        self.assertEqual(m["known_usd"], .02504)
        self.assertEqual(m["case_elapsed_ms"]["c"], 140)
        self.assertEqual(m["unpriced"], ["a3"])
        self.assertIsNone(m["attempts"]["a2"]["billable"]["output"])
