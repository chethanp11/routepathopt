"""One experiment-wide call and cost limit. All amounts are integer microdollars."""
from threading import Lock

from .evidence import Adapter, Outcome, Request


class BudgetStop(Exception):
    """No further work is authorised for this evaluation."""


def _valid(value):
    return type(value) is int and value >= 0


class Budget:
    def __init__(self, micros, calls, ceilings):
        if not _valid(micros) or not _valid(calls):
            raise ValueError("Expected nonnegative integer cost and call limits")
        self._limit, self._cap = micros, calls
        self._prices = dict(ceilings)
        self._spent = self._held = self._calls = 0
        self._halt = None
        self._lock = Lock()

    def call(self, request: Request, adapter: Adapter) -> Outcome:
        """Reserve before dispatch. No lock is held while an adapter runs."""
        if not isinstance(request, Request):
            raise ValueError("Invalid request")
        bound = self._prices.get((request.kind, request.model, request.revision))
        with self._lock:
            if self._halt:
                raise BudgetStop(self._halt)
            if not _valid(bound):
                raise BudgetStop("unpriced")
            if self._calls >= self._cap:
                raise BudgetStop("call_limit")
            if self._spent + self._held + bound > self._limit:
                raise BudgetStop("cost_limit")
            self._held += bound
            self._calls += 1
        # Exceptions and invalid responses leave the original reservation intact.
        try:
            result = adapter(request)
        except TimeoutError:
            raise BudgetStop("unmeasured_timeout") from None
        if not isinstance(result, Outcome) or result.request != request:
            raise BudgetStop("invalid_response")
        if result.micros is not None:
            with self._lock:
                self._held -= bound
                self._spent += result.micros
                if result.micros > bound:
                    self._halt = "ceiling_breached"
                    raise BudgetStop(self._halt)
        return result

    def report(self):
        with self._lock:
            return dict(call_limit=self._cap, calls=self._calls, limit_micros=self._limit,
                        spent_micros=self._spent, reserved_micros=self._held,
                        remaining_micros=max(0, self._limit - self._spent - self._held),
                        halted=self._halt)


def measure(jobs, budget):
    """Process ordered (case ID, callable) pairs. A job uses budget.call per attempt."""
    results, untested = {}, []
    reason = None
    for key, job in jobs:
        if key in results or key in untested:
            raise ValueError("Duplicate evaluation ID")
        if reason is None:
            try:
                results[key] = job(budget)
                continue
            except BudgetStop as stop:
                reason = str(stop)
        untested.append(key)
    return dict(status="partial" if reason else "complete", reason=reason,
                experiment=budget.report(), results=results, untested=untested)
