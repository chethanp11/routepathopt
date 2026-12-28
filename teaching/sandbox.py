"""Generated traffic only. Each request reserves the full route before simulated work."""
from copy import deepcopy
from fractions import Fraction

from routing_optimizer.metering import label
from .resolver import digest, _time
from routing_optimizer.simulation import positive, number, fields


def validate_limits(limits):
    for k in ("duration_ms","calls","exposure","percent"):
        positive(limits.get(k))
    if limits["percent"] > 100:
        raise ValueError("Invalid exposure")
    label(limits.get("seed"))
    number(limits.get("spend_usd"))
    number(limits.get("grader_usd"))


class Trial:
    def __init__(self, release):
        if release.state != "trial" or release._traffic is not None:
            raise ValueError("Require a fresh authorised trial")
        limits = release._data["limits"]
        validate_limits(limits)
        self._r = release
        self._limits = limits
        self._start = self._last = release.history[-1]["now"]
        self._events = {}
        self._status = "healthy"
        self._reason = None
        self._calls = self._exposed = 0
        self._ledger = {k:Fraction() for k in ("incumbent","shadow","canary","grading")}
        release._traffic = self

    def snapshot(self):
        return dict(status=self._status,reason=self._reason,calls=self._calls,exposure=self._exposed,
                    ledger={k:float(v) for k,v in self._ledger.items()},events=deepcopy(self._events))

    def ready(self,now):
        mode = "shadow" if self._r.state=="trial" else "canary"
        return (self._status=="healthy" and self._last <= now < self._start+self._limits["duration_ms"]
                and all(x["done"] for x in self._events.values())
                and any(x["mode"]==mode for x in self._events.values()))

    def _halt(self,status,reason):
        if self._status != "stopped":
            self._status,self._reason = status,reason
        return dict(status=self._status,reason=self._reason,served=None,default="incumbent")

    def begin(self,key,group,*,now,revisions):
        """Reserve a unique generated request. A hold dispatches nothing."""
        if self._r.state not in ("trial","canary") or label(key) in self._events:
            raise ValueError("Invalid or duplicate request")
        self._r._check(now,self._r.pin)
        if now < self._last or self._status != "healthy":
            raise ValueError("Trial unavailable")
        self._last = now
        limits = self._limits
        if now-self._start >= limits["duration_ms"]:
            return self._halt("stopped","duration")
        assigned = int(digest([limits["seed"],key]),16)%100 < limits["percent"]
        mode = ("shadow" if self._r.state=="trial" else
                "canary" if assigned and self._exposed<limits["exposure"] else "incumbent")
        work = {"incumbent":"previous"} if mode!="canary" else {}
        if mode != "incumbent":
            work[mode] = "candidate"
        caps, calls = {"grading":number(limits["grader_usd"])},1
        for bucket,version in work.items():
            policy = self._r._data[version]
            lookup = self._r._prior if version=="previous" else self._r._candidate_lookup()
            answer = lookup.resolve(group,now=now,revisions=revisions)
            if answer["status"] != "resolved":
                return self._halt("paused",answer["reason"])
            charges = [policy["models"][v["model"]].get("ceiling_usd") for v in answer["assignments"]]
            if None in charges:
                return self._halt("paused","unpriced")
            caps[bucket] = sum(map(number,charges))
            calls += len(charges)
        if (self._calls+calls > limits["calls"] or
                sum(self._ledger.values())+sum(caps.values()) > number(limits["spend_usd"])):
            return self._halt("stopped","budget")
        self._calls += calls
        self._exposed += int(mode=="canary")
        for bucket, cost in caps.items():
            self._ledger[bucket] += cost
        event = dict(mode=mode,group=group,started=now,done=False,
                     reserved={k:float(v) for k,v in caps.items()})
        self._events[key] = event
        return deepcopy(event)

    def finish(self,key,*,now,charges,outputs,passed):
        """Settle once. Unknown costs retain the reservation, overruns stay visible."""
        event = self._events[key]
        if event["done"] or _time(now)<max(self._last,self._r.history[-1]["now"]) or type(passed) is not bool:
            raise ValueError("Invalid completion")
        caps = event["reserved"]
        fields(charges, [], caps)
        fields(outputs,set(caps)-{"grading"})
        hashes = {k:digest(v) for k,v in outputs.items()}
        actual = {k:number(charges[k]) if charges.get(k) is not None else None for k in caps}
        self._last = now
        for k,value in actual.items():
            if value is None:
                self._halt("paused","unknown_charge")
                continue
            self._ledger[k] += value-number(caps[k])
            if value > number(caps[k]):
                self._halt("stopped","overrun")
        if not passed or now-self._start >= self._limits["duration_ms"]:
            self._halt("stopped","quality" if not passed else "duration")
        serve = "canary" if event["mode"]=="canary" else "incumbent"
        event.update(done=True,ended=now,passed=passed,charges=deepcopy(charges),hashes=hashes,
                     equal=len(set(hashes.values()))==1 if len(hashes)>1 else None,
                     served=serve if self._status=="healthy" or serve=="incumbent" else None)
        return deepcopy(event)

    def recover_request(self,key,group,*,now,revisions,charges):
        """Account a new synthetic request after containment. No retry of in-flight IDs."""
        if self._r.state!="rolled_back" or label(key) in self._events:
            raise ValueError("Require a new recovery request")
        if _time(now)<max(self._last,self._r.history[-1]["now"]):
            raise ValueError("Invalid recovery time")
        result = self._r.resolve(group,now=now,revisions=revisions)
        if result["status"]!="resolved":
            return result
        policy = self._r._data["previous"]
        caps = {x["stage"]:policy["models"][x["model"]].get("ceiling_usd")
                for x in result["assignments"]}
        fields(charges,[],caps)
        if (self._reason == "recovery_overrun" or None in caps.values() or now-self._start >= self._limits["duration_ms"]
                or self._calls+len(caps)>self._limits["calls"]
                or sum(self._ledger.values())+sum(map(number,caps.values()))>number(self._limits["spend_usd"])):
            return dict(status="review",reason="recovery_limit",assignments=[])
        values = {k:number(charges[k]) if charges.get(k) is not None else number(cap)
                  for k,cap in caps.items()}
        self._calls += len(caps)
        self._last = now
        if any(values[k]>number(cap) for k,cap in caps.items()):
            self._reason = "recovery_overrun"
        self._ledger["recovery"] = self._ledger.get("recovery",Fraction())+sum(values.values())
        self._events[key] = dict(mode="recovery",group=group,started=now,done=True,
                                 reserved=caps,charges=deepcopy(charges),decision=deepcopy(result))
        return result
