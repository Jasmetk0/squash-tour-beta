"""Trace one fixed synthetic native L5 prefix. No external career inputs."""

import argparse
import hashlib
import json
import os
import platform
import re
import sqlite3
import subprocess
import sys
import sysconfig
import zlib
from contextlib import closing
from importlib.util import find_spec
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SCHEMA = "gen2.synthetic_l5_trace.v2"
PARTIAL = "gen2.synthetic_l5_failure.v2"
FLAGS = {
    "PYTHONHASHSEED": "0",
    "PYTHONUTF8": "1",
    "BETA_ENGINE_MATCH_WORKERS": "0",
    "SQUASH_GEN2_MAX_READERS": "1",
    "SQUASH_GEN2_SLOT_WORKERS": "1",
    "SQUASH_GEN2_CPP_CANONICAL": "on",
    "SQUASH_GEN2_SERIAL_RESULT_BYTES": "1",
}
PROFILE = {
    "G2_L5": "1",
    "G2_INCR": "1",
    "G2_SHARE": "1",
    "G2_K27": "1",
    "G2_CPP_CANONICAL": "on",
    "G2_SERIAL_RESULT_BYTES": "1",
}
CASE = {
    "name": "Synthetic L5 trace",
    "optimize": 0,
    "world": "official_fax_world",
    "players": 48,
    "seed": 2030001,
    "command_seed": 231,
    "weekly_rng": "logical-week.v2",
    "observer_contract": "legacy slot or authenticated direct model",
    "start_year": 2030,
    "weeks": 61,
    "offset": 37,
    "seasons": 2,
    "last_ordinal": 8,
    "slots": 1,
    "matches": 2,
    "environment": FLAGS,
    "internal": PROFILE,
}
FACTORS = {
    "os": {"os", "release", "python_build", "python_compiler"},
    "pydantic": {"pydantic", "pydantic_core"},
    "writer": {"writer_build", "writer_sha256"},
    "sqlite": {"sqlite"},
    "zlib": {"zlib"},
}
FIXED = {"machine", "python", "implementation", "sqlalchemy", "fastapi"}
SOURCE = {"memory_blob", "probe_blob", "head", "src_tree", "config_tree", "benchmark_blob"}
INPUTS = {"world_sha256", "probe_sha256", "fixture_sha256", "plan_sha256"}
COMMON = {
    "run",
    "branch",
    "head",
    "preview_payload",
    "identity",
    "root",
    "rng",
    "preview",
    "checkpoint",
    "tour",
    "components",
}
ORIGIN = {
    "pool_before",
    "world_after",
    "world_raw",
    "world_canonical",
    "population",
    "lifecycle",
    "health",
    "packages",
}
COMMAND = {
    "receipt_link",
    "command",
    "receipt_raw",
    "receipt_canonical",
    "result",
    "step_raw",
    "step_canonical",
}
SLOT = {
    "logs",
    "observer_raw",
    "anchor",
    "snapshot",
    "match_identity",
    "match_inputs",
    "match_raw",
    "match_canonical",
    "sport",
}
LIMIT = 128 * 1024


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def encode(value):
    return json.dumps(
        value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False
    ).encode()


def fingerprint(value):
    return digest(encode(value))


def plan():
    """Intent only. Generated guards, player IDs and roots are observed outputs."""
    commands = []
    for week in range(8):
        if week == 0:
            stages = [("schedule", 1, None)]
        elif week == 1:
            stages = []
        elif week < 6:
            stages = [("decide", i, None) for i in (1, 2)]
        else:
            stages = [("draw", 1, "synthetic-portfolio-" + ("a" if week == 6 else "b"))]
        for stage, index, edition in stages:
            suffix = edition or f"{week}:{index}"
            data = {
                "schema_version": "native_entry_portfolio_slot.v1",
                "stage": stage,
                "ordinal": index,
                "edition_id": edition,
            }
            commands.append((week, "resolve-live-entry", f"native-portfolio:{stage}:{suffix}", data))
        commands.append((week, "transition", f"transition-o{week}", {}))
    commands.append((8, "next-slot", "slot-o8-s1-20", {}))
    return [
        {
            "week": week,
            "action": action,
            "command_id": key,
            "data": data,
            "save_id": f"rev-{i:06d}",
            "seed": CASE["command_seed"],
            "operator_label": "FAX v0.3 Benchmark",
            "audit_reason": f"FAX v0.3 native benchmark: {action}",
            "edition_id": None,
        }
        for i, (week, action, key, data) in enumerate(commands, 1)
    ]


