"""Verify complete Y2 series offline and emit only compact, shareable measurements.

Usage: python -B -m experiments.phase2_y_differential.evidence <report.json> ...
Pair seals detect corruption, not deliberate rewriting. This reads the recorded
activation evidence and never loads a compiled module or a simulation database.
"""

import hashlib
import io
import json
import math
import re
import sys
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from .__main__ import parse
from .build import DISABLE, LAB, PROFILES
from .compare import digest, encode, unique
from .runner import MODULE, verify_telemetry
from .scenario import generate, valid

_FINAL = "experiments/phase2_y_differential/corpus/y2_final.json"
_DEPS = ("pydantic", "pydantic-core", "sqlalchemy", "fastapi", "pytest", "httpx")


def _require(ok, reason):
    if not ok:
        raise ValueError(reason)


def _sha(value, length=64):
    _require(re.fullmatch(r"[a-f0-9]{%d}" % length, value), "bad digest")
    return value


def _text(value):
    # CPython Windows release strings include a Git tag, e.g. (tags/v3.12.10:...).
    clean = value.replace("(tags/v", "(tags-v", 1)
    _require(re.fullmatch(r"[A-Za-z0-9 .,():+_\[\]-]{1,256}", clean), "unsafe metadata")
    return value


def _count(value):
    _require(type(value) is int and value >= 0, "bad counter")
    return value


def _ms(value):
    _require(
        type(value) in (float, int) and value >= 0 and math.isfinite(value * 1000),
        "bad timing",
    )
    return round(value * 1000, 6)


def _command(command, case):
    _require(
        isinstance(command, list) and command[:4] == ["python", "-B", "-m", MODULE],
        "bad command",
    )
    argv = command[4:]
    _require(
        all(s == _FINAL or re.fullmatch(r"[A-Za-z0-9_=-]+", s) for s in argv),
        "unsafe argument",
    )
    try:
        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            args = parse(argv)
    except SystemExit as exc:
        raise ValueError("unrecognized command") from exc
    _require(
        not (args.print_case or args.resume or args.shrink is not None)
        and args.fault == "none"
        and re.fullmatch(r"[a-zA-Z0-9_-]{1,48}", args.name)
        and 1 <= args.timeout <= 60
        and 1 <= args.disk_mib <= 1024,
        "controlled or resumed command",
    )
    _require(args.case in ("medium", "long", "replay", _FINAL), "unsupported case")
    if args.generate is None:
        filename = "y2_final.json" if args.case == _FINAL else args.case + ".json"
        expected = json.loads(
            (LAB / "corpus" / filename).read_bytes(), object_pairs_hook=unique
        )
    else:
        _require(args.case in ("medium", "replay"), "unsupported generator")
        expected = generate(args.generate, args.case)
    _require(
        valid(case)
        and "final" in case["operations"]
        and digest(expected) == digest(case),
        "case mismatch",
    )
    return args


def _environment(raw):
    return dict(
        lab_commit=_sha(raw["lab_commit"], 40),
        lab_code=_sha(raw["lab_code"]),
        dependencies={k: _text(raw["dependencies"][k]) for k in _DEPS},
        logical_cpus=_count(raw["logical_cpus"]),
        **{
            k: _text(raw[k])
            for k in ("python", "sqlite", "platform", "compiler", "abi")
        },
    )


def _artifact(build, abi):
    artifact = dict(build["artifact"])
    fingerprint = artifact.pop("fingerprint")
    _require(
        fingerprint == digest([build["sha"], build["tree"], artifact]),
        "artifact fingerprint",
    )
    engine = build["engine"]
    files = artifact["files"]
    binary, source = _sha(files["sha256"]), _sha(artifact["source_sha256"])
    phases = ["version"] if engine == "zig" else []
    checks = [
        dict(phase=p, reason="exit", exit_code=0) for p in [*phases, "build", "--check"]
    ]
    _require(
        artifact["compiler"] == engine
        and encode(artifact["checks"]) == encode(checks)
        and artifact["abi"] == files["abi"] == abi
        and files["record"]
        == dict(module="_g2_canonical" + abi, sources=source, sha256=binary),
        "native proof mismatch",
    )
    result = dict(
        fingerprint=fingerprint,
        binary_sha256=binary,
        compiler_sha256=_sha(artifact["compiler_sha256"]),
        source_sha256=source,
        builder_sha256=_sha(artifact["builder_sha256"]),
        target_sha256=_sha(files["target"]),
    )
    if engine == "zig":
        result.update(
            version=_text(artifact["version"]),
            adapter_sha256=_sha(artifact["adapter_sha256"]),
        )
    return result


