"""Memory & wall-clock profiler for a synthetic Gen II L5 workload.

Uses the real ``L5Store`` and ``ClosedSeq`` stack on purely synthetic data (no
protected FAX data) across four phases:

1. ``save`` — serialize synthetic records via ``canonical_bytes`` (optionally
   using the compiled native writer), write blobs, revisions, and branch heads.
2. ``cold_reopen_read`` — reopen a fresh ``L5Store``, verify headers, and read
   back all written blobs.
3. ``closed_seq_replay`` — append segments to ``ClosedSeq`` (enough to trigger
   ``_freeze`` and Bloom filter creation), verify ``contains``, and replay
   ``element_digests``.
4. ``compact_cold`` — re-compress closed blobs to xz via ``L5Store.compact_cold``.

Always captures real ``tracemalloc`` (current & peak), Linux
``/proc/self/status`` ``VmRSS``/``VmHWM``, ``resource.getrusage`` max RSS, and
baseline vs instrumented wall-clock timings. When ``memray`` is installed, also
runs ``memray.Tracker`` to a temporary ``.bin`` file and parses
``memray stats --json``. When ``memray`` is unavailable, reports
``available: false`` honestly without fabricating numbers.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import os
import platform
import re
import resource
import subprocess
import sys
import time
import tracemalloc
from contextlib import nullcontext
from dataclasses import dataclass, field
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = REPO_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from beta_engine.domain.canonical_records import canonical_bytes
from beta_engine.experiment_gen2.l5store import HEADER_L5, PAGE, ClosedSeq, L5Store
from beta_engine.experiment_gen2.native_encoding import LocalWriter, active_writer

SCHEMA_VERSION = "gen2_memray_profile_report.v1"
SAFE_FILENAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")
PROC_STATUS_KEYS = {"VmRSS:": "vm_rss_bytes", "VmHWM:": "vm_hwm_bytes"}


@dataclass(frozen=True)
class WorkloadConfig:
    """Parameters describing a synthetic Gen II L5 profiling run."""

    revisions: int = 8
    blobs: int = 200
    payload_bytes: int = 512
    mode: str = "python"
    native_encoder: Any = None
    run_id: str = "prof-run-2255"
    branch_id: str = "Timeline 1"
    seed: str = "225502"


@dataclass(frozen=True)
class ProfileOptions:
    """Execution options for ``run_profile`` and optional Memray capture."""

    config: WorkloadConfig = field(default_factory=WorkloadConfig)
    output_dir: str | None = None
    keep_profiles: bool = False



def _reject_bad_path_text(raw: str, label: str) -> None:
    if not raw or "\x00" in raw:
        raise ValueError(f"{label} must be a non-empty path without NUL bytes")
    if ".." in Path(raw).parts:
        raise ValueError(f"{label} must not contain '..' path segments")


def _reject_symlinks(path: Path, label: str) -> None:
    current = path
    while True:
        if os.path.islink(current):
            raise ValueError(f"{label} must not traverse or target a symlink: {current}")
        parent = current.parent
        if parent == current:
            return
        current = parent


def _resolve_safe_output_dir(raw_dir: str, *, repo_root: Path) -> Path:
    _reject_bad_path_text(raw_dir, "output directory")
    abs_path = Path(os.path.abspath(raw_dir))
    _reject_symlinks(abs_path, "output directory")
    resolved = Path(os.path.realpath(abs_path))
    repo_resolved = repo_root.resolve()
    if resolved == repo_resolved or resolved.is_relative_to(repo_resolved):
        raise ValueError("output directory must be outside the repository checkout")
    return resolved


def _ensure_safe_dir_fd(parent_dir: Path) -> int:
    parent_dir.mkdir(parents=True, exist_ok=True)
    _reject_symlinks(parent_dir, "output directory")
    dir_flags = os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_NOFOLLOW", 0)
    return os.open(parent_dir, dir_flags)


def _write_safe_json(raw_path: str, payload: dict[str, Any], *, repo_root: Path) -> Path:
    """Write JSON strictly to a validated non-symlink file outside ``repo_root``."""
    _reject_bad_path_text(raw_path, "output JSON path")
    raw_dir, raw_name = os.path.split(raw_path)
    match = SAFE_FILENAME_RE.fullmatch(raw_name)
    if match is None:
        raise ValueError(f"Invalid output JSON filename: {raw_name!r}")
    safe_name = match.group(0)
    parent_dir = _resolve_safe_output_dir(raw_dir or ".", repo_root=repo_root)
    if os.path.islink(parent_dir / safe_name):
        raise ValueError(f"output JSON path must not target a symlink: {safe_name}")
    text = json.dumps(payload, indent=2, sort_keys=True) + "\n"
    open_flags = os.O_WRONLY | os.O_CREAT | os.O_TRUNC | getattr(os, "O_NOFOLLOW", 0)
    dir_fd = _ensure_safe_dir_fd(parent_dir)
    try:
        file_fd = os.open(safe_name, open_flags, 0o600, dir_fd=dir_fd)
    finally:
        os.close(dir_fd)
    with os.fdopen(file_fd, "w", encoding="utf-8") as handle:
        handle.write(text)
    return parent_dir / safe_name


def _parse_proc_status_line(line: str) -> tuple[str, int] | None:
    parts = line.split()
    if len(parts) < 2:
        return None
    field_name = PROC_STATUS_KEYS.get(parts[0])
    if field_name is None:
        return None
    return field_name, int(parts[1]) * 1024


def read_rss_snapshot() -> dict[str, int | None]:
    """Read current RSS/HWM from ``/proc/self/status`` and ``getrusage`` (bytes)."""
    values: dict[str, int | None] = {"vm_rss_bytes": None, "vm_hwm_bytes": None}
    status_path = Path("/proc/self/status")
    if status_path.is_file():
        parsed = (_parse_proc_status_line(line) for line in status_path.read_text(encoding="utf-8").splitlines())
        values.update(item for item in parsed if item is not None)
    # Linux reports ru_maxrss in KiB.
    values["ru_maxrss_bytes"] = int(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss) * 1024
    return values


def _optional_int(value: Any) -> int | None:
    return int(value) if value is not None else None


def _top_list(data: dict[str, Any], key: str) -> list[Any]:
    value = data.get(key, [])
    return list(value)[:10] if isinstance(value, list) else []


def parse_memray_stats_json(payload: dict[str, Any] | str) -> dict[str, Any]:
    """Normalize ``memray stats --json`` output across known schema shapes."""
    data = json.loads(payload) if isinstance(payload, str) else payload
    if not isinstance(data, dict):
        raise TypeError("Memray stats JSON must be an object")
    raw_meta = data.get("metadata")
    metadata = raw_meta if isinstance(raw_meta, dict) else {}
    return {
        "peak_memory_bytes": _optional_int(metadata.get("peak_memory", data.get("peak_memory"))),
        "total_allocations": _optional_int(
            metadata.get("total_allocations", data.get("total_allocations"))
        ),
        "total_bytes_allocated": _optional_int(
            data.get("total_bytes_allocated", metadata.get("total_bytes_allocated"))
        ),
        "top_allocators_by_size": _top_list(data, "top_allocators_by_size"),
        "top_allocators_by_count": _top_list(data, "top_allocators_by_count"),
    }


def validate_profile_report(report: dict[str, Any]) -> None:
    """Validate required fields of a ``gen2_memray_profile_report.v1`` report."""
    required = {
        "schema_version",
        "environment",
        "config",
        "baseline_wall_seconds",
        "tracemalloc_wall_seconds",
        "tracemalloc_overhead_ratio",
        "phases",
        "serial_encoding_stats",
        "store_metrics",
        "memray",
    }
    missing = required - set(report)
    if missing:
        raise ValueError(f"Profile report missing keys: {sorted(missing)}")
    if report["schema_version"] != SCHEMA_VERSION:
        raise ValueError(f"Unexpected schema_version: {report['schema_version']!r}")


def _load_native_encoder():
    from beta_engine.experiment_gen2.native_encoding import _load

    return _load()


def _make_synthetic_record(index: int, payload_bytes: int, seed: str = "225502") -> dict[str, Any]:
    # Deterministic SHA-256-derived payload (no PRNG) with ASCII + UTF-8.
    digest = hashlib.sha256(f"{seed}:{index}".encode()).hexdigest()
    tag = 1000 + (int(digest[:8], 16) % 9000)
    filler_len = max(16, payload_bytes // 2)
    token = f"rec-{index:05d}-é-{tag}-{digest[:8]}-"
    repeats = max(1, (filler_len // len(token)) + 1)
    filler = (token * repeats)[:filler_len]
    return {
        "id": index,
        "week": (index % 52) + 1,
        "active": index % 2 == 0,
        "rating": round(1000.0 + (index % 250) * 1.375, 4),
        "metrics": [index * 0.5, -0.0, float(index % 17), None],
        "region": "ČR" if index % 3 == 0 else "EU",
        "payload": filler,
    }


def _run_phase(name: str, fn, *, collect_memory: bool) -> tuple[Any, dict[str, Any]]:
    if collect_memory:
        tracemalloc.reset_peak()
    t0 = time.perf_counter()
    result = fn()
    elapsed = time.perf_counter() - t0
    entry: dict[str, Any] = {"phase": name, "wall_seconds": round(elapsed, 6)}
    if collect_memory:
        cur, peak = tracemalloc.get_traced_memory()
        entry["tracemalloc_current_bytes"] = cur
        entry["tracemalloc_peak_bytes"] = peak
        entry.update(read_rss_snapshot())
    return result, entry


def _write_revision_blobs(
    store: L5Store, cfg: WorkloadConfig, start: int, end: int
) -> list[str]:
    digests: list[str] = []
    for idx in range(start, end):
        rec = _make_synthetic_record(idx, cfg.payload_bytes, cfg.seed)
        raw = canonical_bytes(rec)
        digests.append(store.put_blob(raw.decode("utf-8")))
    return digests


def _phase_save(
    db_path: Path, cfg: WorkloadConfig
) -> tuple[list[str], list[tuple[str, str]], dict[str, Any], dict[str, Any]]:
    store = L5Store(db_path, create=True, run_id=cfg.run_id)
    writer = (
        LocalWriter(cfg.native_encoder, False, store.serial_encoding_stats)
        if cfg.mode == "native"
        else None
    )
    ctx = active_writer(writer) if writer is not None else nullcontext()
    written_digests: list[str] = []
    rev_refs: list[tuple[str, str]] = []
    try:
        with ctx:
            blobs_per_rev = max(1, cfg.blobs // cfg.revisions)
            created = 0
            prev_root = ""
            for rev_idx in range(1, cfg.revisions + 1):
                target = cfg.blobs if rev_idx == cfg.revisions else min(cfg.blobs, created + blobs_per_rev)
                rev_digests = _write_revision_blobs(store, cfg, created, target)
                created = target
                written_digests.extend(rev_digests)
                header = {
                    "format": HEADER_L5,
                    "run_id": cfg.run_id,
                    "revision_id": f"rev-{rev_idx:04d}",
                    "branch_id": cfg.branch_id,
                    "sequence": rev_idx,
                    "parent_root": prev_root,
                    "blobs": rev_digests[:8],
                }
                root = store.put_revision(header)
                store.move_branch(
                    cfg.run_id,
                    cfg.branch_id,
                    header["revision_id"],
                    root,
                    expected=rev_refs[-1] if rev_refs else None,
                )
                prev_root = root
                rev_refs.append((header["revision_id"], root))
        return written_digests, rev_refs, dict(store.serial_encoding_stats), store.counters.as_dict()
    finally:
        store.close()


def _phase_cold_read(
    db_path: Path,
    cfg: WorkloadConfig,
    saved: tuple[list[str], list[tuple[str, str]]],
) -> dict[str, Any]:
    written_digests, rev_refs = saved
    reader = L5Store(db_path, create=False, run_id=cfg.run_id)
    try:
        for rev_id, root in rev_refs:
            reader.read_header(cfg.run_id, rev_id, root)
        fetched = reader.get_blobs(written_digests)
        if len(fetched) != len(set(written_digests)):
            raise RuntimeError("Cold reopen blob count mismatch")
        return reader.counters.as_dict()
    finally:
        reader.close()


def _append_closed_seq_segments(
    seq: ClosedSeq,
    store: L5Store,
    written_digests: list[str],
    freeze_segments: int,
) -> int:
    pos = 0
    per_seg = max(1, len(written_digests) // freeze_segments)
    for seg_idx in range(freeze_segments):
        slice_start = (seg_idx * per_seg) % len(written_digests)
        elems = written_digests[slice_start : slice_start + per_seg] or [written_digests[0]]
        keys = [f"k-{seg_idx:04d}-{j}" for j in range(len(elems))]
        seq.append(store, elems, keys, start=pos)
        pos += len(elems)
    return pos


def _phase_closed_seq(
    db_path: Path, cfg: WorkloadConfig, written_digests: list[str]
) -> dict[str, Any]:
    freeze_segments = max(PAGE + 2, 4)
    seq_store = L5Store(db_path, create=False, run_id=cfg.run_id)
    try:
        seq = ClosedSeq("prof_events")
        pos = _append_closed_seq_segments(seq, seq_store, written_digests, freeze_segments)
        hit = seq.contains(seq_store, "k-0000-0")
        miss = seq.contains(seq_store, "missing-key-never-present")
        if not hit or miss:
            raise RuntimeError(f"Unexpected ClosedSeq membership result: hit={hit}, miss={miss}")
        replayed = seq.element_digests(seq_store)
        if len(replayed) != pos:
            raise RuntimeError("ClosedSeq replay count mismatch")
        return {
            "segments_appended": freeze_segments,
            "frozen_pages": len(seq.pages),
            "elements_replayed": len(replayed),
        }
    finally:
        seq_store.close()


def _phase_compact(
    db_path: Path, cfg: WorkloadConfig, written_digests: list[str]
) -> dict[str, Any]:
    comp_store = L5Store(db_path, create=False, run_id=cfg.run_id)
    try:
        return comp_store.compact_cold(written_digests, preset=3, batch=64)
    finally:
        comp_store.close()


def _run_workload(
    db_path: Path, cfg: WorkloadConfig, *, collect_memory: bool
) -> dict[str, Any]:
    if collect_memory:
        tracemalloc.start()
    try:
        save_out, save_entry = _run_phase(
            "save", lambda: _phase_save(db_path, cfg), collect_memory=collect_memory
        )
        written_digests, rev_refs, encoding_stats, write_counters = save_out
        read_counters, read_entry = _run_phase(
            "cold_reopen_read",
            lambda: _phase_cold_read(db_path, cfg, (written_digests, rev_refs)),
            collect_memory=collect_memory,
        )
        seq_metrics, seq_entry = _run_phase(
            "closed_seq_replay",
            lambda: _phase_closed_seq(db_path, cfg, written_digests),
            collect_memory=collect_memory,
        )
        compact_metrics, compact_entry = _run_phase(
            "compact_cold",
            lambda: _phase_compact(db_path, cfg, written_digests),
            collect_memory=collect_memory,
        )
    finally:
        if collect_memory:
            tracemalloc.stop()

    phases = [save_entry, read_entry, seq_entry, compact_entry]
    return {
        "total_wall_seconds": round(sum(p["wall_seconds"] for p in phases), 6),
        "phases": phases,
        "serial_encoding_stats": encoding_stats,
        "store_metrics": {
            "write_counters": write_counters,
            "read_counters": read_counters,
            "closed_seq": seq_metrics,
            "compact_cold": compact_metrics,
        },
    }


def _collect_memray_stats(profile_path: Path, stats_path: Path) -> dict[str, Any]:
    cmd = [sys.executable, "-m", "memray", "stats", "--json", "--output", str(stats_path), str(profile_path)]
    stats_proc = subprocess.run(cmd, check=False, capture_output=True, text=True)
    if stats_proc.returncode != 0:
        raise RuntimeError(f"memray stats failed: {stats_proc.stderr}")
    return parse_memray_stats_json(stats_path.read_text(encoding="utf-8"))


def _cleanup_memray_artifacts(artifacts: tuple[Path, ...], keep_profiles: bool) -> None:
    if keep_profiles:
        return
    for artifact in artifacts:
        if artifact.exists():
            artifact.unlink()


def _run_memray_if_available(
    out_dir: Path, opts: ProfileOptions, baseline_wall: float
) -> dict[str, Any]:
    if importlib.util.find_spec("memray") is None:
        return {"available": False, "reason": "memray is not installed in this environment"}
    import memray

    cfg = opts.config
    profile_path = out_dir / f"gen2_l5_{cfg.mode}.bin"
    stats_path = out_dir / f"gen2_l5_{cfg.mode}_stats.json"
    db_path = out_dir / f"memray_{cfg.mode}.sqlite"
    try:
        t0 = time.perf_counter()
        with memray.Tracker(profile_path, native_traces=True):
            _run_workload(db_path, cfg, collect_memory=False)
        memray_wall = time.perf_counter() - t0
        parsed = _collect_memray_stats(profile_path, stats_path)
    finally:
        _cleanup_memray_artifacts((profile_path, stats_path), opts.keep_profiles)
    return {
        "available": True,
        "version": getattr(memray, "__version__", "unknown"),
        "wall_seconds": round(memray_wall, 6),
        "overhead_ratio": round(memray_wall / baseline_wall, 3) if baseline_wall > 0 else None,
        "stats": parsed,
        "profile_kept": opts.keep_profiles,
        "profile_path": str(profile_path) if opts.keep_profiles else None,
    }


def _verify_native_stats(stats: dict[str, Any]) -> None:
    calls = stats.get("calls", 0)
    fallback = stats.get("fallback", 0)
    if calls <= 0 or fallback != 0:
        raise RuntimeError(f"Native mode did not execute cleanly: {stats}")


def _execute_profile_in_dir(work_dir: Path, opts: ProfileOptions) -> dict[str, Any]:
    cfg = opts.config
    base_res = _run_workload(work_dir / f"baseline_{cfg.mode}.sqlite", cfg, collect_memory=False)
    tm_res = _run_workload(work_dir / f"tracemalloc_{cfg.mode}.sqlite", cfg, collect_memory=True)
    if cfg.mode == "native":
        _verify_native_stats(tm_res["serial_encoding_stats"])
    memray_res = _run_memray_if_available(work_dir, opts, base_res["total_wall_seconds"])
    base_wall = base_res["total_wall_seconds"]
    overhead = round(tm_res["total_wall_seconds"] / base_wall, 3) if base_wall > 0 else None
    report = {
        "schema_version": SCHEMA_VERSION,
        "environment": {
            "python_version": platform.python_version(),
            "platform": platform.platform(),
            "machine": platform.machine(),
        },
        "config": {
            "revisions": cfg.revisions,
            "blobs": cfg.blobs,
            "payload_bytes": cfg.payload_bytes,
            "mode": cfg.mode,
            "closed_seq_page_size": PAGE,
        },
        "baseline_wall_seconds": base_wall,
        "tracemalloc_wall_seconds": tm_res["total_wall_seconds"],
        "tracemalloc_overhead_ratio": overhead,
        "phases": tm_res["phases"],
        "serial_encoding_stats": tm_res["serial_encoding_stats"],
        "store_metrics": tm_res["store_metrics"],
        "memray": memray_res,
    }
    validate_profile_report(report)
    return report


def run_profile(opts: ProfileOptions) -> dict[str, Any]:
    if opts.keep_profiles and opts.output_dir is None:
        raise ValueError("--keep-profiles requires an explicit external --output-dir")
    cfg = opts.config
    if cfg.mode == "native" and cfg.native_encoder is None:
        cfg = WorkloadConfig(
            revisions=cfg.revisions,
            blobs=cfg.blobs,
            payload_bytes=cfg.payload_bytes,
            mode=cfg.mode,
            native_encoder=_load_native_encoder(),
            run_id=cfg.run_id,
            branch_id=cfg.branch_id,
            seed=cfg.seed,
        )
    effective_opts = ProfileOptions(
        config=cfg, output_dir=opts.output_dir, keep_profiles=opts.keep_profiles
    )
    if effective_opts.output_dir is not None:
        resolved = _resolve_safe_output_dir(effective_opts.output_dir, repo_root=REPO_ROOT)
        resolved.mkdir(parents=True, exist_ok=True)
        return _execute_profile_in_dir(resolved, effective_opts)
    with TemporaryDirectory(prefix="gen2-prof-") as tmp:
        return _execute_profile_in_dir(Path(tmp), effective_opts)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--revisions", type=int, default=8)
    parser.add_argument("--blobs", type=int, default=200)
    parser.add_argument("--payload-bytes", type=int, default=512)
    parser.add_argument("--mode", choices=("python", "native"), default="python")
    parser.add_argument("--output-dir", type=str, default=None)
    parser.add_argument("--output-json", type=str, default=None)
    parser.add_argument("--keep-profiles", action="store_true")
    args = parser.parse_args(argv)
    if args.revisions <= 0:
        parser.error("--revisions must be positive")
    if args.blobs <= 0:
        parser.error("--blobs must be positive")
    if args.payload_bytes <= 0:
        parser.error("--payload-bytes must be positive")
    if args.keep_profiles and args.output_dir is None:
        parser.error("--keep-profiles requires an explicit external --output-dir")
    return args


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    opts = ProfileOptions(
        config=WorkloadConfig(
            revisions=args.revisions,
            blobs=args.blobs,
            payload_bytes=args.payload_bytes,
            mode=args.mode,
        ),
        output_dir=args.output_dir,
        keep_profiles=args.keep_profiles,
    )
    report = run_profile(opts)
    if args.output_json is not None:
        _write_safe_json(args.output_json, report, repo_root=REPO_ROOT)
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

