"""Optional per-process Linux memory readings for the private W52 driver."""
import json
from pathlib import Path
import sys


def _memory_kib(status):
    keys = {"VmRSS:": "rss_kib", "VmHWM:": "peak_kib", "VmSwap:": "swap_kib"}
    sample = {}
    for line in status.splitlines():
        fields = line.split()
        if len(fields) == 3 and fields[0] in keys and fields[1].isdigit() and fields[2] == "kB":
            sample[keys[fields[0]]] = int(fields[1])
    return sample


def report_memory(phase, week, pid="self"):
    if not sys.platform.startswith("linux"):
        return
    try:
        # Only the current process or the disposable server launched by this driver.
        status = Path(f"/proc/{pid}/status").read_text(encoding="ascii", errors="replace")
    except OSError:
        return
    sample = _memory_kib(status)
    if sample:
        print("ATP_MEMORY", json.dumps(dict(phase=phase, week=week, **sample), sort_keys=True),
              file=sys.stderr, flush=True)
