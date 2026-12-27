"""Read-only snapshot diff. Persist event IDs in the caller's review queue."""
from .assessment import fingerprint
from .metering import BUCKETS, day, label
from .simulation import fields, number, positive


def _normalise(snapshot):
    fields(snapshot,["schema","version","window","models","shares","configuration","source"])
    if snapshot["schema"]!="assumptions/1" or snapshot["source"] not in ("measured","user"):
        raise ValueError("Unknown assumptions snapshot")
    label(snapshot["version"])
    label(snapshot["configuration"])
    start,end=map(day,snapshot["window"])
    if end<start:
        raise ValueError("Invalid window")
    values,gaps={},[]
    if sum(number(v,rate=True) for v in snapshot["shares"].values())!=1:
        raise ValueError("Mix must sum to one")
    for key,v in snapshot["shares"].items():
        values["mix",label(key)]=number(v)
    values["configuration",]=snapshot["configuration"]
    for key,model in snapshot["models"].items():
        label(key)
        fields(model,["deployment","revision","tariff"])
        values["deployment",key]=label(model["deployment"])
        if not model["revision"]:
            gaps.append([key,"missing_revision"])
            continue
        values["revision",key]=label(model["revision"])
        card=model["tariff"]
        if card is None:
            gaps.append([key,"missing_price"])
            continue
        fields(card,["version","revision","currency","selected","from","until","rates"])
        label(card["version"])
        if card["currency"]!="USD" or card["revision"]!=model["revision"] or card["selected"] is not True:
            gaps.append([key,"unconfirmed_or_incompatible"])
            continue
        if day(card["from"])>start or day(card["until"])<end:
            gaps.append([key,"stale_price"])
            continue
        fields(card["rates"],[],BUCKETS)
        for unit in BUCKETS:
            rate=card["rates"].get(unit)
            if rate is None or rate.get("usd") is None:
                gaps.append([key,unit,"missing_price"])
                continue
            fields(rate,["version","usd","per"])
            label(rate["version"])
            if positive(rate["per"]) not in (1,1000,1000000):
                raise ValueError("Unsupported billing unit")
            values["price",key,unit]=number(rate["usd"])/rate["per"]
    return values,gaps


def changes(approved,current,*,approved_pin,thresholds,seen):
    """Compare against a separately pinned approved snapshot. Never dispatch."""
    if approved_pin!=fingerprint(approved):
        raise ValueError("Untrusted comparison reference")
    fields(thresholds,["share","usd_per_unit"])
    mix,price=number(thresholds["share"],rate=True),number(thresholds["usd_per_unit"])
    old,a=_normalise(approved)
    new,b=_normalise(current)
    if day(current["window"][1])<day(approved["window"][1]):
        raise ValueError("Observation predates reference")
    reasons=[]
    for k in sorted(old.keys()|new.keys()):
        x,y=old.get(k),new.get(k)
        if x==y:
            continue
        numeric=k[0] in ("price","mix")
        if k[0] in ("price","revision") and None in (x,y):
            continue
        if numeric and None not in (x,y) and abs(x-y)<=(mix if k[0]=="mix" else price):
            continue
        reasons.append(dict(field=list(k),before=float(x) if numeric and x is not None else x,
                            after=float(y) if numeric and y is not None else y,
                            unit="USD/unit" if k[0]=="price" else "fraction" if numeric else "ID"))
    pin=fingerprint(current)
    event=fingerprint([approved_pin,pin,thresholds])
    return dict(schema="change-review/1",approved_pin=approved_pin,current_pin=pin,
                snapshots=[approved,current],thresholds=thresholds,changes=reasons,
                gaps=dict(approved=a,current=b),duplicate=event in seen,
                event_id=event if reasons and event not in seen else None)
