"""Reproduce a v3 FAX window or time the existing paired acceptance on an offline copy.

Use one fresh interpreter. The source pair must be an unmodified closed benchmark
snapshot. A window ends before the target ordinal's commands. Comparison of whole
histories is a separate operation (tools.compare_gen2_saved). Timings include
normal engine validation; the full session also includes command witnesses.
"""

import argparse
import cProfile
import hashlib
import json
import os
import platform
import shutil
import sqlite3
import sys
import tempfile
import zlib
from contextlib import ExitStack, contextmanager, nullcontext
from pathlib import Path
from unittest.mock import patch

from tools import bench_fax_v03_full_season as fax
from tools.audit_gen2_fax_saved_pilot import _closed_digest
from tools.gen2_benchmark_memory import current_rss_kib, peak_rss_kib
from tools.gen2_portable_cold_probe import elapsed, sample


def _identity(path):
    if path.is_symlink() or fax._resume_metadata(path) is None:
        raise ValueError("Expected an offline benchmark database and its metadata")
    meta = path.with_suffix(".meta.json")
    return _closed_digest(path), hashlib.sha256(meta.read_bytes()).hexdigest()


@contextmanager
def _private(source, keep):
    before = _identity(source)
    stat = source.stat()
    if keep is not None:
        keep.mkdir(mode=0o700, exist_ok=False)
    directory = (
        tempfile.TemporaryDirectory(prefix="gen2-window-")
        if keep is None
        else nullcontext(keep)
    )
    with directory as temp:
        path = Path(temp).resolve() / "fax.sqlite"
        for original, copy in zip(
            fax._benchmark_paths(source)[:2],
            fax._benchmark_paths(path)[:2],
            strict=True,
        ):
            with original.open("rb") as src, copy.open("xb") as dst:
                shutil.copyfileobj(src, dst, length=1024**2)
        if _identity(path) != before:
            raise RuntimeError("Copy differs")
        yield path, before[0]
        if not os.path.samestat(stat, source.stat()) or _identity(source) != before:
            raise RuntimeError("Source changed during benchmark")


def _timed(call, record):
    def measure(*args, **kwargs):
        start = sample()
        result = call(*args, **kwargs)
        record.update(elapsed(start, sample()))
        record.update(rss_kib=current_rss_kib(), peak_kib=peak_rss_kib())
        return result

    return measure


def _settings():
    """Report only enumerated engine choices and numeric worker limits."""
    from beta_engine.experiment_gen2.performance_profile import SWITCHES

    choices = {
        key: value
        for key, switch in SWITCHES.items()
        if switch.values is not None
        and (value := os.environ.get(key)) in switch.values
    }
    for key in ("SQUASH_GEN2_MAX_READERS", "SQUASH_GEN2_SLOT_WORKERS",
                "BETA_ENGINE_MATCH_WORKERS", "G2_GC_FREEZE"):
        value = os.environ.get(key)
        if value is not None and value.isascii() and value.isdecimal():
            choices[key] = value
    return choices


def _accept(path, closing, opening, *, replay_phases=False):
    from tools.gen2_perf_lab.replay_phases import observe
    from tools.rng_v3 import accept_fax

    reports = tuple(
        json.loads(p.read_text(encoding="utf-8")) for p in (closing, opening)
    )
    phases = {}
    costs = {}
    with ExitStack() as stack:
        for name in (
            "_inspect_saved",
            "_audit_checkpoint",
            "_replay",
            "_check_unchanged",
        ):
            original = getattr(accept_fax, name)
            if replay_phases:
                original = observe(name, original, costs, settings=_settings)
            call = _timed(original, phases.setdefault(name[1:], {}))
            stack.enter_context(patch.object(accept_fax, name, call))
        start = sample()
        proof = accept_fax.accept(path, rollover=True, logs=True, reports=reports)
        duration = elapsed(start, sample())
    # accept() has already discarded any profile defaults for inspection.
    result = {"proof": proof, "phases": phases, "duration": duration, "settings": _settings()}
    if replay_phases:
        result["breakdown"] = costs
        result["native_binary_sha256"] = _loaded_binary_digest()
    return result


@contextmanager
def _math_calls():
    """Observe the original dispatch per step in this process, leaving the choice alone."""
    from beta_engine.experiment_gen2 import native_math

    original = native_math.accelerator
    counts = {"native": 0, "fallback": 0, "replay": 0}

    def observe(stream, *, replay):
        backend = original(stream, replay=replay)
        if replay:
            if backend is not None:
                raise RuntimeError("Unexpected native arithmetic in Replay")
            counts["replay"] += 1
        else:
            counts["native" if backend is not None else "fallback"] += 1
        return backend

    with patch.object(native_math, "accelerator", observe):
        yield counts


@contextmanager
def _worker_results():
    """Count complete child results actually taken over by this parent."""
    from beta_engine.experiment_gen2.match_workers import MatchWorkers

    original = MatchWorkers._result
    counts = {"taken": 0}

    def observe(workers, *args, **kwargs):
        before = workers.played
        result = original(workers, *args, **kwargs)
        if workers.played != before + 1:
            raise RuntimeError("Unexpected match worker counter")
        counts["taken"] += 1
        return result

    with patch.object(MatchWorkers, "_result", observe):
        yield counts


