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
import shutil
import tempfile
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


def _accept(path, closing, opening):
    from tools.rng_v3 import accept_fax

    reports = tuple(
        json.loads(p.read_text(encoding="utf-8")) for p in (closing, opening)
    )
    phases = {}
    with ExitStack() as stack:
        for name in (
            "_inspect_saved",
            "_audit_checkpoint",
            "_replay",
            "_check_unchanged",
        ):
            call = _timed(getattr(accept_fax, name), phases.setdefault(name[1:], {}))
            stack.enter_context(patch.object(accept_fax, name, call))
        start = sample()
        proof = accept_fax.accept(path, rollover=True, logs=True, reports=reports)
        duration = elapsed(start, sample())
    return {"proof": proof, "phases": phases, "duration": duration}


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
    with patch.object(fax, "_exec_and_save", step), profiler or nullcontext():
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
        "command_digest": fax.canonical_hash(witnesses),
        "commands": commands,
        "output_sha256": _closed_digest(path),
        "benchmark": report,
    }
    if profiler:
        from tools.bench_gen2_recovery import _stats

        result["profile"] = _stats(
            profiler,
            extra_names={
                "_exec_and_save",
                "simulate",
                "_apply_slot",
                "_simulate_slot_match",
                "compress",
                "put_blob",
                "save",
                "_save",
                "execute",
                "preview_payload",
                "canonical_bytes",
                "encode_model",
                "hidden_control",
            },
        )
    return result


def run(source, *, target=None, reports=None, keep=None, profile=False):
    if (target is None) == (reports is None):
        raise ValueError("Choose one window or paired acceptance")
    if reports is not None and (len(reports) != 2 or keep is not None or profile):
        raise ValueError("Acceptance uses a disposable, unprofiled copy")
    with _private(source, keep) as (path, digest):
        if reports:
            result = _accept(path, *reports)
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
    args = vars(parser.parse_args())
    print(json.dumps(run(**args), sort_keys=True))
