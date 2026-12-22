"""Turn finished legs into one verdict, machine-readable metrics and Markdown.

A time ratio exists only between legs with the same world, commands, sporting
results, host and dependencies. Everything else is reported without a ratio.
"""

from __future__ import annotations

import json
from pathlib import Path
from statistics import median

SCHEMA = "paired_engine_bench.report.v1"
CORE = ("preview", "execute", "save")
OPERATIONS = (*CORE, "inspect")
CPU_DRIFT_WARNING = 0.10
OTHER_CORES_WARNING = 0.5
SMALLEST_EFFECT = 0.01
SIZES = ("peak_rss_mib", "db_growth_mib", "written_mib")  # a slower CPU cannot change these
DISK_DRIFT_WARNING = 0.50
MIB = 1024 * 1024


def read_rows(path: Path) -> list[dict]:
    """Read flushed rows. Only an interrupted last line may be incomplete."""
    rows, lines = [], path.read_text(encoding="utf-8").splitlines() if path.exists() else []
    for i, line in enumerate(lines):
        try:
            rows.append(json.loads(line))
        except ValueError:
            if i == len(lines) - 1:
                break
            raise
    return rows


def build_leg(rows, *, label, index, exit_status, verify_rows=(), probes=None, host=None, other_cores=None) -> dict:
    one = {r["kind"]: r for r in rows if r["kind"] in ("open", "end", "closed", "done")}
    checks = {r["kind"]: r for r in verify_rows}
    if exit_status != "exited":
        status = exit_status  # timeout or failed: no claim beyond certified Saves
    elif "done" not in one or "end" not in one:
        status = "failed"
    else:
        status = one["end"]["status"]
    return {"label": label, "index": index, "status": status, "open": one.get("open"), "end": one.get("end"),
            "closed": one.get("closed"), "ops": [r for r in rows if r["kind"] == "op"],
            "saved": [r for r in rows if r["kind"] == "saved"], "weeks": [r for r in rows if r["kind"] == "week"],
            "verify": {"done": "done" in checks, "reopened": checks.get("reopened"), "history": checks.get("history")},
            "probes": probes or {}, "host": host or {}, "other_cores": other_cores}


def common_week(legs) -> int | None:
    """Last week that every leg finished and saved."""
    done = [{w["week"] for w in leg["weeks"]} for leg in legs]
    shared = set.intersection(*done) if done else set()
    return max(shared) if shared else None


def _chain(leg, upto):
    saved = [[r["n"], r["week"], r["action"], r["commands"], r["checkpoint"], r["head"]]
             for r in leg["saved"] if r["week"] <= upto]
    weeks = [[w["week"], w["sporting"], w["results"], w["matches"], w["rallies"], w["commands"], w["saves"]]
             for w in leg["weeks"] if w["week"] <= upto]
    return saved, weeks


def _first_difference(a, b):
    for x, y in zip(a, b):
        if x != y:
            return x
    return (a + b)[min(len(a), len(b))] if len(a) != len(b) else None


def evidence(legs, upto) -> list[str]:
    """Reasons why these legs did not play the same sporting season."""
    problems, reference = [], legs[0]
    for leg in legs:
        name = f"leg {leg['index']} ({leg['label']})"
        if not leg["open"] or leg["open"]["sporting"] != (reference["open"] or {}).get("sporting"):
            problems.append(f"{name} did not open the common world")
        if leg["status"] == "complete" and not (leg["verify"]["done"] and leg["verify"]["reopened"]):
            problems.append(f"{name} has no verified cold reopen of its final Saved state")
        if upto is None:
            continue
        for kind, a, b in zip(("Saved command", "week"), _chain(reference, upto), _chain(leg, upto)):
            different = _first_difference(a, b)
            if different is not None:
                problems.append(f"{name} differs from leg {reference['index']} at {kind} {different[0]}")
                break
    by_label = {}
    for leg in legs:
        own = [[r["n"], r["tour"]] for r in leg["saved"] if upto is not None and r["week"] <= upto]
        if by_label.setdefault(leg["label"], own) != own:
            problems.append(f"version {leg['label']} is not deterministic between its own legs")
    return problems


