"""Import a local allowlisted projection of historical workflow attempts."""
import csv
import io
import json
from collections import Counter

from .assessment import fingerprint
from .metering import meter, day, label
from .simulation import fields, number, _unique

IDS = ("workflow","case","cohort","path","policy","stage","stage_revision","context")
REQUIRED = (*IDS,"split","origin","model","revision","attempt","kind","status","date",
            "currency","clock","unit")
COUNTS = ("input","read","write","output","other")
TIMES = ("start_ms","first_ms","last_ms","end_ms")
FLAGS = ("grade","critical","delivered","stream")
MONEY = ("billed_usd","flat_usd","review_minutes","hourly_usd")
OPTIONAL = (*COUNTS,*TIMES,*FLAGS,*MONEY,"tariff","snapshot")


def _rows(text, fmt):
    if fmt=="json":
        rows = json.loads(text,object_pairs_hook=_unique)
        if not isinstance(rows,list):
            raise ValueError
        return rows
    if fmt!="csv":
        raise ValueError
    reader = csv.DictReader(io.StringIO(text),strict=True)
    header = reader.fieldnames or []
    if len(set(header))!=len(header) or set(header)-set(REQUIRED+OPTIONAL):
        raise ValueError
    result = []
    for row in reader:
        for k,v in row.items():
            if v in ("",None):
                row[k] = None
            elif k in COUNTS+TIMES+FLAGS+MONEY+("attempt",):
                row[k] = json.loads(v)
        result.append(row)
    return result


def _normalise(row, catalogue, tariffs, as_of, index):
    if (row["currency"],row["clock"],row["unit"]) != ("USD","relative_ms","count"):
        raise ValueError
    for k in FLAGS:
        if row.get(k) is not None and type(row[k]) is not bool:
            raise ValueError
    if row.get("grade") and (row.get("critical") or row.get("delivered") is False):
        raise ValueError
    for k in MONEY:
        if row.get(k) is not None:
            number(row[k])
    if row["origin"] not in ("observed","replayed","simulated") or row["split"] not in (
            "train","selection","held_out"):
        raise ValueError
    event = {k:row[k] for k in ("case","stage","attempt","kind","model","revision","date","status")}
    event.update(id="event"+str(index), source="user" if row["origin"]=="simulated" else "measured",
                 usage={k:row.get(k) for k in COUNTS})
    event.update({k:row[k] for k in (*TIMES,"stream","billed_usd","flat_usd","tariff")
                  if row.get(k) is not None})
    ledger = meter(dict(attempts=[event],tariffs=tariffs), catalogue, as_of)
    measured = ledger["attempts"][event["id"]]
    trace = {k:row.get(k) for k in REQUIRED+OPTIONAL}
    trace.update({k:measured[k] for k in ("billable","elapsed_ms","ttft_ms","tokens_per_second","usd")})
    trace["cost_source"] = measured["source"]
    trace["tariff_pin"] = fingerprint(tariffs[row["tariff"]]) if row.get("tariff") else None
    return json.loads(json.dumps(trace,default=float,allow_nan=False))


def import_traces(text, *, fmt, approved, catalogue, tariffs, as_of):
    """Reject unsafe inputs as a batch. Count rejected numeric or inconsistent attempts."""
    try:
        rows = _rows(text,fmt)
        when = day(as_of)
        meter(dict(tariffs=tariffs),catalogue,when)
        for row in rows:
            fields(row, REQUIRED, OPTIONAL)
            for k in IDS+("snapshot",):
                if k=="snapshot" and row.get(k) is None:
                    continue
                if label(row[k]) not in approved[k]:
                    raise ValueError
            if (row["model"] not in catalogue or catalogue[row["model"]]["revision"]!=row["revision"]
                    or (row.get("tariff") is not None and row["tariff"] not in tariffs)):
                raise ValueError
    except (ValueError,KeyError,TypeError,AttributeError,csv.Error,OverflowError,RecursionError):
        raise ValueError("Trace schema or identifier rejected") from None
    summary = Counter(dict(rows=len(rows),duplicates=0,rejected=0,conflicts=0))
    unique, conflicts = {}, set()
    for index,row in enumerate(rows):
        key = tuple(row[k] for k in ("workflow","case","path","policy","stage","attempt"))
        try:
            event = _normalise(row,catalogue,tariffs,when,index)
        except (ValueError,KeyError,TypeError,OverflowError):
            summary["rejected"] += 1
            continue
        if key in unique:
            if unique[key]==event:
                summary["duplicates"] += 1
            else:
                conflicts.add(key)
        else:
            unique[key] = event
    events = [unique[k] for k in sorted(unique.keys()-conflicts)]
    summary.update(conflicts=len(conflicts),accepted=len(events),
                   missing_grade=sum(r["grade"] is None for r in events),
                   missing_cost=sum(r["usd"] is None for r in events))
    return dict(schema="history/1",events=events,summary=dict(summary),as_of=as_of,
                input_pin=fingerprint(events),complete=not (conflicts or summary["rejected"]))
