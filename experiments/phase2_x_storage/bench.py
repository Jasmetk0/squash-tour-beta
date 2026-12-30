"""Paired physical reads. No cache invalidation or simulated I/O throughput."""
from contextlib import closing
import ctypes
import math
import multiprocessing as mp
import os
import platform
import shutil
import sqlite3
import sys
import time
import zlib

from . import projection
from .store import EMPTY, Store, check, sha


def memory():
    if os.name == "nt":
        status = (ctypes.c_ulonglong * 8)()
        status[0] = 64
        check(ctypes.windll.kernel32.GlobalMemoryStatusEx(status), "memory status")
        return status[1], status[2]
    return (os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES"),
            os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_AVPHYS_PAGES"))


def counters():
    if os.name == "nt":
        # IO_COUNTERS measures process transfers, not physical drive traffic.
        io = (ctypes.c_ulonglong * 6)()
        info = (ctypes.c_size_t * 12)()
        info[0] = ctypes.sizeof(info)
        check(ctypes.windll.kernel32.GetProcessIoCounters(ctypes.c_void_p(-1), io), "I/O counters")
        check(ctypes.windll.psapi.GetProcessMemoryInfo(ctypes.c_void_p(-1), info, info[0]), "RSS counter")
        return io[3], io[4], info[1 if ctypes.sizeof(ctypes.c_size_t) == 8 else 2]
    import resource
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return 0, 0, peak * (1 if sys.platform == "darwin" else 1024)


def machine(directory):
    cpu = platform.processor()
    if os.name == "nt":
        import winreg
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,
                            r"HARDWARE\DESCRIPTION\System\CentralProcessor\0") as key:
            cpu = winreg.QueryValueEx(key, "ProcessorNameString")[0].strip()
    total, free = memory()
    return dict(os=platform.platform(), cpu=cpu, logical_cpu=os.cpu_count(), ram=total,
                available=free, disk_free=shutil.disk_usage(directory).free,
                python=platform.python_version(), compiler=platform.python_compiler(),
                sqlite=sqlite3.sqlite_version, zlib=zlib.ZLIB_RUNTIME_VERSION,
                io="GetProcessIoCounters transfer bytes" if os.name == "nt" else "unavailable")


def measure(fn):
    read, written, _ = counters()
    cpu, start = time.process_time_ns(), time.perf_counter_ns()
    result = fn()
    elapsed, cost = time.perf_counter_ns() - start, time.process_time_ns() - cpu
    r, w, peak = counters()
    metrics = dict(wall_ms=elapsed / 1e6, cpu_ms=cost / 1e6, peak_rss=peak)
    if os.name == "nt":
        metrics.update(read_transfer=r - read, write_transfer=w - written)
    return result, metrics


def stats(values):
    seq = sorted(values)
    return {"n": len(seq), "p50": seq[math.ceil(len(seq) * .5) - 1],
            "p95": seq[math.ceil(len(seq) * .95) - 1]}


def _cold(channel, path, pin, sample):
    # This process has no children. Full interpreter peak working set is measured.
    def one():
        with Store(path) as s:
            s.bind(pin)
            key, mid, expected = sample
            check(sha(s.detail(key, mid)) == expected, "cold detail")
            return s.decoded
    decoded, metrics = measure(one)
    channel.send(dict(metrics, decoded=decoded))
    channel.close()


def cold(path, pin, sample):
    ctx = mp.get_context("spawn")
    local, remote = ctx.Pipe(False)
    process = ctx.Process(target=_cold, args=(remote, path, pin, sample))
    start = time.perf_counter_ns()
    process.start()
    remote.close()
    try:
        check(local.poll(60), "cold child timeout")
        metrics = local.recv()
        process.join(60)
        check(process.exitcode == 0, "cold read failed")
        metrics["including_spawn_ms"] = (time.perf_counter_ns() - start) / 1e6
        return metrics
    finally:
        if process.is_alive():
            process.kill()
            process.join()
        process.close()
        local.close()


def _bytes(path):
    return sum(p.stat().st_size for p in path.iterdir() if p.is_file())


def build(directory, blobs, width, codec, segment):
    with Store(directory, width=width, codec=codec, segment_mib=segment) as s:
        pin, write = measure(lambda: s.put("corpus", EMPTY, blobs))
        wal = directory / "index.sqlite-wal"
        shm = directory / "index.sqlite-shm"
        count, verify = measure(lambda: s.verify(pin))
        check(count == len(blobs), "lost blobs")
        sizes = dict(open_files=_bytes(directory), wal=wal.stat().st_size if wal.exists() else 0,
                     shm=shm.stat().st_size if shm.exists() else 0,
                     manifests=s.db.execute("SELECT sum(length(layout)) FROM manifests").fetchone()[0],
                     receipts=s.db.execute("SELECT sum(length(delta)) FROM commits").fetchone()[0],
                     segments=len(list(directory.glob("*.pack"))))
    sizes["closed_files"] = _bytes(directory)
    sizes["write_transfer_per_raw"] = (write["write_transfer"] / sum(map(len, blobs.values()))
                                        if "write_transfer" in write else None)
    return pin, dict(write_with_readback=write, verify=verify, sizes=sizes)


