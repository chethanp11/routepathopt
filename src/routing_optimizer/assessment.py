"""Explicit offline assessments. Legacy scenarios remain standalone simulations."""
import json
from copy import deepcopy
from fractions import Fraction
from hashlib import sha256
from pathlib import Path

from .metering import day, label, meter
from .optimise import optimise
from .economics import compare
from .simulation import COSTS, OUTCOMES, fields, load_config, name, number

SCHEMA = "routing-optimizer-assessment/1"
LIMITS = ("min_acceptance", "min_coverage", "max_critical_error", "max_ms")
UNITS = {"volume": "requests/month", "max_paths": "paths", "weight": "weight",
         "usd": "USD/call", "ms": "ms", "extra_ms": "ms", "max_ms": "ms",
         "rework": "USD/request", "router_per_request": "USD/request",
         **{k: "USD/month" for k in COSTS if k != "router_per_request"}}


def fingerprint(data):
    """Normalise JSON numbers read from files and Python objects identically."""
    def canonical(value):
        if isinstance(value, dict):
            return {k: canonical(v) for k, v in value.items()}
        if isinstance(value, (list, tuple)):
            return [canonical(v) for v in value]
        if type(value) in (int, float, Fraction):
            return ["number", str(Fraction(str(value)))]
        return value
    return sha256(json.dumps(canonical(data), sort_keys=True).encode()).hexdigest()


class Inputs:
    def __init__(self, as_of, fallbacks):
        self.as_of = day(as_of)
        self.fallbacks = fallbacks
        self.records = {}
        self.missing = []
        self.projected = []

    def read(self, path, raw, unit, *, revision=None, policy=False, optional=False):
        meta = raw if isinstance(raw, dict) else {"value": raw}
        fields(meta, ["value"], ["source", "unit", "as_of", "until", "revision",
                                 "fallback", "override", "enabled", "reason"])
        source = meta.get("source", "user")
        if policy and source != "user":
            raise ValueError("Policy settings require user input")
        if source not in ("user", "measured", "excluded") or meta.get("unit", unit) != unit:
            raise ValueError(f"Invalid source or unit at {path}")
        if meta.get("revision", revision) != revision:
            raise ValueError(f"Revision mismatch at {path}")
        start = day(meta["as_of"]) if "as_of" in meta else self.as_of
        if start > self.as_of or ("until" in meta and day(meta["until"]) < self.as_of):
            raise ValueError(f"Stale or future input at {path}")
        value = meta["value"]
        if value is not None:
            number(value)
        if source == "excluded" and (value is not None or policy):
            raise ValueError(f"Invalid exclusion at {path}")
        rec = dict(source=source, unit=unit, scope=path, as_of=start.isoformat(),
                   revision=revision, until=meta.get("until"), original=value)
        changes = set(meta) & {"override", "fallback"}
        if changes:
            if policy or len(changes) != 1 or type(meta.get("enabled")) is not bool:
                raise ValueError(f"Invalid adjustment at {path}")
            kind = next(iter(changes))
            if (kind == "fallback") != (value is None) or source == "excluded":
                raise ValueError(f"Invalid {kind} at {path}")
            number(meta[kind])
            rec.update(reason=label(meta.get("reason")), proposed=meta[kind])
            if meta["enabled"] and (kind == "override" or self.fallbacks):
                value = meta[kind]
                rec.update(original_source=source, source=kind)
                self.projected.append(path)
        if value is None:
            if not optional:
                self.missing.append(path)
            if source != "excluded":
                rec["source"] = "missing"
        rec["value"] = value
        self.records[path] = rec
        return value

    def resolve(self, obj, path, keys, *, revision=None, policy=False):
        for key in keys:
            obj[key] = self.read(f"{path}.{key}" if path else key, obj.get(key),
                                 UNITS.get(key, "fraction"), revision=revision, policy=policy)


