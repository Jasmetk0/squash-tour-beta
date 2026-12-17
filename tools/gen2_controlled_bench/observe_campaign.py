"""Measure owned synthetic campaign children and SQLite file sizes on Linux."""

import argparse
import json
import os
import resource
import subprocess
import time
from collections import defaultdict
from pathlib import Path

MEMORY_FILES = (
    "memory.max", "memory.high", "memory.current", "memory.peak",
    "memory.events", "memory.events.local", "memory.swap.max",
)


def rss_tree(root):
    """Use known PPids; task/*/children may omit live children in sandboxes."""
    page_kib = os.sysconf("SC_PAGE_SIZE") // 1024
    children = defaultdict(list)
    resident = {}
    for entry in Path("/proc").iterdir():
        if not entry.name.isdecimal():
            continue
        try:
            fields = (entry / "stat").read_text().rsplit(")", 1)[1].split()
            pid = int(entry.name)
            ppid = int(fields[1])
            resident[pid] = int(fields[21]) * page_kib
            children[ppid].append(pid)
        except (OSError, ValueError, IndexError):
            continue
    pending = [root]
    seen = {root}
    while pending:
        for child in children[pending.pop()]:
            if child not in seen:
                pending.append(child)
                seen.add(child)
    return resident.get(root, 0), sum(resident.get(pid, 0) for pid in seen), len(seen) - 1


def memory_cgroup():
    try:
        mount = next(line for line in Path("/proc/self/mountinfo").read_text().splitlines()
                     if " - cgroup2 " in line)
        root, target = map(Path, mount.split()[3:5])
        cgroup = next(line[3:] for line in Path("/proc/self/cgroup").read_text().splitlines()
                      if line.startswith("0::"))
        relative = Path(cgroup).relative_to(root)
    except (OSError, StopIteration, ValueError):
        return {"available": False}
    directory = target / relative
    values = {}
    for key in MEMORY_FILES:
        try:
            values[key] = (directory / key).read_text().strip()
        except OSError:
            continue
    return {"available": bool(values), **values}


def sqlite_sizes(progress):
    try:
        with progress.open(encoding="utf-8") as stream:
            first = json.loads(stream.readline())
        directory = Path(first["directory"])
    except (OSError, ValueError, KeyError):
        return {}
    # Do NOT access SQLite, acquire its locks or follow symbolic links.
    if not directory.name.startswith(("gen2-native-year-", "generated-multi-seasons-")):
        return {}
    sizes = {}
    for file in directory.glob("*.sqlite*"):
        try:
            if not file.is_symlink() and file.is_file():
                sizes[file.name] = file.stat().st_size
        except FileNotFoundError:
            continue
    return sizes


def mem_available():
    return next(int(line.split()[1]) for line in Path("/proc/meminfo").read_text().splitlines()
                if line.startswith("MemAvailable:"))


def supervise(command, *, progress, trace, log):
    started = time.monotonic()
    with trace.open("x", encoding="utf-8") as measurement, log.open("xb") as output:
        def record(**fields):
            print(json.dumps({"elapsed_s": round(time.monotonic() - started, 3), **fields}),
                  file=measurement, flush=True)

        record(stage="start", cgroup=memory_cgroup(), mem_available_kib=mem_available())
        with subprocess.Popen(command, stdout=output, stderr=subprocess.STDOUT) as child:
            while child.poll() is None:
                root, total, descendants = rss_tree(child.pid)
                record(stage="sample", root_rss_kib=root, tree_rss_kib=total,
                       descendants=descendants, mem_available_kib=mem_available(),
                       sqlite=sqlite_sizes(progress), cgroup=memory_cgroup())
                time.sleep(0.25)
            used = resource.getrusage(resource.RUSAGE_CHILDREN)
            record(stage="exit", process_exit=child.returncode,
                   signal=-child.returncode if child.returncode < 0 else None,
                   sqlite=sqlite_sizes(progress), cgroup=memory_cgroup(),
                   reaped_cpu_s=round(used.ru_utime + used.ru_stime, 6),
                   max_reaped_child_rss_kib=used.ru_maxrss,
                   io_block_inputs=used.ru_inblock, io_block_outputs=used.ru_oublock)
        return child.returncode


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--progress", required=True, type=Path)
    parser.add_argument("--trace", required=True, type=Path)
    parser.add_argument("--log", required=True, type=Path)
    parser.add_argument("command", nargs=argparse.REMAINDER)
    args = parser.parse_args()
    command = args.command[1:] if args.command[:1] == ["--"] else args.command
    if not command or os.name != "posix" or not Path("/proc/self/status").exists():
        parser.error("Provide a Linux campaign command after --")
    code = supervise(command, progress=args.progress, trace=args.trace, log=args.log)
    raise SystemExit(128 - code if code < 0 else code)


if __name__ == "__main__":
    main()
