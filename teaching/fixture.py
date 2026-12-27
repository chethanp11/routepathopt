"""Offline test adapter for checkout examples only."""
from routing_optimizer.evidence import Adapter, STATUSES, Outcome


def fake(status="ok") -> Adapter:
    """Return a deterministic synthetic adapter for one response category."""
    if status not in STATUSES:
        raise ValueError("Unknown fake status")

    def run(request):
        delivered = status in ("ok", "unmetered")
        tokens = 0 if request.kind == "tool" else 30
        if status in ("timeout", "unmetered"):
            tokens, micros = None, None
        elif status == "unavailable":
            tokens, micros = 0, 0
        else:
            micros = 100
        return Outcome(request, status, tokens, micros, 500 if status == "timeout" else 50,
                       request.stage if delivered else None)
    return run
