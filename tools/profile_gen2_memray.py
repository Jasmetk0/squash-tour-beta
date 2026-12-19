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
import importlib.util
import json
import platform
import random
import resource
import subprocess
import sys
import time
import tracemalloc
from contextlib import nullcontext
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


def read_rss_snapshot() -> dict[str, int | None]:
    """Read current RSS/HWM from ``/proc/self/status`` and ``getrusage`` (bytes)."""
    vm_rss: int | None = None
    vm_hwm: int | None = None
    status_path = Path("/proc/self/status")
    if status_path.is_file():
        for line in status_path.read_text(encoding="utf-8").splitlines():
            if line.startswith("VmRSS:"):
                parts = line.split()
                if len(parts) >= 2:
                    vm_rss = int(parts[1]) * 1024
            elif line.startswith("VmHWM:"):
                parts = line.split()
                if len(parts) >= 2:
                    vm_hwm = int(parts[1]) * 1024
    # Linux reports ru_maxrss in KiB.
    ru_maxrss = int(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss) * 1024
    return {
        "vm_rss_bytes": vm_rss,
        "vm_hwm_bytes": vm_hwm,
        "ru_maxrss_bytes": ru_maxrss,
    }


def parse_memray_stats_json(payload: dict[str, Any] | str) -> dict[str, Any]:
    """Normalize ``memray stats --json`` output across known schema shapes."""
    data = json.loads(payload) if isinstance(payload, str) else payload
    if not isinstance(data, dict):
        raise TypeError("Memray stats JSON must be an object")
    metadata = data.get("metadata") if isinstance(data.get("metadata"), dict) else {}
    peak = metadata.get("peak_memory", data.get("peak_memory"))
    total_allocs = metadata.get("total_allocations", data.get("total_allocations"))
    total_bytes = data.get("total_bytes_allocated", metadata.get("total_bytes_allocated"))
    top_size = data.get("top_allocators_by_size", [])
    top_count = data.get("top_allocators_by_count", [])
    return {
        "peak_memory_bytes": int(peak) if peak is not None else None,
        "total_allocations": int(total_allocs) if total_allocs is not None else None,
        "total_bytes_allocated": int(total_bytes) if total_bytes is not None else None,
        "top_allocators_by_size": list(top_size)[:10] if isinstance(top_size, list) else [],
        "top_allocators_by_count": list(top_count)[:10] if isinstance(top_count, list) else [],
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


def _make_synthetic_record(index: int, payload_bytes: int, rng: random.Random) -> dict[str, Any]:
    # Deterministic, compressible yet non-trivial JSON record with ASCII + UTF-8.
    filler_len = max(16, payload_bytes // 2)
    token = f"rec-{index:05d}-é-{rng.randint(1000, 9999)}-"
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


def _run_workload(
    db_path: Path,
    *,
    revisions: int,
    blobs: int,
    payload_bytes: int,
    mode: str,
    native_encoder,
    collect_memory: bool,
) -> dict[str, Any]:
    rng = random.Random(225502)
    run_id = "prof-run-2255"
    branch_id = "Timeline 1"
    phases: list[dict[str, Any]] = []

    if collect_memory:
        tracemalloc.start()

    try:
        def run_phase(name: str, fn):
            if collect_memory:
                tracemalloc.reset_peak()
            t0 = time.perf_counter()
            result = fn()
            elapsed = time.perf_counter() - t0
            entry: dict[str, Any] = {
                "phase": name,
                "wall_seconds": round(elapsed, 6),
            }
            if collect_memory:
                cur, peak = tracemalloc.get_traced_memory()
                entry["tracemalloc_current_bytes"] = cur
                entry["tracemalloc_peak_bytes"] = peak
                entry.update(read_rss_snapshot())
            phases.append(entry)
            return result

        store = L5Store(db_path, create=True, run_id=run_id)
        writer = (
            LocalWriter(native_encoder, False, store.serial_encoding_stats)
            if mode == "native"
            else None
        )
        ctx = active_writer(writer) if writer is not None else nullcontext()

        written_digests: list[str] = []
        rev_refs: list[tuple[str, str]] = []
        try:
            def phase_save():
                with ctx:
                    blobs_per_rev = max(1, blobs // revisions)
                    created = 0
                    prev_root = ""
                    for rev_idx in range(1, revisions + 1):
                        target = (
                            blobs
                            if rev_idx == revisions
                            else min(blobs, created + blobs_per_rev)
                        )
                        rev_digests = []
                        while created < target:
                            rec = _make_synthetic_record(created, payload_bytes, rng)
                            raw = canonical_bytes(rec)
                            rev_digests.append(store.put_blob(raw.decode("utf-8")))
                            created += 1
                        written_digests.extend(rev_digests)
                        header = {
                            "format": HEADER_L5,
                            "run_id": run_id,
                            "revision_id": f"rev-{rev_idx:04d}",
                            "branch_id": branch_id,
                            "sequence": rev_idx,
                            "parent_root": prev_root,
                            "blobs": rev_digests[:8],
                        }
                        root = store.put_revision(header)
                        store.move_branch(
                            run_id,
                            branch_id,
                            header["revision_id"],
                            root,
                            expected=rev_refs[-1] if rev_refs else None,
                        )
                        prev_root = root
                        rev_refs.append((header["revision_id"], root))

            run_phase("save", phase_save)
            encoding_stats = dict(store.serial_encoding_stats)
            write_counters = store.counters.as_dict()
        finally:
            store.close()

        # Phase 2: cold reopen and authenticated readback.
        def phase_cold_read():
            reader = L5Store(db_path, create=False, run_id=run_id)
            try:
                for rev_id, root in rev_refs:
                    reader.read_header(run_id, rev_id, root)
                fetched = reader.get_blobs(written_digests)
                if len(fetched) != len(set(written_digests)):
                    raise RuntimeError("Cold reopen blob count mismatch")
                return reader.counters.as_dict()
            finally:
                reader.close()

        read_counters = run_phase("cold_reopen_read", phase_cold_read)

        # Phase 3: closed sequence replay (triggering at least one frozen page).
        freeze_segments = max(PAGE + 2, 4)

        def phase_closed_seq():
            seq_store = L5Store(db_path, create=False, run_id=run_id)
            try:
                seq = ClosedSeq("prof_events")
                pos = 0
                per_seg = max(1, len(written_digests) // freeze_segments)
                for seg_idx in range(freeze_segments):
                    slice_start = (seg_idx * per_seg) % len(written_digests)
                    elems = written_digests[slice_start : slice_start + per_seg]
                    if not elems:
                        elems = [written_digests[0]]
                    keys = [f"k-{seg_idx:04d}-{j}" for j in range(len(elems))]
                    seq.append(seq_store, elems, keys, start=pos)
                    pos += len(elems)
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

        seq_metrics = run_phase("closed_seq_replay", phase_closed_seq)

        # Phase 4: cold compaction to xz.
        def phase_compact():
            comp_store = L5Store(db_path, create=False, run_id=run_id)
            try:
                return comp_store.compact_cold(written_digests, preset=3, batch=64)
            finally:
                comp_store.close()

        compact_metrics = run_phase("compact_cold", phase_compact)
    finally:
        if collect_memory:
            tracemalloc.stop()

    total_wall = sum(p["wall_seconds"] for p in phases)
    return {
        "total_wall_seconds": round(total_wall, 6),
        "phases": phases,
        "serial_encoding_stats": encoding_stats,
        "store_metrics": {
            "write_counters": write_counters,
            "read_counters": read_counters,
            "closed_seq": seq_metrics,
            "compact_cold": compact_metrics,
        },
    }


def _run_memray_if_available(
    out_dir: Path,
    *,
    revisions: int,
    blobs: int,
    payload_bytes: int,
    mode: str,
    native_encoder,
    baseline_wall: float,
    keep_profiles: bool,
) -> dict[str, Any]:
    spec = importlib.util.find_spec("memray")
    if spec is None:
        return {
            "available": False,
            "reason": "memray is not installed in this environment",
        }
    import memray

    profile_path = out_dir / f"gen2_l5_{mode}.bin"
    stats_path = out_dir / f"gen2_l5_{mode}_stats.json"
    db_path = out_dir / f"memray_{mode}.sqlite"
    try:
        t0 = time.perf_counter()
        with memray.Tracker(profile_path, native_traces=True):
            _run_workload(
                db_path,
                revisions=revisions,
                blobs=blobs,
                payload_bytes=payload_bytes,
                mode=mode,
                native_encoder=native_encoder,
                collect_memory=False,
            )
        memray_wall = time.perf_counter() - t0
        stats_proc = subprocess.run(
            [sys.executable, "-m", "memray", "stats", "--json", "--output", str(stats_path), str(profile_path)],
            check=False,
            capture_output=True,
            text=True,
        )
        if stats_proc.returncode != 0:
            raise RuntimeError(f"memray stats failed: {stats_proc.stderr}")
        parsed = parse_memray_stats_json(stats_path.read_text(encoding="utf-8"))
    finally:
        if not keep_profiles:
            for artifact in (profile_path, stats_path):
                if artifact.exists():
                    artifact.unlink()
    return {
        "available": True,
        "version": getattr(memray, "__version__", "unknown"),
        "wall_seconds": round(memray_wall, 6),
        "overhead_ratio": round(memray_wall / baseline_wall, 3) if baseline_wall > 0 else None,
        "stats": parsed,
        "profile_kept": keep_profiles,
        "profile_path": str(profile_path) if keep_profiles else None,
    }


def run_profile(
    *,
    revisions: int = 8,
    blobs: int = 200,
    payload_bytes: int = 512,
    mode: str = "python",
    output_dir: Path | None = None,
    keep_profiles: bool = False,
) -> dict[str, Any]:
    if keep_profiles and output_dir is None:
        raise ValueError("--keep-profiles requires an explicit external --output-dir")

    native_encoder = None
    if mode == "native":
        native_encoder = _load_native_encoder()

    def execute_in_dir(work_dir: Path) -> dict[str, Any]:
        base_res = _run_workload(
            work_dir / f"baseline_{mode}.sqlite",
            revisions=revisions,
            blobs=blobs,
            payload_bytes=payload_bytes,
            mode=mode,
            native_encoder=native_encoder,
            collect_memory=False,
        )
        tm_res = _run_workload(
            work_dir / f"tracemalloc_{mode}.sqlite",
            revisions=revisions,
            blobs=blobs,
            payload_bytes=payload_bytes,
            mode=mode,
            native_encoder=native_encoder,
            collect_memory=True,
        )
        if mode == "native":
            calls = tm_res["serial_encoding_stats"].get("calls", 0)
            fallback = tm_res["serial_encoding_stats"].get("fallback", 0)
            if calls <= 0 or fallback != 0:
                raise RuntimeError(
                    f"Native mode did not execute cleanly: {tm_res['serial_encoding_stats']}"
                )
        memray_res = _run_memray_if_available(
            work_dir,
            revisions=revisions,
            blobs=blobs,
            payload_bytes=payload_bytes,
            mode=mode,
            native_encoder=native_encoder,
            baseline_wall=base_res["total_wall_seconds"],
            keep_profiles=keep_profiles,
        )
        overhead = (
            round(tm_res["total_wall_seconds"] / base_res["total_wall_seconds"], 3)
            if base_res["total_wall_seconds"] > 0
            else None
        )
        report = {
            "schema_version": SCHEMA_VERSION,
            "environment": {
                "python_version": platform.python_version(),
                "platform": platform.platform(),
                "machine": platform.machine(),
            },
            "config": {
                "revisions": revisions,
                "blobs": blobs,
                "payload_bytes": payload_bytes,
                "mode": mode,
                "closed_seq_page_size": PAGE,
            },
            "baseline_wall_seconds": base_res["total_wall_seconds"],
            "tracemalloc_wall_seconds": tm_res["total_wall_seconds"],
            "tracemalloc_overhead_ratio": overhead,
            "phases": tm_res["phases"],
            "serial_encoding_stats": tm_res["serial_encoding_stats"],
            "store_metrics": tm_res["store_metrics"],
            "memray": memray_res,
        }
        validate_profile_report(report)
        return report

    if output_dir is not None:
        resolved = output_dir.resolve()
        if resolved == REPO_ROOT or REPO_ROOT in resolved.parents:
            raise ValueError("--output-dir must be outside the repository checkout")
        resolved.mkdir(parents=True, exist_ok=True)
        return execute_in_dir(resolved)

    with TemporaryDirectory(prefix="gen2-prof-") as tmp:
        return execute_in_dir(Path(tmp))


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--revisions", type=int, default=8)
    parser.add_argument("--blobs", type=int, default=200)
    parser.add_argument("--payload-bytes", type=int, default=512)
    parser.add_argument("--mode", choices=("python", "native"), default="python")
    parser.add_argument("--output-dir", type=Path, default=None)
    parser.add_argument("--output-json", type=Path, default=None)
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
    report = run_profile(
        revisions=args.revisions,
        blobs=args.blobs,
        payload_bytes=args.payload_bytes,
        mode=args.mode,
        output_dir=args.output_dir,
        keep_profiles=args.keep_profiles,
    )
    text = json.dumps(report, indent=2, sort_keys=True)
    if args.output_json is not None:
        args.output_json.parent.mkdir(parents=True, exist_ok=True)
        args.output_json.write_text(text + "\n", encoding="utf-8")
    print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
