"""Owner-controlled UAT runs. Reserve before dispatch. Never retry an unknown outcome."""

import os, threading, time, uuid, subprocess, sys, importlib.util
from copy import deepcopy
from .revision import impact, reference
from .owner import read_receipt
from .baseline import inspect_baseline
from .recording import audit, discover, inspect_capabilities
from .ranking import describe_selection
from .local import Store, encode, parse
from .nomination import (
    SCHEMA, PRICED_SCHEMA,
    fields,
    require,
    validate_scope,
    rank,
    nominate,
    validate,
    digest,
    check_row, entry_cost, fixed, unresolved, needs_entry,
    key, attempt_cost,
    number,
)


def receiver_env():
    # Source credentials are never required for a local handoff.
    return {
        k: v for k, v in os.environ.items()
        if not k.upper().endswith(("_TOKEN", "_API_KEY", "_SECRET", "_PASSWORD", "_ACCESS_KEY_ID"))
    }


def saved_receipt(code):
    """Ask the installed reader to check its own workspace without importing a plan."""
    try:
        reply = subprocess.run(
            [sys.executable, "-I", "-m", "routing_decider", "receive", "--receipt"],
            input=code + "\n", stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            env=receiver_env(), text=True, timeout=5, check=True,
        ).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return False
    return reply == code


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
    if "frozen" not in data:
        fields(data, ["scope", "selection"], ["holdout"])
        require(not data.get("holdout"), "Freeze selection before importing holdout records")
        rank(data["scope"], data["selection"])
        d = scope_data(data["scope"])
        d.update(selection=data["selection"], state="partial")
        return d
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
                if ("entry" in s and unresolved(s, cid) and not fixed(s["plans"][name])):
                    continue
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
        revision=digest(s), manifest=s["plans"], search=d.get("access", {}).get("search"), permissions=d.get("authorised"),
        pricing=d.get("access", {}).get("pricing_revision"),
        remaining_seconds=max(0, limits["seconds"] - d["elapsed"]),
        settled_usd=sum(e["usd"] for e in d["events"]),
        cases={k: len(v) for k, v in s["cases"].items()},
        impact=d.get("impact"),
        additional_requests=maximum - len(d["events"]),
        additional_usd=(maximum - len(d["events"])) * limits["per_request_usd"],
        max_requests=maximum,
        max_usd=maximum * limits["per_request_usd"],
        seconds=limits["seconds"],
    )


def resolve(d, row):
    token = os.environ.get("ROUTING_TOKEN")
    require(not token or token not in encode(row), "Remove credentials from receipt")
    pending = d["pending"]
    row = read_receipt(pending, row)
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
    if d.get("impact"):
        # A new case label alone cannot establish independence of the actual receipt.
        for a in row["attempts"]:
            old = d["previous_attempts"]
            ref = digest(a["id"])
            require(ref not in old["holdout"] and (split != "holdout" or ref not in old["selection"]),
                "Prior validation receipt. Reconcile before resuming.")
    cost = check_row(d["scope"], row, split, prior)
    require(
        cost is not None and row["evaluation_usd"] is not None,
        "Incomplete charges. Reconcile with owner.",
    )
    charge = cost + row["evaluation_usd"]
    if "entry" in d["scope"] and not any(r["case"] == row["case"] for r in d[split]):
        amount = entry_cost(d["scope"]["entry"]["events"][row["case"]])
        require(amount is not None, "Missing entry charge. Reconcile with owner.")
        charge += amount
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