def _loaded_binary_digest():
    """Identify a loaded, accepted binary without loading one after the measurement."""
    from beta_engine.experiment_gen2.native_module import native_module

    digest = None
    if "beta_engine.experiment_gen2._g2_canonical" in sys.modules:
        try:
            native = native_module()
        except ImportError:
            pass
        else:
            with Path(native.__file__).open("rb") as stream:
                digest = hashlib.file_digest(stream, "sha256").hexdigest()
    return digest


def _runtime(calls):
    return {
        "affinity": sorted(os.sched_getaffinity(0))
        if hasattr(os, "sched_getaffinity")
        else None,
        "python": platform.python_version(),
        "sqlite": sqlite3.sqlite_version,
        "zlib": zlib.ZLIB_RUNTIME_VERSION,
        "native_binary_sha256": _loaded_binary_digest(),
        "settings": _settings(),
        "sport_math_available": calls["native"] > 0,
        "sport_math_calls": calls,
    }


def _commands(path, target, profile):
    fax.configure_benchmark_runtime()
    execute = fax._exec_and_save
    save = fax.L5Runtime.save
    commands = []
    witnesses = []

    def step(rt, action, command_id, **kwargs):
        record = {"action": action, "revision": kwargs["save_id"], "save": {}}
        with patch.object(fax.L5Runtime, "save", _timed(save, record["save"])):
            result = _timed(execute, record)(rt, action, command_id, **kwargs)
        if not record["save"] or rt.head_id != record["revision"]:
            raise RuntimeError(
                "Command did not advance to the requested Saved revision"
            )
        witnesses.append([rt.head_id, action, rt.head_root, fax.canonical_hash(result)])
        commands.append(record)
        return result

    profiler = cProfile.Profile() if profile else None
    with (
        patch.object(fax, "_exec_and_save", step),
        _math_calls() as calls,
        _worker_results() as workers,
        profiler or nullcontext(),
    ):
        report = fax.run_benchmark(
            db_path=path,
            sport_rng_v3=True,
            open_next_season=True,
            target_ordinal=target,
            verify_reopen_restore=False,
            verbose=False,
        )
    integrity = report["integrity"]
    if not commands or witnesses[-1][:3:2] != [
        integrity["final_head_id"],
        integrity["final_head_root"],
    ]:
        raise ValueError("Expected a non-empty window up to the final Saved revision")
    if len(commands) != sum(
        n for k, n in report["phase_timers"].items() if k.endswith("_n")
    ):
        raise RuntimeError("Missing command timings")
    result = {
        "runtime": _runtime(calls),
        "worker_results": workers["taken"],
        "command_digest": fax.canonical_hash(witnesses),
        "witnesses": witnesses,
        "commands": commands,
        "output_sha256": _closed_digest(path),
        "benchmark": report,
    }
    if profiler:
        from tools.bench_gen2_recovery import _stats

        result["profile"] = _stats(
            profiler,
            extra_names={
                "simulate",
                "_save",
                "execute",
                "preview_payload",
                "canonical_bytes",
                "encode_model",
            },
        )
    return result


def run(source, *, target=None, reports=None, keep=None, profile=False, replay_phases=False):
    if (target is None) == (reports is None):
        raise ValueError("Choose one window or paired acceptance")
    if reports is not None and (len(reports) != 2 or keep is not None or profile):
        raise ValueError("Acceptance uses a disposable, unprofiled copy")
    if replay_phases and reports is None:
        raise ValueError("Replay phase timings require paired reports")
    with _private(source, keep) as (path, digest):
        if reports:
            result = _accept(path, *reports, replay_phases=replay_phases)
            # Inspection may create empty SQLite sidecars in the private directory.
            with path.open("rb") as source_file:
                if hashlib.file_digest(source_file, "sha256").hexdigest() != digest:
                    raise RuntimeError("Acceptance mutated the backup")
        else:
            result = _commands(path, target, profile)
    return {
        "schema": "gen2.lab.fax_window.v1",
        "source_sha256": digest,
        "hash_seed": os.getenv("PYTHONHASHSEED"),
        "peak_rss_kib": peak_rss_kib(),
        **result,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    choice = parser.add_mutually_exclusive_group(required=True)
    choice.add_argument("--target", type=int)
    choice.add_argument(
        "--reports", type=Path, nargs=2, metavar=("CLOSING", "ROLLOVER")
    )
    parser.add_argument(
        "--keep", type=Path, help="New private directory for this window's output"
    )
    parser.add_argument(
        "--profile", action="store_true", help="Separate diagnostic pass"
    )
    parser.add_argument(
        "--replay-phases", action="store_true",
        help="Observe command stages, nested costs, GC and per-revision RSS during paired acceptance",
    )
    args = vars(parser.parse_args())
    print(json.dumps(run(**args), sort_keys=True))
