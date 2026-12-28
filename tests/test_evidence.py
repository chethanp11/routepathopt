import subprocess
import sys
import unittest
from dataclasses import replace

from routing_optimizer.evidence import Request, evaluate
from response_adapter import fake


class Contract(unittest.TestCase):
    def setUp(self):
        self.request = Request("card1", "plan", "Small", "v1", "case1")

    def test_statuses(self):
        for status, tokens, micros, ms in [
            ("ok", 30, 100, 50), ("unmetered", None, None, 50),
            ("timeout", None, None, 500), ("refusal", 30, 100, 50),
            ("unavailable", 0, 0, 50)
        ]:
            with self.subTest(status=status):
                run = evaluate([self.request], fake(status))
                self.assertEqual(run, evaluate([self.request], fake(status)))
                self.assertEqual((run.status, run.events[0].tokens, run.micros, run.ms),
                                 (status, tokens, micros, ms))
                self.assertEqual(run.events[0].request.revision, "v1")

    def test_validate(self):
        for key, value in [("attempt", True), ("attempt", 0), ("kind", "unknown"),
                           ("case", "a sentence"), ("schema", "evaluation/2")]:
            with self.assertRaises(ValueError):
                replace(self.request, **{key: value})
        event = fake()(self.request)
        for key, value in [("tokens", None), ("micros", -1), ("ms", True),
                           ("status", "refusal"), ("schema", "other")]:
            with self.assertRaises(ValueError):
                replace(event, **{key: value})
        with self.assertRaises(ValueError):
            evaluate([replace(self.request, revision="v2")], lambda _: event)
        with self.assertRaises(ValueError):
            evaluate([self.request, self.request], fake())

    def test_missing_attempt_cost_stays_unknown(self):
        run = evaluate([self.request, replace(self.request, attempt=2)],
                       lambda r: fake("ok" if r.attempt == 2 else "timeout")(r))
        self.assertEqual((run.status, run.ms, run.micros), ("unmetered", 550, None))

    def test_offline_defaults(self):
        code = """
import os, sys
os.environ.clear()
def deny(event, args):
    if event.startswith('socket.'):
        raise AssertionError('unexpected network operation')
sys.addaudithook(deny)
from routing_optimizer import load_config, optimise
from routing_optimizer.evidence import Request, evaluate
import routing_optimizer.evidence as ev
assert not hasattr(ev, "fake")
from response_adapter import fake
assert evaluate([Request('a','b','c','v1','d')], fake()).status == 'ok'
from pathlib import Path
for p in Path('tests/inputs').glob('*.json'):
    optimise(load_config(p))
"""
        # No third-party modules on the import path, including in installed CI.
        import routing_optimizer
        from pathlib import Path
        root = str(Path(routing_optimizer.__file__).resolve().parents[1])
        subprocess.run([sys.executable, "-I", "-S", "-c",
                        f"import sys\nsys.path[:0]=[{root!r},str(__import__('pathlib').Path.cwd()/'tests')]\n" + code], check=True)
