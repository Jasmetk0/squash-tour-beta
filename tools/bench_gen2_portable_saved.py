"""Measure Full Archive on a *closed, generated* native L5 SQLite snapshot.

Every phase gets a fresh interpreter. The input is copied and hashed outside
the timed intervals. CPU and peak RSS are per worker process. Set
SQUASH_GEN2_ARCHIVE_READERS=0 to avoid helper processes in a fast profile.
Use --profile only for a separate diagnostic pass.
"""
from __future__ import annotations

import argparse
import cProfile
import gc
import json
import os
import pstats
import shutil
import sqlite3
import subprocess
import sys
import tracemalloc
from contextlib import closing, nullcontext
from pathlib import Path
from tempfile import TemporaryDirectory

from tools.gen2_benchmark_memory import peak_rss_kib
from tools.gen2_portable_cold_probe import _probe, elapsed, sample


def _closed_digest(path: Path) -> str:
    from tools import audit_gen2_fax_saved_pilot

    if path.is_symlink() or not path.is_file():
        raise ValueError("Expected a regular generated SQLite snapshot")
    try:
        return audit_gen2_fax_saved_pilot._closed_digest(path)
    except ValueError as exc:
        raise ValueError(f"Close and checkpoint the generated snapshot first. {exc}") from exc


def _hotspots(profile):
    rows = pstats.Stats(profile).stats
    top = sorted(rows, key=lambda key: -rows[key][2])[:10]
    selected = {
        "_verify_decoded", "collect_reachable_blobs", "_stream_blobs_into_zip",
        "_stage_sqlite_from_zip", "_verify_staged_blobs", "_verify_one_branch",
        "audit_checkpoint", "_load_head", "_verify_staged_health",
    }
    return {
        f"{Path(path).name}:{line}:{name}": [calls, round(own, 6), round(total, 6)]
        for (path, line, name), (_, calls, own, total, _) in rows.items()
        if name in selected or (path, line, name) in top
    }


def _operation(root, phase, preview):
    target = root / "restored.sqlite"
    if phase == "cold":
        return lambda: _probe(target, preview.get("sporting_run_id", preview["run_id"]), preview["primary_branch_id"])

    from beta_engine.experiment_gen2 import portable

    source = root / "source.sqlite"
    archive = root / "full.sqg2"
    return {
        "preview": lambda: portable.preview_full_export(source),
        "export": lambda: portable.export_full_archive(
            source, archive, expected_archive_digest=preview["archive_digest"],
            expected_branch_heads=preview["expected_branch_heads"],
        )[0],
        "validate": lambda: portable.validate_archive_file(archive),
        "import": lambda: portable.import_standalone_archive(
            archive, target, expected_archive_digest=preview["archive_digest"],
        ),
    }[phase]


def _worker(root, phase, preview, profile):
    if sys.getprofile() is not None or tracemalloc.is_tracing():
        raise RuntimeError("Run the worker without external profiling")
    call = _operation(Path(root), phase, preview)
    profiler = cProfile.Profile() if profile else None
    gc.collect()
    with profiler or nullcontext():
        start = sample()
        result = call()
        timing = elapsed(start, sample())
    timing["peak_rss_kib"] = peak_rss_kib()
    if profiler is not None:
        timing["profile_calls_self_s_total_s"] = _hotspots(profiler)
    return result, timing


def _phase(root, phase, measurements, preview=None, *, profile):
    proc = subprocess.run(
        [sys.executable, "-m", "tools.bench_gen2_portable_saved", "--worker"],
        input=json.dumps([str(root), phase, preview, profile]), text=True, stdout=subprocess.PIPE,
        env={**os.environ, "TMPDIR": str(root), "TEMP": str(root), "TMP": str(root)}, check=True,
    )
    result, measurements[phase] = json.loads(proc.stdout)
    return result


def _check_restored_content(db, preview):
    source_revisions = db.execute("SELECT count(*) FROM src.l5_revisions").fetchone()[0]
    restored_revisions = db.execute("SELECT count(*) FROM l5_revisions").fetchone()[0]
    if source_revisions != restored_revisions or restored_revisions != preview["revision_count"]:
        raise RuntimeError("Benchmark requires a complete transfer of all Saved revisions")
    if db.execute("SELECT * FROM l5_revisions EXCEPT SELECT * FROM src.l5_revisions LIMIT 1").fetchone():
        raise RuntimeError("Restored Saved revisions differ")
    # Compare each transferred packed body by key, never via EXCEPT or a
    # Python dict of all blobs. Full intentionally omits unreachable blobs.
    blobs = db.execute("SELECT count(*) FROM l5_blobs").fetchone()[0]
    if blobs != preview["blob_count"] or db.execute(
        "SELECT 1 FROM l5_blobs AS b LEFT JOIN src.l5_blobs AS s USING (digest) "
        "WHERE b.body IS NOT s.body LIMIT 1"
    ).fetchone():
        raise RuntimeError("Restored packed blobs differ")


