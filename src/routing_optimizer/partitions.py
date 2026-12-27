"""Freeze groups of related observations without reading outcomes."""
from collections import Counter, defaultdict
from datetime import date
from random import Random

from .evidence import identifier
from .simulation import positive

PARTS = ("train", "selection", "held_out")


def split(records, *, seed=17, chronological=False, minimum=1):
    """Return IDs only. Keep the transitive closure of case/group links together."""
    if type(seed) is not int or type(chronological) is not bool:
        raise ValueError("Invalid split settings")
    positive(minimum)
    links, parent, rows, exclusions = {}, {}, {}, {}

    def root(key):
        while key != parent[key]:
            parent[key] = parent[parent[key]]
            key = parent[key]
        return key

    for row in records:
        key = row["id"]
        identifier(key)
        if key in parent:
            raise ValueError("Duplicate observation ID")
        parent[key] = key
        for attr in ("group", "case"):
            value = row[attr]
            identifier(value)
            prior = links.setdefault((attr, value), key)
            parent[root(prior)] = root(key)
        identifier(row["cohort"])
        rows[key] = row
        if "exclude" in row:
            identifier(row["exclude"])
            exclusions[key] = row["exclude"]

    grouped = defaultdict(list)
    for key in sorted(rows.keys() - exclusions.keys()):
        grouped[root(key)].append(key)
    blocks = sorted(grouped.values())
    if chronological:
        # Overlapping date ranges form one indivisible time block, including ties.
        dates = {key: date.fromisoformat(rows[key]["date"]) for ids in blocks for key in ids}
        spans = sorted((min(map(dates.get, ids)), max(map(dates.get, ids)), ids)
                       for ids in blocks)
        blocks, end = [], None
        for start, stop, ids in spans:
            if end is None or start > end:
                blocks.append([])
            blocks[-1].extend(ids)
            end = max(end or stop, stop)
    else:
        Random(seed).shuffle(blocks)
    if len(blocks) < 3:
        raise ValueError("Need three independent groups or non-overlapping time blocks")

    n = max(1, len(blocks) // 3)
    chunks = (blocks[:-2*n], blocks[-2*n:-n], blocks[-n:])
    ids, counts, support, thin = {}, {}, {}, []
    cohorts = sorted({r["cohort"] for r in rows.values()})
    for part, chunk in zip(PARTS, chunks):
        ids[part] = sorted(k for block in chunk for k in block)
        totals = Counter(rows[k]["cohort"] for k in ids[part])
        counts[part] = {c: totals[c] for c in cohorts}
        support[part] = {}
        for c in cohorts:
            groups = {root(k) for k in ids[part] if rows[k]["cohort"] == c}
            support[part][c] = len(groups)
            if len(groups) < minimum:
                thin.append([part, c])
    return dict(method="chronological" if chronological else "grouped", seed=seed,
                ids=ids, counts=counts, independent_groups=support, minimum=minimum,
                insufficient=thin, exclusions=exclusions)
