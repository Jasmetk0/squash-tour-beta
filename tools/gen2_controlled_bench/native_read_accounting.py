"""Private Linux process accounting for a benchmark-owned server group."""

from pathlib import Path


PROC = Path("/proc")
IO_FIELDS = frozenset({"rchar", "wchar", "syscr", "syscw", "read_bytes", "write_bytes", "cancelled_write_bytes"})


def read_io(pid):
    try:
        text = (PROC / str(pid) / "io").read_text()
        fields = {key: int(value) for key, value in (line.split(":", 1) for line in text.splitlines())}
        return fields if IO_FIELDS <= fields.keys() else None
    except (OSError, ValueError):
        return None


def delta_io(first, last):
    if first is None or last is None:
        return None
    delta = {key: last[key] - first[key] for key in sorted(IO_FIELDS)}
    return delta if all(value >= 0 for value in delta.values()) else None


def group_rss(root):
    """Sample summed VmRSS for the private session rooted at the owned server.

    Enumerating a private group avoids relying on the optional kernel task
    children list. RSS sums include shared pages and auxiliary processes, e.g.
    Python's resource tracker. Neither a missing worker nor a partial stat
    read counts as a zero-memory observation.
    """
    all_rss = {}
    for entry in PROC.iterdir():
        if not entry.name.isascii() or not entry.name.isdecimal():
            continue
        try:
            # From state onward: parent, pgrp and session are fields 2–4.
            tail = (entry / "stat").read_text().rsplit(")", 1)[1].split()
            if int(tail[2]) != root or int(tail[3]) != root or tail[0] == "Z":
                continue
            rss = next(line for line in (entry / "status").read_text().splitlines() if line.startswith("VmRSS:"))
            all_rss[int(entry.name)] = int(rss.split()[1])
        except (OSError, ValueError, IndexError, StopIteration):
            continue
    parent = all_rss.get(root)
    if parent is None:
        return None
    return parent, sum(all_rss.values()), len(all_rss) - 1
