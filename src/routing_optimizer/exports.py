"""Strict local projections only. Never persist raw monitoring payloads."""
from datetime import datetime, timezone
import json

from .history import import_traces
from .metering import label, _price
from .simulation import fields, number


def _stamp(s):
    value=datetime.fromisoformat(s.replace("Z","+00:00"))
    if value.tzinfo is None:
        raise ValueError
    return value.astimezone(timezone.utc)


def _langfuse(row):
    fields(row,["id","traceId","parentObservationId","type","startTime"],
           ["endTime","completionStartTime","providedModelName","usageDetails","costDetails",
            "totalCost","level"])
    kind={"SPAN":None,"GENERATION":"model","TOOL":"tool"}[row["type"]]
    u=row.get("usageDetails") or {}
    fields(u,[],["input","output","cache_read_input_tokens","cache_creation_input_tokens","other","total"])
    cost=row.get("costDetails") or {}
    fields(cost,[],["total","input","output","cache_read_input_tokens","cache_creation_input_tokens","other"])
    bill=cost.get("total")
    if bill is None:
        bill=row.get("totalCost")
    elif row.get("totalCost") not in (None,bill):
        raise ValueError
    return dict(trace=row["traceId"],parent=row["parentObservationId"],kind=kind,
                start=row["startTime"],end=row.get("endTime"),first=row.get("completionStartTime"),
                model=row.get("providedModelName"),error=row.get("level")=="ERROR",cost=bill,
                input=u.get("input"),output=u.get("output"),read=u.get("cache_read_input_tokens"),
                write=u.get("cache_creation_input_tokens"),other=u.get("other"))


def _langsmith(row):
    fields(row,["id","trace_id","parent_run_id","run_type","start_time"],
           ["end_time","first_token_time","model_name","prompt_tokens","completion_tokens",
            "prompt_tokens_details","total_cost","error","feedback_stats"])
    kind={"chain":None,"llm":"model","tool":"tool"}[row["run_type"]]
    detail=row.get("prompt_tokens_details") or {}
    fields(detail,[],["cache_read","cache_creation"])
    if row.get("error") is not None and type(row["error"]) is not bool:
        raise ValueError
    feedback=row.get("feedback_stats") or {}
    fields(feedback,[],["accepted"])
    accepted=feedback.get("accepted")
    grade=None
    if accepted is not None:
        fields(accepted,["n","avg"])
        if accepted["n"]==1 and accepted["avg"] in (0,1):
            grade=bool(accepted["avg"])
    return dict(trace=row["trace_id"],parent=row["parent_run_id"],kind=kind,
                start=row["start_time"],end=row.get("end_time"),first=row.get("first_token_time"),
                model=row.get("model_name"),error=row.get("error"),grade=grade,
                cost=row.get("total_cost"),input=row.get("prompt_tokens"),
                output=row.get("completion_tokens"),read=detail.get("cache_read"),
                write=detail.get("cache_creation"),other=None)


def _convert(payload, *, mapping, catalogue, tariffs, approved, as_of):
    fields(payload,["schema","rows"])
    convert={"langfuse-observations-v2/1":_langfuse,"langsmith-runs/1":_langsmith}[payload["schema"]]
    nodes={}
    for raw in payload["rows"]:
        key=label(raw["id"])
        if key in nodes:
            raise ValueError
        nodes[key]=convert(raw)
    starts={}
    for key,node in nodes.items():
        trace=label(node["trace"])
        parent=node["parent"]
        visited={key}
        while parent is not None:
            if parent in visited or nodes[parent]["trace"]!=trace or nodes[parent]["kind"] is not None:
                raise ValueError
            visited.add(parent)
            parent=nodes[parent]["parent"]
        if node["parent"] is None:
            if trace in starts:
                raise ValueError
            starts[trace]=_stamp(node["start"])
    fields(mapping,[k for k,v in nodes.items() if v["kind"]])
    native,conflicts,ignored=[],[],0
    for key,node in nodes.items():
        if not node["kind"]:
            ignored+=int(node["cost"] is not None)
            continue
        meta=mapping[key]
        fields(meta,["workflow","case","cohort","path","policy","stage","stage_revision",
                     "context","split","origin","model","revision","attempt","charge_source"],
               ["grade","critical","delivered","review_minutes","hourly_usd","snapshot","tariff",
                "last_token","token_stream","status","other_units"])
        model=catalogue[meta["model"]]
        if node["model"] is not None and node["model"]!=model["deployment"]:
            raise ValueError
        start=starts[node["trace"]]
        def offset(value):
            return round((_stamp(value)-start).total_seconds()*1000,3) if value else None
        row=dict(meta)
        source=row.pop("charge_source")
        if source not in ("bill","estimate","unknown"):
            raise ValueError
        row.update(kind=node["kind"],currency="USD",clock="relative_ms",unit="count",
                   date=_stamp(node["start"]).date().isoformat(),start_ms=offset(node["start"]),
                   end_ms=offset(node["end"]),first_ms=offset(node["first"]),
                   last_ms=offset(row.pop("last_token",None)),stream=row.pop("token_stream",False))
        if node["error"]:
            row["status"]="failed"
        elif "status" not in row:
            raise ValueError
        for k in ("input","output","read","write","other"):
            row[k]=node[k]
        if "other_units" in row:
            if row["other"] is not None:
                raise ValueError
            row["other"]=row.pop("other_units")
        if node.get("grade") is not None:
            if "grade" in row and row["grade"]!=node["grade"]:
                raise ValueError
            row["grade"]=node["grade"]
        if node["cost"] is not None:
            if source=="unknown":
                raise ValueError
            row["billed_usd" if source=="bill" else "flat_usd"]=float(number(node["cost"]))
            if "tariff" in row:
                card=row.pop("tariff")
                from .metering import _usage
                calculated=_price(dict(model=row["model"],revision=row["revision"],date=row["date"],tariff=card),_usage({k:row[k] for k in
                                  ("input","output","read","write","other")}),tariffs)["usd"]
                if calculated is not None and calculated!=number(node["cost"]):
                    conflicts.append(dict(case=row["case"],stage=row["stage"],attempt=row["attempt"],
                                          repriced_usd=float(calculated)))
        native.append(row)
    result=import_traces(json.dumps(native,allow_nan=False),fmt="json",approved=approved,
                         catalogue=catalogue,tariffs=tariffs,as_of=as_of)
    if not result["complete"] or not native:
        raise ValueError
    result.update(source_layout=payload["schema"],ignored_parent_totals=ignored,conflicts=conflicts)
    return result


def map_export(payload, **options):
    try:
        return _convert(payload,**options)
    except (TypeError,ValueError,KeyError,AttributeError,OverflowError):
        raise ValueError("Unsupported or unsafe trace projection") from None
