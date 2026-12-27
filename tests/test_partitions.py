import unittest

from routing_optimizer.partitions import split


def records():
    return [dict(id=f"row{i}", case=f"case{i}", group=f"g{i}", cohort="routine",
                 date=f"2026-01-{i+1:02d}") for i in range(9)]


class PartitionTests(unittest.TestCase):
    def test_transitive_and_repeats(self):
        rows = records()
        rows[0]["case"] = rows[1]["case"]
        rows[1]["group"] = rows[2]["group"]
        a = split(rows)
        self.assertEqual(a, split(reversed(rows)))
        self.assertNotEqual(a["ids"], split(rows, seed=19)["ids"])
        self.assertTrue(any({"row0", "row1", "row2"} <= set(ids)
                            for ids in a["ids"].values()))
        self.assertEqual(sorted(sum(a["ids"].values(), [])), [r["id"] for r in rows])

    def test_dates_exclusions_and_thin_cohort(self):
        rows = records()
        rows[0]["group"] = rows[2]["group"]
        rows[3]["date"] = rows[4]["date"]
        rows[-1]["cohort"] = "rare"
        rows[5]["exclude"] = "withdrawn"
        result = split(rows, chronological=True, minimum=2)
        by_id = {r["id"]: r for r in rows}
        train, select, hold = [[by_id[k]["date"] for k in keys]
                               for keys in result["ids"].values()]
        self.assertLess(max(train), min(select))
        self.assertLess(max(select), min(hold))
        self.assertEqual(result["exclusions"], {"row5": "withdrawn"})
        self.assertEqual(result["counts"]["held_out"]["rare"], 1)
        self.assertIn(["held_out", "rare"], result["insufficient"])
        self.assertNotIn("row5", sum(result["ids"].values(), []))

    def test_split_does_not_consume_grades(self):
        rows = records()
        a = split(rows, chronological=True)
        for row in rows:
            if row["id"] in a["ids"]["held_out"]:
                row["grade"] = False
        self.assertEqual(split(rows, chronological=True), a)
        with self.assertRaises(ValueError):
            split(rows + rows[:1])
        rows[0]["case"] = rows[-1]["case"]
        with self.assertRaises(ValueError):
            split(rows, chronological=True)