def _build(build, args, side, abi):
    name = side.lower()
    engine = getattr(args, name + "_engine")
    disable, profile = getattr(args, name + "_disable"), getattr(args, name)
    native = engine != "python"
    _require(
        build["engine"] == engine
        and build["native"] is native
        and ("artifact" in build) == native
        and build["sha"] == getattr(args, name + "_ref")
        and build["profile"] == profile
        and profile in PROFILES
        and build["disable"] == disable
        and build.get("without_pool", False) is args.without_pool
        and (
            not args.without_pool or (profile == "fast" and disable != "MATCH_WORKERS")
        )
        and (native or disable not in ("CPP_CANONICAL", "NATIVE_MATCH_RNG"))
        and (disable is None or profile == "fast")
        and _count(build["slot_workers"]) == 1
        and _count(build["python_hash_seed"]) == 0,
        "build does not match command",
    )
    result = dict(
        sha=_sha(build["sha"], 40),
        tree=_sha(build["tree"], 40),
        engine=engine,
        profile=profile,
        disable=disable,
        without_pool=args.without_pool,
        selection=digest(build),
    )
    if native:
        result["artifact"] = _artifact(build, abi)
    return result


def _activation(raw, selection):
    expected = selection.get("artifact", {}).get("binary_sha256")
    _require(
        raw["selection"] == selection["selection"]
        and raw["imported_sha256"] == expected,
        "activation mismatch",
    )
    switches = raw["effective"]
    if selection["profile"] == "off":
        _require(switches == {}, "unexpected profile")
    else:
        _require(
            all(
                switches["SQUASH_GEN2_" + k]
                == (
                    "0"
                    if selection["disable"] == k
                    or (k == "MATCH_WORKERS" and selection["without_pool"])
                    else "on"
                    if k == "CPP_CANONICAL"
                    else "1"
                )
                for k in DISABLE
            ),
            "effective profile mismatch",
        )
    seen = digest(switches)
    _require(selection.setdefault("effective_sha256", seen) == seen, "profile drift")


def _clocks(row):
    return [_ms(row["wall_s"]), _ms(row["cpu_s"])]


def _sample(sample):
    phases = sample["phases"]
    for clocks in phases.values():
        _clocks(clocks)
    total = _clocks(sample)
    capture = [_ms(sample["capture_s"]), _ms(sample["capture_cpu_s"])]
    calls = _count(sample["writer_calls"])
    if sample["operation"] != "final":
        return None
    free = sample["free_before_mib"]
    children = _count(sample["worker_children"])
    ready = _count(sample["workers_ready"]) if "workers_ready" in sample else None
    _require(ready is None or ready <= children, "excess ready workers")
    return dict(
        index=sample["index"],
        writer_calls=calls,
        free_before_mib=None if free is None else _count(free),
        worker_matches=_count(sample["worker_matches"]),
        worker_children=children,
        workers_ready=ready,
        workers_cpu_ms=_ms(sample["workers_cpu_s"])
        if sample.get("workers_cpu_s") is not None
        else None,
        total_ms=total,
        capture_ms=capture,
        **{
            name + "_ms": _clocks(phases[name])
            for name in ("preview", "execute", "save")
        },
    )