PLAN = plan()
BOUNDARIES = ["create", *(step["command_id"] for step in PLAN)]


def position(index):
    if not index:
        return {"index": 0, "ordinal": 0, "action": "create"}
    step = PLAN[index - 1]
    return {
        "index": index,
        "pre_index": index - 1,
        "ordinal": step["week"],
        "action": step["action"],
        "save_id": step["save_id"],
    }


def require(condition, message):
    if not condition:
        raise ValueError(message)


def fields(value, expected, label):
    require(type(value) is dict, f"{label}: expected object")
    require(value.keys() == expected, f"{label}: missing or foreign fields {sorted(expected ^ value.keys())}")


def check_hash(value, name, size=64):
    require(
        type(value) is str and value != "0" * size and re.fullmatch(f"[0-9a-f]{{{size}}}", value),
        f"invalid {name} digest",
    )


def saved_id(origin, index):
    return PLAN[index - 1]["save_id"] if index else "saved-revision-" + origin


def expected_request(step, head, pre, preview):
    command = {k: v for k, v in step.items() if k not in {"week", "save_id"}}
    command.update(
        expected_saved_head=head,
        expected_checkpoint_fingerprint=pre["checkpoint"],
        expected_tour_fingerprint=pre["tour"],
    )
    return {"command": command, "expected_preview_fingerprint": preview, "explicit_confirmation": True}


def receipt_link(command_id, request_hash, result_hash, hashes):
    return fingerprint(
        [command_id, request_hash, result_hash, hashes["receipt_raw"], hashes["receipt_canonical"]]
    )


def verify_boundary(row, previous, origin, index):
    fields(row, {"id", "position", "hashes", "pre" if index else "origin"}, f"row {index}")
    require(encode(row["position"]) == encode(position(index)), f"misaligned position at {index}")
    hashes = row["hashes"]
    keys = COMMON | (COMMAND if index else ORIGIN) | (SLOT if index == len(PLAN) else set())
    fields(hashes, keys, row["id"])
    for key, value in hashes.items():
        check_hash(value, f"{row['id']}.{key}")
    check_hash(origin, "synthetic identity", 32)
    run, branch, head = "run-" + origin, "branch-" + origin, saved_id(origin, index)
    for key, value in (("run", run), ("branch", branch), ("head", head), ("identity", [run, branch, head])):
        require(hashes[key] == fingerprint(value), f"wrong {key} at {index}")
    if index != len(PLAN):
        require(
            hashes["rng"] == fingerprint(CASE["command_seed" if index else "seed"]), f"wrong seed at {index}"
        )
    if not index:
        return
    pre = row["pre"]
    expected = {k: previous[k] for k in ("head", "root", "checkpoint", "tour")}
    require(pre == expected, f"broken parent or guard at {index}")
    request = expected_request(PLAN[index - 1], saved_id(origin, index - 1), pre, hashes["preview"])
    require(
        hashes["command"] == fingerprint(request["command"])
        and hashes["step_canonical"] == fingerprint(request),
        f"wrong command or request at {index}",
    )
    require(
        hashes["receipt_link"] == receipt_link(row["id"], hashes["step_canonical"], hashes["result"], hashes),
        f"wrong receipt binding at {index}",
    )


