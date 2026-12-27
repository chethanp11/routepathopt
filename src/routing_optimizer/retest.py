"""Validation impact, common checks and incremental cost with explicit scope."""
from .assessment import fingerprint
from .metering import label
from .simulation import number, positive, fields


def _checks(policy):
    fields(policy,["version","paths","monthly_usd","accepted","upkeep_usd"])
    label(policy["version"])
    checks,models={},set()
    for path,stages in policy["paths"].items():
        label(path)
        if not stages:
            raise ValueError("Empty path")
        prefix=[]
        for row in stages:
            fields(row,["stage","model","revision","prompt","qualification","handoff","check"])
            for value in row.values():
                label(value)
            models.add((row["model"],row["revision"]))
            prefix.append(row)
            key=row["check"]
            signature=fingerprint(prefix)
            if key in checks and checks[key]["pin"]!=signature:
                raise ValueError("Shared check must cover identical dependencies")
            checks.setdefault(key,dict(pin=signature,paths=[]))["paths"].append(path)
    return checks,models


def _sum(values):
    return None if None in values else sum(values)


def _work(row,rates):
    if row is None:
        return None,None
    fields(row,["runs"],["fee_usd","hours"])
    count=row["runs"]
    if type(count) is not int or count<0:
        raise ValueError("Declare a nonnegative test volume")
    if ("fee_usd" in row)==("hours" in row):
        raise ValueError("Use effort or a direct price")
    if "fee_usd" in row:
        return None,number(row["fee_usd"])*count if row["fee_usd"] is not None else None
    if not row["hours"]:
        raise ValueError("Declare hours including explicit zero")
    hours,charges=0,[]
    for role,amount in row["hours"].items():
        price=rates.get(label(role))
        effort=number(amount)*count
        hours+=effort
        charges.append(0 if not effort else None if price is None else effort*number(price))
    return hours,_sum(charges)


def _export(value):
    return float(value) if value is not None else None


def retest(current,proposal,*,change,work,rates,months):
    """work maps check keys to one-off and monthly effort plans."""
    if months is not None:
        positive(months)
    old,previous=_checks(current)
    new,future=_checks(proposal)
    keys=old.keys()|new.keys()
    fields(work,[],keys)
    impact={}
    costs={k:[] for k in ("once","current","proposal")}
    hours={k:[] for k in costs}
    for key in sorted(keys):
        state=("added" if key not in old else "retired" if key not in new else
               "changed" if old[key]["pin"]!=new[key]["pin"] else "reusable")
        required=[]
        if state!="reusable":
            required.append("once")
        if key in old:
            required.append("current")
        if key in new:
            required.append("proposal")
        plans=work.get(key,{})
        fields(plans,[],required)
        detail={}
        for k in required:
            effort,cost=_work(plans.get(k),rates)
            hours[k].append(effort)
            costs[k].append(cost)
            detail[k]=dict(hours=_export(effort),usd=_export(cost))
        impact[key]=dict(state=state,prior=old.get(key),proposed=new.get(key),work=detail)
    totals={k:_sum(v) for k,v in costs.items()}
    unit={}
    for side,policy in (("current",current),("proposal",proposal)):
        values=[totals[side]]+[number(policy[k]) if policy[k] is not None else None
                               for k in ("monthly_usd","upkeep_usd")]
        if side=="proposal":
            values.append(totals["once"]/months if months and totals["once"] is not None else None)
        spend=_sum(values)
        accepted=policy["accepted"]
        unit[side]=(spend/number(accepted) if accepted is not None and number(accepted)>0
                    and spend is not None else None)
    ready=not any(change["gaps"].values()) and None not in unit.values()
    return dict(approved_pin=change["approved_pin"],current_pin=change["current_pin"],
                policy_pins=[fingerprint(current),fingerprint(proposal)],months=months,
                checks=impact,retired_models=sorted(previous-future),
                hours={k:_export(_sum(v)) for k,v in hours.items()},
                usd={k:_export(v) for k,v in totals.items()},
                usd_per_accepted={k:_export(v) for k,v in unit.items()},
                net_saving_per_accepted=_export(unit["current"]-unit["proposal"]) if ready else None)
