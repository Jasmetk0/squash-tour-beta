"""Serial whole-file pairs or a separate continuation proof, on X/I1 W52 and W61 only."""
import argparse
import json
import os
import platform
import resource
import shutil
import signal
import sqlite3
import subprocess
import sys
import tempfile
import time
import zlib
from contextlib import closing
from pathlib import Path

ROOT = Path(__file__).resolve().parent
U = ROOT.parent / "phase2_u_lossless_footprint"
sys.path.insert(0, str(ROOT / "bench"))
from corpus import MIB, file_digest, source_check
from run import GROUP, constrain, memory_limit, read_value, require, schedule, stats

ORIGINAL_AS = resource.getrlimit(resource.RLIMIT_AS)
SAMPLE = .025
DISK = 3072 * MIB
MAX_WALL = 3600


def sample(work, pid):
    """Include the engine leg launched by pinned U in the same private process group."""
    pids = {os.getpid(), pid}
    todo = [pid]
    while todo:
        current = todo.pop()
        children = read_value(Path(f"/proc/{current}/task/{current}/children")) or ""
        for child in map(int, children.split()):
            if child not in pids:
                todo.append(child)
                pids.add(child)
        require(len(pids) <= 8, "unexpected process count")
    result = {}
    for p in pids:
        lines = (read_value(Path(f"/proc/{p}/smaps_rollup")) or "").splitlines()
        for line in lines:
            if line.startswith(("Rss:", "Pss:")):
                k = "tree_" + line[:3].lower() + "_kib"
                result[k] = result.get(k, 0) + int(line.split()[1])
    current = read_value(GROUP / "memory.current")
    if current and current.isdecimal():
        result["cgroup_bytes"] = int(current)
    # Hard links around publication count once. Include journals and private traces.
    files = {}
    for parent, _, names in os.walk(work):
        for name in names:
            try:
                st = (Path(parent)/name).stat()
            except FileNotFoundError:
                continue
            files[(st.st_dev, st.st_ino)] = st.st_blocks * 512
    result["allocated_work_bytes"] = sum(files.values())
    require(result["allocated_work_bytes"] <= DISK, "disk budget")
    require(result.get("tree_rss_kib", 0) <= 5*1024*1024, "RSS budget")
    return result


def io_counters():
    data = read_value(Path("/proc/self/io")) or ""
    return {k: int(v) for k, v in (line.split(":") for line in data.splitlines())}


def run(work, deadline, script, *args):
    def child_limits():
        cap = min(x for x in (*ORIGINAL_AS, 2048*MIB, available) if x != resource.RLIM_INFINITY)
        resource.setrlimit(resource.RLIMIT_AS, (cap, cap))
        constrain(resource.RLIMIT_FSIZE, 512*MIB)
        constrain(resource.RLIMIT_CPU, 900)
        constrain(resource.RLIMIT_CORE, 0)

    available = memory_limit()
    require(available >= 512*MIB, "memory headroom")
    require(shutil.disk_usage(work).free > 1152*MIB, "disk headroom")
    t, cpu = time.monotonic(), time.process_time_ns()
    finish = min(deadline, t + 900)
    require(finish > t, "series timeout")
    env = dict(os.environ, TMPDIR=str(work), PYTHONDONTWRITEBYTECODE="1")
    peaks, samples = {}, 0
    before = io_counters()
    with subprocess.Popen([sys.executable, "-B", str(script), *map(str, args)],
                          stdout=subprocess.PIPE, start_new_session=True,
                          preexec_fn=child_limits, env=env) as proc:
        try:
            while True:
                left = finish - time.monotonic()
                require(left > 0, "wall time limit")
                try:
                    output, _ = proc.communicate(timeout=min(SAMPLE, left))
                except subprocess.TimeoutExpired:
                    for key, value in sample(work, proc.pid).items():
                        peaks[key] = max(peaks.get(key, 0), value)
                    samples += 1
                    continue
                break
        except BaseException:
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            proc.wait()
            raise
        require(proc.returncode == 0, f"{script.name} failed, exit {proc.returncode}")
    after = io_counters()
    require(len(output) < MIB, "unexpected output")
    return dict(exit=0, data=json.loads(output), samples=samples, sampled_peaks=peaks,
                process_wall_s=time.monotonic()-t, monitor_cpu_ns=time.process_time_ns()-cpu,
                parent_io_including_waited_children={k: after[k]-before[k] for k in before.keys() & after.keys()})


def job(args, work, deadline, operation, *params, native=False):
    switches = ["--library", args.library] if native and args.library else []
    if switches:
        require(file_digest(args.library) == args.library_sha, "changed build")
    return run(work, deadline, ROOT/"transcode.py", *switches, "--seconds", 900,
               operation, *params)


def pair(args, work, deadline, mode):
    archive = work / (mode + ".u2")
    rebuilt = work / (mode + ".sqlite")
    use = mode != "stock"
    encode = job(args, work, deadline, "pack", args.source, args.receipt, archive,
                 "--mode", mode, native=use)
    decode = job(args, work, deadline, "unpack", archive, encode["data"]["sha256"],
                 rebuilt, native=use)
    a, b = encode["data"], decode["data"]
    require(a["inventory"] == b["inventory"] and a["audit"] == b["audit"], "audit mismatch")
    require(a["mode"] == b["mode"] == mode, "mode changed")
    source_check(args.source, args.receipt)
    return dict(pack=encode, unpack=decode, closed_bytes=a["bytes"],
                saving_vs_input=1-a["bytes"]/args.source.stat().st_size)


