"""Reproducible local lookup measurements. No inference, activation or network."""
from collections import Counter
from importlib.metadata import version,PackageNotFoundError
from math import ceil
import platform
import time
import tracemalloc

from .resolver import Resolver
from routing_optimizer.simulation import number, positive


def _measure(action, requests, repeats, clock):
    samples=[]
    start=clock()
    count=0
    for _ in range(repeats):
        for req in requests:
            a=clock()
            action(req)
            b=clock()
            count+=1
            if None not in (a,b) and b>=a:
                samples.append((b-a)/1e6)
    stop=clock()
    elapsed=stop-start if None not in (start,stop) and stop>start else None
    samples.sort()
    times={f"p{q}_ms":samples[ceil(q*count/100)-1] if len(samples)==count else None
           for q in (50,95,99)}
    return dict(times,completions=count,timed=len(samples),duration_ns=elapsed,
                lookups_per_second=count*1e9/elapsed if elapsed is not None else None)


def benchmark_lookup(policy, trust, requests, *, repeats, fixed, faults, target_ms=None,
                     clock=time.perf_counter_ns):
    positive(repeats)
    if not requests:
        raise ValueError("Empty workload")
    if target_ms is not None:
        number(target_ms)
    try:
        package=version("routing-optimizer")
    except PackageNotFoundError:
        package="source"
    start=clock()
    resolver=Resolver(policy,**trust)
    end=clock()
    cold=(end-start)/1e6 if None not in (start,end) and end>=start else None
    def lookup(req):
        return resolver.resolve(**req)
    def constant(req):
        return fixed
    counts=Counter(dict(review=0,fallback=0,invalid_route=0))
    for req in requests:
        if lookup(req)["status"]!="resolved":
            counts["review"]+=1
    warm=_measure(lookup,requests,repeats,clock)
    baseline=_measure(constant,requests,repeats,clock)
    owned=not tracemalloc.is_tracing()
    memory=None
    if owned:
        tracemalloc.start()
        try:
            probe=Resolver(policy,**trust)
            for req in requests:
                probe.resolve(**req)
            memory=tracemalloc.get_traced_memory()[1]
        finally:
            tracemalloc.stop()
    observed={}
    for fault in faults:
        test=Resolver(fault.get("policy",policy),**trust)
        result=(test.recover(**fault["recover"]) if "recover" in fault else
                test.resolve(**fault["request"]))
        observed[fault["name"]]=result["reason"]
        counts[result["status"]]+=1
        actual=[a["model"] for a in result["assignments"]]
        if actual!=fault["expected"]:
            counts["invalid_route"]+=1
    target=None if (target_ms is None or warm["p95_ms"] is None or
                    warm["duration_ns"] is None) else warm["p95_ms"]>target_ms
    return dict(package=package,python=platform.python_version(),platform=platform.platform(),
                version=policy["version"],requests=len(requests),repeats=repeats,
                cold_ms=cold,peak_python_bytes=memory,resolver=warm,fixed=baseline,
                counts=dict(counts),faults=observed,p95_target_ms=target_ms,regression=target)
