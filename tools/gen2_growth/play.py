"""Play a private FAX career and record what every command and its Save did.

    SQUASH_GEN2_PROFILE=fast python -m tools.gen2_growth.play LAB/career.sqlite \
        --seasons 5 --planned 10 --log LAB/commands.jsonl --snapshots LAB

One JSON line per command: wall and CPU time of the command and of its Save,
of the compression inside that Save, the number and size of the stored texts,
and how many texts the command read back. The commands, the switches and the
engine are those of ``tools.bench_fax_v03_full_season``; nothing here changes a
value. With ``--snapshots`` the closed database is copied at the end of every
season. Only counts, sizes and times are written, never career contents.

``--compressor`` selects a laboratory variant, never an engine setting:
``libdeflate:6`` writes the same zlib format with another library, ``early``
starts the engine's own compression when a large text is queued instead of when
it is written, with byte-identical results. Linux only.
"""

import argparse
import ctypes
import json
import os
import shutil
import sqlite3
import time
import zlib
from contextlib import closing
from pathlib import Path

from tools.gen2_growth.reads import Reads

WEEKS = 61
MIN_LAB_BYTES = 1 << 20  # shorter texts keep the engine's own path


def status_mib(key):
    text = Path("/proc/self/status").read_text()
    return next(int(line.split()[1]) >> 10 for line in text.splitlines() if line.startswith(key + ":"))


def backup(source, target):
    """An independent closed copy, taken between two commands."""
    with closing(sqlite3.connect(f"file:{source}?mode=ro", uri=True)) as src, closing(sqlite3.connect(target)) as dst:
        src.backup(dst)
        dst.execute("PRAGMA journal_mode=DELETE")
    shutil.copyfile(source.with_suffix(".meta.json"), target.with_suffix(".meta.json"))


def libdeflate(level):
    """The same RFC 1950 envelope from the installed libdeflate, one thread, one buffer."""
    api = ctypes.CDLL("libdeflate.so.0")
    api.libdeflate_alloc_compressor.restype = ctypes.c_void_p
    api.libdeflate_zlib_compress_bound.argtypes = [ctypes.c_void_p, ctypes.c_size_t]
    api.libdeflate_zlib_compress_bound.restype = ctypes.c_size_t
    api.libdeflate_zlib_compress.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_size_t,
                                             ctypes.c_void_p, ctypes.c_size_t]
    api.libdeflate_zlib_compress.restype = ctypes.c_size_t
    unit = api.libdeflate_alloc_compressor(level)
    if not unit:
        raise MemoryError("libdeflate compressor")

    def compress(raw):
        size = api.libdeflate_zlib_compress_bound(unit, len(raw))
        room = ctypes.create_string_buffer(size)
        used = api.libdeflate_zlib_compress(unit, bytes(raw), len(raw), room, size)
        if not used:
            raise RuntimeError("libdeflate did not finish the text")
        return ctypes.string_at(room, used)

    return compress


class Early:
    """Compress a queued text while the command goes on. Same parts, same bytes as the engine."""

    def __init__(self):
        self.started = {}

    def install(self):
        from beta_engine.experiment_gen2 import threaded_deflate
        from beta_engine.experiment_gen2.runtime_l5 import _Sink

        if os.environ.get(threaded_deflate.FLAG) != "1" or threaded_deflate._cpu_budget() < 2:
            raise RuntimeError("Early compression needs the threaded writer")
        self.engine, put = threaded_deflate, _Sink.put_blob

        def queued(sink, text, digest=None):
            digest = put(sink, text, digest)
            if type(text) is bytes and len(text) >= MIN_LAB_BYTES and sink.pending.get(digest) is text:
                self.start(text)
            return digest

        _Sink.put_blob = queued

    def start(self, raw):
        if id(raw) in self.started:
            return
        part, view, pool = self.engine._part, memoryview(raw), self.engine._pool()
        parts = [pool.submit(part, view, start, 6) for start in range(0, len(raw), self.engine.PART_BYTES)]
        self.started[id(raw)] = raw, parts  # holding the text keeps its id unique

    def __call__(self, raw):
        known, parts = self.started.pop(id(raw), (None, None))
        if known is not raw:
            return None
        checksum = zlib.adler32(raw).to_bytes(4, "big")
        return b"".join((zlib.compress(b"", 6)[:2], *(part.result() for part in parts), checksum))


