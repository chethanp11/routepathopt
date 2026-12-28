import runpy
import unittest
from routing_optimizer.bridge import reconcile
from routing_optimizer.nomination import digest

sample = runpy.run_path("scripts/check_bridge.py")["sample"]


class Bridge(unittest.TestCase):
    def test_explicit(self):
        p,l,s = sample()
        result = reconcile(p,l,scope=s)
        self.assertAlmostEqual(result["monthly_usd"],21 + .00012*(100+160+60+9+4+57))
        self.assertEqual(result["catalogue"]["Fir"]["revision"], "r3")
        del p["models"][0]["input_price_per_1m"]
        l["policy_pin"] = digest(p)
        with self.assertRaises(ValueError):
            reconcile(p,l,scope=s)
        for r in l["attempts"][:2]:
            del r["input"],r["output"]
            r["usd"] = .02
        self.assertGreater(reconcile(p,l,scope=s)["monthly_usd"],23)

    def test_reject(self):
        for change in (lambda p,l,s: p["routes"].pop("draft"),
                       lambda p,l,s: p["models"].pop(),
                       lambda p,l,s: s.update(months=9),
                       lambda p,l,s: s.update(unit="accepted"),
                       lambda p,l,s: l.update(source="fallback"),
                       lambda p,l,s: l["fixed"].update(upkeep=None),
                       lambda p,l,s: l["attempts"].append(l["attempts"][0])):
            p,l,s = sample()
            change(p,l,s)
            l["policy_pin"] = digest(p)
            with self.assertRaises(ValueError):
                reconcile(p,l,scope=s)
        p,l,s = sample()
        p["models"][0]["input_price_per_1m"] = 9
        with self.assertRaises(ValueError):
            reconcile(p,l,scope=s)
