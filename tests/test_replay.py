import json
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

from routepathopt.evidence import Request, Outcome, Run
from routepathopt.replay import freeze, replay

SAMPLE = Path(__file__).parent / "recordings" / "card_handoff.json"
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
        self.assertEqual(text, freeze("cards", example(), False))
        with patch("builtins.open", side_effect=AssertionError), \
                patch("socket.socket", side_effect=AssertionError):
            result = replay(text, "cards", PLAN)
            self.assertEqual(result, replay(text, "cards", PLAN))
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
            result = replay(json.dumps(dict(data, **changes)), "cards", PLAN)
            self.assertTrue(result.gap)
            self.assertIsNone(result.run)
            self.assertIsNone(result.grade)
        for bad in ("", None, "{}", text.replace("A60_B40", "A40_B60", 1),
                    text.replace('"grade":', '"grade": true, "grade":'),
                    text.replace('"attempt": 1,', "", 1)):
            self.assertTrue(replay(bad, "cards", PLAN).gap)
        self.assertTrue(replay(text, "other", PLAN).gap)
        self.assertTrue(replay(text, "cards", PLAN[:-1]).gap)
        self.assertTrue(replay(text, "cards", [replace(PLAN[0], revision="v2"), *PLAN[1:]]).gap)

    def test_terminal_failure(self):
        failed = Run(example().events[:3])
        text = freeze("cards", failed, False)
        self.assertEqual(replay(text, "cards", PLAN[:3]).run.status, "refusal")
        with self.assertRaises(ValueError):
            freeze("cards", failed, True)
        with self.assertRaises(ValueError):
            Run((example().events[0],) * 2)
