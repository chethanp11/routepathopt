"""Version-pinned local lookup. No optimiser, model call or activation step."""
import json
from hashlib import sha256
from types import MappingProxyType

from routing_optimizer.metering import label
from routing_optimizer.simulation import fields, name, number, positive


def digest(record):
    """Pin the canonical JSON from an independent, trusted source."""
    data=json.dumps(record,sort_keys=True,separators=(",",":"),allow_nan=False)
    return sha256(data.encode("utf8")).hexdigest()


def _lock(obj):
    if type(obj) is dict:
        return MappingProxyType({k:_lock(v) for k,v in obj.items()})
    if type(obj) is list:
        return tuple(_lock(v) for v in obj)
    return obj


def _time(value):
    if type(value) is not int or value<0:
        raise ValueError("Invalid time")
    return value


def _review(reason,version=None):
    return dict(status="review",reason=reason,version=version,assignments=[])


TYPES={"string":str,"integer":int,"boolean":bool}
FORBIDDEN={"grade","score","output","latency","cost","quality","critical","delivered",
           "acceptance","outcome","truth","response","tokens"}


def _features(spec, routes):
    fields(spec,["schema","fields","groups","missing"])
    if spec["schema"]!="before/1" or not spec["fields"]:
        raise ValueError
    for key,rule in spec["fields"].items():
        if name(key).lower() in FORBIDDEN:
            raise ValueError
        fields(rule,["type","allowed","max_age_ms","phase"])
        if rule["phase"]!="pre_dispatch" or not rule["allowed"] or type(rule["allowed"]) is not list:
            raise ValueError
        positive(rule["max_age_ms"])
        for value in rule["allowed"]:
            if type(value) is not TYPES[rule["type"]]:
                raise ValueError
    if spec["missing"] is not None and spec["missing"] not in routes:
        raise ValueError
    seen=set()
    for group,match in spec["groups"].items():
        fields(match,spec["fields"])
        if group not in routes or digest(match) in seen:
            raise ValueError
        seen.add(digest(match))
        for key,v in match.items():
            rule=spec["fields"][key]
            if type(v) is not TYPES[rule["type"]] or v not in rule["allowed"]:
                raise ValueError


def _cohort(spec,inputs,now):
    if type(inputs) is not dict or set(inputs)-spec["fields"].keys():
        return None,"unapproved_feature"
    values={}
    for k,item in inputs.items():
        rule=spec["fields"][k]
        fields(item,["value","observed_ms"])
        v=item["value"]
        if type(v) is not TYPES[rule["type"]] or v not in rule["allowed"]:
            return None,"invalid_feature"
        if not 0<=now-_time(item["observed_ms"])<=rule["max_age_ms"]:
            return None,"stale_feature"
        values[k]=v
    if len(values)!=len(spec["fields"]):
        return spec["missing"],"approved_default" if spec["missing"] else "missing_feature"
    for group,match in spec["groups"].items():
        if match==values:
            return group,"approved_features"
    return None,"unknown_cohort"


def _validate(policy):
    fields(policy,["schema","version","input_pin","stages","routes","models","max_usd"],["features","recovery"])
    if "features" in policy:
        _features(policy["features"],policy["routes"])
    if policy["schema"]!="resolution/1" or not policy["routes"] or not policy["stages"]:
        raise ValueError
    if type(policy["stages"]) is not list or len(set(policy["stages"]))!=len(policy["stages"]):
        raise ValueError
    for stage in policy["stages"]:
        name(stage)
    if policy["max_usd"] is not None:
        number(policy["max_usd"])
    for model,row in policy["models"].items():
        name(model)
        fields(row,["revision","eligible"],["ceiling_usd","deadline_ms"])
        label(row["revision"])
        if type(row["eligible"]) is not list or set(row["eligible"])-set(policy["stages"]):
            raise ValueError
        for k in ("ceiling_usd","deadline_ms"):
            if row.get(k) is not None:
                number(row[k])
    for stage,rule in policy.get("recovery",{}).items():
        fields(rule,["reserve","repeatable","max_attempts","deadline_ms","failures"])
        positive(rule["max_attempts"])
        positive(rule["deadline_ms"])
        if (stage not in policy["stages"] or type(rule["repeatable"]) is not bool or
                type(rule["failures"]) is not list or
                set(rule["failures"])-{"outage","timeout","failed"} or
                stage not in policy["models"][rule["reserve"]]["eligible"]):
            raise ValueError
    for cohort,assignments in policy["routes"].items():
        name(cohort)
        fields(assignments,policy["stages"])
        for stage,model in assignments.items():
            if stage not in policy["models"][model]["eligible"]:
                raise ValueError


