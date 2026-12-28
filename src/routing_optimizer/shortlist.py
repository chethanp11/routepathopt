"""Build an owner-authorised finite manifest. No execution or price guesses."""
from itertools import product, zip_longest
from math import prod

from .nomination import digest, fields, fixed, require, validate_scope, single


def generate(scope, policy):
    slots = validate_scope(scope)
    fields(policy, ["mode", "limit"])
    limit = policy["limit"]
    require(policy["mode"] == "eligible/1" and type(limit) is int and 1 <= limit <= 500,
            "Authorise eligible/1 with an explicit shortlist limit from 1 to 500")
    require(scope.get("contract") and "limits" in scope, "Generation requires bounded owner/1")
    require(set(scope["plans"]) <= {scope["incumbent"], scope["no_routing"]},
            "Use an explicit allowlist or generated alternatives, never both")
    groups = sorted(scope["groups"])
    base = dict(scope["plans"])
    seen = set(map(digest, base.values()))
    names = sorted(slots)
    by_class = bool(scope.get("entry"))
    require(by_class or all(map(fixed, base.values())), "Entry evidence required")
    axes = [(k, g) for k in names
            for g in (groups if by_class and slots[k][2] else [None])]
    axes.sort(key=lambda pair: pair[1] is not None)
    pools = {k: [c] + [x for x in choices if x != c]
             for k, (c, choices, _) in slots.items()}
    size = prod(len(pools[k]) for k, _ in axes)
    fixed_size = prod(map(len, pools.values()))
    lim = scope["limits"]

    def fits(n):
        count = n * len(scope["cases"]["selection"]) + min(n, 4) * len(scope["cases"]["holdout"])
        return count <= lim["requests"] and count * lim["per_request_usd"] <= lim["usd"]

    def assignments(keys):
        for values in product(*(pools[k] for k, _ in keys)):
            row = dict(zip(keys, values))
            yield {g: {k: row.get((k, g), row.get((k, None))) for k in names} for g in groups}

    # Interleave fixed and class-specific policies so a small budget can explore both.
    # Start with the incumbent row. A single-model comparator must be owner-declared.
    common = set.intersection(*(set(v) for v in pools.values())) if pools else set()
    require(not common or (scope["no_routing"] is not None and single(base[scope["no_routing"]])),
            "Declare the permitted single-model comparator before generation")
    global_rows = assignments([(k, None) for k in names])
    varied = (row for row in assignments(axes) if not fixed(row)) if size > fixed_size else ()
    for pair in zip_longest(global_rows, varied):
        if len(base) >= limit or not fits(len(base) + 1):
            break
        for row in pair:
            if row is None or len(base) >= limit or not fits(len(base) + 1):
                continue
            pin = digest(row)
            if pin not in seen:
                name = "candidate-" + pin[:16]
                require(name not in base, "Reserved candidate name")
                base[name] = row
                seen.add(pin)
    require(limit >= len(base), "Do not exclude a required comparator")
    result = dict(scope, plans=base)
    validate_scope(result)
    return result, dict(possible=str(size), fixed=str(fixed_size), proposed=len(base),
                        excluded=str(size - len(base)), limit=limit,
                        method="exact" if len(base) == size else "bounded",
                        within_caps=fits(len(base)), by_class=by_class)
