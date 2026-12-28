from copy import deepcopy
import unittest
from routing_optimizer.bridge import reconcile
from routing_optimizer.nomination import digest

def sample():
    models = [dict(id=k, provider="lab", deployment="lab/"+k, revision="r3",
                   input_price_per_1m=i, output_price_per_1m=2*i)
              for i,k in enumerate(("Oak", "Ash", "Elm", "Fir"), 1)]
    policy = dict(id="C", version="team.3", routes=dict(plan=["Oak"], draft=["Ash","Elm"],
                  check=["Elm"]), reserves=dict(draft="Fir"), summary=["Ash"], breakdown=["Elm"],
                  min_quality=.8, max_cost=1, max_latency_ms=900, max_replans=1,
                  growth_factor=1, input=100, output=10, models=models)
    scope = dict(as_of="2026-12-01", months=12, volume=100, unit="USD/request",
                 shares=dict(summary=.8, breakdown=.2), excluded=dict(review="common"))
    attempts = [dict(id=str(i), group=g, stage=s, model=m, calls=n, kind=k,
                     input=100, output=10, source="measured")
                for i,(g,s,m,n,k) in enumerate([
                    ("summary","plan","Oak",80,"primary"), ("breakdown","plan","Oak",20,"primary"),
                    ("summary","draft","Ash",80,"primary"), ("breakdown","draft","Elm",20,"primary"),
                    ("breakdown","draft","Elm",3,"repeat"), ("breakdown","draft","Fir",1,"reserve"),
                    ("breakdown","check","Elm",19,"primary")])]
    ledger = dict(policy_pin=digest(policy), scope=deepcopy(scope), attempts=attempts, source="user",
                  fixed=dict(build=120, releases=2, per_release=4, upkeep=0, review=None,
                             correction=2, routing=1))
    return policy, ledger, scope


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

    def test_mismatched_group(self):
        policy, ledger, scope = sample()
        policy["summary"] = ["Elm"]
        ledger["policy_pin"] = digest(policy)
        with self.assertRaises(ValueError):
            reconcile(policy, ledger, scope=scope)
