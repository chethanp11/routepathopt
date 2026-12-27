from itertools import count
import runpy
import unittest

from routing_optimizer.overhead import benchmark_lookup


class Bench(unittest.TestCase):
    def test_observations(self):
        f=runpy.run_path("scripts/check_resolution.py")["fixture"]()
        r=benchmark_lookup(**f,repeats=100)
        self.assertEqual(r["counts"],dict(review=4,fallback=1,invalid_route=0))
        self.assertIsNone(r["regression"])
        for k in ("resolver","fixed"):
            self.assertEqual(r[k]["completions"],100)
            self.assertEqual(r[k]["lookups_per_second"],100e9/r[k]["duration_ns"])
            self.assertLessEqual(r[k]["p50_ms"],r[k]["p99_ms"])
        clock=count(step=2000000).__next__
        self.assertTrue(benchmark_lookup(**f,repeats=5,clock=clock,target_ms=1)["regression"])
        r=benchmark_lookup(**f,repeats=10,clock=lambda:None,target_ms=1)
        self.assertIsNone(r["regression"])
        self.assertIsNone(r["resolver"]["p95_ms"])
