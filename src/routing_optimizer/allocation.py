"""Plan an offline evaluation batch from selection data, without dispatch."""
from collections import Counter
from random import Random

from .metering import label
from .simulation import fields, number, positive


def allocate(pairs, *, partition, budget_usd, minimum, material, seed):
    """Compare fixed-seed uniform and uncertainty-weighted plans under one ceiling."""
    positive(minimum)
    if type(seed) is not int:
        raise ValueError("Supply an integer seed")
    budget, threshold = number(budget_usd), number(material, rate=True)
    selection = set(partition["ids"]["selection"])
    if any(selection.intersection(partition["ids"][k]) for k in ("train","held_out")):
        raise ValueError("Overlapping partitions")
    excluded, pool, seen, groups = Counter(), [], set(), set()
    for row in pairs:
        if row["id"] not in selection:
            excluded["outside_selection"] += 1
            continue
        fields(row, ["id","path","cohort","uncertainty","model_usd","tool_usd","grading_usd",
                     "ceiling_usd","source"])
        key = label(row["id"]), label(row["path"])
        if key in seen or row["source"] not in ("measured","user"):
            raise ValueError("Duplicate or unsupported comparison")
        seen.add(key)
        groups.add(label(row["cohort"]))
        if any(row[k] is None for k in ("model_usd","tool_usd","grading_usd","ceiling_usd")):
            excluded["unpriced"] += 1
            continue
        expected = sum(number(row[k]) for k in ("model_usd","tool_usd","grading_usd"))
        cap = number(row["ceiling_usd"])
        if cap < expected:
            raise ValueError("Ceiling below expected charge")
        pool.append(dict(row, expected=expected, cap=cap, score=number(row["uncertainty"],rate=True)))
    pool.sort(key=lambda x:(x["id"],x["path"]))
    Random(seed).shuffle(pool)

    def schedule(adaptive):
        remaining, pending, counts, chosen = budget, pool.copy(), Counter(), []
        if adaptive:
            pending.sort(key=lambda x:(x["expected"]>0,
                         -x["score"]/x["expected"] if x["expected"] else -x["score"]))
        while True:
            # Reserve the cheapest remaining feasible coverage before discretionary work.
            deficit = {g for g in groups if counts[g] < minimum}
            mandatory = [x for x in pending if x["cohort"] in deficit]
            if mandatory:
                candidate = min(mandatory,key=lambda x:(counts[x["cohort"]],x["cap"]))
                if candidate["cap"] > remaining:
                    reason = "coverage_budget"
                    break
            elif deficit:
                reason = "coverage_gap"
                break
            else:
                useful = [x for x in pending if x["score"] > threshold]
                if not useful:
                    reason = "no_material_uncertainty"
                    break
                candidate = next((x for x in useful if x["cap"] <= remaining), None)
                if candidate is None:
                    reason = "budget"
                    break
            pending.remove(candidate)
            chosen.append(candidate)
            counts[candidate["cohort"]] += 1
            remaining -= candidate["cap"]
        return dict(reason=reason, selected=[dict(id=x["id"],path=x["path"],cohort=x["cohort"],
                    source=x["source"], expected_usd=float(x["expected"]), ceiling_usd=float(x["cap"]),
                    uncertainty=x["uncertainty"]) for x in chosen],
                    coverage={g:counts[g] for g in sorted(groups)}, deferred=len(pending),
                    reserved_usd=float(budget-remaining), remaining_usd=float(remaining),
                    expected_usd=float(sum(x["expected"] for x in chosen)),
                    unresolved_score=float(sum(x["score"] for x in pending)))

    return dict(seed=seed, budget_usd=float(budget), material=float(threshold), minimum=minimum,
                excluded=dict(excluded), adaptive=schedule(True), uniform=schedule(False))
