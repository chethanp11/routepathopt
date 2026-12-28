"""Owner-controlled UAT runs. Reserve before dispatch. Never retry an unknown outcome."""

import threading, time, uuid, subprocess, sys, importlib.util
from copy import deepcopy
from .ranking import describe_selection
from .local import Store, encode, parse
from .nomination import (
    fields,
    require,
    validate_scope,
    rank,
    nominate,
    validate,
    digest,
    check_row,
    key,
    number,
)


def scope_data(s):
    validate_scope(s)
    return dict(
        scope=s,
        selection=[],
        holdout=[],
        events=[],
        state="draft",
        pending=None,
        elapsed=0,
    )


def recorded(data):
    packet = nominate(data)
    return dict(
        **data, events=[], state="snapshot", pending=None, elapsed=None, packet=packet
    )


def plan_jobs(d):
    s = d["scope"]
    for split in ("selection", "holdout"):
        names = (
            list(s["plans"])
            if split == "selection"
            else rank(s, d["selection"])["holdout"]
        )
        if split == "holdout" and not d.get("frozen"):
            return
        existing = {(r["case"], r["plan"]) for r in d[split]}
        for cid in s["cases"][split]:
            for name in names:
                if (cid, name) not in existing:
                    yield split, cid, name


def approval(d):
    s = d["scope"]
    limits = s.get("limits")
    require(limits, "Provide request, time and expenditure caps")
    maximum = len(s["plans"]) * len(s["cases"]["selection"]) + min(
        4, len(s["plans"])
    ) * len(s["cases"]["holdout"])
    require(
        maximum <= limits["requests"]
        and maximum * limits["per_request_usd"] <= limits["usd"] + 1e-10,
        "Increase approved limits or narrow the plan before testing",
    )
    return dict(
        revision=digest(s),
        max_requests=maximum,
        max_usd=maximum * limits["per_request_usd"],
        seconds=limits["seconds"],
    )


def resolve(d, row):
    pending = d["pending"]
    split = pending["split"]
    require(
        (row["plan"], row["case"]) == (pending["plan"], pending["case"]),
        "Wrong receipt",
    )
    prior = {
        a["id"]
        for part in ("selection", "holdout")
        for r in d[part]
        for a in r["attempts"]
    }
    cost = check_row(d["scope"], row, split, prior)
    require(
        cost is not None and row["evaluation_usd"] is not None,
        "Incomplete charges. Reconcile with owner.",
    )
    charge = cost + row["evaluation_usd"]
    d[split].append(row)
    d["events"].append(
        dict(
            id=pending["id"],
            plan=row["plan"],
            case=row["case"],
            split=split,
            usd=charge,
            ms=row["ms"],
        )
    )
    d["pending"] = None
    if charge > pending["cap_usd"] + 1e-10:
        d["state"] = "cap_exceeded"