def validate(report, *, partial=False):
    schema = PARTIAL if partial else SCHEMA
    require(
        isinstance(report, dict) and report.get("schema") == schema,
        "unsupported schema, partial or aggregate-only evidence; complete v2 traces required",
    )
    fields(
        report,
        {"schema", "manifest", "rows", "sha256"} | ({"failure", "complete"} if partial else set()),
        "trace",
    )
    manifest = report["manifest"]
    fields(manifest, {"case", "build"} | SOURCE | INPUTS, "manifest")
    require(encode(manifest["case"]) == encode(CASE), "different workload or runtime profile")
    for key in SOURCE | INPUTS:
        check_hash(manifest[key], key, 40 if key in SOURCE else 64)
    require(manifest["plan_sha256"] == fingerprint(PLAN), "different command plan")
    build = manifest["build"]
    fields(build, FIXED.union(*FACTORS.values()), "build")
    for key, value in build.items():
        require(
            type(value) is str
            and 0 < len(value) <= 256
            and value == value.strip()
            and value.isprintable()
            and value.lower() not in {"unknown", "null", "none", "n/a", "-"},
            f"missing or invalid {key}",
        )
    check_hash(build["writer_sha256"], "writer")
    require(
        re.fullmatch(r"(GCC|Clang|MSVC|Zig) [0-9]+(?:\.[0-9]+)+ [-/]O[0-3] C\+\+17", build["writer_build"]),
        "expected writer build such as GCC 14.2.0 -O3 C++17",
    )
    for name in ("python", "pydantic", "pydantic_core", "sqlite", "zlib", "sqlalchemy", "fastapi"):
        require(re.fullmatch(r"\d+\.\d+(?:\.\d+)*", build[name]), f"invalid {name} version")
    require(
        build["implementation"] == "CPython"
        and build["os"] in {"Linux", "Windows"}
        and re.fullmatch(r"3\.(11|12)\.\d+", build["python"])
        and (build["machine"] == "x86_64" or (build["os"], build["machine"]) == ("Linux", "aarch64")),
        "unsupported platform",
    )
    rows = report["rows"]
    require(type(rows) is list, "expected rows")
    if partial:
        require(report["complete"] is False and len(rows) <= len(BOUNDARIES), "invalid partial length")
        failure = report["failure"]
        fields(failure, {"index", "expected", "reason"}, "failure")
        require(
            failure["reason"] in {"contract", "runtime", "storage"}
            and encode(failure) == encode(failure_at(len(rows), failure["reason"])),
            "wrong failure boundary",
        )
    seen = set()
    for i, row in enumerate(rows):
        require(type(row) is dict, f"invalid row {i}")
        key = row.get("id")
        require(key in BOUNDARIES, f"foreign command at {i}")
        require(key not in seen, f"duplicate command at {i}")
        seen.add(key)
    for i, expected in enumerate(BOUNDARIES[: len(rows)] if partial else BOUNDARIES):
        require(expected in seen, f"missing command at {i}: {expected}")
        require(rows[i]["id"] == expected, f"reordered command at {i}: expected {expected}")
    content = [schema, manifest, rows] + ([False, report["failure"]] if partial else [])
    require(report["sha256"] == fingerprint(content), "trace checksum mismatch")
    for i, row in enumerate(rows):
        verify_boundary(row, rows[i - 1]["hashes"] if i else None, rows[0].get("origin"), i)


def compare(left, right, vary=()):
    validate(left)
    validate(right)
    require(set(vary) <= FACTORS.keys(), "unknown experimental factor")
    a, b = left["manifest"], right["manifest"]
    changed = sorted(k for k in SOURCE | INPUTS if a[k] != b[k])
    require(not changed, f"incomparable inputs: {changed}")
    delta = {k: [v, b["build"][k]] for k, v in a["build"].items() if v != b["build"][k]}
    blocked = delta.keys() - set().union(*(FACTORS[k] for k in vary))
    require(not blocked, f"uncontrolled build differences: {sorted(blocked)}")
    differences = []
    first_by_layer = {}
    for i, (x, y) in enumerate(zip(left["rows"], right["rows"], strict=True)):
        changed = {k: [v, y["hashes"][k]] for k, v in x["hashes"].items() if v != y["hashes"][k]}
        if changed:
            for layer in changed:
                first_by_layer.setdefault(layer, i)
            differences.append({**position(i), "id": x["id"], "hashes": changed})
    return {
        "status": "different" if differences else "equal",
        "sport_comparable": "match_identity" not in first_by_layer,
        "traces": [left["sha256"], right["sha256"]],
        "allowed_factors": sorted(set(vary)),
        "build_differences": delta,
        "first_by_layer": first_by_layer,
        "boundaries": len(BOUNDARIES),
        "first": differences[0] if differences else None,
        "differences": differences,
        "scope": "Observed layers only. Root changes alone establish neither cause nor score changes.",
    }


def unique(pairs):
    result = dict(pairs)
    require(len(pairs) == len(result), "duplicate JSON key")
    return result


def read_trace(path):
    require(path.is_file(), "expected a regular trace file")
    with path.open("rb") as stream:
        raw = stream.read(LIMIT + 1)
    require(len(raw) <= LIMIT, "oversize trace")
    return json.loads(raw.decode("utf-8"), object_pairs_hook=unique)


