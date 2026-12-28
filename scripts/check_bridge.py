"""Run with both wheels installed. All example rates and counts are synthetic."""
from copy import deepcopy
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


if __name__ == "__main__":
    from routing_decider.policy import validate_policy
    from routing_decider.economics import estimate_inference_cost

    p, l, s = sample()
    for price in (1, 3):
        p["models"][0]["input_price_per_1m"] = price
        l["policy_pin"] = digest(validate_policy(p))
        models = {m["id"]: m for m in p["models"]}
        reference = sum(estimate_inference_cost(models[x["model"]], x["input"], x["output"])
                        * x["calls"] for x in l["attempts"])
        assert abs(reconcile(p,l,scope=s)["monthly_usd"] - 21 - reference) < 1e-9
    print("Synthetic two-package reconciliation passed")
