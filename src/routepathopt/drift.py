"""Compare measured workload windows without mutating a policy."""
from collections import defaultdict
from math import ceil
from statistics import fmean

from .coverage import executions
from .metering import day, label
from .simulation import fields, number, positive

METRICS=("share","acceptance","usd","p95_ms","tokens","tokens_per_second","cases_per_day")


def _window(history,workflow,split,window):
    start,end=map(day,window)
    if end<start or not history["complete"]:
        raise ValueError("Invalid window or incomplete import")
    days=(end-start).days+1
    groups=defaultdict(list)
    seen=set()
    for (_,_,key),(r,events) in executions(history,workflow,split).items():
        if not start<=day(r["dates"][0])<=day(r["dates"][1])<=end:
            continue
        if r["origin"]!="observed":
            continue
        if key in seen:
            raise ValueError("Choose one observed path per request")
        seen.add(key)
        groups[r["cohort"]].append((r,events))
    result={}
    for cohort,items in groups.items():
        n=len(items)
        events=[e for _,batch in items for e in batch]
        streams=[e["tokens_per_second"] for e in events if e["kind"]!="tool"]
        values=dict(acceptance=[r["grade"] for r,_ in items],usd=[r["usd"] for r,_ in items],
                    p95_ms=[r["ms"] for r,_ in items],tokens=[r["tokens"] for r,_ in items],
                    tokens_per_second=streams)
        row=dict(n=n,share=n/len(seen),cases_per_day=n/days,coverage={},
                 stages=sorted({e["stage"] for e in events}),
                 routes=sorted({e["path"] for e in events}),
                 versions=sorted({(e["stage"],e["stage_revision"],e["model"],e["revision"]) for e in events}),
                 tariffs=sorted({e["tariff_pin"] for e in events if e["tariff_pin"]}),
                 unavailable=sorted({e["model"] for e in events if e["status"]=="unavailable"}))
        for k,xs in values.items():
            row["coverage"][k]=dict(known=sum(x is not None for x in xs),total=len(xs))
            row[k]=None if not xs or None in xs else (sorted(xs)[ceil(.95*n)-1] if k=="p95_ms" else fmean(xs))
        result[cohort]=row
    return dict(window=window,cases=len(seen),cohorts=result,input_pin=history["input_pin"])


def drift(before,after,*,workflow,split,windows,minimum,thresholds):
    """Absolute thresholds in native units. Report gaps independently per metric."""
    positive(minimum)
    label(workflow)
    fields(thresholds,METRICS)
    if len(windows)!=2 or day(windows[0][1])>=day(windows[1][0]):
        raise ValueError("Require two ordered, non-overlapping windows")
    for k in METRICS:
        number(thresholds[k],rate=k in ("share","acceptance"))
    a,b=(_window(h,workflow,split,w) for h,w in zip((before,after),windows))
    changes={}
    for key in sorted(a["cohorts"].keys()|b["cohorts"].keys()):
        x,y=a["cohorts"].get(key),b["cohorts"].get(key)
        sides=[s for s in (x,y) if s]
        reasons, gaps, deltas=[],[],{}
        if not x or not y:
            gaps.append("absent_window")
            reasons.append("new_cohort" if y else "missing_cohort")
        elif min(x["n"],y["n"])<minimum:
            gaps.append("sparse")
        else:
            for k in METRICS:
                if x[k] is None or y[k] is None:
                    gaps.append(k)
                else:
                    deltas[k]=y[k]-x[k]
                    if abs(deltas[k])>thresholds[k]:
                        reasons.append("mix" if k=="share" else k)
            for k in ("versions","routes","unavailable","tariffs"):
                if x[k]!=y[k]:
                    reasons.append(k)
            if not x["tariffs"] or not y["tariffs"]:
                gaps.append("tariff_comparison")
        changes[key]=dict(reasons=reasons,gaps=gaps,deltas=deltas,
                          stages=sorted({k for s in sides for k in s["stages"]}),
                          routes=sorted({k for s in sides for k in s["routes"]}))
    return dict(before=a,after=b,minimum=minimum,thresholds=thresholds,changes=changes,
                insufficient=not changes or any(c["gaps"] for c in changes.values()),
                review=[g for g,c in changes.items() if c["reasons"]])