def event_page(project, d, cursor):
    """Derive replay pages from durable rows. No second copy of application data."""
    rows = d["selection"] + d["holdout"]
    events = d["events"]
    end = min(cursor + 100, len(events))
    page = []
    for idx in range(cursor, end):
        row, ev = rows[idx], events[idx]
        require((row["case"], row["plan"]) == (ev["case"], ev["plan"]),
                "Receipt order changed. Inspect the assessment.")
        attempts = [dict(a, charge_usd=attempt_cost(a)) for a in row["attempts"]]
        page.append(dict(ev, sequence=idx + 1, at=row["observed_at"],
                         attempts=attempts, grade=row["score"], accepted=row["accepted"],
                         evaluation_usd=row["evaluation_usd"]))
    lim = d["scope"].get("limits")
    pending = d.get("pending")
    reserved = ({k: pending[k] for k in ("id", "case", "plan", "split", "cap_usd")}
                if pending else None)
    settled = sum(ev["usd"] for ev in events)
    snapshot = not d.get("run")
    if d.get("packet"):
        total = d["packet"]["result"]["experiment"]["total_usd"]
        require(snapshot or total is None or abs(total - settled) <= 1e-8 * max(1, settled),
                "Ledger mismatch. Inspect the assessment.")
        settled = total
    elif snapshot:
        settled = None
    return dict(project=project, events=page, pending=reserved, confirmed=len(events),
                snapshot=snapshot, last_at=rows[-1]["observed_at"] if rows else None,
                settled_usd=settled, remaining_usd=(
                    lim["usd"] - settled if lim and not snapshot and not pending else None))