class Workspace:
    def __init__(self, path, source=None):
        self.store = Store(path)
        self.source = source
        self.jobs = {}
        self.lock = threading.RLock()
        self.transfers = {}

    def persist(self, p):
        return self.store.save(p["title"], p["data"], p["id"], p["rev"])

    def run(self, i, stop):
        t0 = time.monotonic()
        p = self.store.get(i)
        d = p["data"]
        s = d["scope"]
        lim = s["limits"]
        previous = d["elapsed"]
        try:
            while True:
                d["elapsed"] = previous + time.monotonic() - t0
                work = next(plan_jobs(d), None)
                if not work:
                    if not d.get("frozen"):
                        d["frozen"] = digest(rank(s, d["selection"]))
                        p = self.persist(p)
                        continue
                    d["packet"] = nominate(
                        {k: d[k] for k in ["scope", "selection", "holdout", "frozen"]}
                    )
                    d["state"] = "finished"
                    break
                if stop.is_set():
                    d["state"] = "stopped"
                    break
                if (
                    d["elapsed"] >= lim["seconds"]
                    or len(d["events"]) >= lim["requests"]
                    or sum(e["usd"] for e in d["events"]) + lim["per_request_usd"]
                    > lim["usd"] + 1e-10
                ):
                    d["state"] = "limit"
                    break
                split, cid, name = work
                task = dict(
                    id=uuid.uuid4().hex,
                    run=d["run"],
                    application=s["application"],
                    revision=s["revision"],
                    scope=digest(s),
                    evidence=s["evidence"],
                    split=split,
                    case=cid,
                    plan=name,
                    bindings=s["plans"][name][s["cases"][split][cid]],
                    cap_usd=lim["per_request_usd"],
                    seconds=lim["seconds"] - d["elapsed"],
                    protocol=s["protocol"],
                )
                d["pending"] = task
                p = self.persist(p)
                reply = self.source.call(
                    "execute", task, timeout=min(60, task["seconds"])
                )
                resolve(d, reply)
                d["elapsed"] = previous + time.monotonic() - t0
                if d["state"] == "cap_exceeded":
                    break
                if d["elapsed"] > lim["seconds"]:
                    d["state"] = "limit"
                    break
                p = self.persist(p)
        except Exception:
            d["state"] = "reconcile" if d.get("pending") else "interrupted"
        finally:
            try:
                self.persist(p)
            finally:
                with self.lock:
                    self.jobs.pop(i, None)

    def transfer(self, packet):
        """The companion receives only the reviewed document over a private pipe."""
        import threading

        validate(packet)
        require(
            packet["result"]["status"] == "qualified",
            "Only qualified plans may be sent",
        )
        code = packet["id"]
        if code in self.transfers and self.transfers[code]["state"] in (
            "waiting",
            "received",
        ):
            return self.transfers[code]
        require(
            importlib.util.find_spec("routing_decider") is not None,
            "Install the compatible companion or save a file",
        )
        # Older installations expose a CLI but cannot receive an evidence packet.
        try:
            probe = subprocess.run(
                [
                    sys.executable,
                    "-I",
                    "-m",
                    "routing_decider",
                    "receive",
                    "--capabilities",
                ],
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                text=True,
                timeout=5,
                check=True,
            )
            require(
                probe.stdout.strip() == packet["schema"],
                "Unsupported receiver. Upgrade Routing Decider or save the assessment.",
            )
        except (OSError, subprocess.SubprocessError):
            raise ValueError(
                "Incompatible Routing Decider. Upgrade the companion or save the assessment."
            ) from None
        status = dict(state="waiting")
        self.transfers[code] = status

        def send():
            try:
                process = subprocess.Popen(
                    [sys.executable, "-I", "-m", "routing_decider", "receive"],
                    stdin=subprocess.PIPE,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.DEVNULL,
                    text=True,
                )
                process.stdin.write(encode(packet) + "\n")
                process.stdin.close()
                reply = process.stdout.readline().strip()
                status["state"] = (
                    "received"
                    if reply == code
                    else "cancelled" if reply == "-" else "unavailable"
                )
                process.stdout.close()
                process.wait()
            except (OSError, ValueError):
                status["state"] = "unavailable"

        threading.Thread(target=send, daemon=True).start()
        return status.copy()

    def action(self, q):
        with self.lock:
            result = self.handle(q)
            data = result.get("data") if isinstance(result, dict) else None
            if isinstance(data, dict) and data.get("packet"):
                packet = data["packet"]
                return {**result, "ranking": describe_selection(data["scope"], packet["result"])}
            return result

    def handle(self, q):
        op = q["op"]
        store = self.store
        if op == "list":
            return dict(
                projects=store.listing(),
                connected=bool(self.source),
                storage=str(store.path),
            )
        if op == "import":
            data = parse(q["text"]) if "text" in q else q["data"]
            require(
                isinstance(data, dict)
                and not (set(data) & {"schema", "synthetic", "example_origin", "demo"}),
                "Use an authorised scope or measured recording. Reports and examples cannot be imported.",
            )
            title = q["title"]
            if "application" in data:
                d = scope_data(data)
            else:
                d = recorded(data)
            return store.save(title, d)
        if op == "connect":
            require(self.source, "Launch with --source first")
            caps = self.source.call("capabilities")
            fields(
                caps, ["revision", "visibility", "isolated", "enforces_caps"], ["scope"]
            )
            key(caps["revision"])
            if caps["visibility"] == "final":
                return {
                    "notice": "Final answers only. No stage binding or billing evidence. Ask the application owner for recorded stage runs."
                }
            require(
                caps["visibility"] == "stages"
                and caps["scope"]["revision"] == caps["revision"],
                "Check workflow revision",
            )
            d = scope_data(caps["scope"])
            require(
                caps["isolated"] is True and caps["enforces_caps"] is True,
                "Read-only source. Import records. Live tests require isolation and hard caps.",
            )
            d["authorised"] = digest(caps["scope"])
            d["original"] = deepcopy(caps["scope"])
            d["source_id"] = digest(getattr(self.source, "url", "callback"))
            if q.get("prior"):
                prev = store.get(q["prior"])["data"]["scope"]
                require(
                    prev["application"] == d["scope"]["application"]
                    and prev["revision"] == d["scope"]["revision"],
                    "Application revision changed. Start a new assessment.",
                )
                require(
                    not set(prev["cases"]["holdout"]).intersection(
                        k for part in d["scope"]["cases"].values() for k in part
                    ),
                    "Fresh case IDs required. Do not reuse the previous holdout.",
                )
                d["prior"] = q["prior"]
            return store.save(q["title"], d)
        i = q["id"]
        p = store.get(i)
        d = p["data"]
        s = d["scope"]
        if op == "events":
            cursor = q.get("cursor", 0)
            require(
                type(cursor) == int and 0 <= cursor <= len(d["events"]),
                "Invalid cursor",
            )
            return dict(
                events=d["events"][cursor : cursor + 100],
                cursor=min(cursor + 100, len(d["events"])),
                state=d["state"],
                run=d.get("run"),
            )
        if op == "open":
            if i not in self.jobs and d["state"] == "running":
                d["state"] = "reconcile" if d.get("pending") else "interrupted"
            if i in self.jobs and self.jobs[i].is_set():
                d["state"] = "stopping"
            return p
        if op == "stop":
            require(i in self.jobs, "No running job")
            self.jobs[i].set()
            return {"state": "stopping"}
        require(i not in self.jobs, "Wait for pending work")
        require(
            q["rev"] == p["rev"],
            "Another tab saved this project. Reopen or save as a copy.",
        )
        if op == "delete":
            store.delete(i, p["rev"])
            return {}
        if op == "fork":
            require(
                not d.get("pending")
                and d["state"] in ("draft", "snapshot", "finished"),
                "Only unstarted or complete projects can be copied",
            )
            return store.save(q["title"], d)
        if op == "configure":
            require(
                d["state"] == "draft",
                "Use a new assessment and new holdout cases to retest",
            )
            s = deepcopy(d.get("original", s))
            d["scope"] = s
            chosen = q["plans"]
            require(
                isinstance(chosen, list)
                and chosen
                and set(chosen) <= s["plans"].keys(),
                "Choose approved plans",
            )
            s["plans"] = {k: v for k, v in s["plans"].items() if k in chosen}
            if "limits" in q:
                if "limits" in s:
                    require(
                        all(
                            number(q["limits"][k]) <= v for k, v in s["limits"].items()
                        ),
                        "Cannot raise owner limits",
                    )
                s["limits"] = q["limits"]
            validate_scope(s)
            return self.persist(p)
        if op in ("validate", "start"):
            require(
                self.source
                and digest(getattr(self.source, "url", "callback"))
                == d.get("source_id")
                and d.get("authorised")
                and d["state"] in ("draft", "stopped", "interrupted", "running")
                and not d.get("pending"),
                "Connect an approved isolated UAT source or import recorded evidence",
            )
            estimate = approval(d)
            if op == "validate":
                return estimate
            require(estimate == q["approval"], "Scope changed. Review limits again")
            caps = self.source.call("capabilities")
            require(
                caps.get("isolated") is True
                and caps.get("enforces_caps") is True
                and digest(caps.get("scope")) == d["authorised"],
                "Permissions or workflow changed. Connect again.",
            )
            if not d.get("run"):
                for project in store.listing():
                    other = store.get(project["id"])["data"]
                    if (
                        other.get("run")
                        and other["scope"]["application"] == s["application"]
                    ):
                        previous = set(other["scope"]["cases"]["holdout"])
                        require(
                            not previous.intersection(
                                set(s["cases"]["selection"])
                                | set(s["cases"]["holdout"])
                            ),
                            "Holdout already reserved. Resume the original run or obtain fresh cases.",
                        )
            d.setdefault("run", uuid.uuid4().hex)
            d["state"] = "running"
            p = self.persist(p)
            stop = threading.Event()
            self.jobs[i] = stop
            threading.Thread(target=self.run, args=(i, stop), daemon=True).start()
            return p
        if op == "reconcile":
            require(
                d.get("pending")
                and self.source
                and digest(getattr(self.source, "url", "callback"))
                == d.get("source_id"),
                "No pending receipt for this source",
            )
            row = self.source.call("receipts/" + d["pending"]["id"])
            d["state"] = "stopped"
            resolve(d, row)
            return self.persist(p)
        if op == "export":
            return {"text": encode(validate(d["packet"]))}
        if op == "send":
            packet = validate(d["packet"])
            require(
                packet["result"]["status"] == "qualified",
                "Only a qualified nomination can transfer",
            )
            return self.transfer(packet)
        if op == "receipt":
            return self.transfers.get(d["packet"]["id"], dict(state="unknown"))
        raise ValueError("Unsupported action")
