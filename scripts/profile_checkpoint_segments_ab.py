"""A/A and A/B of the opt-in segmented live v13 checkpoint (#1951). Diagnostic only.

Never part of pytest or CI. It reuses the pinned production-HTTP W16 driver of
#1950 (``scripts/profile_w16_sqlite_wal.py`` and ``scripts/sqlite_wal_probe.py``
at commit 19cae982b5be9adb348814f02052979831813a45, passed with ``--driver``)
and adds, without changing it:

* a logical comparison: the reconstructed live checkpoint text (monolithic row
  or verified segments), its fingerprint, plus the physical layout separately;
* ``convert``: the explicit offline conversion of a verified copy;
* ``parts``: identical/appended/changed bytes per logical part between two
  checkpoints (root, every event);
* optional attribution (``PROBE_CHECKPOINT=1``, never in timing trials): wall
  time and calls of checkpoint decode, whole-checkpoint dump, composed text,
  canonical hashing and the storage read/write per HTTP request.

Run from the root of the engine tree under test with the same environment as
the #1950 driver; arm B additionally sets BETA_ENGINE_LIVE_CHECKPOINT_STORAGE=segmented.

  run      <#1950 driver run arguments>          (adds logical history)
  restart  <#1950 driver restart arguments>
  convert  --input <db> --sha <sha256> --output <new db> [--to segmented|monolithic]
  logical  <db>                                  logical/physical digests of one database
  parts    <db before> <db after>                per-part delta of the live checkpoint
  table    <dir with NN-A / NN-B trials> [...]   one row per measured request
"""
from __future__ import annotations

import argparse
import collections
import contextlib
import hashlib
import importlib.util
import json
import os
import shutil
import sqlite3
import sys
import threading
import time
from pathlib import Path

