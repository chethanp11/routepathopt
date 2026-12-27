from datetime import date
import unittest
from routing_optimizer.trial import trial


def batch():
    today = date.today().isoformat()
    rates = {k:dict(usd=v, per=1000) for k,v in
             dict(uncached=2, read=1, write=3, output=5, other=0).items()}
    card = dict(model="A", revision="r1", rates=rates)
    card.update({"from":today,"until":today})
    calls = [dict(id=k, model="A", revision="r1", stage="check", kind="grader", tariff="price",
                  input_cap=10, output_cap=4, other_cap=0) for k in ("x","y")]
    return dict(dataset="synthetic-v1", synthetic=True, as_of=today, calls=calls,
                tariffs={"price":card},max_calls=2,max_usd=.06)


class Fake:
    enforces_caps = True
    def __init__(self, failure=None):
        self.calls = 0
        self.failure = failure

    def __call__(self, request, *, credential):
        self.calls += 1
        if self.failure:
            raise self.failure
        return dict(status="ok", usage=dict(input=10, read=1, write=0, output=4, other=0),
                    start_ms=1, first_ms=2, last_ms=22, end_ms=24, stream=True)


def run_fake(plan, fake):
    return trial(plan,adapter=fake,approval=trial(plan)["plan_id"],credential="test-only",opt_in=True)


class Trial(unittest.TestCase):
    def test_preview_and_budget(self):
        p, f = batch(), Fake()
        self.assertEqual(trial(p,adapter=f)["batch_ceiling_usd"],.1)
        self.assertEqual(f.calls,0)
        r = run_fake(p,f)
        self.assertEqual(r["status"],"budget_stop")
        self.assertEqual(r["spent_usd"],.039)
        self.assertEqual(r["attempts"][0]["tokens_per_second"],150)
        self.assertEqual(f.calls,1)
        self.assertNotIn("test-only",str(r))

    def test_fail_closed(self):
        p, f = batch(), Fake()
        pin = trial(p)["plan_id"]
        for opts in ({},dict(credential="example"),dict(approval=pin)):
            with self.assertRaises(ValueError):
                trial(p,adapter=f,opt_in=True,**opts)
        p["calls"][0]["output_cap"] = 5
        with self.assertRaises(ValueError):
            trial(p,adapter=f,opt_in=True,approval=pin,credential="example")
        del p["tariffs"]["price"]["rates"]["write"]
        with self.assertRaises(ValueError):
            run_fake(p,f)
        self.assertEqual(f.calls,0)

    def test_timeout_and_redaction(self):
        for ex in (TimeoutError("private"), RuntimeError("private")):
            f = Fake(ex)
            r = run_fake(batch(), f)
            self.assertEqual((r["spent_usd"],r["reserved_usd"],f.calls),(0,.05,1))
            self.assertNotIn("private", str(r))
