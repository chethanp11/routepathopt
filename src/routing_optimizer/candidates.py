"""Enumeration is local to Routing Optimizer and never grants execution permission."""
from itertools import product
from .nomination import validate_scope, require


def assignments(scope, limit):
    """Enumerate only the owner-permitted product, including shared slots once."""
    slots = validate_scope(scope)
    require(type(limit) == int and limit > 0, "Supply a positive enumeration limit")
    axes = [
        (k, g, pool)
        for k, (_, pool, signal) in slots.items()
        for g in (list(scope["groups"]) if signal else [None])
    ]
    for i, values in enumerate(product(*(a[2] for a in axes))):
        if i >= limit:
            return
        yield {
            g: {
                k: v
                for (k, group, _), v in zip(axes, values)
                if group is None or group == g
            }
            for g in scope["groups"]
        }
