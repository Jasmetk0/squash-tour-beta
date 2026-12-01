"""Linux-only guard for diagnostic processes, not the production HTTP timeout.

The HTTP server and client run in the same interpreter (ApiServer thread).
Record VmRSS/VmHWM and host MemAvailable even when the child never completes.
Stop before exhausting runner memory. A guard stop is not proof of OOM.
"""
import argparse
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time


def kib_fields(path, fields):
    try:
        lines = Path(path).read_text().splitlines()
    except (OSError, ProcessLookupError):
        return {}
    values = {}
    for line in lines:
        name, _, rest = line.partition(":")
        if name in fields:
            values[name] = int(rest.split()[0])
    return values


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--max-rss-mib", type=int, default=5632)
    parser.add_argument("--max-seconds", type=int, default=240)
    parser.add_argument("command", nargs=argparse.REMAINDER)
    args = parser.parse_args()
    command = args.command
    if command and command[0] == "--":
        command = command[1:]
    if not command:
        parser.error("child command required")
    start = time.monotonic()
    env = dict(os.environ, COLD_LAUNCH_NS=str(time.monotonic_ns()))
    child = subprocess.Popen(command, env=env, start_new_session=True)
    stop_reason = None
    peak = 0
    last_print = -10.0
    with args.out.open("w", buffering=1) as stream:
        try:
            while child.poll() is None:
                elapsed = time.monotonic() - start
                mem = kib_fields(f"/proc/{child.pid}/status", {"VmRSS","VmHWM"})
                host = kib_fields("/proc/meminfo", {"MemAvailable","MemTotal"})
                peak = max(peak, mem.get("VmHWM",0), mem.get("VmRSS",0))
                row = {"elapsed_s": round(elapsed,3), "pid":child.pid,
                       "process_kib":mem, "host_kib":host}
                stream.write(json.dumps(row)+"\n")
                if elapsed-last_print >= 10:
                    print("COLD_GUARD_SAMPLE",json.dumps(row),flush=True)
                    last_print = elapsed
                if peak >= args.max_rss_mib*1024:
                    stop_reason = "process_rss_guard"
                elif host.get("MemAvailable", 2**60) < 1536*1024:
                    stop_reason = "host_available_guard"
                elif elapsed >= args.max_seconds:
                    stop_reason = "diagnostic_time_guard"
                if stop_reason:
                    print("COLD_GUARD_STOP",json.dumps({"reason":stop_reason,**row}),flush=True)
                    os.killpg(child.pid,signal.SIGTERM)
                    try:
                        child.wait(timeout=5)
                    except subprocess.TimeoutExpired:
                        os.killpg(child.pid,signal.SIGKILL)
                        child.wait()
                    break
                time.sleep(0.25)
        finally:
            if child.poll() is None:
                os.killpg(child.pid,signal.SIGKILL)
                child.wait()
    summary = {"stop_reason":stop_reason,"child_exit":child.returncode,
               "peak_sampled_kib":peak,"max_rss_mib":args.max_rss_mib,
               "max_seconds":args.max_seconds,
               "elapsed_s":round(time.monotonic()-start,3)}
    args.out.with_suffix(".summary.json").write_text(json.dumps(summary,indent=2))
    print("COLD_GUARD_RESULT",json.dumps(summary),flush=True)
    return 86 if stop_reason else (child.returncode if child.returncode >= 0 else 128-child.returncode)


if __name__ == "__main__":
    sys.exit(main())