PROBE = "tools/gen2_determinism_trace.py"
BENCH = "tools/bench_fax_v03_full_season.py"
MEMORY = "tools/gen2_benchmark_memory.py"
WRITER = "beta_engine.experiment_gen2._g2_canonical"


def verify_module(name, origin, tracked):
    if name == WRITER:
        expected = ROOT / ("src/" + name.replace(".", "/") + sysconfig.get_config_var("EXT_SUFFIX"))
        require(origin and Path(origin).resolve() == expected, "foreign writer")
        return
    base = ("src/" if name.startswith("beta_engine") else "") + name.replace(".", "/")
    path = Path(origin).resolve() if origin else None
    require(path in (ROOT / (base + ".py"), ROOT / base / "__init__.py"), f"foreign module {name}")
    relative = path.relative_to(ROOT).as_posix()
    require(relative in tracked, f"untracked module {name}")
    raw = path.read_bytes()
    blob = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw, usedforsecurity=False)
    require(blob.hexdigest() == tracked[relative], f"uncommitted module {name}")


def verify_tools_path():
    import tools

    require(
        not getattr(tools, "__file__", None)
        and {Path(p).resolve() for p in tools.__path__} == {ROOT / "tools"},
        "foreign tools namespace",
    )


def verify_imports(tracked, *, loaded):
    verify_tools_path()
    for name in ("tools.gen2_benchmark_memory", "tools.bench_fax_v03_full_season", "beta_engine"):
        spec = find_spec(name)
        require(spec is not None, f"missing local module {name}")
        verify_module(name, spec.origin, tracked)
    verify_module("tools.gen2_determinism_trace", __file__, tracked)
    if loaded:
        require(
            {
                WRITER,
                "tools.gen2_benchmark_memory",
                "tools.bench_fax_v03_full_season",
                "beta_engine.experiment_gen2.native_creation",
            }
            <= sys.modules.keys(),
            "missing runtime module",
        )
    for name, module in tuple(sys.modules.items()):
        if name == "beta_engine" or name.startswith(("beta_engine.", "tools.", "tests.")):
            verify_module(name, getattr(module, "__file__", None), tracked)
            require(
                module.__spec__
                and module.__spec__.origin
                and Path(module.__spec__.origin).resolve() == Path(module.__file__).resolve(),
                "foreign module spec",
            )


def provenance():
    def git(*args):
        return subprocess.check_output(["git", *args], cwd=ROOT, text=True).strip()

    require(Path.cwd().resolve() == ROOT, "run capture from the repository root")
    verify_tools_path()
    require(Path(git("rev-parse", "--show-toplevel")).resolve() == ROOT, "unexpected Git root")
    require(
        not git(
            "status", "--porcelain", "--untracked-files=all", "--", "src", "config", PROBE, BENCH, MEMORY
        ),
        "dirty engine, config, probe or benchmark",
    )
    tracked = {}
    for line in git("ls-tree", "-r", "HEAD", "--", "src/beta_engine", PROBE, BENCH, MEMORY).splitlines():
        meta, path = line.split("\t")
        tracked[path] = meta.split()[-1]
    verify_imports(tracked, loaded=False)
    return {
        "head": git("rev-parse", "HEAD"),
        "src_tree": git("rev-parse", "HEAD:src"),
        "config_tree": git("rev-parse", "HEAD:config"),
        "benchmark_blob": tracked[BENCH],
        "memory_blob": tracked[MEMORY],
        "probe_blob": tracked[PROBE],
        "probe_sha256": digest(Path(__file__).read_bytes()),
        "plan_sha256": fingerprint(PLAN),
    }, tracked


def build_info(writer_build):
    import fastapi
    import pydantic
    import pydantic_core
    import sqlalchemy

    from beta_engine.experiment_gen2 import _g2_canonical as writer

    machine = platform.machine().lower()
    return {
        "os": platform.system(),
        "release": platform.release(),
        "machine": "x86_64" if machine == "amd64" else machine,
        "python": platform.python_version(),
        "implementation": platform.python_implementation(),
        "python_build": " ".join(platform.python_build()),
        "python_compiler": platform.python_compiler().strip(),
        "pydantic": pydantic.__version__,
        "pydantic_core": pydantic_core.__version__,
        "sqlalchemy": sqlalchemy.__version__,
        "fastapi": fastapi.__version__,
        "sqlite": sqlite3.sqlite_version,
        "zlib": zlib.ZLIB_RUNTIME_VERSION,
        "writer_build": writer_build,
        "writer_sha256": digest(Path(writer.__file__).read_bytes()),
    }