STORAGE_PREFIX = '{"storage_schema_version":"calendar_sporting_checkpoint_storage.v1"'
ATTRIBUTION: dict = collections.defaultdict(lambda: collections.defaultdict(lambda: [0, 0.0]))
_LABEL = threading.local()


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def logical_checkpoint(connection) -> dict:
    """Reconstruct with plain sqlite3 (independent of the code under test)."""
    rows = connection.execute(
        "SELECT run_id, branch_id, fingerprint, payload_json FROM calendar_player_sporting_checkpoints ORDER BY 1, 2"
    ).fetchall()
    tables = {r[0] for r in connection.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    out = {"rows": len(rows), "layouts": [], "logical": hashlib.sha256(), "physical": hashlib.sha256(),
           "segments": 0, "logical_chars": 0}
    for run_id, branch_id, fingerprint, payload in rows:
        out["physical"].update(repr((run_id, branch_id, fingerprint, payload)).encode())
        if payload.startswith(STORAGE_PREFIX):
            header = json.loads(payload)
            segments = connection.execute(
                "SELECT ordinal, kind, sha256, payload_json FROM calendar_player_sporting_checkpoint_segments"
                " WHERE run_id=? AND branch_id=? ORDER BY ordinal", (run_id, branch_id)).fetchall()
            texts = []
            for expected, (ordinal, kind, digest, text) in enumerate(segments):
                assert ordinal == expected and hashlib.sha256(text.encode()).hexdigest() == digest
                out["physical"].update(repr((ordinal, kind, digest)).encode())
                texts.append(text)
            assert len(texts) == header["segment_count"]
            text = header["head"] + texts[0] + ',"events":[' + ",".join(texts[1:]) + "]}"
            out["layouts"].append("segmented")
            out["segments"] += len(texts)
        else:
            text = payload
            out["layouts"].append("monolithic")
        out["logical"].update(repr((run_id, branch_id, fingerprint, hashlib.sha256(text.encode()).hexdigest())).encode())
        out["logical_chars"] += len(text)
    if "calendar_player_sporting_checkpoint_segments" in tables:
        out["segment_rows_total"] = connection.execute(
            "SELECT count(*) FROM calendar_player_sporting_checkpoint_segments").fetchone()[0]
    out["logical"], out["physical"] = out["logical"].hexdigest(), out["physical"].hexdigest()
    return out


def install_logical_history(driver):
    original = driver.history

    def history(database: Path) -> dict:
        out = original(database)
        with contextlib.closing(sqlite3.connect(database.resolve().as_uri() + "?mode=ro", uri=True)) as c:
            checkpoint = logical_checkpoint(c)
        # Physical row digests stay in the record; equality uses the logical value.
        out["checkpoint_physical"] = out.pop("checkpoint")
        out["checkpoint_logical"] = {"sha256": checkpoint["logical"], "chars": checkpoint["logical_chars"]}
        out["checkpoint_layout"] = {"layouts": checkpoint["layouts"], "segments": checkpoint["segments"]}
        return out

    driver.history = history


def install_attribution(driver):
    """Wrap checkpoint encode/decode/hash/storage calls (attribution runs only)."""
    from beta_engine.domain import run_packages
    from beta_engine.domain.tournaments import calendar_global_slots as slots
    from beta_engine.infrastructure.db import calendar_sporting_checkpoint as cp

    probe = driver.probe
    original_set_label = probe.set_label

    def set_label(label):
        _LABEL.value = label
        return original_set_label(label)

    probe.set_label = set_label

    def timed(name, fn):
        def wrapper(*args, **kwargs):
            t0 = time.perf_counter()
            try:
                return fn(*args, **kwargs)
            finally:
                cell = ATTRIBUTION[getattr(_LABEL, "value", "?")][name]
                cell[0] += 1
                cell[1] += time.perf_counter() - t0
        return wrapper

    cp.parse_checkpoint_json = timed("decode parse_checkpoint_json", cp.parse_checkpoint_json)
    original_dump = slots.GlobalCompetitionCheckpoint.model_dump_json
    slots.GlobalCompetitionCheckpoint.model_dump_json = timed("encode whole v13 model_dump_json", original_dump)
    run_packages.canonical_hash = timed("canonical_hash (all callers)", run_packages.canonical_hash)
    try:
        from beta_engine.infrastructure.db import calendar_sporting_checkpoint_storage as storage
    except ImportError:
        return
    storage.write_live_checkpoint = timed("storage write_live_checkpoint", storage.write_live_checkpoint)
    storage.reconstruct = timed("storage reconstruct+verify", storage.reconstruct)
    storage.compose_checkpoint_text = timed("encode composed text", storage.compose_checkpoint_text)


def load_driver(path: Path):
    sys.path.insert(0, str(path.parent))
    spec = importlib.util.spec_from_file_location("profile_w16_sqlite_wal", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def cmd_convert(args):
    from sqlalchemy.orm import sessionmaker
    from beta_engine.infrastructure.db.calendar_sporting_checkpoint_storage import convert_live_checkpoint
    from beta_engine.infrastructure.db.engine import DatabaseSettings, create_sqlite_engine
    from beta_engine.infrastructure.db.models import Base

    if sha256(args.input) != args.sha:
        raise SystemExit("input SHA mismatch")
    work = args.output.with_suffix(".tmp")
    shutil.copyfile(args.input, work)
    os.chmod(work, 0o644)
    engine = create_sqlite_engine(DatabaseSettings(url=f"sqlite:///{work}"))
    Base.metadata.create_all(engine)
    t0, c0 = time.perf_counter(), time.process_time()
    with sessionmaker(engine).begin() as session:
        stats = convert_live_checkpoint(session, run_id="run", branch_id="branch", to=args.to)
    elapsed, cpu = time.perf_counter() - t0, time.process_time() - c0
    engine.dispose()
    with contextlib.closing(sqlite3.connect(work)) as source, contextlib.closing(sqlite3.connect(args.output)) as target:
        source.backup(target)
        assert target.execute("PRAGMA quick_check").fetchall() == [("ok",)]
    for suffix in ("", "-wal", "-shm"):
        Path(str(work) + suffix).unlink(missing_ok=True)
    os.chmod(args.output, 0o444)
    with contextlib.closing(sqlite3.connect(args.input.resolve().as_uri() + "?mode=ro", uri=True)) as a, \
            contextlib.closing(sqlite3.connect(args.output.resolve().as_uri() + "?mode=ro", uri=True)) as b:
        before, after = logical_checkpoint(a), logical_checkpoint(b)
    record = {"input": str(args.input), "input_sha256": args.sha, "output": str(args.output),
              "output_sha256": sha256(args.output), "to": args.to, "wall_s": elapsed, "cpu_s": cpu,
              "stats": stats, "logical_equal": before["logical"] == after["logical"],
              "before": before, "after": after}
    print(json.dumps(record, indent=1, default=str))
    if not record["logical_equal"]:
        raise SystemExit("conversion changed the logical checkpoint")


def _parts(path: Path):
    with contextlib.closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)) as c:
        payload = c.execute("SELECT payload_json FROM calendar_player_sporting_checkpoints").fetchone()[0]
        if payload.startswith(STORAGE_PREFIX):
            texts = [r[0] for r in c.execute(
                "SELECT payload_json FROM calendar_player_sporting_checkpoint_segments ORDER BY ordinal")]
            return {"root": texts[0], "events": texts[1:]}
    # Monolithic: strict decode, then each part's own text. The composition is
    # checked to equal the actual stored text, so the parts are exact spans.
    from beta_engine.infrastructure.db.calendar_sporting_checkpoint import parse_checkpoint_json
    from beta_engine.infrastructure.db.calendar_sporting_checkpoint_storage import compose_checkpoint_text

    state = parse_checkpoint_json(payload)
    if compose_checkpoint_text(state) != payload:
        raise SystemExit(f"{path}: parts do not compose the stored text")
    return {"root": state.competition_root.model_dump_json(),
            "events": [e.model_dump_json() for e in state.events]}