def _prepare(data, inputs):
    config = deepcopy(data.get("workflow", {}))
    fields(config, [], ["schema", "volume", "models", "stages", "cohorts", "costs",
                        "max_paths", "path_basis"])
    for key in ("schema", "models", "stages", "cohorts"):
        if not config.get(key):
            inputs.missing.append(key)
    inputs.resolve(config, "", ["volume"])
    inputs.resolve(config, "", ["max_paths"], policy=True)
    costs=config.setdefault("costs", {})
    fields(costs, [], COSTS)
    inputs.resolve(costs,"costs",["router_per_request"])
    for k in COSTS[:-1]:
        if k in costs:
            inputs.read("costs."+k, costs.pop(k), "USD/month", optional=True)
    catalogue = {}
    eligible = {key for s in config.get("stages", []) for key in s.get("models", [])}
    eligible.update(key for g in config.get("cohorts", {}).values()
                    for key in g.get("reserves", {}).values())
    identities = set()
    for key, model in config.get("models", {}).items():
        name(key)
        fields(model, [], ["provider", "deployment", "revision", "usd", "ms", "sample"])
        prefix = f"models.{key}"
        identity = {}
        for attr in ("provider", "deployment", "revision"):
            value = model.pop(attr, None)
            if not value:
                inputs.missing.append(f"{prefix}.{attr}")
            else:
                identity[attr] = label(value)
        if len(identity) == 3:
            uid = tuple(identity.values())
            if uid in identities:
                raise ValueError("Duplicate deployment and revision")
            identities.add(uid)
        catalogue[key] = identity
        for unit in ("usd", "ms"):
            model[unit] = inputs.read(f"{prefix}.{unit}", model.get(unit), UNITS[unit],
                                      revision=identity.get("revision"), optional=key not in eligible)
    stages = {}
    for index, stage in enumerate(config.get("stages", [])):
        fields(stage, ["id"], ["type", "after", "models", "when", "replan", "usd", "ms"])
        key = name(stage["id"])
        if key in stages:
            raise ValueError("Duplicate stage")
        stages[key] = stage.get("models", [])
        if stage.get("type") in ("rule", "tool"):
            inputs.resolve(stage, f"stages.{index}", ("usd", "ms"))
        elif not stage.get("models"):
            inputs.missing.append(f"stages.{index}.models")
        elif catalogue and set(stage["models"]) - catalogue.keys():
            raise ValueError("Undeclared stage model")
    for key, group in config.get("cohorts", {}).items():
        prefix = "cohorts." + name(key)
        inputs.resolve(group, prefix, ["weight"])
        inputs.resolve(group.setdefault("limits", {}), prefix + ".limits", LIMITS, policy=True)
        inputs.resolve(group.setdefault("default", {}), prefix + ".default", OUTCOMES)
        if config.get("schema") == "routing-optimizer/2":
            failure = group.setdefault("failure", {})
            for field in ("rework", "extra_ms"):
                failure[field] = inputs.read(f"{prefix}.failure.{field}", failure.get(field),
                                             UNITS[field], optional=True)
        for i, override in enumerate(group.get("overrides", [])):
            inputs.resolve(override["outcome"], f"{prefix}.overrides.{i}", OUTCOMES)
        if "allowed" not in group:
            inputs.missing.append(prefix + ".allowed")
        for stage, allowed_models in group.get("allowed", {}).items():
            if stage not in stages or set(allowed_models) - set(stages[stage]):
                raise ValueError("Undeclared stage or assignment")
        if catalogue and set(group.get("reserves", {}).values()) - catalogue.keys():
            raise ValueError("Undeclared reserve model")
    return config, catalogue, eligible


def stages_summary(config):
    return {name(s["id"]): [name(k) for k in s.get("models", [])]
            for s in config.get("stages", [])}