def observed(rt, header, preview, rng):
    require(
        rt.store.branch_head(rt.run_id, rt.branch_id) == (rt.head_id, rt.head_root), "unconfirmed Saved head"
    )
    return {
        "run": fingerprint(rt.run_id),
        "branch": fingerprint(rt.branch_id),
        "head": fingerprint(rt.head_id),
        "identity": fingerprint([rt.run_id, rt.branch_id, rt.head_id]),
        "root": rt.head_root,
        "checkpoint": header["checkpoint_fingerprint"],
        "tour": header["tour_fingerprint"],
        "components": fingerprint(header["components"]),
        "preview": preview,
        "rng": fingerprint(rng),
    }


def match_hashes(matches):
    require(len(matches) == CASE["matches"], "unexpected accepted match count")
    require(len({m.match_id for m in matches}) == len(matches), "duplicate match")
    ids, inputs, seeds, sport = [], [], [], []
    for match in matches:
        result = match.result
        a, b = result.player_a_id, result.player_b_id
        require(a != b and result.rally_log and result.rally_log.events, "missing rally evidence")
        context = match.input_context
        require(
            match.match_id == context.match_id == result.match_id
            and (a, b) == (context.player_a.player.player_id, context.player_b.player.player_id)
            and match.log_anchor_hash == result.rally_log.input_snapshot_hash,
            "inconsistent match",
        )
        ids.append([result.match_id, a, b])
        inputs.append(
            [
                match.input_context.model_dump(mode="json"),
                match.effective_health.model_dump(mode="json"),
                match.log_anchor_hash,
            ]
        )
        seeds.append([match.seed, [event.rally_seed for event in result.rally_log.events]])
        # Side-relative outcomes keep an ID relabel separate from a score change.
        sides = {a: "A", b: "B", None: None}
        sport.append(
            [
                sides[result.winner_player_id],
                result.termination_reason.value,
                sides[result.retired_player_id],
                [[sides[s.winner_player_id], s.winner_games, s.loser_games] for s in result.sets],
            ]
        )
    return {
        "logs": fingerprint(
            [
                [
                    log.model_dump(mode="json")
                    for log in (m.result.rally_log, m.result.timeline_log, m.result.stamina_log)
                ]
                for m in matches
            ]
        ),
        "anchor": fingerprint([m.log_anchor_hash for m in matches]),
        "snapshot": fingerprint([m.result.rally_log.input_snapshot_hash for m in matches]),
        "match_identity": fingerprint(ids),
        "match_inputs": fingerprint(inputs),
        "match_raw": fingerprint([digest(m.result.model_dump_json().encode()) for m in matches]),
        "match_canonical": fingerprint([m.result.model_dump(mode="json") for m in matches]),
        "rng": fingerprint([CASE["command_seed"], seeds]),
        "sport": fingerprint(sport),
    }


