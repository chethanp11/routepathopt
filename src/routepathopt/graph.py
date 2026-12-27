"""Static, per-cohort execution graphs. No tools or models are invoked."""

from .simulation import name, number, fields, choices

SKIP = "-"


def compile_graph(config, models):
    """Return canonical stage order and one validated execution plan per cohort."""
    nodes = {}
    groups = set(config["cohorts"])
    for n in config["stages"]:
        fields(n, ["id", "type", "after"], ["models", "ms", "usd", "when", "replan"])
        key = name(n["id"])
        if key in nodes or n["type"] not in ("model", "rule", "tool"):
            raise ValueError(f"Duplicate or unsupported operation {key}")
        deps = n["after"]
        if not isinstance(deps, list) or len(set(map(name, deps))) != len(deps):
            raise ValueError(f"Invalid dependencies at {key}")
        if "when" in n:
            choices(n["when"], groups)
        if n["type"] == "model":
            if "usd" in n or "ms" in n:
                raise ValueError(f"Use model rates at {key}")
            choices(n.get("models"), models)
        else:
            if "models" in n or not {"ms","usd"} <= n.keys():
                raise ValueError(f"Specify only fixed charges at {key}")
            models["@"+key] = number(n["usd"]), number(n["ms"])
        nodes[key] = n
    order = []
    while len(order) < len(nodes):
        ready = sorted(k for k,n in nodes.items() if k not in order and set(n["after"]) <= set(order))
        if not ready:
            raise ValueError(f"Missing dependency or cycle at {sorted(set(nodes)-set(order))}")
        order += ready
    plans = {}
    for group in groups:
        plan = {}
        for key in order:
            node = nodes[key]
            if group not in node.get("when", groups):
                continue
            missing = set(node["after"]) - set(plan)
            if missing:
                raise ValueError(f"{group}/{key} requires {sorted(missing)}")
            retry = node.get("replan", {"limit":0,"failures":{}})
            fields(retry, ["limit","failures"])
            fields(retry["failures"], [], groups)
            limit, failed = retry["limit"], retry["failures"].get(group,0)
            if any(type(v) is not int or not 0 <= v <= 100 for v in (limit,failed)):
                raise ValueError(f"Invalid bounded replan at {key}")
            plan[key] = (node["after"], min(failed,limit)+1, failed > limit)
        if not plan or not any(nodes[k]["type"]=="model" for k in plan):
            raise ValueError(f"No reachable model for {group}")
        plans[group] = plan
    models[SKIP] = (0,0)
    return {k:nodes[k].get("models", ["@"+k]) for k in order}, plans


def timing(stages, plan, path, models, charges=None):
    if any(exhausted for _, _, exhausted in plan.values()):
        return _failed_timing(plan, dict(zip(stages, path)), models, charges)
    finish, traces, ledger = {}, {}, {}
    total = 0
    for key, model in zip(stages,path):
        if key not in plan:
            continue
        parents, attempts, exhausted = plan[key]
        prev = max(parents, key=lambda x:(finish[x],x), default=None)
        work = charges[key] if charges else [models[model]]*attempts
        cost, delay = map(sum,zip(*work))
        total += cost
        finish[key] = finish.get(prev,0) + delay
        traces[key] = traces.get(prev,[]) + [key]
        ledger[key] = dict(attempts=attempts, usd=float(cost),
                           finish_ms=float(finish[key]), exhausted=exhausted)
    last = max(finish, key=finish.get)
    edges = tuple((src, dst) for dst,(deps,_,_) in plan.items() for src in deps)
    return (total,
            finish[last], edges, dict(steps=ledger, critical_path=traces[last]))


def _failed_timing(plan, selected, models, charges):
    """Dispatch in waves. Process all completions before starting more work."""
    pending, done, active, ledger = set(plan), set(), {}, {}
    now = total = 0
    while True:
        ready = sorted(k for k in pending if done.issuperset(plan[k][0]))
        for key in ready:
            pending.remove(key)
            attempts = ledger.get(key, {}).get("attempts", 0) + 1
            work = charges[key] if charges else [models[selected[key]]]*plan[key][1]
            cost, delay = work[attempts-1]
            active[key] = now + delay
            total += cost
            ledger[key] = dict(attempts=attempts, usd=float(sum(x[0] for x in work[:attempts])),
                               finish_ms=float(active[key]), exhausted=False, state="in_flight")
        now = min(active.values())
        failed = []
        for key in sorted(k for k, end in active.items() if end == now):
            del active[key]
            _, attempts, exhausted = plan[key]
            if ledger[key]["attempts"] < attempts:
                ledger[key]["state"] = "retry_pending"
                pending.add(key)
            elif exhausted:
                failed.append(key)
                ledger[key].update(exhausted=True, state="failed")
            else:
                ledger[key]["state"] = "completed"
                done.add(key)
        if failed:
            return total, now, (), dict(steps=ledger, failed_node=failed[0], failed_nodes=failed)