def _assess(data, fallbacks):
    fields(data, ["schema"], ["as_of", "evidence_revision", "split", "workflow", "attempts", "tariffs", "economics",
                               "constraints", "synthetic", "measurements"])
    if data["schema"] != SCHEMA:
        raise ValueError("Expected routing-optimizer-assessment/1")
    if type(data.get("synthetic", False)) is not bool:
        raise ValueError("Invalid synthetic marker")
    pin = fingerprint(data)
    report = dict(schema="assessment-report/1", mode="example" if data.get("synthetic") else "user",
                  synthetic=data.get("synthetic", False), decision="incomplete",
                  reason="Supply the missing inputs", policy=None, run_id=pin,
                  missing=[], inputs={}, catalogue={}, projected=[])
    for k in ("as_of", "evidence_revision", "split"):
        if not data.get(k):
            report["missing"].append(k)
    if report["missing"]:
        report["missing"].extend(k for k in ("models", "stages", "cohorts")
                                 if not data.get("workflow", {}).get(k))
        return report
    if data["split"] not in ("selection", "held_out"):
        raise ValueError("Declare selection or held_out")
    inputs = Inputs(data["as_of"], fallbacks)
    config, catalogue, eligible = _prepare(data, inputs)
    caps = data.get("constraints", {})
    fields(caps, [], ["max_variable", "max_upkeep"])
    if "max_upkeep" in caps:
        raise ValueError("Remove max_upkeep from a copy. Evaluate upkeep in Routing Decider.")
    constraints = {key: inputs.read("constraints."+key, raw,
                                   "stages" if key == "max_variable" else "USD/month", policy=True)
                   for key, raw in caps.items()}
    prices = None
    if "measurements" in data:
        from .profiling import measured_rates
        prices, gaps = measured_rates(data,data["measurements"])
        for key, model in config["models"].items():
            if key not in eligible:
                continue
            if "sample" in model or any(model[k] is not None for k in ("usd","ms")):
                raise ValueError("Choose prefix measurements or flat model rates")
            for k in ("usd","ms"):
                inputs.missing.remove(f"models.{key}.{k}")
        report.update(measurements=data["measurements"],profiling_gaps=gaps)
        if gaps:
            inputs.missing.append("complete prefix measurements")
    ledger = meter(data, catalogue, inputs.as_of)
    for key, model in config.get("models", {}).items():
        if "sample" not in model:
            continue
        sample = ledger["attempts"].get(model.pop("sample"))
        if (not sample or sample["model"] != key or sample["status"] != "ok"
                or sample["kind"] not in ("model", "reserve")
                or key not in stages_summary(config).get(sample["stage"], []) and
                not any(g.get("reserves", {}).get(sample["stage"]) == key
                        for g in config.get("cohorts", {}).values())):
            raise ValueError("Invalid calibration sample")
        for field, metric in (("usd", "usd"), ("ms", "elapsed_ms")):
            path = f"models.{key}.{field}"
            rec = inputs.records[path]
            if rec["source"] != "missing" or "proposed" in rec:
                raise ValueError("Supply a sample or flat rates, never both")
            if sample[metric] is not None:
                model[field] = sample[metric]
                inputs.missing.remove(path)
                rec.update(value=model[field], source="derived", formula="selected attempt",
                           inputs=[f"attempts.{sample['id']}.{metric}"])
    report.update(metering=ledger, inputs=inputs.records, catalogue=catalogue, missing=inputs.missing,
                  projected=inputs.projected, as_of=data["as_of"], split=data["split"],
                  evidence_revision=label(data["evidence_revision"]),
                  scope="Execution costs only", stage_inputs=stages_summary(config))
    report["derivations"] = dict(
        stage_analysis="lowest USD per accepted answer subject to cohort limits and caps",
        workflow="volume * weighted mean of dispatch, rework and variable routing",
        inputs=["stage_inputs", "catalogue", "inputs", "metering"])
    if data["split"] == "held_out":
        report.update(decision="withheld", reason="Held-out evidence cannot select paths")
    elif not inputs.missing:
        config["models"] = {k: m for k, m in config["models"].items() if k in eligible}
        solved = optimise(config, _prices=prices, **constraints)
        for k in ("schema", "evidence"):
            solved.pop(k)
        report.update(solved)
        if report["policy"]:
            report["policy"].update(run_id=pin, catalogue=catalogue, status="proposed",
                                    synthetic=report["synthetic"], projected=inputs.projected)
    # Preserve supplied historical lines for reconciliation, never score on them.
    report["economics"] = compare(data.get("economics", {}), report, inputs)
    report["excluded_legacy_costs"] = sorted(set(data.get("workflow",{}).get("costs",{})) - {"router_per_request"})
    return report


def assess(profile, *, expected_run_id=None):
    """Assess an explicit profile or re-evaluate a pinned input snapshot."""
    try:
        data = load_config(profile) if isinstance(profile, (str, Path)) else profile
        comparison = data.get("comparison")
        selection = {k:v for k,v in data.items() if k!="comparison"}
        report = _assess(selection, True)
        report["validation"] = "selection_only"
        if "comparison" in data:
            from .comparison import review, freeze_comparison
            fields(comparison, ["spec","recordings"])
            plan = freeze_comparison(selection,**comparison["spec"])
            result = review(selection,plan,recordings=comparison["recordings"])
            report.update(comparison=result,validation=result["status"],run_id=fingerprint(data))
            if result["status"]!="recommend":
                report.update(policy=None,decision=result["status"],
                              reason="No validated improvement over the declared incumbent")
            else:
                if not report["policy"]:
                    report["decision"]="optimized_routing" if report["recommendation"]["variable_stages"] else "fixed"
                    report["policy"]=dict(schema="routing-optimizer-policy/"+selection["workflow"]["schema"][-1],
                                          status="proposed",stages=report["stages"],catalogue=report["catalogue"],
                                          routes=report["recommendation"]["mapping"],unknown_cohort="review",
                                          synthetic=report["synthetic"],projected=report["projected"])
                report["policy"].update(run_id=report["run_id"],comparison_pin=result["pin"])
                report["reason"]="Lower matched spend under the declared quality rule"
        if report["policy"]:
            report["policy"]["validation"]=report["validation"]
        if expected_run_id is not None and report["run_id"] != expected_run_id:
            raise ValueError("Run inputs changed. Recompute before reuse.")
        if any(v["source"] == "fallback" for v in report["inputs"].values()):
            baseline = _assess(selection, False)
            report["without_fallbacks"] = {k: baseline[k] for k in
                                           ("decision", "missing", "inputs", "economics")}
        return json.loads(json.dumps(report, default=float, allow_nan=False))
    except (KeyError, TypeError, AttributeError, IndexError, OverflowError) as err:
        raise ValueError("Invalid assessment structure") from err
