import unittest
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from threading import Event

from routing_optimizer.budget import Budget, BudgetStop, measure
from routing_optimizer.evidence import Request
from teaching.fixture import fake

REQ = Request("case", "analyse", "Small", "v1", "input")
PRICES = {("model", "Small", "v1"): 100, ("tool", "grade", "v1"): 100}


class Limits(unittest.TestCase):
    def test_zero_exact_partial_and_retry(self):
        def job(budget):
            budget.call(REQ, fake("refusal"))
            budget.call(replace(REQ, attempt=2), fake())
            budget.call(replace(REQ, kind="tool", model="grade", stage="check"), fake())
            return True
        for dollars, calls, used, done in [(0, 3, 0, False), (300, 0, 0, False),
                                           (299, 4, 2, False), (300, 2, 2, False),
                                           (300, 3, 3, True)]:
            report = measure([("a", job), ("b", job)], Budget(dollars, calls, PRICES))
            self.assertEqual(report["untested"], ["b"] if done else ["a", "b"])
            self.assertEqual(report["experiment"]["spent_micros"], 100 * used)
            self.assertEqual(report["experiment"]["calls"], used)
            self.assertNotIn("winner", report)
        self.assertEqual(measure([("a", job)], Budget(300, 3, PRICES))["status"], "complete")

    def test_unsafe_bound(self):
        for ceiling in (None, True, -1, float("inf"), 1.2):
            b = Budget(1000, 5, {("model", "Small", "v1"): ceiling})
            with self.assertRaisesRegex(BudgetStop, "unpriced"):
                b.call(REQ, lambda _: self.fail("called"))
            self.assertEqual(b.report()["calls"], 0)
        b = Budget(500, 10, PRICES)
        with self.assertRaisesRegex(BudgetStop, "unpriced"):
            b.call(replace(REQ, revision="v2"), fake())

    def test_reconcile(self):
        b = Budget(200, 10, PRICES)
        b.call(REQ, fake("unavailable"))
        b.call(REQ, fake("timeout"))
        b.call(REQ, fake())
        self.assertEqual(b.report()["reserved_micros"], 100)
        self.assertEqual(b.report()["spent_micros"], 100)
        with self.assertRaises(BudgetStop):
            b.call(REQ, fake())
        b = Budget(500, 10, PRICES)
        with self.assertRaisesRegex(BudgetStop, "ceiling_breached"):
            b.call(REQ, lambda r: replace(fake()(r), micros=101))
        self.assertEqual(b.report()["spent_micros"], 101)
        with self.assertRaises(BudgetStop):
            b.call(REQ, fake())

    def test_concurrent_reservation(self):
        started, finish = Event(), Event()
        b = Budget(100, 10, PRICES)

        def slow(req):
            started.set()
            self.assertTrue(finish.wait(5))
            return fake()(req)

        with ThreadPoolExecutor(2) as pool:
            first = pool.submit(b.call, REQ, slow)
            try:
                self.assertTrue(started.wait(2))
                with self.assertRaisesRegex(BudgetStop, "cost_limit"):
                    pool.submit(b.call, REQ, fake()).result(timeout=2)
            finally:
                finish.set()
            self.assertEqual(first.result().micros, 100)
        self.assertEqual(b.report()["calls"], 1)

    def test_timeout_without_meter(self):
        b = Budget(100, 2, PRICES)

        def timeout(_):
            raise TimeoutError

        result = measure([("a", lambda ledger: ledger.call(REQ, timeout))], b)
        self.assertEqual(result["reason"], "unmeasured_timeout")
        self.assertEqual(result["experiment"]["reserved_micros"], 100)
        self.assertEqual(result["untested"], ["a"])