def leg_metrics(leg, upto) -> dict:
    ops = [r for r in leg["ops"] if r["week"] is not None and r["week"] <= upto]
    weeks = [w for w in leg["weeks"] if w["week"] <= upto]
    last = weeks[-1]
    by_op = {}
    for name in OPERATIONS:
        rows = [r for r in ops if r["op"] == name]
        by_op[name] = {"count": len(rows), "wall_s": sum(r["wall_s"] for r in rows),
                       "cpu_s": sum(r["cpu_s"] for r in rows),
                       "median_s": median(r["wall_s"] for r in rows), "max_s": max(r["wall_s"] for r in rows)}
    by_action = {}
    for r in ops:
        if r["op"] in CORE:
            by_action[r["action"]] = by_action.get(r["action"], 0.0) + r["wall_s"]
    core = sum(by_op[n]["wall_s"] for n in CORE)
    week_wall = sum(w["wall_s"] for w in weeks)
    operations = core + by_op["inspect"]["wall_s"]
    matches = sum(w["matches"] for w in weeks)
    opened = leg["open"]
    whole = leg["status"] == "complete" and weeks[-1]["week"] == leg["weeks"][-1]["week"]
    reopened = leg["verify"]["reopened"] if whole else None
    closed = leg["closed"] if whole else None
    io = [x["io"] for x in weeks if x.get("io")]
    return {
        "engine_s": core, "inspect_s": by_op["inspect"]["wall_s"], "operations_s": operations,
        "engine_cpu_s": sum(by_op[n]["cpu_s"] for n in CORE),
        "operations_cpu_s": sum(by_op[n]["cpu_s"] for n in OPERATIONS),
        "client_overhead_s": week_wall - operations, "by_operation": by_op, "engine_by_action": by_action,
        "weeks": len(weeks), "matches": matches, "rallies": sum(w["rallies"] for w in weeks),
        "saved_commands": last["saves"], "commands": last["commands"],
        "matches_per_min": matches * 60 / operations, "weeks_per_min": len(weeks) * 60 / operations,
        "saves_per_min": last["saves"] * 60 / operations,
        "week_engine_s": {w["week"]: sum(r["wall_s"] for r in ops if r["week"] == w["week"] and r["op"] in CORE)
                          for w in weeks},
        "peak_rss_mib": last["peak_rss_mib"], "open_rss_mib": opened["rss_mib"],
        "db_mib": last["db_bytes"] / MIB, "wal_mib": last["wal_bytes"] / MIB,
        # The write-ahead log is folded in when the leg closes, so only then is the size final.
        "db_growth_mib": (closed["db_bytes"] - opened["db_bytes"]) / MIB if closed else None,
        "written_mib": io[-1]["write_bytes"] / MIB if io else None,
        "first_open_s": opened["open_s"] + opened["first_inspect_s"],
        "cold_reopen_s": reopened["open_s"] + reopened["first_inspect_s"] if reopened else None,
    }


SAMPLED = ("engine_s", "inspect_s", "operations_s", "engine_cpu_s", "operations_cpu_s", "peak_rss_mib",
           "db_growth_mib", "written_mib", "first_open_s", "cold_reopen_s", "matches_per_min", "weeks_per_min", "saves_per_min")


def summarize(samples):
    values = [v for v in samples if v is not None]
    if len(values) != len(samples) or not values:
        return None
    return {"median": median(values), "min": min(values), "max": max(values), "samples": samples}


def spread(values):
    values = [v for v in values if v]
    return max(values) / min(values) - 1 if values else None


def host_drift(legs) -> dict:
    drift = {}
    for name in ("arithmetic", "encoding", "sqlite"):
        drift[name] = spread([leg["probes"].get(side, {}).get(name) for leg in legs for side in ("before", "after")])
    return drift


