"""Transport-independent contract for an owner-controlled application."""

from typing import Protocol
from .nomination import OWNER_CONTRACT, fields, key, require


class OwnerAdapter(Protocol):
    """Accept capabilities, execute, or receipts/<id>. Only execute may run work."""

    def call(self, path: str, payload: dict | None = None, timeout: float = 15) -> dict:
        ...


# These fields are stable across a timeout and a subsequent receipt lookup.
IDENTITY = ("contract", "id", "run", "application", "revision", "scope",
            "permissions", "pricing_revision", "evidence", "split", "case", "plan")


def receipt(request, observation):
    """Build the response to execute. Store and replay this *same* envelope by ID."""
    require(request.get("contract") == OWNER_CONTRACT, "Unsupported owner contract version")
    identity = {k: key(request.get(k)) for k in IDENTITY}
    return dict(**identity, observation=observation)


def read_receipt(request, response):
    if "contract" not in request:
        return response
    fields(response, [*IDENTITY, "observation"])
    require(all(request[k] == response[k] for k in IDENTITY),
            "Receipt identity or version changed. Reconcile the original request.")
    return response["observation"]