def execute(bench, rt, step, previous):
    from beta_engine.application.calendar_global_slot_service import slot_inspection
    from beta_engine.experiment_gen2.slot_encoding import SlotEncoding

    key, action = step["command_id"], step["action"]
    require(rt.state.week.ordinal == step["week"], f"unexpected week at {key}")
    due = bench.native_entry_portfolio.pending(rt)
    if action == "resolve-live-entry":
        require(
            due and due["command_id"] == key and encode(due["data"]) == encode(step["data"]),
            f"unexpected entry at {key}",
        )
    else:
        slot = slot_inspection(rt.state, rt.cp)
        require(
            not due and bool(slot and slot.get("remaining")) == (action == "next-slot"),
            f"unexpected pending work at {key}",
        )
        if action == "next-slot":
            require(slot["number"] == 1, "unexpected first slot")

    parent = rt.head_id, rt.head_root
    # The preceding Saved boundary is the pre-state. Check it before dispatch.
    require(
        (fingerprint(rt.head_id), rt.head_root, rt.cp_fp, rt.tour_fingerprint)
        == tuple(previous[k] for k in ("head", "root", "checkpoint", "tour")),
        f"pre-state at {key}",
    )
    previews, snapshots = [], []
    preview, capture_result = rt.preview_payload, SlotEncoding.capture
    writer = rt._native_writer
    model_before = rt.store.serial_encoding_stats.get("models", 0)

    def observe_preview(command):
        payload = preview(command)
        previews.append((payload["preview_fingerprint"], fingerprint(payload)))
        return payload

    def observe_result(owner, match, snapshot):
        snapshots.append((match.match_id, digest(snapshot[1])))
        return capture_result(owner, match, snapshot)

    with (
        patch.object(rt, "preview_payload", observe_preview),
        patch.object(SlotEncoding, "capture", observe_result),
    ):
        result = bench._exec_and_save(
            rt, action, key, data=step["data"].copy(), save_id=step["save_id"], timers={}
        )
    ((preview_id, preview_payload),) = previews
    receipt = rt.receipt_ids.get(key)
    require(
        rt.head_id == step["save_id"]
        and receipt
        and receipt.command_id == key
        and fingerprint(receipt.result) == fingerprint(result),
        f"missing or foreign receipt at {key}",
    )
    header = rt.store.read_header(rt.run_id, rt.head_id, rt.head_root)
    require((header["parent_revision_id"], header["parent_root"]) == parent, f"broken Saved chain at {key}")
    (step_hash,) = header["steps"]
    raw = rt.store.get_utf8_bytes(step_hash)
    request = json.loads(raw, object_pairs_hook=unique)
    command = request["command"].copy()
    require(
        command.pop("expected_saved_head") == parent[0] and request["explicit_confirmation"] is True,
        f"unexpected command guard at {key}",
    )
    require(
        command.pop("expected_checkpoint_fingerprint") == previous["checkpoint"]
        and command.pop("expected_tour_fingerprint") == previous["tour"]
        and request["expected_preview_fingerprint"] == preview_id,
        f"foreign guard at {key}",
    )
    intent = {k: v for k, v in step.items() if k not in {"week", "save_id"}}
    require(
        encode(request) == encode(receipt.model_dump(mode="json")["request"])
        and encode(command) == encode(intent),
        f"unexpected Saved request at {key}",
    )
    hashes = observed(rt, header, request["expected_preview_fingerprint"], command["seed"])
    hashes.update(
        command=fingerprint(request["command"]),
        preview_payload=preview_payload,
        receipt_raw=digest(receipt.model_dump_json().encode()),
        receipt_canonical=bench.canonical_hash(receipt.model_dump(mode="json")),
        result=bench.canonical_hash(result),
        step_raw=digest(raw),
        step_canonical=fingerprint(request),
    )
    received = receipt.model_dump(mode="json")
    hashes["receipt_link"] = receipt_link(
        receipt.command_id, fingerprint(received["request"]), fingerprint(received["result"]), hashes
    )
    pre = {
        "head": fingerprint(header["parent_revision_id"]),
        "root": header["parent_root"],
        "checkpoint": request["command"]["expected_checkpoint_fingerprint"],
        "tour": request["command"]["expected_tour_fingerprint"],
    }
    if action == "next-slot":
        matches = rt.cp.events[-1].accepted
        if getattr(writer, "model", None) is not None:
            # The direct model writer deliberately disables the legacy
            # SlotEncoding observer. Validate the real Save's model use before
            # performing any extra diagnostic encoding.
            require(not snapshots, "legacy observer unexpectedly called by direct writer")
            require(rt.store.serial_encoding_stats.get("models", 0) > model_before,
                    "no real direct model writer calls during slot")
            for match in matches:
                native = writer.model(match.result)
                require(native is not None and native == encode(match.result.model_dump(mode="json")),
                        "direct canonical MatchResult differs from Python")
                raw = digest(native)
                require(match.effects and all(effect.result_fingerprint == raw for effect in match.effects),
                        "direct result differs from saved authenticated sporting effects")
                snapshots.append((match.match_id, raw))
        require(
            [key for key, _ in snapshots] == [m.match_id for m in matches],
            f"unexpected observer order or count ({len(snapshots)})",
        )
        hashes.update(match_hashes(matches), observer_raw=fingerprint([raw for _, raw in snapshots]))
    else:
        require(not snapshots, "unexpected match observer")
    return {"id": key, "pre": pre, "hashes": hashes}