def compare_cost(base, other, *, cpu_drift):
    """How many times less ``other`` costs. Ranges use the least favourable legs."""
    if base is None or other is None or not other["median"] or not other["max"] or not other["min"]:
        return None
    ratio = base["median"] / other["median"]
    low, high = base["min"] / other["max"], base["max"] / other["min"]
    repeated = min(len(base["samples"]), len(other["samples"])) >= 2
    separated = low > 1 or high < 1
    # A drifting host must not be able to produce the whole effect on its own.
    beyond_drift = max(ratio, 1 / ratio) - 1 > max(SMALLEST_EFFECT, 2 * (cpu_drift or 0))
    return {"ratio": ratio, "range": [low, high],
            "evidence": "proven" if repeated and separated and beyond_drift else "indicative"}


def balanced(order: str) -> bool:
    centre = {label: sum(i for i, x in enumerate(order) if x == label) / order.count(label) for label in set(order)}
    return max(centre.values()) - min(centre.values()) < 1e-9


def assess(manifest, legs) -> dict:
    """The complete report for one suite."""
    problems, warnings = [], []
    order = "".join(leg["label"] for leg in legs)
    if not legs or set(order) != {arm["label"] for arm in manifest["arms"]}:
        problems.append("a requested version has no leg")
    upto = common_week(legs)
    if legs:
        problems += evidence(legs, upto)
    if upto is None:
        problems.append("the legs share no completed and saved week")
    hosts = [{k: leg["host"].get(k) for k in manifest["stable_host_fields"]} for leg in legs]
    if any(h != hosts[0] for h in hosts):
        problems.append("the legs ran on different hosts or runtimes")
    incomplete = [f"leg {leg['index']} ({leg['label']}): {leg['status']}" for leg in legs if leg["status"] != "complete"]
    if incomplete:
        warnings.append("incomplete legs, compared only up to the last common week: " + "; ".join(incomplete))
    if order != manifest["order"]:
        problems.append(f"legs ran as {order}, not {manifest['order']}")
    if order and not balanced(order):
        warnings.append("unbalanced order: linear host drift favours one version")
    if order and min(order.count(x) for x in set(order)) < 2:
        warnings.append("a version has a single leg, so its variance is unknown")
    drift = host_drift(legs)
    cpu_drift = max((drift[k] for k in ("arithmetic", "encoding") if drift[k] is not None), default=None)
    if cpu_drift is None:
        warnings.append("host drift was not measured")
    elif cpu_drift > CPU_DRIFT_WARNING:
        warnings.append(f"CPU probes drifted by {cpu_drift:.0%}")
    if drift["sqlite"] is not None and drift["sqlite"] > DISK_DRIFT_WARNING:
        warnings.append(f"SQLite probe drifted by {drift['sqlite']:.0%}; disk timings are noisy")
    noisy = [f"leg {leg['index']}: {leg['other_cores']:.1f}" for leg in legs if (leg.get("other_cores") or 0) > OTHER_CORES_WARNING]
    if noisy:
        warnings.append("other programs kept CPU cores busy during " + ", ".join(noisy))
    encoded = {leg["label"]: (leg["end"] or {}).get("encoded") or [] for leg in legs}
    if any(value != encoded[order[0]] for value in encoded.values()):
        warnings.append("only some versions encode their Inspect response in the handler; compare Inspect over HTTP")
    warnings += manifest.get("warnings", [])

    verdict = "not_comparable" if problems else "comparable_prefix" if incomplete else "comparable"
    arms, metrics = {}, []
    if upto is not None:
        metrics = [leg_metrics(leg, upto) for leg in legs]
    for arm in manifest["arms"]:
        own = [m for leg, m in zip(legs, metrics) if leg["label"] == arm["label"]]
        if own:
            arms[arm["label"]] = {
                **{name: summarize([m[name] for m in own]) for name in SAMPLED},
                "operations": {op: {"count": own[0]["by_operation"][op]["count"],
                                    "wall_s": summarize([m["by_operation"][op]["wall_s"] for m in own]),
                                    "median_s": summarize([m["by_operation"][op]["median_s"] for m in own])}
                               for op in OPERATIONS},
                "actions": {a: summarize([m["engine_by_action"][a] for m in own]) for a in own[0]["engine_by_action"]},
                "week_engine_s": {w: summarize([m["week_engine_s"][w] for m in own]) for w in own[0]["week_engine_s"]}}
    comparisons = []
    if verdict != "not_comparable":
        base = manifest["arms"][0]["label"]
        for arm in manifest["arms"][1:]:
            a, b = arms[base], arms[arm["label"]]
            costs = {name: compare_cost(a[name], b[name], cpu_drift=0 if name in SIZES else cpu_drift) for name in
                     ("engine_s", "inspect_s", "operations_s", "engine_cpu_s", "peak_rss_mib",
                      "db_growth_mib", "written_mib", "cold_reopen_s")}
            costs |= {op + "_s": compare_cost(a["operations"][op]["wall_s"], b["operations"][op]["wall_s"],
                                              cpu_drift=cpu_drift) for op in CORE}
            if encoded[base] != encoded[arm["label"]]:
                costs |= {"inspect_s": None, "operations_s": None}
            comparisons.append({"base": base, "other": arm["label"], "times_lower": costs})
    work = {k: metrics[0][k] for k in ("weeks", "matches", "rallies", "commands", "saved_commands")} if metrics else None
    return {"schema": SCHEMA, "verdict": verdict, "problems": problems, "warnings": warnings,
            "manifest": manifest, "last_common_week": upto, "work": work, "host_drift": drift,
            "arms": arms, "comparisons": comparisons,
            "legs": [{**{k: leg[k] for k in ("index", "label", "status", "probes", "other_cores")},
                      "available_memory_mib": leg["host"].get("available_memory_mib"),
                      "verify": leg["verify"], "writer": (leg["end"] or {}).get("writer"),
                      "metrics": metrics[i] if metrics else None} for i, leg in enumerate(legs)]}


