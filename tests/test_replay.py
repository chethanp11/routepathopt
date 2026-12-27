import json
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

from routing_optimizer.manifest import Manifest
from routing_optimizer.evidence import Request, Outcome, Run
from routing_optimizer.replay import freeze, replay

SAMPLE = Path(__file__).parent / "recordings" / "card_handoff.json"
PINS = Manifest(dataset="cards-v1", scenario="cards", prompt="draft-v3",
                models=(("Capable", "v1"), ("Small", "v1")), tools=(("Totals", "v2"),),
                grader="groups-v1", prices="usd-v1", splits=("test-1",), seed=17)
PLAN = (
    Request("card1", "plan", "Capable", "v1", "case1"),
    Request("card1", "breakdown", "Totals", "v2", "get_groups", kind="tool"),
    Request("card1", "analyse", "Small", "v1", "A60_B40"),
    Request("card1", "analyse", "Small", "v1", "A60_B40", attempt=2),
    Request("card1", "draft", "Small", "v1", "total100"),
)


def example():
    return Run((
        Outcome(PLAN[0], "ok", 40, 40000, 300, "get_groups"),
        Outcome(PLAN[1], "ok", 0, 20000, 350, "A60_B40"),
        Outcome(PLAN[2], "refusal", 5, 1000, 60, None),
        Outcome(PLAN[3], "ok", 30, 10000, 100, "total100"),
        Outcome(PLAN[4], "ok", 25, 10000, 100, "total100_only"),
    ))


class ReplayTests(unittest.TestCase):
    def test_offline_handoff(self):
        text = SAMPLE.read_text()
        self.assertEqual(text, freeze(PINS, example(), False))
        with patch("builtins.open", side_effect=AssertionError), \
                patch("socket.socket", side_effect=AssertionError):
            result = replay(text, PINS, PLAN)
            self.assertEqual(result, replay(text, PINS, PLAN))
        self.assertIsNone(result.gap)
        self.assertIs(result.grade, False)
        self.assertEqual(result.run, example())
        self.assertEqual(result.run.events[1].output_id, "A60_B40")
        self.assertEqual((result.run.status, result.run.micros, result.run.ms), ("ok", 81000, 910))

    def test_mismatch_is_a_gap(self):
        text = SAMPLE.read_text()
        data = json.loads(text)
        rows = data["events"]
        for changes in [
            {"events": rows[:-1]}, {"events": rows + rows[-1:]}, {"events": rows[::-1]},
            {"events": rows[:1] + rows[2:]}, {"case": "other"}, {"schema": "replay/2"},
            {"grade": 1}, {"status": "timeout"}, {"decisions": []}, {"unexpected": True},
        ]:
            result = replay(json.dumps(dict(data, **changes)), PINS, PLAN)
            self.assertTrue(result.gap)
            self.assertIsNone(result.run)
            self.assertIsNone(result.grade)
        for bad in ("", None, "{}", text.replace("A60_B40", "A40_B60", 1),
                    text.replace('"grade":', '"grade": true, "grade":'),
                    text.replace('"attempt": 1,', "", 1)):
            self.assertTrue(replay(bad, PINS, PLAN).gap)
        self.assertTrue(replay(text, replace(PINS, scenario="other"), PLAN).gap)
        self.assertTrue(replay(text, PINS, PLAN[:-1]).gap)
        self.assertTrue(replay(text, PINS, [replace(PLAN[0], revision="v2"), *PLAN[1:]]).gap)

    def test_terminal_failure(self):
        failed = Run(example().events[:3])
        text = freeze(PINS, failed, False)
        self.assertEqual(replay(text, PINS, PLAN[:3]).run.status, "refusal")
        with self.assertRaises(ValueError):
            freeze(PINS, failed, True)
        with self.assertRaises(ValueError):
            Run((example().events[0],) * 2)


class ManifestTests(unittest.TestCase):
    def test_version_changes_invalidate_reuse(self):
        text = SAMPLE.read_text()
        for key, value in [
            ("dataset", "cards-v2"), ("scenario", "other"), ("prompt", "new"),
            ("models", (("Small", "v3"),)), ("tools", ()), ("grader", "groups-v2"),
            ("prices", "usd-v2"), ("splits", ("test-2",)), ("seed", 18)
        ]:
            result = replay(text, replace(PINS, **{key: value}), PLAN)
            self.assertIsNone(result.run)
            self.assertIn(key, result.gap)
        changed = json.loads(text)
        changed["manifest"].update(contract="future", grader="other", prices="other")
        self.assertEqual(replay(json.dumps(changed), PINS, PLAN).gap,
                         "Recompute after change to grader, prices, contract")

    def test_repeatable_and_strict(self):
        pins = replace(PINS, models=PINS.models[::-1])
        self.assertEqual(freeze(pins, example(), False), SAMPLE.read_text())
        with self.assertRaisesRegex(ValueError, "tool"):
            freeze(replace(pins, tools=()), example(), False)
        with self.assertRaisesRegex(ValueError, "model"):
            freeze(replace(pins, models=pins.models[:1]), example(), False)
        for key, value in [("splits", ()), ("seed", True), ("dataset", "free text"),
                           ("tools", (("a",),)), ("contract", "other")]:
            with self.assertRaises(ValueError):
                replace(pins, **{key: value})
        data = json.loads(SAMPLE.read_text())
        data["manifest"]["private_field"] = "unused"
        self.assertEqual(replay(json.dumps(data), pins, PLAN).gap,
                         "Recompute after change to unexpected fields")
        data = json.loads(SAMPLE.read_text())
        data["events"][0]["micros"] = 0
        self.assertIsNone(replay(json.dumps(data), pins, PLAN).run)