def _warm(path, pin, index, authority, scope, samples):
    queries = 0

    def trace(_):
        nonlocal queries
        queries += 1

    with Store(path) as s, closing(projection.Reader(index, authority)) as reader:
        s.bind(pin)
        s.db.set_trace_callback(trace)
        reader.db.set_trace_callback(trace)
        latencies, decoded = [], []
        for key, mid, expected in samples:
            before = s.decoded
            start = time.perf_counter_ns()
            raw = s.detail(key, mid)
            latencies.append((time.perf_counter_ns() - start) / 1e6)
            check(sha(raw) == expected, "detail mismatch")
            decoded.append(s.decoded - before)
        body, queries_detail = s.read_bytes, queries
        # The public-facing equivalent here stops at a validated domain record.
        validated = []
        selection = [mid for _, mid, _ in samples[:8]]
        for mid in selection:
            start = time.perf_counter_ns()
            reader.details(scope, s, [mid])
            validated.append((time.perf_counter_ns() - start) / 1e6)
        _, batch = measure(lambda: reader.details(scope, s, selection))
        _, page = measure(lambda: reader.page(scope))
        return dict(detail_ms=latencies, decoded=decoded, packed_body_bytes=body,
                    sql_detail=queries_detail, sql_all=queries, validated_ms=validated,
                    batch_ms=batch["wall_ms"], page_ms=page["wall_ms"])


def detailed_cost(path, pin, index, authority, scope, samples):
    """Additional chronological decomposition. Do not mix with paired latencies."""
    from beta_engine.domain.players.calendar_continuation_match import CalendarContinuationMatch

    phases = {name: [] for name in ("posting", "detail", "model_and_rules", "model_digest")}
    with Store(path) as s, closing(projection.Reader(index, authority)) as reader:
        s.bind(pin)
        for key, mid, expected in samples:
            start = time.perf_counter_ns()
            row, = reader.page(scope, group="match", key=mid)
            a = time.perf_counter_ns()
            raw = s.detail(row.source, mid)
            b = time.perf_counter_ns()
            model = CalendarContinuationMatch.model_validate_json(raw)
            c = time.perf_counter_ns()
            digest = sha(model.model_dump_json().encode())
            d = time.perf_counter_ns()
            check(key == row.source and sha(raw) == expected and row.model == digest
                  and row.mid == mid == model.match_id, "diagnostic mismatch")
            for bucket, elapsed in zip(phases.values(), (a-start, b-a, c-b, d-c), strict=True):
                bucket.append(elapsed / 1e6)
            del model
    return {name: dict(stats(series), total_ms=sum(series)) for name, series in phases.items()}


def run(corpus, blobs, directory, repeats=2):
    check(repeats >= 2, "paired repetitions required")
    directory.mkdir()
    host = machine(directory)
    check(host["disk_free"] >= 2 << 30 and host["available"] >= 1 << 30, "resource guard")
    view = next(v for v in corpus.views if v["revision"] == "x-published")
    scope = projection.Scope.from_view(view)
    index = directory / "projection.sqlite"
    variants = [(f"sql-{w}", w, "zlib", 0) for w in (0, 1, 2, 4, 8)]
    variants += [(f"pack-{m}", 1, "zlib", m) for m in (16, 64, 256)]
    variants += [(codec, 1, codec, 0) for codec in ("xz", "bz2")]
    pins, results = {}, {}
    samples = []
    for name, width, codec, segment in variants:
        check(memory()[1] >= 1 << 30, "memory pressure")
        path = directory / name
        pin, report = build(path, blobs, width, codec, segment)
        if not samples:
            with Store(path) as s:
                s.bind(pin)
                authority = projection.build(index, [view], s)[scope]
                for match in view["matches"]:
                    key, mid = match["digest"], match["mid"]
                    samples.append((key, mid, sha(s.detail(key, mid))))
        pins[name] = pin
        results[name] = dict(report, trials=[])
    orders = []
    for repeat in range(repeats):
        order = list(pins) if repeat % 2 == 0 else list(reversed(pins))
        orders.append(order)
        sample = sorted(samples, key=lambda x: sha(f"X-2489/{repeat}/{x[1]}".encode()))
        for name in order:
            check(memory()[1] >= 1 << 30, "memory pressure")
            path = directory / name
            cold_metrics = cold(path, pins[name], sample[0])
            rows, cost = measure(lambda: _warm(path, pins[name], index, authority, scope, sample))
            results[name]["trials"].append(dict(warm=cost, cold=cold_metrics, **rows))
    # Keep these independent diagnostic reads outside the paired series.
    breakdown = {}
    for name in ("sql-0", "sql-1"):
        breakdown[name] = detailed_cost(directory / name, pins[name], index, authority, scope, samples)
    for report in results.values():
        trials = report["trials"]
        for field in ("detail_ms", "decoded", "validated_ms"):
            report[field] = stats(x for trial in trials for x in trial.pop(field))
        report["cold_ms"] = stats(t["cold"]["wall_ms"] for t in trials)
    return dict(host=host, orders=orders, variants=results, index_bytes=index.stat().st_size,
                diagnostic_ms=breakdown,
                profile="x-published", sample_order="sha256(X-2489/repeat/match_id)",
                cache="cold interpreter only, OS cache uncontrolled, warm after bind",
                note="Each write and full verification timed once. No direct SQLite page miss counter.")