class Recorder:
    """Timers around the unchanged engine functions of one process."""

    def __init__(self, log, compressor=None, reads=None):
        self.log, self.other, self.reads = log, compressor, reads
        self.in_save = False
        self.clear()

    def clear(self):
        self.row = {"deflate_n": 0, "deflate_wall_s": 0.0, "deflate_cpu_s": 0.0, "deflate_raw": 0, "deflate_body": 0,
                    "deflate_longest_s": 0.0, "deflate_largest_raw": 0, "deflate_outside_save": 0,
                    "save_wall_s": 0.0, "save_cpu_s": 0.0, "parts_wall_s": 0.0, "flush_wall_s": 0.0, "after_wall_s": 0.0}

    def install(self):
        from beta_engine.experiment_gen2 import threaded_deflate
        from beta_engine.experiment_gen2.runtime_l5 import L5Runtime, _Sink

        original = threaded_deflate.compress

        def compress(raw, level):
            wall, cpu = time.perf_counter(), time.process_time()
            body = self.other(raw) if self.other and len(raw) >= MIN_LAB_BYTES else None
            if body is None:
                body = original(raw, level)
            wall, cpu = time.perf_counter() - wall, time.process_time() - cpu
            row = self.row
            row["deflate_n"] += 1
            row["deflate_wall_s"] += wall
            row["deflate_cpu_s"] += cpu
            row["deflate_raw"] += len(raw)
            row["deflate_body"] += len(body)
            row["deflate_longest_s"] = max(row["deflate_longest_s"], wall)
            row["deflate_largest_raw"] = max(row["deflate_largest_raw"], len(raw))
            row["deflate_outside_save"] += not self.in_save
            return body

        threaded_deflate.compress = compress
        save = L5Runtime.save

        def timed_save(runtime, *args, **kwargs):
            self.in_save = True
            wall, cpu = time.perf_counter(), time.process_time()
            try:
                return save(runtime, *args, **kwargs)
            finally:
                self.row["save_wall_s"] += time.perf_counter() - wall
                self.row["save_cpu_s"] += time.process_time() - cpu
                self.in_save = False

        L5Runtime.save = timed_save
        for owner, name, field in ((L5Runtime, "_save_parts", "parts_wall_s"), (_Sink, "flush", "flush_wall_s"),
                                   (L5Runtime, "_after_save", "after_wall_s")):
            self._time(owner, name, field)

    def _time(self, owner, name, field):
        original = getattr(owner, name)

        def timed(*args, **kwargs):
            wall = time.perf_counter()
            try:
                return original(*args, **kwargs)
            finally:
                self.row[field] += time.perf_counter() - wall

        setattr(owner, name, timed)

    def command(self, step, db, snapshots):
        counted = ("blobs_read", "bytes_read", "blobs_written", "bytes_written", "segments_loaded", "bloom_positive",
                   "headers_read")

        def measured(rt, action, command_id, **kwargs):
            ordinal, timers = rt.cp.week.ordinal, kwargs["timers"]
            before = {key: timers.get(key, 0.0) for key in ("preview_s", "execute_s")}
            store = rt.store.counters.as_dict()
            self.clear()
            if self.reads:
                self.reads.clear()
            wall, cpu = time.perf_counter(), time.process_time()
            result = step(rt, action, command_id, **kwargs)
            wall, cpu = time.perf_counter() - wall, time.process_time() - cpu
            stage = (result.get("entry") or {}).get("stage") if action == "resolve-live-entry" else None
            now = rt.store.counters.as_dict()
            row = {"ordinal": ordinal, "revision": rt.head_id, "root": rt.head_root,
                   "action": action + (f"/{stage}" if stage else ""), "wall_s": wall, "cpu_s": cpu,
                   **{key: timers.get(key, 0.0) - start for key, start in before.items()}, **self.row,
                   **{key: now[key] - store[key] for key in counted}}
            if self.reads:
                row["reads"] = self.reads.result()
            if action in ("transition", "season-transition"):
                row["rss_mib"], row["db_bytes"] = status_mib("VmRSS"), db.stat().st_size
            print(json.dumps({key: round(value, 6) if isinstance(value, float) else value
                              for key, value in row.items()}), file=self.log, flush=True)
            season = ordinal // WEEKS
            if snapshots and rt.cp.week.ordinal // WEEKS != season:
                backup(db, snapshots / f"s{season:02d}.sqlite")
            return result

        return measured


def play(options):
    from tools import bench_fax_v03_full_season as bench

    bench.configure_benchmark_runtime()
    other = None
    if options.compressor:
        name, _, level = options.compressor.partition(":")
        if name not in ("libdeflate", "early"):
            raise ValueError("Use libdeflate:LEVEL or early")
        other = libdeflate(int(level)) if name == "libdeflate" else Early()
        if name == "early":
            other.install()
    target = options.target if options.target is not None else WEEKS * (options.seasons + 1)
    with options.log.open("a", encoding="utf-8") as log:
        reads = Reads() if options.kinds else None
        if reads:
            reads.install()
        recorder = Recorder(log, other, reads)
        recorder.install()
        bench._exec_and_save = recorder.command(bench._exec_and_save, options.career, options.snapshots)
        start = time.perf_counter(), time.process_time()
        report = bench.run_benchmark(
            sport_rng_v3=True, planned_seasons=options.planned, target_ordinal=target, db_path=options.career,
            entry_result_format="entry_portfolio_result.v2", verify_reopen_restore=False, verbose=False)
        spent = time.perf_counter() - start[0], time.process_time() - start[1]
    return {"wall_s": spent[0], "cpu_s": spent[1], "peak_rss_mib": status_mib("VmHWM"),
            "head": report["integrity"]["final_head_id"], "root": report["integrity"]["final_head_root"],
            "matches": report["sporting_counts"]["persisted_matches_played"], "compressor": options.compressor,
            "profile": os.environ.get("SQUASH_GEN2_PROFILE"), "cpus": sorted(os.sched_getaffinity(0))}


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("career", type=Path)
    parser.add_argument("--seasons", type=int, default=1, help="Finish this many sporting seasons.")
    parser.add_argument("--target", type=int, help="Stop at this week ordinal instead.")
    parser.add_argument("--planned", type=int, default=10, help="Seasons owned by the calendar of a new career.")
    parser.add_argument("--log", type=Path, required=True)
    parser.add_argument("--snapshots", type=Path, help="Folder for a closed copy after every season.")
    parser.add_argument("--kinds", action="store_true", help="Also count by kind what each command read. Slower.")
    parser.add_argument("--compressor", help="Laboratory only: libdeflate:6 or early.")
    options = parser.parse_args()
    options.career = options.career.resolve()
    if options.seasons > 10:
        parser.error("Longer careers are not a part of this measurement")
    print(json.dumps(play(options)))


if __name__ == "__main__":
    main()