class Workspace:
    def __init__(self, path, source=None):
        self.store = Store(path)
        self.source = source
        self.jobs = {}
        self.lock = threading.RLock()
        self.transfers = {}
        self.discoveries = {}

    def authorised(self, d):
        caps = discover(self.source)
        require(caps["can_test"] and digest(caps) == d.get("authorised"),
                "Permissions, pricing or workflow changed. Connect again.")

    def summary(self, project):
        try:
            obj = self.store.get(project["id"])
            d = obj["data"]
            state = d["state"]
            if state in ("running", "queued") and project["id"] not in self.jobs:
                state = "reconcile" if d.get("pending") else "interrupted"
            source = (d.get("scope") or {}).get("source", d.get("access", {}).get("source", d.get("access", {}).get("visibility", "local")))
            action = {
                "draft": "Review assignments", "empty": "Attach evidence",
                "reconcile": "Check outstanding receipt", "partial": "Complete recording upstream",
                "interrupted": "Review before resuming", "stopped": "Review before resuming",
                "queued": "Monitor", "running": "Monitor",
            }.get(state, "Inspect evidence")
            return dict(project, source=source, state=state, next=action,
                        completed=len(d.get("events", [])), recovered=obj.get("recovered", False))
        except (ValueError, KeyError, TypeError):
            return dict(project, source="Unknown", state="unreadable", next="Restore a backup")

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
            d["state"] = "running"
            p = self.persist(p)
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
                self.authorised(d)
                d["elapsed"] = previous + time.monotonic() - t0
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
                    permissions=d["authorised"],
                    pricing_revision=d["access"]["pricing_revision"],
                    limits=lim,
                    evidence=s["evidence"],
                    split=split,
                    case=cid,
                    plan=name,
                    bindings=s["plans"][name][s["cases"][split][cid]],
                    cap_usd=lim["per_request_usd"],
                    seconds=lim["seconds"] - d["elapsed"],
                    protocol=s["protocol"],
                )
                if "contract" in s:
                    task["contract"] = s["contract"]
                if "entry" in s:
                    policy = s["entry"]
                    event = policy["events"][cid]
                    task["entry"] = dict(event=event["id"], label=event["label"],
                                         revision=policy["revision"], reason=event["reason"])
                if "search" in d["access"]:
                    task["assignment"] = s["plans"][name]
                d["pending"] = task
                p = self.persist(p)
                remaining = lim["seconds"] - previous - (time.monotonic() - t0)
                if stop.is_set() or remaining <= 0:
                    d.update(pending=None, state="stopped" if stop.is_set() else "limit")
                    break
                task = dict(task, seconds=remaining)
                reply = self.source.call(
                    "execute", deepcopy(task), timeout=min(60, task["seconds"])
                )
                resolve(d, deepcopy(reply))
                d["elapsed"] = previous + time.monotonic() - t0
                if d["state"] == "cap_exceeded":
                    break
                if d["elapsed"] > lim["seconds"]:
                    d["state"] = "limit"
                    break
                p = self.persist(p)
        except Exception:
            d["elapsed"] = previous + time.monotonic() - t0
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
        require(not needs_entry(packet),
                "Unverified request groups. Supply entry observations or save for diagnostics.")
        code = packet["id"]
        state = self.transfers.get(code, {}).get("state")
        if state == "waiting":
            return self.transfers[code].copy()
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
                    *([packet["schema"]] if packet["schema"] != SCHEMA else []),
                ],
                env=receiver_env(), stdin=subprocess.DEVNULL,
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
        self.transfers.pop(code, None)
        # Never trust a cached success after deletion, restart or a lost acknowledgement.
        if saved_receipt(code):
            self.transfers[code] = dict(state="received", id=code)
            return self.transfers[code].copy()
        status = dict(state="waiting", id=code)
        self.transfers[code] = status

        def send():
            try:
                process = subprocess.Popen(
                    [sys.executable, "-I", "-m", "routing_decider", "receive"],
                    env=receiver_env(), stdin=subprocess.PIPE,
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
                if status["state"] == "unavailable" and saved_receipt(code):
                    status["state"] = "received"
                process.wait()
            except (OSError, ValueError):
                status["state"] = "unavailable"

        threading.Thread(target=send, daemon=True).start()
        return status.copy()

    def action(self, q):
        token = os.environ.get("ROUTING_TOKEN")
        if token:
            require(token not in encode(q), "Remove credentials from project data")
        if q["op"] == "cancel":
            with self.lock:
                event = self.discoveries.get(q["request"])
                if event:
                    event.set()
                return {}
        if q["op"] == "connect":
            request = key(q.get("request", uuid.uuid4().hex))
            with self.lock:
                require(request not in self.discoveries, "Already connecting")
                self.discoveries[request] = stop = threading.Event()
            try:
                caps = discover(self.source, cancel=stop)
                with self.lock:
                    require(not stop.is_set(), "Discovery cancelled")
                    return self.connect(q, caps)
            finally:
                with self.lock:
                    self.discoveries.pop(request, None)
        with self.lock:
            result = self.handle(q)
            data = result.get("data") if isinstance(result, dict) else None
            if isinstance(data, dict) and data.get("packet"):
                packet = data["packet"]
                return {**result, "ranking": describe_selection(data["scope"], packet["result"])}
            return result

    def attach(self, q, data):
        if not q.get("attach"):
            return self.store.save(q["title"], data)
        project = self.store.get(q["attach"])
        require(project["data"]["state"] == "empty" and project["rev"] == q["rev"],
                "Project already changed. Reopen it.")
        project["data"] = data
        return self.persist(project)

    def connect(self, q, caps):
        token = os.environ.get("ROUTING_TOKEN")
        require(not token or token not in encode(caps), "Remove credentials from source metadata")
        store = self.store
        access = {k: v for k, v in caps.items() if k != "scope"}
        if caps["visibility"] == "final":
            if not any(v is not None for v in caps["baseline"].values()):
                return dict(notice="Final answers only. No aggregate evidence supplied.")
            d = dict(state="aggregate", scope=None, access=access)
        else:
            scope = deepcopy(caps["scope"])
            if caps["can_test"]:
                scope["pricing_revision"] = caps["pricing_revision"]
            d = scope_data(scope)
            d["access"] = access
            d["original"] = deepcopy(scope)
            if caps["can_test"]:
                d["authorised"] = digest(caps)
                d["source_id"] = digest(getattr(self.source, "url", "callback"))
            else:
                d["state"] = "read_only"
            if q.get("prior"):
                prev = store.get(q["prior"])["data"]
                require(prev.get("packet"), "Open a completed assessment first")
                request = reference(q["request_doc"], prev["packet"]) if "request_doc" in q else None
                d["prior"] = q["prior"]
                impact(d, prev, request)
        return self.attach(q, d)

    def handle(self, q):
        op = q["op"]
        store = self.store
        if op == "list":
            return dict(
                projects=[self.summary(item) for item in store.listing()],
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
            if "visibility" in data:
                caps = inspect_capabilities(data)
                caps["can_test"] = False
                return self.connect(q, caps)
            if "application" in data:
                d = scope_data(data)
                d["state"] = "read_only"
            else:
                d = recorded(data)
            return self.attach(q, d)
        if op == "new":
            return store.save(q["title"], dict(state="empty", scope=None))
        i = q["id"]
        p = store.get(i)
        d = p["data"]
        s = d["scope"]
        if d["state"] == "aggregate" and op not in ("open", "delete", "fork"):
            require(op == "baseline", "Read-only evidence cannot run or transfer as a plan")
            require(q.get("rev") == p["rev"], "Reopen the current project")
            payload = inspect_baseline(d["access"])
            require("source" in payload, "Supply source and observation time before sharing")
            return payload
        if op in ("events", "status"):
            cursor = q.get("cursor", 0)
            require(
                type(cursor) == int and 0 <= cursor <= len(d["events"]),
                "Invalid cursor",
            )
            require(q.get("run", d.get("run")) == d.get("run"),
                    "Expired run cursor. Reopen this assessment.")
            return dict(
                **event_page(i, d, cursor),
                cursor=min(cursor + 100, len(d["events"])),
                state=("stopping" if i in self.jobs and self.jobs[i].is_set() else
                       "reconcile" if i not in self.jobs and d.get("pending") else
                       "interrupted" if i not in self.jobs and d["state"] in ("running", "queued")
                       else d["state"]),

                run=d.get("run"),
            )
        if op == "recheck":
            return reference(parse(q["text"]), d["packet"])
        if op == "open":
            if i not in self.jobs and d["state"] in ("running", "queued"):
                d["state"] = "reconcile" if d.get("pending") else "interrupted"
            if s:
                p["usage"] = audit(d["selection"] + d["holdout"])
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
                and d["state"] in ("draft", "snapshot", "finished", "partial", "read_only", "empty", "aggregate"),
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
            d.pop("bindings", None)
            chosen = list(q["plans"])
            if q.get("bindings"):
                match = [k for k, plan in s["plans"].items() if plan == q["bindings"]]
                require(len(match) == 1, "Choose a combination approved by the owner")
                chosen += match
            require(
                isinstance(chosen, list)
                and chosen
                and set(chosen) <= s["plans"].keys(),
                "Choose approved plans",
            )
            s["plans"] = {k: v for k, v in s["plans"].items() if k in chosen}
            if "bindings" in q:
                d["bindings"] = q["bindings"]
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
            if d.get("prior"):
                impact(d, store.get(d["prior"])["data"], d["impact"]["request"])
            return self.persist(p)
        if op in ("validate", "estimate", "start", "resume"):
            require(
                self.source
                and digest(getattr(self.source, "url", "callback"))
                == d.get("source_id")
                and d.get("authorised")
                and d["state"] in ("draft", "stopped", "interrupted", "running", "queued")
                and not d.get("pending"),
                "Connect an approved isolated UAT source or import recorded evidence",
            )
            require(d.get("access", {}).get("can_test"), "Reconnect to confirm test permissions")
            estimate = approval(d)
            if op in ("validate", "estimate"):
                return estimate
            require(estimate == q["approval"], "Scope changed. Review limits again")
            self.authorised(d)
            if op == "resume":
                require(d.get("run"), "No job to resume")
            if not d.get("run"):
                for project in store.listing():
                    other = store.get(project["id"])["data"]
                    if (
                        (other.get("run") or other.get("packet"))
                        and other["scope"]["application"] == s["application"]
                    ):
                        previous = set(other["scope"]["cases"]["holdout"])
                        require(
                            not set(other["scope"]["cases"]["selection"]).intersection(s["cases"]["holdout"])
                            and not previous.intersection(
                                set(s["cases"]["selection"])
                                | set(s["cases"]["holdout"])
                            ),
                            "Holdout already reserved. Resume the original run or obtain fresh cases.",
                        )
            require(estimate["remaining_seconds"] > 0, "Time limit reached")
            d.setdefault("run", uuid.uuid4().hex)
            d["state"] = "queued"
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
            code = d["packet"]["id"]
            state = self.transfers.get(code, dict(state="unknown"))
            if (state["state"] == "received" and d["packet"]["schema"] == PRICED_SCHEMA
                    and not saved_receipt(code)):
                state = self.transfers[code] = dict(state="unavailable")
            return state.copy()
        raise ValueError("Unsupported action")
