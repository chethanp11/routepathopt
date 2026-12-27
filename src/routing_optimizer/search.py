"""Deterministic bounded candidate generation and small-portfolio comparisons."""
from itertools import product
from time import perf_counter

from .simulation import positive, number


def options(mode, width, budget, refine, stages, spend):
    if mode not in ("beam","exact") or (refine and mode != "beam"):
        raise ValueError("Use exact or beam search. Refinement requires beam.")
    if positive(width)>256 or positive(budget)>100000:
        raise ValueError("Width up to 256 and budget up to 100000")
    if stages is not None and (type(stages)!=int or stages<0):
        raise ValueError("Nonnegative variable stage cap required")
    return number(spend) if spend is not None else None


def beam(groups, width):
    """Rank prefixes by expected per-request charges, then lexical path."""
    prefixes=[(0,())]
    for pool in groups.values():
        prefixes=sorted(((v+(r.inference+r.rework)/r.acceptance, runs+(r,))
                         for v,runs in prefixes for r in pool),
                        key=lambda x:(x[0],tuple(r.path for r in x[1])))[:width]
    return [runs for _,runs in prefixes]


def swaps(groups, incumbent, limit):
    """Consider each one-for-one swap with every supported reassignment."""
    old={r.path for r in incumbent.runs}
    new={r.path for pool in groups.values() for r in pool} - old
    for drop in sorted(old):
        for add in sorted(new):
            selection=(old-{drop})|{add}
            if len(selection)>limit:
                continue
            pools=[[r for r in pool if r.path in selection] for pool in groups.values()]
            if all(pools):
                yield from product(*pools)


def pareto(best, limit, groups, describe):
    candidates=[p for k,p in best.items() if isinstance(k,tuple) and k[0]=="point"]
    frontier=[]
    for p in sorted(candidates,key=lambda p:p.rank):
        if not any(q.counts["paths"]<=p.counts["paths"] and
                   len(q.variable)<=len(p.variable) and q.rank[0]<=p.rank[0]
                   for q in frontier):
            frontier.append(p)
    caps=[]
    prev=None
    for size in range(1,min(limit,len(groups))+1):
        candidate=best.get(("size",size))
        winner=min((p for p in (candidate,prev) if p),key=lambda p:p.rank,default=None)
        row=dict(cap=size, feasible=bool(winner))
        if winner:
            row.update(paths=winner.counts["paths"],monthly_usd=float(winner.total),
                       usd_per_accepted=float(winner.rank[0]),
                       handoffs=winner.counts["handoffs"],assignments=winner.counts["assignments"])
        if prev:
            row.update(saving_usd=float(prev.total-winner.total),
                       saving_per_accepted=float(prev.rank[0]-winner.rank[0]),
                       upkeep_delta=float(winner.fixed_cost-prev.fixed_cost),
                       changed=[(g,s) for g,x,y in zip(groups,prev.runs,winner.runs)
                                for s,(a,b) in enumerate(zip(x.path,y.path)) if a!=b])
            row["changed"]=[list(x) for x in row["changed"]]
        caps.append(row)
        prev=winner
    return [describe(p,groups) for p in frontier],caps


def benchmark(config, **kwargs):
    """Run on matched inputs. Unknown exact references have no claimed gap."""
    from .optimise import optimise
    results={}
    for mode in ("exact","beam","swap"):
        start=perf_counter()
        try:
            r=optimise(config,mode="exact" if mode=="exact" else "beam",
                       refine=mode=="swap",**kwargs)
        except ValueError as e:
            if "exact search limit" not in str(e):
                raise
            results[mode]={"decision":"unavailable"}
            continue
        cost=r.get("recommendation",{}).get("usd_per_accepted")
        ref=results.get("exact",{}).get("cost")
        gap=None if ref is None or cost is None else cost-ref
        results[mode]=dict(cost=cost,decision=r["decision"],gap=gap,
            relative_gap=gap/ref if ref and gap is not None else None,
            hit=bool(cost is not None) if ref is not None else None,
            evaluated=r["search"]["evaluated_policies"],
            budget=r["search"].get("budget"),seconds=perf_counter()-start)
    return results


def compare_suite(cases, **kwargs):
    """Aggregate only over cases with an exact feasible reference."""
    reports = [benchmark(c, **kwargs) for c in cases]
    rates = {}
    for method in ("beam","swap"):
        comparable = [r[method]["hit"] for r in reports if r[method]["hit"] is not None]
        rates[method] = sum(comparable)/len(comparable) if comparable else None
    return {"runs": reports, "feasible_hit_rate": rates}