def cmd_parts(args):
    before, after = _parts(args.before), _parts(args.after)
    out = {"root": {"chars_before": len(before["root"]), "chars_after": len(after["root"]),
                    "identical": before["root"] == after["root"]}}
    common = 0
    for a, b in zip(before["events"], after["events"]):
        if a != b:
            break
        common += 1
    changed = [i for i in range(common, min(len(before["events"]), len(after["events"])))]
    out["events"] = {
        "before": len(before["events"]), "after": len(after["events"]), "identical_prefix": common,
        "identical_chars": sum(len(e) for e in before["events"][:common]),
        "changed_indices": changed,
        "changed_chars_before": sum(len(before["events"][i]) for i in changed),
        "changed_chars_after": sum(len(after["events"][i]) for i in changed),
        "appended": len(after["events"]) - max(common, len(before["events"])) if len(after["events"]) > len(before["events"]) else 0,
        "appended_chars": sum(len(e) for e in after["events"][len(before["events"]):]),
        "appended_schemas": [json.loads(e)["schema_version"] for e in after["events"][len(before["events"]):]],
        "removed": max(len(before["events"]) - len(after["events"]), 0),
    }
    total_after = len(after["root"]) + sum(len(e) for e in after["events"])
    out["total_chars_after"] = total_after
    out["identical_share"] = round((out["events"]["identical_chars"] + (len(after["root"]) if out["root"]["identical"] else 0)) / total_after, 4)
    print(json.dumps(out, indent=1))


def cmd_logical(args):
    with contextlib.closing(sqlite3.connect(args.database.resolve().as_uri() + "?mode=ro", uri=True)) as c:
        print(json.dumps(logical_checkpoint(c), indent=1))


def cmd_table(args):
    rows = []
    for root in args.dirs:
        for trial in sorted(p for p in root.iterdir() if p.is_dir() and (p / "result.json").exists()):
            reqs = [json.loads(line) for line in (trial / "requests.jsonl").read_text().splitlines() if line.strip()]
            txns = [json.loads(line) for line in (trial / "transactions.jsonl").read_text().splitlines() if line.strip()]
            result = json.loads((trial / "result.json").read_text())
            for r in reqs:
                if r["endpoint"] in ("/health",) or r["endpoint"].endswith("/preview"):
                    continue
                writer = next((t for t in txns if t["label"] == r["label"] and t["writes"]), {})
                rows.append({
                    "trial": f"{root.name}/{trial.name}", "tree": result["environment"]["tree"][:10],
                    "request": r["label"], "status": r["status"], "wall_s": r["wall_to_headers_s"],
                    "cpu_s": r["process_cpu_s"], "peak_rss_gib": round((r["peak_rss_kib"] or 0) / 1048576, 2),
                    "write_mb": round((r["io"].get("write_bytes") or 0) / 1048576, 1),
                    "lock_s": writer.get("lock_hold_s"), "commit_s": writer.get("end_call_s"),
                    "frames": (writer.get("wal") or {}).get("frames_appended"),
                    "db_mb": round(r["sizes_after"]["db_bytes"] / 1048576, 1),
                    "wal_mb": round(r["sizes_after"]["wal_bytes"] / 1048576, 1),
                })
    keys = list(rows[0]) if rows else []
    print("| " + " | ".join(keys) + " |")
    print("|" + "---|" * len(keys))
    for row in rows:
        print("| " + " | ".join("" if row[k] is None else str(row[k]) for k in keys) + " |")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--driver", type=Path, default=os.environ.get("W16_DRIVER"),
                        help="#1950 scripts/profile_w16_sqlite_wal.py at 19cae98")
    sub = parser.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("convert")
    c.add_argument("--input", type=Path, required=True)
    c.add_argument("--sha", required=True)
    c.add_argument("--output", type=Path, required=True)
    c.add_argument("--to", default="segmented")
    p = sub.add_parser("parts")
    p.add_argument("before", type=Path)
    p.add_argument("after", type=Path)
    l_ = sub.add_parser("logical")
    l_.add_argument("database", type=Path)
    t = sub.add_parser("table")
    t.add_argument("dirs", type=Path, nargs="+")
    for name in ("run", "restart"):
        sub.add_parser(name, add_help=False)
    args, rest = parser.parse_known_args()
    if args.cmd in ("convert", "parts", "logical", "table"):
        return {"convert": cmd_convert, "parts": cmd_parts, "logical": cmd_logical, "table": cmd_table}[args.cmd](args)
    if args.driver is None:
        raise SystemExit("--driver (or W16_DRIVER) must point at the pinned #1950 driver")
    driver = load_driver(args.driver)
    install_logical_history(driver)
    if os.environ.get("PROBE_CHECKPOINT") == "1":
        install_attribution(driver)
    sys.argv = [str(args.driver), args.cmd, *rest]
    try:
        driver.main()
    finally:
        out = next((Path(rest[i + 1]) for i, a in enumerate(rest) if a == "--out"), None)
        if ATTRIBUTION and out is not None and out.exists():
            (out / "attribution.json").write_text(json.dumps(
                {label: {name: {"calls": v[0], "seconds": round(v[1], 3)} for name, v in cells.items()}
                 for label, cells in ATTRIBUTION.items()}, indent=1) + "\n")


if __name__ == "__main__":
    main()