def rounded(value, digits=4):
    if isinstance(value, float):
        return round(value, digits)
    if isinstance(value, dict):
        return {k: rounded(v, digits) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [rounded(v, digits) for v in value]
    return value


def _number(value, digits=1):
    return "–" if value is None else f"{value:,.{digits}f}".replace(",", " ")


def _sample(summary, digits=1):
    if summary is None:
        return "–"
    if summary["min"] == summary["max"]:
        return _number(summary["median"], digits)
    return f"{_number(summary['median'], digits)} ({_number(summary['min'], digits)}–{_number(summary['max'], digits)})"


def _times(cost):
    if cost is None:
        return "–"
    low, high = cost["range"]
    return f"{cost['ratio']:.2f}× ({low:.2f}–{high:.2f}), {cost['evidence']}"


def _table(header, rows):
    line = lambda cells: "| " + " | ".join(str(c) for c in cells) + " |"  # noqa: E731
    return [line(header), line(["---"] + ["---:"] * (len(header) - 1)), *map(line, rows), ""]


def markdown(report) -> str:
    manifest, arms = report["manifest"], report["arms"]
    labels = [a["label"] for a in manifest["arms"] if a["label"] in arms]
    load, host = manifest["workload"], manifest["host"]
    out = [f"# Paired engine benchmark: {report['verdict']}", ""]
    out += [f"{load['players']} players, {load['born']} signed births, season 0 weeks "
            f"{load['first_week']}–{report['last_common_week']}, order {manifest['order']}.", ""]
    if report["work"]:
        w = report["work"]
        out += [f"Common work per leg: {w['weeks']} weeks, {w['matches']} matches, {w['rallies']} rallies, "
                f"{w['commands']} commands, {w['saved_commands']} Saves.", ""]
    out += [f"Host: {host['cpu_model']}, {host['logical_cpus']} logical CPUs, "
            f"{host['total_memory_mib']} MiB RAM, {host['os']}, Python {host['python']}, SQLite {host['sqlite']}.", ""]
    for title, rows in (("Not comparable because", report["problems"]), ("Warnings", report["warnings"])):
        if rows:
            out += [f"**{title}:**", "", *(f"- {row}" for row in rows), ""]
    out += _table(["Version", "Engine", "Transport", "Commit", "Settings"],
                  [[a["label"], a["generation"], a["transport"], f"`{a['commit'][:12]}`",
                    ", ".join(f"{k}={v}" for k, v in a["env"].items()) or "defaults"] for a in manifest["arms"]])
    if not labels:
        return "\n".join(out)
    out += ["Median of the legs, with their range in brackets.", ""]
    rows = [(title, name, digits) for title, name, digits in (
        ("Preview + Execute + Save (s)", "engine_s", 2), ("Inspect (s)", "inspect_s", 2),
        ("All operations (s)", "operations_s", 2), ("Engine CPU (s)", "engine_cpu_s", 2),
        ("Matches per minute", "matches_per_min", 1), ("Weeks per minute", "weeks_per_min", 2),
        ("Saves per minute", "saves_per_min", 1), ("Peak RSS (MiB)", "peak_rss_mib", 0),
        ("Database growth (MiB)", "db_growth_mib", 1), ("Bytes written (MiB)", "written_mib", 0),
        ("First open + Inspect, not counted (s)", "first_open_s", 2),
        ("Cold reopen + Inspect, not counted (s)", "cold_reopen_s", 2))]
    out += _table(["Metric", *labels], [[t, *(_sample(arms[x][n], d) for x in labels)] for t, n, d in rows])
    out += _table(["Operation total (s)", "Count", *labels],
                  [[op.capitalize(), arms[labels[0]]["operations"][op]["count"],
                    *(_sample(arms[x]["operations"][op]["wall_s"], 2) for x in labels)] for op in OPERATIONS])
    out += _table(["Engine time by command (s)", *labels],
                  [[a, *(_sample(arms[x]["actions"].get(a), 2) for x in labels)] for a in arms[labels[0]]["actions"]])
    out += _table(["Engine time by week (s)", *labels],
                  [[f"W{w}", *(_sample(arms[x]["week_engine_s"].get(w), 2) for x in labels)]
                   for w in arms[labels[0]]["week_engine_s"]])
    if report["comparisons"]:
        out += ["How many times lower the cost is than in the first version. The range pairs the least",
                "and the most favourable legs. *Proven* needs repeated, non-overlapping legs and, for times,",
                "an effect beyond host drift.", ""]
        names = (("Preview + Execute + Save", "engine_s"), ("Preview", "preview_s"), ("Execute", "execute_s"),
                 ("Save", "save_s"), ("Inspect", "inspect_s"), ("All operations", "operations_s"),
                 ("Engine CPU", "engine_cpu_s"), ("Peak RSS", "peak_rss_mib"), ("Database growth", "db_growth_mib"),
                 ("Bytes written", "written_mib"), ("Cold reopen", "cold_reopen_s"))
        out += _table(["Cost", *(f"{c['base']} / {c['other']}" for c in report["comparisons"])],
                      [[t, *(_times(c["times_lower"][n]) for c in report["comparisons"])] for t, n in names])
    out += _table(["Leg", "Status", "Engine (s)", "Peak RSS (MiB)", "CPU probe before / after (ms)", "Other programs (cores)",
                   "Cold reopen", "History check"],
                  [[f"{leg['index']} {leg['label']}", leg["status"],
                    _number(leg["metrics"]["engine_s"], 2) if leg["metrics"] else "–",
                    _number(leg["metrics"]["peak_rss_mib"], 0) if leg["metrics"] else "–",
                    " / ".join(_number(1000 * leg["probes"].get(s, {}).get("arithmetic", 0), 0) for s in ("before", "after")),
                    _number(leg["other_cores"], 1),
                    "exact" if leg["verify"]["reopened"] else "–",
                    (leg["verify"]["history"] or {}).get("method", "–")] for leg in report["legs"]])
    return "\n".join(out)
