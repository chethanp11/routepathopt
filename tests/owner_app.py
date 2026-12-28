"""Isolated, runnable owner harness. A SQL portfolio query and two trained text classifiers.
Uses invented training examples and explicit test tariffs. Never distributed in wheels.
"""

import json, sqlite3, time, threading
from contextlib import contextmanager, closing
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from copy import deepcopy
from routing_optimizer import OWNER_CONTRACT, receipt
from routing_optimizer.nomination import rank, digest, nominate


def now():
    return datetime.now(timezone.utc).isoformat()


def scope():
    groups = {"summary": 0.8, "breakdown": 0.2}
    rule = dict(
        min_cases=2, min_score=1, min_acceptance=1, max_ms=5000, max_corrections=0
    )

    def mapping(a, b):
        return {k: dict(planner="rules@1", draft=v) for k, v in zip(groups, [a, b])}

    cases = {
        part: {part + str(i): list(groups)[i % 2] for i in range(4)}
        for part in ("selection", "holdout")
    }
    return dict(
        application="portfolio",
        revision="uat-1",
        source="local-sql",
        currency="USD",
        as_of=now(),
        evidence="round-1",
        stages=dict(
            orchestrator=dict(kind="fixed"),
            planner=dict(kind="model", binding="planner", current="rules@1"),
            executor=dict(kind="fixed"),
            sql=dict(kind="tool"),
            validator=dict(kind="fixed"),
            draft=dict(
                kind="model",
                binding="draft",
                current="bigram@1",
                eligible=["bigram@1", "unigram@1"],
                signal="request_group",
            ),
        ),
        groups=groups,
        protocol=dict(
            rubric="exact@1",
            scorer="independent@1",
            blind=True,
            checks=["reconciles"],
            rules={k: rule.copy() for k in groups},
        ),
        cases=cases,
        plans={
            "current": mapping("bigram@1", "bigram@1"),
            "small": mapping("unigram@1", "unigram@1"),
            "mixed": mapping("unigram@1", "bigram@1"),
        },
        incumbent="current",
        no_routing="current",
        limits=dict(requests=24, seconds=60, usd=3, per_request_usd=0.1),
    )


def classify(text, n):
    def terms(txt):
        words = txt.split()
        return set(zip(*(words[i:] for i in range(n))))

    training = [
        ("show portfolio total", False),
        ("portfolio total now", False),
        ("show breakdown by segment", True),
        ("breakdown by account", True),
    ]
    return max(training, key=lambda sample: len(terms(sample[0]) & terms(text)))[1]


class Owner:
    def __init__(self, paths=False):
        self.s = scope()
        self.paths = paths
        if paths:
            self.s["contract"] = OWNER_CONTRACT
            self.s["stages"]["check"] = dict(kind="model", binding="review",
                                             current="bigram@1", conditional=True)
            for mapping in self.s["plans"].values():
                for assignment in mapping.values():
                    assignment["review"] = "bigram@1"
        self.receipts = {}
        self.dispatched = []
        self.opaque = False
        self.fail_once = False

    def execute(self, cid, name):
        s = self.s
        g = next(cases[cid] for cases in s["cases"].values() if cid in cases)
        start = time.perf_counter()
        effective = dict(s["plans"][name][g])
        detail = g == "breakdown"
        text = ("show breakdown by segment" if detail else "show portfolio total") + (
            " now" if cid[-1] in "23" else ""
        )

        def stamp():
            return (time.perf_counter() - start) * 1000

        logs = []

        def record(stage, kind, t, usd):
            logs.append(
                dict(
                    id=cid + "." + name + "." + stage,
                    stage=stage,
                    kind=kind,
                    status="ok",
                    deployment=effective.get(stage),
                    start_ms=t,
                    ms=stamp() - t,
                    usd=usd,
                )
            )

        case = int("".join(c for c in cid if c.isdigit())) + (1000 if cid.startswith("holdout") else 2000 if cid.startswith("fresh") else 0)
        a, b = 25000 + case, -5000 - case * 2
        plan = classify(text, 2)
        record("planner", "model", 0, 0.002)
        t = stamp()
        with closing(sqlite3.connect(":memory:")) as db:
            db.execute("create table ledger(segment text, delta integer)")
            db.executemany("insert into ledger values (?,?)", [("A", a), ("B", b)])
            values = db.execute(
                "select segment,sum(delta) from ledger group by segment order by segment"
                if plan
                else "select 'total',sum(delta) from ledger"
            ).fetchall()
        record("sql", "tool", t, 0.001)
        t = stamp()
        small = effective["draft"] == "unigram@1"
        response = (
            values
            if classify(text, 1 if small else 2)
            else [("total", sum(v for _, v in values))]
        )
        if small:
            response = response[:1]
        record("draft", "model", t, 0.005 if small else 0.02)
        extra = {}
        if self.paths:
            if not detail:
                effective.pop("review")
                extra["skipped"] = {"check": "total-only"}
            else:
                # Run one independent verification per returned segment.
                for index, (segment, _) in enumerate(response):
                    started = stamp()
                    classify("show breakdown by segment " + segment, 2)
                    record("check", "model", started, 0.001)
                    logs[-1].update(id=logs[-1]["id"] + "." + str(index),
                                    deployment=effective["review"])
        elapsed = stamp()
        valid = response == ([("A", a), ("B", b)] if detail else [("total", a + b)])
        return dict(
            **extra, case=cid,
            plan=name,
            revision=s["revision"],
            observed_at=now(),
            effective=effective,
            score=int(valid),
            checks=dict(reconciles=valid),
            accepted=valid,
            corrected=False,
            ms=elapsed,
            attempts=logs,
            evaluation_usd=0.001,
        )

    def call(self, path, payload=None, timeout=None):
        if path == "capabilities":
            return dict(
                **({"contract": OWNER_CONTRACT} if self.paths else {}),
                scope=deepcopy(self.s),
                visibility="final" if self.opaque else "stages",
                revision=self.s["revision"],
                isolated=True,
                enforces_caps=True,
                can_test=True, pricing_revision="test-rates-1",
                fields=["attempts", "grades", "bills", "timing"],
            )
        if path.startswith("receipts/"):
            return self.receipts[path.split("/")[1]]
        assert (
            path == "execute"
            and payload["cap_usd"] >= 0.024
            and payload["seconds"] > 0
            and payload["id"] not in self.receipts
        )
        self.dispatched.append(payload)
        r = self.receipts[payload["id"]] = self.execute(
            payload["case"], payload["plan"]
        )
        if self.paths:
            r = self.receipts[payload["id"]] = receipt(payload, r)
        if self.fail_once:
            self.fail_once = False
            raise TimeoutError()
        return r


def run(paths=False):
    owner = Owner(paths)
    s = owner.s

    def collect(split, names):
        return [owner.execute(cid, k) for cid in s["cases"][split] for k in names]

    selection = collect("selection", s["plans"])
    choice = rank(s, selection)
    return dict(
        scope=s,
        selection=selection,
        frozen=digest(choice),
        holdout=collect("holdout", choice["holdout"]),
    )


@contextmanager
def endpoint(owner):
    class API(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_GET(self):
            payload = (
                json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                if self.command == "POST"
                else None
            )
            response = owner.call(self.path[1:], payload)
            self.send_response(200)
            self.end_headers()
            self.wfile.write(json.dumps(response).encode())

        do_POST = do_GET

    app = ThreadingHTTPServer(("127.0.0.1", 0), API)
    threading.Thread(target=app.serve_forever, daemon=True).start()
    try:
        yield "http://127.0.0.1:" + str(app.server_port)
    finally:
        app.shutdown()
        app.server_close()