def failure_at(index, reason):
    expected = BOUNDARIES[index] if index < len(BOUNDARIES) else "finalize"
    return {"index": index, "expected": expected, "reason": reason}


def collect(manifest, observations):
    """Only validated, completed boundaries survive a failed capture. Never serialize exception text."""
    rows = []
    try:
        with closing(observations):
            for row in observations:
                i = len(rows)
                require(i < len(BOUNDARIES) and row["id"] == BOUNDARIES[i], "unexpected command")
                verify_boundary(
                    row, rows[-1]["hashes"] if rows else None, rows[0]["origin"] if rows else row["origin"], i
                )
                rows.append(row)
            require(len(rows) == len(BOUNDARIES), "unexpected end of trace")
    except (
        ValueError,
        KeyError,
        TypeError,
        OSError,
        sqlite3.Error,
        RuntimeError,
        AssertionError,
        AttributeError,
        ImportError,
        IndexError,
        ArithmeticError,
    ) as error:
        # Fixed scenario; locations only, no exception text or state.
        import traceback
        print(json.dumps({"failure_type":type(error).__name__,
                          "locations":[[Path(f.filename).name,f.name,f.lineno]
                                       for f in traceback.extract_tb(error.__traceback__)]}),file=sys.stderr)
        if isinstance(error, (OSError, sqlite3.Error)):
            reason = "storage"
        else:
            reason = "contract" if isinstance(error, (ValueError, KeyError, TypeError)) else "runtime"
        failure = failure_at(len(rows), reason)
        report = {
            "schema": PARTIAL,
            "complete": False,
            "manifest": manifest,
            "rows": rows,
            "failure": failure,
            "sha256": fingerprint([PARTIAL, manifest, rows, False, failure]),
        }
        validate(report, partial=True)
        return report
    report = {
        "schema": SCHEMA,
        "manifest": manifest,
        "rows": rows,
        "sha256": fingerprint([SCHEMA, manifest, rows]),
    }
    validate(report)
    return report


def capture(writer_build):
    require(
        all(os.getenv(k) == v for k, v in FLAGS.items())
        and sys.flags.utf8_mode
        and not sys.flags.ignore_environment
        and not sys.flags.hash_randomization,
        "launch a fresh process with the documented runtime flags",
    )
    require(
        not any(k.startswith(("G2_", "SQUASH_GEN2_", "BETA_ENGINE_")) and k not in FLAGS for k in os.environ),
        "unexpected engine override",
    )
    require(sys.flags.optimize == 0, "optimized Python is unsupported")
    manifest, tracked = provenance()
    from tools import bench_fax_v03_full_season as bench

    bench.configure_benchmark_runtime()
    from beta_engine.application.world_package_registry_service import (
        WorldPackageRegistryService,
    )
    from beta_engine.application.world_package_run_adapter import WorldPackageRunAdapter
    from beta_engine.experiment_gen2 import native_creation

    require(
        Path(native_creation.__file__).resolve().is_relative_to(ROOT / "src")
        and Path(bench.__file__).resolve().parent == ROOT / "tools",
        "foreign runtime",
    )
    require({k: v for k, v in os.environ.items() if k.startswith("G2_")} == PROFILE, "unexpected profile")
    clock = bench.RunCalendar.fax_default(start_year=CASE["start_year"], season_count=CASE["seasons"])
    require(
        (clock.weeks_per_year, clock.season_start_year_week) == (CASE["weeks"], CASE["offset"]),
        "unexpected FAX calendar",
    )
    generation = bench.RunCalendarInitialPoolPreviewRequest(
        world_package_id=CASE["world"], target_pool_size=CASE["players"], seed=CASE["seed"]
    )
    document = bench.native_entry_portfolio.reviewed_package(clock)
    inputs = {"name": CASE["name"], "clock": clock, "generation": generation, "edition_package": document}
    world = WorldPackageRunAdapter(WorldPackageRegistryService()).build_document(CASE["world"])
    manifest.update(
        case=CASE,
        world_sha256=fingerprint(world.model_dump(mode="json")),
        build=build_info(writer_build),
        fixture_sha256=fingerprint(
            [clock.to_metadata(), generation.model_dump(mode="json"), document.model_dump(mode="json")]
        ),
    )
    verify_imports(tracked, loaded=True)
    report = collect(manifest, runtime_rows(bench, native_creation, inputs))
    verify_imports(tracked, loaded=True)
    require(
        digest(Path(sys.modules[WRITER].__file__).read_bytes()) == manifest["build"]["writer_sha256"],
        "writer changed during capture",
    )
    return report


