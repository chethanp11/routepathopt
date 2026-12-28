"""Execution-only selection on matched application runs. No owner calls here."""

from collections import Counter
from datetime import datetime
from hashlib import sha256
import math, json, re

SCHEMA = "routing-nomination/1"
OWNER_CONTRACT = "routing-owner/1"
PATH_SCHEMA = "routing-nomination/2"
COSTS = ("model", "tool", "routing", "retry", "fallback", "cache", "other")


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def fields(row, required, optional=()):
    require(isinstance(row, dict), "Expected a record")
    missing = set(required) - row.keys()
    require(not missing, "Missing " + ", ".join(sorted(missing)))
    require(
        not row.keys() - set(required) - set(optional),
        "Unexpected fields. Use only redacted evidence.",
    )


def key(x):
    require(
        type(x) == str and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.:@/-]{0,119}", x),
        "Use opaque identifiers without spaces, secrets or content",
    )
    return x


def number(x, cap=1e12):
    require(
        type(x) in (int, float) and 0 <= x <= cap and math.isfinite(x),
        "Supply a finite nonnegative measurement",
    )
    return x


def digest(x):
    return sha256(
        json.dumps(x, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    ).hexdigest()


def timestamp(x):
    require(
        isinstance(x, str)
        and datetime.fromisoformat(x.replace("Z", "+00:00")).tzinfo is not None,
        "Provide a dated observation with timezone",
    )


def validate_scope(s):
    fields(
        s,
        "application revision evidence as_of source currency stages groups plans incumbent no_routing protocol cases".split(),
        ["limits", "contract"],
    )
    if "contract" in s:
        require(s["contract"] == OWNER_CONTRACT, "Unsupported owner contract version")
    for k in ("application", "revision", "evidence", "source"):
        key(s[k])
    timestamp(s["as_of"])
    for field in ("source", "evidence"):
        tags = set(re.split(r"[^a-z0-9]+", s[field].lower()))
        require(
            not tags.intersection(
                {
                    "mock",
                    "demo",
                    "synthetic",
                    "example",
                    "mixed",
                    "simulation",
                    "teaching",
                    "simulated",
                }
            ),
            "Teaching or mixed evidence cannot be nominated. Import an authorised recording.",
        )
    require(s["currency"] == "USD", "Supply USD amounts with explicit units")
    groups = s["groups"]
    stages = s["stages"]
    plans = s["plans"]
    require(
        all(isinstance(z, dict) and z for z in (groups, stages, plans)),
        "Supply groups, stages and approved plans",
    )
    for g, w in groups.items():
        key(g)
        require(number(w, 1) > 0, "Each request group needs a positive share")
    require(
        math.isclose(sum(groups.values()), 1, abs_tol=1e-9),
        "Group shares must total one",
    )
    slots = {}
    for name, row in stages.items():
        key(name)
        fields(row, ["kind"], ["binding", "current", "eligible", "signal", "reason", "conditional"])
        if "conditional" in row:
            require("contract" in s and type(row["conditional"]) is bool,
                    "Conditional stages need routing-owner/1 and a boolean flag")
        key(row["kind"])
        if "reason" in row:
            key(row["reason"])
        if row["kind"] != "model":
            require(
                not set(row) & {"binding", "current", "eligible", "signal"},
                "Only model stages may have a binding",
            )
            continue
        slot = key(row["binding"])
        current = key(row["current"])
        choices = row.get("eligible", [current])
        require(
            isinstance(choices, list)
            and current in choices
            and all(key(m) and "@" in m and all(m.split("@")) for m in choices)
            and len(set(choices)) == len(choices),
            "Use unique deployment@revision identifiers including the current deployment",
        )
        require(
            row.get("signal") in (None, "request_group"),
            "Only an already available request group can vary a binding",
        )
        signature = (current, sorted(choices), row.get("signal"))
        require(
            slot not in slots or slots[slot] == signature, "Inconsistent shared binding"
        )
        slots[slot] = signature
    p = s["protocol"]
    fields(p, ["rubric", "scorer", "blind", "checks", "rules"])
    key(p["rubric"])
    key(p["scorer"])
    require(
        p["blind"] is True
        and isinstance(p["checks"], list)
        and p["checks"]
        and all(key(i) for i in p["checks"]),
        "Independent blind grades and mandatory checks required",
    )
    fields(p["rules"], groups)
    for g, rule in p["rules"].items():
        fields(
            rule,
            ["min_cases", "min_score", "min_acceptance", "max_ms", "max_corrections"],
        )
        require(
            type(rule["min_cases"]) == int and rule["min_cases"] > 0,
            "Specify minimum group support",
        )
        number(rule["min_score"])
        number(rule["min_acceptance"], 1)
        number(rule["max_ms"])
        number(rule["max_corrections"], 1)
    cases = s["cases"]
    fields(cases, ["selection", "holdout"])
    seen = set()
    for split, ids in cases.items():
        require(
            isinstance(ids, dict) and ids, "Supply separate selection and holdout cases"
        )
        for cid, g in ids.items():
            require(
                key(cid) not in seen and g in groups, "Repeated case or unknown group"
            )
            seen.add(cid)
    for name, assignment in plans.items():
        key(name)
        fields(assignment, groups)
        for g, mapping in assignment.items():
            fields(mapping, slots)
            for slot, (current, pool, signal) in slots.items():
                require(mapping[slot] in pool, "Unapproved deployment")
                if not signal:
                    require(
                        len({m[slot] for m in assignment.values()}) == 1,
                        "Shared or fixed binding varies across groups",
                    )
                if name == s["incumbent"]:
                    require(
                        mapping[slot] == current,
                        "Incumbent does not match current workflow",
                    )
    require(
        len(set(map(digest, plans.values()))) == len(plans),
        "Use one ID per distinct assignment and reuse that ID for equivalent comparators",
    )
    require(s["incumbent"] in plans, "Actual incumbent required")
    if s["no_routing"] is not None:
        require(
            s["no_routing"] in plans and fixed(plans[s["no_routing"]]),
            "Invalid no-routing comparator",
        )
    if "limits" in s:
        fields(s["limits"], ["requests", "usd", "seconds", "per_request_usd"])
        for a, v in s["limits"].items():
            number(v)
        require(
            type(s["limits"]["requests"]) == int
            and s["limits"]["requests"] > 0
            and s["limits"]["seconds"] > 0,
            "Invalid budget",
        )
    combinations = math.prod(
        len(pool) ** (len(groups) if signal else 1)
        for _, pool, signal in slots.values()
    )
    require(
        combinations.bit_length() < 1024,
        "Split the assignment space into smaller scopes",
    )
    return slots


def fixed(plan):
    return len({digest(m) for m in plan.values()}) == 1


def attempt_cost(a):
    fields(
        a,
        ["id", "stage", "kind", "deployment", "status", "ms"],
        [
            "input_tokens",
            "output_tokens",
            "usd",
            "input_per_million",
            "output_per_million",
            "start_ms",
        ],
    )
    key(a["id"])
    key(a["stage"])
    if a["ms"] is not None:
        number(a["ms"])
    require(
        a["kind"] in COSTS and a["status"] in ("ok", "failed", "timeout"),
        "Unknown attempt type or status",
    )
    if a["deployment"] is not None:
        key(a["deployment"])
    if "start_ms" in a:
        number(a["start_ms"])
    for k in ("input_tokens", "output_tokens"):
        if k in a:
            require(
                type(a[k]) == int and number(a[k]) >= 0, "Token counts must be integers"
            )
    for k in ("input_per_million", "output_per_million"):
        if k in a:
            number(a[k])
    if "usd" in a:
        require(
            not any(k.endswith("_million") for k in a),
            "Supply a bill or rates, never both",
        )
        return None if a["usd"] is None else number(a["usd"])
    if not all(
        k in a
        for k in (
            "input_tokens",
            "output_tokens",
            "input_per_million",
            "output_per_million",
        )
    ):
        return None
    return (
        a["input_tokens"] * number(a["input_per_million"])
        + a["output_tokens"] * number(a["output_per_million"])
    ) / 1e6


def check_row(s, r, split, seen):
    versioned = s.get("contract") == OWNER_CONTRACT
    fields(
        r,
        "case plan revision observed_at effective score accepted checks corrected ms attempts evaluation_usd".split(),
        ["skipped"] if versioned else [],
    )
    require(
        r["revision"] == s["revision"] and r["plan"] in s["plans"],
        "Stale workflow or unknown plan",
    )
    timestamp(r["observed_at"])
    g = s["cases"][split].get(r["case"])
    require(g is not None, "Unexpected case")
    skipped = r.get("skipped", {})
    stages = s["stages"]
    optional = {name for name, stage in stages.items() if stage.get("conditional")}
    fields(skipped, [], optional)
    for reason in skipped.values():
        key(reason)
    expected = {name for name, stage in stages.items()
                if stage["kind"] == "model" and name not in skipped}
    bindings = s["plans"][r["plan"]][g]
    active = {stages[name]["binding"] for name in expected}
    require(r["effective"] == {slot: bindings[slot] for slot in active},
            "Unconfirmed deployment or unexpected case")
    number(r["score"])
    number(r["ms"])
    fields(r["checks"], s["protocol"]["checks"])
    require(
        all(
            type(b) == bool
            for b in [r["accepted"], r["corrected"], *r["checks"].values()]
        ),
        "Provide explicit final-answer checks",
    )
    if r["evaluation_usd"] is not None:
        number(r["evaluation_usd"])
    require(isinstance(r["attempts"], list) and r["attempts"], "No attempt evidence")
    observed = set()
    executed = set()
    cost = 0
    for a in r["attempts"]:
        usd = attempt_cost(a)
        stage = s["stages"].get(a["stage"])
        require(stage and a["id"] not in seen, "Duplicate charge or unknown stage")
        require(a["stage"] not in skipped, "Skipped stage has an attempt")
        executed.add(a["stage"])
        seen.add(a["id"])
        if stage["kind"] == "model":
            if versioned:
                require(a["kind"] in ("model", "retry", "fallback", "cache"),
                        "Expected a model attempt for this stage")
            if a["kind"] == "fallback":
                require(a["deployment"] is not None, "Unknown fallback")
                if versioned:
                    require(a["deployment"] in stage.get("eligible", [stage["current"]]),
                            "Unapproved fallback deployment")
            else:
                require(
                    a["deployment"] == r["effective"][stage["binding"]],
                    "Owner did not apply requested deployment",
                )
                observed.add(a["stage"])
        else:
            require(a["deployment"] is None, "Unexpected model on a locked stage")
        cost = None if usd is None or cost is None else cost + usd
    if versioned:
        require(observed == expected and optional <= (executed | set(skipped)),
                "Missing stage evidence. Record each attempt or an explicit conditional skip.")
    else:
        require({stages[name]["binding"] for name in observed} == active,
                "Missing stage evidence. Scope branch-specific bindings separately.")
    return cost


def summarise(s, rows, split, names, seen):
    cases = s["cases"][split]
    index = {}
    spend = []
    evaluation = []
    for r in rows:
        usd = check_row(s, r, split, seen)
        pair = (r["plan"], r["case"])
        require(
            pair not in index and pair[0] in names, "Duplicate or unplanned comparison"
        )
        index[pair] = (r, usd)
        spend.append(usd)
        evaluation.append(r["evaluation_usd"])
    result = {}
    # A changed binding must actually be observed in each phase. Shared
    # bindings need one observation across groups, variable ones per group.
    variable = {stage["binding"] for stage in s["stages"].values()
                if stage.get("signal") == "request_group"}
    for name in names:
        errors = []
        groups = {}
        weighted = accepted = 0
        known = True
        used = set()
        parts = Counter()
        for g, weight in s["groups"].items():
            rule = s["protocol"]["rules"][g]
            ids = [cid for cid, v in cases.items() if v == g]
            found = [index[name, c] for c in ids if (name, c) in index]
            n = len(found)
            rr = [r for r, _ in found]
            for row in rr:
                used.update((g if slot in variable else None, slot) for slot in row["effective"])
            if n != len(ids) or n < rule["min_cases"]:
                errors.append(g + ": incomplete support")
                known = False
            if not n:
                continue
            avg = lambda k: math.fsum(r[k] for r in rr) / n
            dollars = _sum([u for _, u in found])
            a = avg("accepted")
            p95 = sorted(r["ms"] for r in rr)[math.ceil(0.95 * n) - 1]
            groups[g] = dict(
                n=n,
                required=len(ids),
                accepted=sum(r["accepted"] for r in rr),
                acceptance=a,
                score=avg("score"),
                p95_ms=p95,
                corrections=avg("corrected"),
                usd=dollars,
            )
            if any(not all(r["checks"].values()) for r in rr):
                errors.append(g + ": critical failure")
            if avg("score") < rule["min_score"] or a < rule["min_acceptance"] or not a:
                errors.append(g + ": quality")
            if p95 > rule["max_ms"] or avg("corrected") > rule["max_corrections"]:
                errors.append(g + ": service limits")
            if dollars is None:
                errors.append(g + ": missing charge")
                known = False
            else:
                weighted += weight * dollars / n
                accepted += weight * a
                for r in rr:
                    for item in r["attempts"]:
                        parts[item["kind"]] += weight * attempt_cost(item) / n
        if "contract" in s:
            for g, mapping in s["plans"][name].items():
                for slot, model in mapping.items():
                    if (model != s["plans"][s["incumbent"]][g][slot]
                            and (g if slot in variable else None, slot) not in used):
                        errors.append(g + ": unobserved binding " + slot)
                        known = False
        result[name] = dict(
            groups=groups,
            errors=errors,
            usd_per_accepted=weighted / accepted if known and accepted else None,
            execution=(
                {k: v / accepted for k, v in parts.items()}
                if known and accepted
                else {}
            ),
        )
    return result, dict(
        execution_usd=_sum(spend), evaluation_usd=_sum(evaluation), completed=len(rows)
    )


def _sum(xs):
    return None if None in xs else math.fsum(xs)


def _eligible_order(plans, base, selection):
    eligible = [k for k, v in selection.items() if not v["errors"]]
    order = lambda k: (
        selection[k]["usd_per_accepted"],
        not fixed(plans[k]),
        k != base,
        k,
    )
    return sorted(eligible, key=order)


def rank(s, rows):
    slots = validate_scope(s)
    plans = s["plans"]
    base = s["incumbent"]
    selection, _ = summarise(s, rows, "selection", plans, set())
    ordered = _eligible_order(plans, base, selection)
    simple = next((k for k in ordered if fixed(plans[k])), None)
    winner = next(iter(ordered), None)
    total = math.prod(
        len(pool) ** (len(s["groups"]) if signal else 1)
        for _, pool, signal in slots.values()
    )
    count = len(set(map(digest, plans.values())))
    return dict(
        selection=selection,
        candidate=winner,
        fixed=simple,
        holdout=list(
            dict.fromkeys(x for x in [base, s["no_routing"], simple, winner] if x)
        ),
        scope=digest(s),
        selection_pin=digest(rows),
        search=dict(
            possible=total,
            measured=count,
            complete=count == total
            and all(v["usd_per_accepted"] is not None for v in selection.values()),
        ),
    )


def evaluate(s, selection, holdout):
    ranking = rank(s, selection)
    seen = set()
    _, spent = summarise(s, selection, "selection", s["plans"], seen)
    results, validation = summarise(s, holdout, "holdout", ranking["holdout"], seen)
    reasons = []
    candidate = ranking["candidate"]
    inc = s["incumbent"]
    simple = ranking["fixed"]
    if s["no_routing"] is None:
        reasons.append("Missing no-routing comparator")
    if not simple:
        reasons.append("No eligible fixed assignment")
    if not candidate:
        reasons.append("No eligible selection")
    for k in ranking["holdout"]:
        reasons.extend(k + " · " + reason for reason in results[k]["errors"])
        if candidate and k != candidate:
            for g, row in results[k]["groups"].items():
                target = results[candidate]["groups"].get(g)
                if target and (
                    target["score"] < row["score"]
                    or target["acceptance"] < row["acceptance"]
                ):
                    reasons.append(g + ": final quality below " + k)
    expense = _sum(
        [
            spent["execution_usd"],
            validation["execution_usd"],
            spent["evaluation_usd"],
            validation["evaluation_usd"],
        ]
    )
    if expense is None:
        reasons.append("Incomplete test spend")
    if "limits" in s:
        lim = s["limits"]
        for receipt in selection + holdout:
            charges = _sum(
                [attempt_cost(a) for a in receipt["attempts"]]
                + [receipt["evaluation_usd"]]
            )
            if charges is not None and charges > lim["per_request_usd"] + 1e-10:
                reasons.append("Per-request limit exceeded")
                break
        if (expense is not None and expense > lim["usd"]) or len(selection) + len(
            holdout
        ) > lim["requests"]:
            reasons.append("Test limit exceeded")
    if len({digest(p) for p in s["plans"].values()}) == 1:
        reasons.append("Baseline only · no alternative tested")
    if reasons:
        status = "blocked"
    elif (
        candidate == inc
        or results[candidate]["usd_per_accepted"] >= results[inc]["usd_per_accepted"]
        or (
            candidate != simple
            and results[candidate]["usd_per_accepted"]
            >= results[simple]["usd_per_accepted"]
        )
    ):
        status = "no_gain"
        reasons.append("Keep the simpler assignment")
    else:
        status = "qualified"
    return {
        **ranking,
        "status": status,
        "reasons": reasons,
        "validation": results,
        "experiment": {"selection": spent, "holdout": validation, "total_usd": expense},
        "unit": "USD/accepted final answer",
        "excludes": ["implementation", "future evaluation", "support", "maintenance"],
    }


def nominate(data):
    fields(data, ["scope", "selection", "holdout", "frozen"])
    s = data["scope"]
    selection = data["selection"]
    require(
        data["frozen"] == digest(rank(s, selection)),
        "Selection or protocol changed. Freeze a new run before grading.",
    )
    result = evaluate(s, selection, data["holdout"])
    schema = PATH_SCHEMA if "contract" in s else SCHEMA
    packet = dict(schema=schema, evidence=data, result=result)
    return dict(packet, id=digest(packet))


def validate(packet):
    fields(packet, ["schema", "evidence", "id", "result"])
    require(
        packet["schema"] in (SCHEMA, PATH_SCHEMA),
        "Unsupported version. Export a compatible nomination from the original evidence.",
    )
    clean = nominate(packet["evidence"])
    require(
        clean == packet and digest(clean) == digest(packet),
        "Plan or ledger changed. Export again from source.",
    )
    return clean
