from itertools import product
import unittest

from routing_optimizer import load_config, optimise


def branches(n):
    p = load_config("tests/inputs/parallel.json")
    p["stages"] = [dict(id=f"s{i}", type="model", models=list(p["models"]), after=[],
                        when=[list(p["cohorts"])[i % 2]]) for i in range(n)]
    return p


class Reachable(unittest.TestCase):
    def test_branch_oracle(self):
        p = branches(14)
        p["models"]["Writer"]["usd"] = .02
        r = optimise(p)
        audit = r["search"]
        self.assertEqual(audit["paths"], 16384)
        self.assertEqual(audit["reachable_mappings"], 128**2)
        self.assertEqual(audit["evaluated_policies"], 128**2)
        oracle = min(sum(a)*80 + sum(b)*20 for a,b in product(product((1,2), repeat=7),repeat=2))
        self.assertEqual(r["recommendation"]["monthly_usd"], oracle)

    def test_shared_and_restricted(self):
        p = branches(14)
        del p["stages"][0]["when"]
        p["cohorts"]["routine"]["outages"] = ["Writer"]
        p["cohorts"]["complex"]["allowed"] = {"s0":["Small"]}
        self.assertEqual(optimise(p)["search"]["reachable_mappings"],128)

    def test_guards(self):
        for size, limit in [(25, "4096"), (17, "100000")]:
            with self.assertRaisesRegex(ValueError,limit):
                optimise(branches(size))
