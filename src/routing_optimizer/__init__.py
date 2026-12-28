"""Measure application-owned assignments and nominate a validated plan."""

# Keep the function bound even after importing the same-named submodule.
from .optimise import optimise
from .nomination import nominate, rank, validate, digest
from .candidates import assignments
from .ranking import selection_report
from .recording import Recorder, discover, inspect_capabilities
from .owner import OWNER_CONTRACT, OwnerAdapter, receipt

__all__ = [
    "nominate", "rank", "validate", "assignments", "digest", "selection_report",
    "Recorder", "discover", "OWNER_CONTRACT", "OwnerAdapter", "receipt",
    "inspect_capabilities", "load_config", "optimise", "assess",
]


def __getattr__(name):
    """Resolve the two older profile helpers only when requested."""
    if name == "assess":
        from .assessment import assess
        return assess
    if name == "load_config":
        from .simulation import load_config
        return load_config
    raise AttributeError(name)


def __dir__():
    return sorted(set(globals()) | set(__all__))
