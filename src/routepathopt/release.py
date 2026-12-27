"""Single-process release rehearsal. No credentials, dispatch or deployment API."""
from copy import deepcopy

from .metering import label
from .reassessment import reassess, verify_routes
from .resolver import Resolver, digest, _time


class Release:
    """Freeze one reviewed snapshot and a second evaluation set before approval."""

    _edges = {
        "proposed": {"reviewed": "reviewer"},
        "reviewed": {"approved": "approver"},
        "approved": {"trial": "approver"},
        "trial": {"canary": "approver", "rolled_back": "operator"},
        "canary": {"active": "approver", "rolled_back": "operator"},
        "active": {"retired": "operator", "rolled_back": "operator"},
    }

    def __init__(self, *, profile, terms, previous, trust, candidate, replay, limits,
                 report, author, now, until, reason):
        expected = reassess(profile,terms)
        if (not expected["proposal"] or expected["projected"] or
                digest(expected) != digest({k: report[k] for k in expected})
                or report.get("active_pin",digest(previous)) != digest(previous)
                or candidate["input_pin"] != expected["input_pin"]
                or previous["version"] == candidate["version"] or _time(now) >= _time(until)):
            raise ValueError("Stale or unsupported proposal")
        verify_routes(previous,report,"incumbent")
        verify_routes(candidate,report,"candidate")
        self._prior = Resolver(previous,**trust)
        revisions = {k:v["revision"] for k,v in previous["models"].items()}
        for group in previous["routes"]:
            if self._prior.resolve(group,now=now,revisions=revisions)["status"] != "resolved":
                raise ValueError("Untrusted prior policy")
        self._data = deepcopy(dict(profile=profile,terms=terms,previous=previous,trust=trust,
                                   candidate=candidate,replay=replay,limits=limits,report=report,
                                   author=label(author),until=until))
        self._pin = digest(self._data)
        self._history = []
        self._gate = self._traffic = None
        self._record("proposed","proposal",author,"author",now,reason,digest(report))

    @property
    def pin(self):
        return self._pin

    @property
    def history(self):
        return deepcopy(self._history)

    @property
    def state(self):
        return self._history[-1]["state"]

    def _record(self,state,event,actor,role,now,reason,evidence):
        self._history.append(dict(state=state,event=label(event),actor=label(actor),role=role,
                                  now=_time(now),reason=label(reason),evidence=evidence,
                                  previous=self._data["previous"]["version"],pin=self.pin,
                                  version=self._data["candidate"]["version"],
                                  prior_event=digest(self._history[-1]) if self._history else None))

    def _check(self,now,pin):
        if (self.pin != pin or self.pin != digest(self._data)
                or not self._history[-1]["now"] <= _time(now) < self._data["until"]
                or now >= self._data["trust"]["approval"]["valid_until"]):
            raise ValueError("Stale material or expired review")

    @property
    def evidence(self):
        if self.state == "approved":
            return digest(self._gate) if self._gate else None
        if self.state in ("trial","canary","active") and self._traffic:
            return digest(self._traffic.snapshot())
        return digest(self._history[-1])

    def advance(self,state,*,expected,event,actor,role,now,reason,pin,evidence):
        self._check(now,pin)
        if (expected != self.state or role != self._edges.get(expected,{}).get(state)
                or not role or state == "rolled_back" or not evidence or evidence != self.evidence
                or any(h["event"] == event for h in self._history)):
            raise ValueError("Invalid transition or stale evidence")
        if role in ("reviewer","approver") and actor == self._data["author"]:
            raise ValueError("Independent decision required")
        if role == "approver" and actor == self._history[1]["actor"]:
            raise ValueError("Separate review and approval")
        if state == "trial" and not (self._gate and self._gate["passed"]):
            raise ValueError("Blocked by replay")
        if state in ("canary","active") and not (self._traffic and self._traffic.ready(now)):
            raise ValueError("Require healthy trial evidence")
        self._record(state,event,actor,role,now,reason,evidence)

    def resolve(self,group,*,now,revisions):
        """Dry-run lookup. The previous policy serves until explicit sandbox activation."""
        if self.state == "retired":
            return dict(status="review",reason="retired",assignments=[])
        lookup = self._prior
        if self.state == "active":
            self._check(now,self.pin)
            lookup = self._candidate_lookup()
        return lookup.resolve(group,now=now,revisions=revisions)

    def _candidate_lookup(self):
        policy = self._data["candidate"]
        receipt = self._history[2]
        approval = dict(schema="approval/1",status="approved",version=policy["version"],
                        input_pin=policy["input_pin"],policy_digest=digest(policy),
                        approved_by=receipt["actor"],valid_from=receipt["now"],
                        valid_until=self._data["until"])
        return Resolver(policy,approval,trusted_digest=digest(approval),
                        version=policy["version"],input_pin=policy["input_pin"])

    def replay(self,*,now,pin):
        """Read recordings only. The second set must be disjoint and use the same protocol."""
        from .assessment import assess
        from .reassessment import _changes
        from .simulation import fields, number
        self._check(now,pin)
        if self.state != "approved":
            raise ValueError("Replay requires approval")
        data = self._data
        original, trial = data["profile"],data["replay"]
        blocked = []
        result = dict(pin=pin, previous=digest(data["previous"]), candidate=digest(data["candidate"]),
                      snapshot=digest(trial), blocked=blocked, passed=False)
        try:
            def common(profile):
                c = deepcopy(profile)
                spec = c.pop("comparison")["spec"]
                cases = spec.pop("cases")
                return digest([c,spec]), {v["id"] for v in cases}

            base, seen = common(original)
            current, fresh = common(trial)
            if base != current or seen & fresh:
                raise ValueError("Check protocol or overlapping IDs")
            report = assess(trial)
            comparison = report["comparison"]
            if comparison["designs"] != data["report"]["comparison"]["designs"]:
                raise ValueError("Changed shortlist")
            result.update(comparison=comparison, **_changes(trial))
            blocked.extend(comparison["failures"] + comparison["gaps"])
            if comparison["status"] != "recommend":
                blocked.append("no validated improvement")
            limits = data["limits"]["cohorts"]
            fields(limits, comparison["cohorts"])
            for group,row in comparison["cohorts"].items():
                rule = limits[group]
                fields(rule, ["max_usd","max_losses"])
                if type(rule["max_losses"]) is not int or rule["max_losses"] < 0:
                    raise ValueError("Missing loss limit")
                if row["losses"] > rule["max_losses"]:
                    blocked.append(group+".lost")
                if number(row["candidate"]["usd"]) > number(rule["max_usd"]):
                    blocked.append(group+".price")
        except (ValueError,KeyError,TypeError,AttributeError):
            blocked.append("incomplete or incompatible replay evidence")
        result["passed"] = not blocked
        self._gate = deepcopy(result)
        return result