def proof(args, work, deadline):
    rows = {}
    for mode in ("stock", "wide", "adaptive"):
        rows[mode] = pair(args, work, deadline, mode)
    ref = rows["stock"]["pack"]["data"]["inventory"]
    require(all(row["pack"]["data"]["inventory"] == ref for row in rows.values()),
            "input inventory")
    # Verify a real indexed hit against a manifest, outside the paired timers.
    idx = work / "manifest.idx"
    src = work / "wide.u2"
    manifest = job(args, work, deadline, "scan", src, rows["wide"]["pack"]["data"]["sha256"], idx)
    require(file_digest(idx) == manifest["data"]["manifest_sha256"], "manifest changed")
    with closing(sqlite3.connect(idx.as_uri()+"?mode=ro&immutable=1", uri=True)) as db:
        key, frame, envelope = db.execute(
            "SELECT digest,frame_sha,envelope_sha FROM objects WHERE transformed=1 "
            "ORDER BY raw_bytes DESC,digest LIMIT 1").fetchone()
    point = job(args, work, deadline, "inspect", src, key, frame, envelope, native=True)
    require(point["data"]["envelope_sha"] == envelope, "point envelope")
    del point["data"]["digest"], point["data"]["envelope_sha"]
    # U runs pristine stock and each new independent file in fresh engine processes.
    paths = [work/(m + ".sqlite") for m in rows]
    continuation = run(work, deadline, U/"oracle.py", args.source, *paths)
    require(len(continuation["data"]) == len(rows), "missing leg")
    for mode, leg in zip(rows, continuation["data"], strict=True):
        require(leg["before"]["repacked"] == leg["after"]["repacked"] == 0,
                "original or continued envelopes differ")
        require(leg["new_matches"] == (10 if args.weeks == 52 else 4)
                and leg["new_rallies"] > 0, "incomplete continuation")
        leg["mode"] = mode
    return dict(copies=rows, manifest=manifest, point=point, continuation=continuation)


def paired(args, work, deadline):
    observations = []
    outputs = {}
    for item in schedule(args.candidate, args.repeats, False):
        with tempfile.TemporaryDirectory(dir=work) as tmp:
            row = pair(args, Path(tmp), deadline, item["mode"])
            signature = tuple(row[phase]["data"]["sha256"] for phase in ("pack", "unpack"))
            require(signature == outputs.setdefault(item["mode"], signature),
                    "nonrepeatable closed-file bytes")
            observations.append({**item, **row})
    summary = {}
    for mode in args.candidate:
        rows = [r for r in observations if r["candidate"] == mode]
        def group(label):
            return [r for r in rows if ("AA" if r["group"] == "AA" else r["arm"]) == label]
        stock = group("A")[0]["closed_bytes"]
        candidate = group("B")[0]["closed_bytes"]
        metrics = {}
        for label in ("AA", "A", "B"):
            metrics[label] = {phase: {clock: stats([r[phase]["data"][clock] for r in group(label)])
                                      for clock in ("wall_ns", "cpu_ns", "rss_kib")}
                              for phase in ("pack", "unpack")}
        summary[mode] = dict(bytes_stock_copy=stock, bytes_candidate=candidate,
                             saving_vs_stock_copy=1-candidate/stock,
                             saving_vs_input=1-candidate/args.source.stat().st_size, metrics=metrics)
    return dict(observations=observations, summary=summary)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("action", choices=("proof", "paired"))
    cli.add_argument("source", type=Path)
    cli.add_argument("receipt")
    cli.add_argument("weeks", type=int, choices=(52, 61))
    cli.add_argument("--library", type=Path)
    cli.add_argument("--compiler")
    cli.add_argument("--candidate", nargs="+", choices=("wide", "adaptive"),
                     default=["wide", "adaptive"])
    cli.add_argument("--seconds", type=int, default=1800)
    cli.add_argument("--repeats", type=int, default=1)
    args = cli.parse_args()
    require(sys.platform.startswith("linux") and 0 < args.seconds <= MAX_WALL, "platform/time")
    require(1 <= args.repeats <= 5 and len(set(args.candidate)) == len(args.candidate), "plan")
    require(bool(args.compiler) == bool(args.library), "compiler label required with library")
    os.umask(0o077)
    source_check(args.source, args.receipt)
    require(args.source.stat().st_size <= 16*MIB, "tiny fixtures only")
    if args.library:
        require(args.library.is_absolute() and args.library.stat().st_size <= 64*MIB, "library")
    args.library_sha = file_digest(args.library) if args.library else None
    deadline = time.monotonic()+args.seconds
    # Lower the monitor's soft limit only. Child soft limits are set independently.
    soft, hard = resource.getrlimit(resource.RLIMIT_AS)
    monitor = min(x for x in (soft, hard, 768*MIB) if x != resource.RLIM_INFINITY)
    resource.setrlimit(resource.RLIMIT_AS, (monitor, hard))
    with tempfile.TemporaryDirectory(prefix="u2-closed-") as tmp:
        work = Path(tmp).resolve()
        require(shutil.disk_usage(work).free >= DISK + 64*MIB, "scratch reserve")
        preflight = run(work, deadline, ROOT/"bench/run.py", "--source", args.source,
                        "--receipt", args.receipt, "--weeks", args.weeks, "--worker", "preflight",
                        "--worker-seconds", 600)
        result = (proof if args.action == "proof" else paired)(args, work, deadline)
    source_check(args.source, args.receipt)
    report = dict(schema="u2.closed.1", action=args.action, origin=preflight, result=result,
                  seconds=args.seconds, disk_cap=DISK, sample_seconds=SAMPLE, cache_controlled=False,
                  host=platform.platform(), python=sys.version, sqlite=sqlite3.sqlite_version,
                  zlib=zlib.ZLIB_RUNTIME_VERSION, library_sha=args.library_sha, compiler=args.compiler)
    print(json.dumps(report, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