def _leg(run, selection, common):
    _require(
        run["status"] == "PASS"
        and run["reason"] == "exit"
        and _count(run["exit_code"]) == 0,
        "incomplete leg",
    )
    _activation(run["activation"], selection)
    trace = _sha(run["trace_sha256"])
    size = _count(run["trace_bytes"])
    _require(
        size
        and common.setdefault("trace_sha256", trace) == trace
        and common.setdefault("trace_bytes", size) == size,
        "trace mismatch",
    )
    final = [detail for sample in run["samples"] if (detail := _sample(sample))]
    metrics = run["metrics"]
    counts = (
        "tree_peak_rss_bytes",
        "tree_peak_commit_bytes",
        "processes_total",
        "processes_peak",
    )
    return dict(
        wall_ms=_ms(metrics["wall_s"]),
        tree_cpu_ms=_ms(metrics["tree_cpu_s"]),
        host_busy_ms=_ms(run["host_busy_s"])
        if run.get("host_busy_s") is not None
        else None,
        final=final,
        **{k: None if metrics[k] is None else _count(metrics[k]) for k in counts},
    )


def _pair(path, key, pair, order, builds, common, ctx):
    record = json.loads(path.read_bytes(), object_pairs_hook=unique)
    seal = digest([key, pair])
    _require(
        record["seal"] == seal == digest([key, record["pair"]]), "invalid pair seal"
    )
    _require(
        pair["status"] == "PASS"
        and pair["first"] is None
        and pair["order"] == order
        and pair["case_sha256"] == common["case_sha256"]
        and _count(pair["differing_frames"]) == 0
        and _count(pair["compared"]) == len(common["case"]["operations"])
        and pair["runs"].keys() == {"A", "B"},
        "incomplete pair",
    )
    for side in order:
        verify_telemetry(ctx[side], pair["runs"][side], common["case"])
    return dict(
        order=order,
        seal=seal,
        **{k: _leg(pair["runs"][k], builds[k], common) for k in order},
    )


def _series(path, common):
    raw = path.read_bytes()
    report = json.loads(raw, object_pairs_hook=unique)
    _require(
        report["status"] == "PASS" and report["reused"] == [], "need fresh PASS series"
    )
    case, ctx = report["case"], report["context"]
    args = _command(report["command"], case)
    key = digest([ctx, case, args.diff_bench, False])
    count = _count(report["expected_pairs"])
    _require(
        ctx["schema"] == "Y.2"
        and ctx["fault"] == "none"
        and key == report["experiment"]
        and ctx["limits"] == dict(timeout=args.timeout, disk_limit=args.disk_mib << 20)
        and 2 <= count <= 10
        and count % 2 == 0
        and count == args.pairs == len(report["pairs"]),
        "experiment mismatch",
    )
    _require(
        common.setdefault("case_sha256", digest(case))
        == report["case_sha256"]
        == digest(case),
        "different cases",
    )
    common["case"] = case
    env = _environment(ctx["environment"])
    builds = {k: _build(ctx[k], args, k, env["abi"]) for k in "AB"}
    files = [path.with_name(f"pair-{i}.json") for i in range(count)]
    _require(
        set(files) == set(path.parent.glob("pair-*.json")),
        "missing or surplus sidecars",
    )
    pairs = [
        _pair(files[i], key, pair, "BA" if i % 2 else "AB", builds, common, ctx)
        for i, pair in enumerate(report["pairs"])
    ]
    return dict(
        command=report["command"],
        experiment=key,
        report_sha256=hashlib.sha256(raw).hexdigest(),
        report_bytes=len(raw),
        environment=env,
        builds=builds,
        pairs=pairs,
    )


def manifest(paths):
    """Report sealed measurements only. Ignore stored summaries, logs and paths."""
    common = {}
    series = [_series(Path(path), common) for path in paths]
    _require(
        series and len({s["report_sha256"] for s in series}) == len(series),
        "empty or duplicate series",
    )
    return dict(
        schema="Y.2.evidence.1",
        final_clocks=["wall_ms", "cpu_ms"],
        **common,
        series=series,
    )


def main(argv):
    try:
        result = encode(manifest(argv))
    except (
        OSError,
        KeyError,
        ValueError,
        TypeError,
        AttributeError,
        OverflowError,
        RecursionError,
    ):
        print(
            "Rejected missing, inconsistent or unsupported Y2 evidence.",
            file=sys.stderr,
        )
        return 2
    print(result.decode())
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
