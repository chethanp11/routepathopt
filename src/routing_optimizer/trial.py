"""Optional, caller-owned adapter. No provider or credentials are bundled."""
from copy import deepcopy
from datetime import date

from .assessment import fingerprint
from .metering import BUCKETS, day, label, meter
from .simulation import fields, name, number, positive


def trial(plan, *, adapter=None, credential=None, approval=None, opt_in=False):
    """Preview a fixed synthetic batch, or invoke a caller's capped adapter."""
    plan = deepcopy(plan)
    fields(plan, ["dataset", "synthetic", "as_of", "calls", "tariffs", "max_calls", "max_usd"])
    label(plan["dataset"])
    if plan["synthetic"] is not True or not plan["calls"]:
        raise ValueError("Only a non-empty synthetic batch is supported")
    as_of = day(plan["as_of"])
    limit, maximum = positive(plan["max_calls"]), number(plan["max_usd"])
    rows, bounds, catalogue = [], [], {}
    for call in plan["calls"]:
        fields(call, ["id", "model", "revision", "tariff", "input_cap", "output_cap",
                      "other_cap", "stage", "kind"])
        label(call["id"])
        name(call["stage"])
        if call["kind"] not in ("model", "classifier", "grader"):
            raise ValueError("Unsupported operation")
        key, revision = name(call["model"]), label(call["revision"])
        if catalogue.setdefault(key, {"revision":revision})["revision"] != revision:
            raise ValueError("Conflicting versions")
        card = plan["tariffs"].get(label(call["tariff"]))
        if (not card or card["model"] != key or card["revision"] != revision
                or not day(card["from"]) <= as_of <= day(card["until"])
                or set(card["rates"]) != set(BUCKETS)):
            raise ValueError("Incomplete or incompatible tariff")
        if type(call["other_cap"]) is not int or call["other_cap"] < 0:
            raise ValueError("Supply a bound for every extra unit")
        prices = {k:number(v["usd"])/positive(v["per"]) for k,v in card["rates"].items()}
        worst = (positive(call["input_cap"])*max(prices[k] for k in ("uncached","read","write"))
                 + positive(call["output_cap"])*prices["output"] + call["other_cap"]*prices["other"])
        bounds.append(worst)
        rows.append(dict(call, ceiling_usd=float(worst)))
    meter(plan, catalogue, as_of)
    if len({c["id"] for c in rows}) != len(rows):
        raise ValueError("Duplicate dispatch")
    report = dict(plan_id=fingerprint(plan), dataset=plan["dataset"], intended=rows,
                  data_fields=["dataset", *sorted(plan["calls"][0])],
                  authorised_usd=float(maximum), max_calls=limit, batch_ceiling_usd=float(sum(bounds)),
                  status="dry_run", attempts=[], reserved_usd=0, spent_usd=0)
    if not opt_in:
        return report
    if (opt_in is not True or approval != report["plan_id"] or not credential
            or getattr(adapter, "enforces_caps", None) is not True or as_of != date.today()):
        raise ValueError("Need current approved plan, capped adapter and local credentials")
    spent = 0
    report["status"] = "complete"
    for i, (call, bound) in enumerate(zip(plan["calls"], bounds)):
        if i >= limit or spent + bound > maximum:
            report["status"] = "budget_stop"
            break
        report["reserved_usd"] = float(bound)
        args = dict(deepcopy(call), dataset=plan["dataset"])
        try:
            observation = adapter(args, credential=credential)
            fields(observation, ["status"], ["usage","billed_usd","stream","start_ms","first_ms",
                                             "last_ms","end_ms","ms"])
            event = {k:call[k] for k in ("id","stage","model","revision","kind")}
            event.update(observation, case=call["id"], attempt=1, date=plan["as_of"], source="measured")
            if event.get("billed_usd") is None:
                event["tariff"] = call["tariff"]
            row = meter(dict(plan, attempts=[event]), catalogue, as_of)["attempts"][call["id"]]
        except Exception as error:
            report["status"] = "timeout" if isinstance(error, TimeoutError) else "adapter_error"
            report["attempts"].append(dict(id=call["id"], status=report["status"], usd=None))
            break
        report["attempts"].append(row)
        if row["usd"] is None:
            report["status"] = "unknown_charge"
            break
        spent += row["usd"]
        report.update(spent_usd=float(spent), reserved_usd=0)
        if row["usd"] > bound or any((row.get("usage", {}).get(k) or 0) > call[k+"_cap"]
                                    for k in ("input","output","other")):
            report["status"] = "bound_breached"
            break
    return report