def _check_transfer(root: Path, preview, receipt, cold):
    # Reuse the standalone benchmark's receipt checks after every child has
    # exited. Loading the synthetic fixture helpers must not affect phase RSS.
    from beta_engine.experiment_gen2.portable import (
        FULL_ARCHIVE_FORMAT,
        FULL_ARCHIVE_SCOPE,
    )
    from tools.bench_gen2_portable_archive import (
        _require_restored_scope,
        _require_source_heads,
    )

    if (preview["format"], preview["scope"]) != (FULL_ARCHIVE_FORMAT, FULL_ARCHIVE_SCOPE):
        raise RuntimeError("Expected Full Archive")
    primary = preview["primary_branch_id"]
    _require_restored_scope(preview, receipt, primary, cold)
    restored = root / "restored.sqlite"
    source = root / "source.sqlite"
    with closing(sqlite3.connect(restored.as_uri() + "?mode=ro", uri=True)) as db:
        db.execute("ATTACH DATABASE ? AS src", (source.as_uri() + "?mode=ro",))
        heads = {key: [rid, h] for key, rid, h in db.execute("SELECT * FROM src.l5_branches")}
        _require_source_heads(preview, heads, primary, "full_run")
        restored_heads = {key: [rid, h] for key, rid, h in db.execute("SELECT * FROM l5_branches")}
        if restored_heads != heads:
            raise RuntimeError("Restored branch rows differ")
        _check_restored_content(db, preview)


def _check_files(source, identity, before, root, preview):
    # Import recovery tools only after timing. Their dependencies initialize
    # much of the engine, which would distort the worker's peak RSS.
    from tools.bench_gen2_recovery import _digest

    if not os.path.samestat(identity, source.stat()) or _closed_digest(source) != before:
        raise RuntimeError("Source changed during benchmark")
    if _digest(root / "full.sqg2") != preview["archive_digest"] or _digest(root / "source.sqlite") != before:
        raise RuntimeError("Source copy or archive hash changed")


def _copy_closed(source, target, digest):
    with source.open("rb") as src, target.open("xb") as dst:
        shutil.copyfileobj(src, dst)
    if _closed_digest(target) != digest:
        raise RuntimeError("Source changed during copy")


def run(source: Path, root: Path, *, profile=False, keep_import=None):
    identity = source.lstat()
    before = _closed_digest(source)
    copy = root / "source.sqlite"
    archive = root / "full.sqg2"
    imported = root / "restored.sqlite"
    if keep_import is not None and (keep_import.exists() or keep_import.is_symlink()):
        raise FileExistsError(keep_import)
    _copy_closed(source, copy, before)

    phases = {}
    preview = _phase(root, "preview", phases, profile=profile)
    exported = _phase(root, "export", phases, preview, profile=profile)
    if exported != preview or archive.stat().st_size != preview["archive_size_bytes"]:
        raise RuntimeError("Export differs from preview")
    if _phase(root, "validate", phases, profile=profile) != preview:
        raise RuntimeError("Validation differs from preview")
    receipt = _phase(root, "import", phases, preview, profile=profile)
    imported_digest = _closed_digest(imported)  # opening L5Store later switches journal mode
    imported_bytes = imported.stat().st_size
    if keep_import is not None:
        keep_import.mkdir(mode=0o700)
        _copy_closed(imported, keep_import / "fax.sqlite", imported_digest)
        if _closed_digest(imported) != imported_digest:
            raise RuntimeError("Import changed during copy")
    cold = _phase(root, "cold", phases, preview, profile=profile)
    _check_transfer(root, preview, receipt, cold)
    _check_files(source, identity, before, root, preview)
    if keep_import is not None and _closed_digest(keep_import / "fax.sqlite") != imported_digest:
        raise RuntimeError("Retained import changed during verification")
    for name in ("preview", "export", "validate", "import"):
        phases[name]["archive_mib_s"] = round(preview["archive_size_bytes"] * 1e9 / phases[name]["wall_ns"] / 2**20, 3)
    return {
        "schema_version": "gen2_portable_saved.v1", "profiled": profile,
        "python": sys.version.split()[0], "sqlite": sqlite3.sqlite_version,
        "profile": os.environ.get("SQUASH_GEN2_PROFILE", "off"),
        "archive_readers_override": os.environ.get("SQUASH_GEN2_ARCHIVE_READERS"),
        "source_sha256": before, "source_bytes": source.stat().st_size,
        "restored_sha256_before_open": imported_digest, "restored_bytes": imported_bytes,
        "archive_sha256": preview["archive_digest"], "archive_bytes": preview["archive_size_bytes"],
        "revisions": preview["revision_count"], "blobs": preview["blob_count"],
        "verified_heads": preview["expected_branch_heads"], "weekly_rng": preview["rng_contract"].get("weekly_rng"),
        "phases": phases, "cold_open_phases": cold["cold_open_phases"],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("database", type=Path, help="Closed snapshot of a generated native career")
    parser.add_argument("--profile", action="store_true", help="Separate diagnostic pass with cProfile")
    parser.add_argument("--keep", type=Path, help="Keep local copies under this NEW private directory")
    parser.add_argument("--keep-import", type=Path, help="Copy the closed import before opening it into a NEW private directory")
    args = parser.parse_args()
    if args.keep:
        args.keep.mkdir(mode=0o700)
    with nullcontext(args.keep) if args.keep else TemporaryDirectory(prefix="portable-saved-") as root:
        report = run(args.database, Path(root).resolve(), profile=args.profile, keep_import=args.keep_import)
        print(json.dumps(report, indent=2))


if __name__ == "__main__":
    if sys.argv[1:] == ["--worker"]:
        print(json.dumps(_worker(*json.load(sys.stdin))))
    else:
        main()
