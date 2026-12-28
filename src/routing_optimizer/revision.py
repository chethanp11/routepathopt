"""Read-only impact analysis. Only the owner can attest unchanged selection inputs."""
from copy import deepcopy

from .nomination import (attempt_cost, digest, entry_cost, fields, fixed,
                         require, unresolved, validate)


def reference(doc, packet):
    fields(doc, ["schema", "plan_id", "scope", "reason", "checks"])
    require(doc["schema"] == "routing-recheck/1" and doc["plan_id"] == packet["id"]
            and doc["scope"] == digest(packet["evidence"]["scope"]),
            "Select the original nomination for this request")
    require(doc["reason"] in ("deployment", "classification", "quality", "price", "workload", "prompt")
            and doc["checks"] == ["permissions", "selection", "fresh_holdout"],
            "Unknown reassessment request")
    return deepcopy(doc)


def impact(d, previous, request=None):
    """Never copy holdout observations, grades from other cells or inferred measurements."""
    packet = validate(previous["packet"])
    old = packet["evidence"]["scope"]
    s = d["scope"]
    require(old["application"] == s["application"], "Choose the same application")
    old_cases, cases = old["cases"], s["cases"]
    require(not (old_cases["holdout"].keys() & (cases["selection"].keys() | cases["holdout"].keys())
                 or cases["holdout"].keys() & old_cases["selection"].keys()),
            "Fresh case IDs required. Keep validation separate from all previous cases.")
    def policy(scope):
        return {k:v for k,v in scope.get("entry", {}).items() if k != "events"}
    changed = [k for k in ("source","revision","evidence","currency","protocol","pricing_revision",
                           "groups","stages","contract","incumbent","no_routing")
               if old.get(k) != s.get(k)]
    if policy(s) != policy(old):
        changed.append("entry policy")
    if (not d.get("source_id") or d["source_id"] != previous.get("source_id")
            or not previous.get("run") or not s.get("contract")
            or d["access"].get("reuse_selection_from") != packet["id"]):
        changed.append("no matching owner confirmation")
    if request and request["reason"] != "deployment":
        changed.append("requested " + request["reason"] + " review")
    old_events = old.get("entry", {}).get("events", {})
    events = s.get("entry", {}).get("events", {})
    require(not ({e["id"] for e in old_events.values()} &
                 {events[c]["id"] for c in cases["holdout"] if c in events}),
            "Fresh holdout observations required")
    require(not ({old_events[c]["id"] for c in old_cases["holdout"] if c in old_events}
                 & {e["id"] for e in events.values()}), "Fresh holdout observations required")
    rows = {(r["case"],r["plan"]):r for r in packet["evidence"]["selection"]}
    reuse, rerun, seen, carried = [], [], set(), []
    for cid, group in cases["selection"].items():
        for name, plan in s["plans"].items():
            if events and unresolved(s, cid) and not fixed(plan):
                continue
            row = rows.get((cid,name))
            reason = (", ".join(changed) if changed else
                      "new case or assignment" if not row else
                      "input or entry" if old_cases["selection"][cid] != group or
                      old_events.get(cid) != events.get(cid) else
                      "binding and downstream grade" if old["plans"][name][group] != plan[group] else None)
            if reason:
                rerun.append(dict(case=cid, plan=name, group=group, reason=reason))
                continue
            cost = sum(attempt_cost(a) for a in row["attempts"]) + row["evaluation_usd"]
            if events and cid not in seen:
                cost += entry_cost(events[cid])
            seen.add(cid)
            reuse.append(deepcopy(row))
            carried.append(dict(id=digest([packet["id"],cid,name]), reused=True,
                                case=cid, plan=name, split="selection", usd=cost, ms=row["ms"]))
    d["previous_attempts"] = {
        split: {digest(a["id"]): True for row in packet["evidence"][split] for a in row["attempts"]}
        for split in ("selection","holdout")
    }
    d.update(selection=reuse, events=carried, impact=dict(
        previous=packet["id"], changed=changed, reused=len(reuse), rerun=rerun,
        previous_usd=sum(e["usd"] for e in carried), fresh_cases=len(cases["holdout"]),
        request=request, selection_pin=digest(reuse)))