def runtime_rows(bench, native_creation, inputs):
    with TemporaryDirectory() as directory:
        db = Path(directory) / "trace.sqlite"
        populations = []
        generate = native_creation.build_calendar_initial_population

        def observe_population(run, branch, setup, pool):
            before = fingerprint(pool.model_dump(mode="json"))
            result = generate(run, branch, setup, pool)
            populations.append((before, fingerprint(result.model_dump(mode="json"))))
            return result

        with patch.object(native_creation, "build_calendar_initial_population", observe_population):
            preview = native_creation.create(db, **inputs)
            created = native_creation.create(db, **inputs, confirmation=preview["preview_fingerprint"])
        require(
            len(populations) == 2 and populations[0] == populations[1], "population changed at confirmation"
        )
        run, branch = created["run_id"], created["branch_id"]
        with (
            closing(bench.L5Store(db, run_id=run)) as store,
            closing(bench.L5Runtime.open(store, run, branch)) as rt,
        ):
            require(
                rt._native_writer is not None
                and rt.world.bootstrap_seed == CASE["seed"]
                and rt.world.weekly_rng == "logical-week.v2"
                and len(rt.cp.players) == CASE["players"],
                "unexpected writer or population",
            )
            header = store.read_header(run, rt.head_id, rt.head_root)
            origin = observed(rt, header, preview["preview_fingerprint"], rt.world.bootstrap_seed)
            origin.update(
                pool_before=populations[0][0],
                world_after=populations[0][1],
                preview_payload=fingerprint(preview),
                world_raw=digest(rt.world.model_dump_json().encode()),
                world_canonical=fingerprint(rt.world.model_dump(mode="json")),
                population=preview["population_fingerprint"],
                lifecycle=preview["lifecycle_fingerprint"],
                health=preview["health_fingerprint"],
                packages=preview["package_fingerprint"],
            )
            yield {
                "id": "create",
                "position": position(0),
                "hashes": origin,
                "origin": run.removeprefix("run-"),
            }
            previous = origin
            for index, step in enumerate(PLAN, 1):
                row = execute(bench, rt, step, previous)
                yield {**row, "position": position(index)}
                previous = row["hashes"]
            stats = store.serial_encoding_stats
            require(
                stats.get("calls")
                and not stats.get("fallback")
                and (stats.get("models", 0) > 0 if getattr(rt._native_writer, "model", None) is not None
                     else stats.get("reused_results") == 2 * CASE["matches"]),
                "expected active native model writer or legacy serial result reuse",
            )


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    record = sub.add_parser("capture")
    record.add_argument("output", type=Path)
    record.add_argument("--writer-build", required=True, help="compiler version and flags, operator supplied")
    diff = sub.add_parser("compare")
    diff.add_argument("left", type=Path)
    diff.add_argument("right", type=Path)
    diff.add_argument("--vary", choices=sorted(FACTORS), action="append", default=[])
    args = parser.parse_args(argv)
    try:
        if args.action == "capture":
            require(not args.output.exists() and not args.output.is_symlink(), "output already exists")
            report = capture(args.writer_build)
            with args.output.open("xb") as stream:
                stream.write(encode(report) + b"\n")
            if report["schema"] == PARTIAL:
                print(
                    json.dumps(
                        {
                            "schema": PARTIAL,
                            "complete": False,
                            "failure": report["failure"],
                            "boundaries": len(report["rows"]),
                            "sha256": report["sha256"],
                        }
                    ),
                    file=sys.stderr,
                )
                return 2
            print(json.dumps({"sha256": report["sha256"], "boundaries": len(report["rows"])}))
            return 0
        result = compare(read_trace(args.left), read_trace(args.right), args.vary)
        print(json.dumps(result, sort_keys=True))
        return int(result["status"] == "different")
    except (
        ValueError,
        KeyError,
        TypeError,
        RecursionError,
        RuntimeError,
        ImportError,
        OSError,
        subprocess.CalledProcessError,
        sqlite3.Error,
    ) as error:
        parser.error(str(error))


if __name__ == "__main__":
    sys.exit(main())