class Resolver:
    """Load once. The trust anchor must come from outside the supplied artefacts."""
    __slots__=("_policy","_valid","_error")

    def __init__(self,policy,approval,*,trusted_digest,version,input_pin):
        self._policy=None
        self._error="invalid_policy"
        try:
            fields(approval,["schema","version","input_pin","policy_digest","status",
                             "approved_by","valid_from","valid_until"])
            if (approval["schema"]!="approval/1" or approval["status"]!="approved"
                    or digest(approval)!=trusted_digest or digest(policy)!=approval["policy_digest"]):
                self._error="untrusted"
                return
            if (label(version)!=approval["version"] or policy["version"]!=version or
                    label(input_pin)!=approval["input_pin"] or policy["input_pin"]!=input_pin):
                self._error="version_mismatch"
                return
            label(approval["approved_by"])
            self._valid=(_time(approval["valid_from"]),_time(approval["valid_until"]))
            if self._valid[0]>=self._valid[1]:
                raise ValueError
            _validate(policy)
            self._policy=_lock(policy)
        except (ValueError,KeyError,TypeError,AttributeError,OverflowError,RecursionError):
            self._policy=None

    def resolve(self,cohort=None,*,now,revisions,features=None):
        if not self._policy:
            return _review(self._error)
        p=self._policy
        version=p["version"]
        try:
            if not self._valid[0]<=_time(now)<self._valid[1]:
                return _review("expired",version)
            reason="approved_cohort"
            if "features" in p:
                if cohort is not None:
                    return _review("cohort_override",version)
                cohort,reason=_cohort(p["features"],{} if features is None else features,now)
                if cohort is None:
                    return _review(reason,version)
            elif features is not None:
                return _review("unapproved_feature",version)
            if cohort not in p["routes"]:
                return _review("unknown_cohort",version)
            result=[]
            cost=0
            for stage in p["stages"]:
                model=p["routes"][cohort][stage]
                info=p["models"][model]
                if revisions.get(model)!=info["revision"]:
                    return _review("incompatible_revision",version)
                if p["max_usd"] is not None:
                    if info.get("ceiling_usd") is None:
                        return _review("missing_ceiling",version)
                    cost+=number(info["ceiling_usd"])
                    if cost>number(p["max_usd"]):
                        return _review("cost_limit",version)
                result.append(dict(stage=stage,model=model,revision=info["revision"]))
            return dict(status="resolved",version=version,reason=reason,assignments=result)
        except (ValueError,TypeError,AttributeError,KeyError):
            return _review("invalid_input",version)

    def recover(self,stage,*,request,attempts,unavailable,elapsed_ms,budget_usd,prior_usd):
        """Return instructions only. Caller supplies the complete stage ledger and other spend."""
        try:
            decision=self.resolve(**request)
            if decision["status"]!="resolved":
                return decision
            p=self._policy
            version=p["version"]
            rule=p.get("recovery",{}).get(stage)
            if rule is None:
                return _review("no_rule",version)
            primary=next(x["model"] for x in decision["assignments"]
                                                   if x["stage"]==stage)
            reserve=rule["reserve"]
            info=p["models"][reserve]
            elapsed,used,limit=map(number,(elapsed_ms,prior_usd,budget_usd))
            if p["max_usd"] is not None:
                limit=min(limit,number(p["max_usd"]))
            if (reserve==primary or reserve in unavailable or
                    request["revisions"].get(reserve)!=info["revision"]):
                return _review("reserve_unavailable",version)
            if type(attempts) is not list or type(unavailable) is not list:
                return _review("invalid_ledger",version)
            if len(attempts)>=rule["max_attempts"]:
                return _review("attempt_limit",version)
            ledger=[]
            failure="outage"
            if not attempts and primary not in unavailable:
                return _review("no_outage",version)
            if attempts and not rule["repeatable"]:
                return _review("unsafe_repeat",version)
            for index,event in enumerate(attempts,1):
                fields(event,["attempt","model","status","usd"])
                model=event["model"]
                if (positive(event["attempt"])!=index or event["status"] not in ("failed","timeout")
                        or model not in ([primary,reserve] if index==1 else [reserve])):
                    return _review("invalid_ledger",version)
                failure=event["status"]
                if failure not in rule["failures"]:
                    return _review("failure_not_approved",version)
                cap=p["models"][model].get("ceiling_usd")
                if event["usd"] is None and cap is None:
                    return _review("unknown_prior_spend",version)
                charge=number(event["usd"] if event["usd"] is not None else cap)
                if cap is not None and charge>number(cap):
                    return _review("ceiling_breached",version)
                used+=charge
                ledger.append(dict(attempt=index,model=model,usd=float(charge),reserved=event["usd"] is None))
            if failure not in rule["failures"]:
                return _review("failure_not_approved",version)
            if info.get("ceiling_usd") is None or info.get("deadline_ms") is None:
                return _review("unbounded_reserve",version)
            if used+number(info["ceiling_usd"])>limit:
                return _review("cost_limit",version)
            if elapsed>=rule["deadline_ms"] or elapsed+number(info["deadline_ms"])>rule["deadline_ms"]:
                return _review("time_limit",version)
            return dict(status="fallback",version=version,reason=failure,attempted=ledger,
                        spent_or_reserved_usd=float(used),remaining_ms=float(rule["deadline_ms"]-elapsed),
                        assignments=[dict(stage=stage,model=reserve,revision=info["revision"],
                                          attempt=len(attempts)+1,ceiling_usd=info["ceiling_usd"],
                                          deadline_ms=info["deadline_ms"])])
        except (TypeError,KeyError,ValueError,AttributeError,StopIteration):
            return _review("invalid_ledger")
