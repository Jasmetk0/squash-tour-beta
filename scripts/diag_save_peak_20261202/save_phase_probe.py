"""Diagnostic-only Save phase probe (never part of production).

Each mark() records wall/thread-CPU time and kernel memory counters, then
resets the kernel peak-RSS counter (``/proc/self/clear_refs`` value 5). The
VmHWM read at the NEXT mark is therefore the exact peak process RSS reached
between the two marks (kernel accounting, no sampling gap). The probe holds no
references to application objects. ``SAVE_PROBE_DETAIL=1`` additionally reads
glibc mallinfo2 and pymalloc block counts (slower; attribution runs only).
"""
from __future__ import annotations

import ctypes
import json
import os
import sys
import time

_DETAIL = os.environ.get("SAVE_PROBE_DETAIL") == "1"
_ACTIVE = False
_SEQ = 0
_STATUS_KEYS = ("VmRSS", "VmHWM", "RssAnon", "RssFile", "RssShmem")
_SMAPS_KEYS = ("Rss", "Pss", "Pss_Anon", "Pss_File", "Anonymous", "Private_Dirty")


class _MallInfo2(ctypes.Structure):
    _fields_ = [(name, ctypes.c_size_t) for name in (
        "arena", "ordblks", "smblks", "hblks", "hblkhd", "usmblks",
        "fsmblks", "uordblks", "fordblks", "keepcost")]


try:
    _libc = ctypes.CDLL("libc.so.6")
    _libc.mallinfo2.restype = _MallInfo2
except (OSError, AttributeError):  # pragma: no cover - diagnostic host only
    _libc = None


def _status():
    out = {}
    with open("/proc/self/status") as handle:
        for line in handle:
            key, _, rest = line.partition(":")
            if key in _STATUS_KEYS:
                out[key] = int(rest.split()[0])
    return out


def _smaps():
    out = {}
    with open("/proc/self/smaps_rollup") as handle:
        for line in handle:
            key, _, rest = line.partition(":")
            if key in _SMAPS_KEYS:
                out[key] = int(rest.split()[0])
    return out


def _reset_peak():
    with open("/proc/self/clear_refs", "w") as handle:
        handle.write("5")


_ARMED = True


def arm(flag):
    """Probe only Saves issued while armed (a scenario's preparation Saves are not)."""
    global _ARMED
    _ARMED = bool(flag)


def begin(label="request"):
    """Start a probed Save request: reset the kernel peak at its entry."""
    global _ACTIVE, _SEQ
    if not _ARMED:
        return
    _ACTIVE = True
    _SEQ = 0
    mark("begin:" + label)


def end(label="request"):
    global _ACTIVE
    if _ACTIVE:
        mark("end:" + label)
    _ACTIVE = False


def mark(label, **extra):
    """Record one phase boundary; returns immediately when no Save is probed."""
    global _SEQ
    if not _ACTIVE:
        return
    started = time.perf_counter_ns()
    row = {
        "seq": _SEQ, "label": label, "pid": os.getpid(),
        "monotonic_ns": time.monotonic_ns(), "thread_cpu_ns": time.thread_time_ns(),
        "status": _status(), "smaps": _smaps(),
    }
    if _DETAIL:
        row["pymalloc_blocks"] = sys.getallocatedblocks()
        if _libc is not None:
            info = _libc.mallinfo2()
            row["mallinfo2"] = {name: getattr(info, name) for name, _ in _MallInfo2._fields_}
    if extra:
        row["extra"] = extra
    _reset_peak()
    row["probe_ns"] = time.perf_counter_ns() - started
    _SEQ += 1
    print("SAVE_PHASE " + json.dumps(row, separators=(",", ":")), flush=True)


# ---------------------------------------------------------------------------
# Attribution-only census of large text objects (SAVE_PROBE_CENSUS=label,...)
# ---------------------------------------------------------------------------
_CENSUS_LABELS = frozenset(filter(None, os.environ.get("SAVE_PROBE_CENSUS", "").split(",")))
_LARGE = 8 * 1024 * 1024


def _short(value):
    if isinstance(value, (str, int, float, bool)) or value is None:
        text = repr(value)
    elif isinstance(value, tuple):
        text = "(" + ",".join(_short(v) for v in value[:6]) + ")"
    else:
        text = "<" + type(value).__name__ + ">"
    return text[:90]


def census(label):
    import gc
    from beta_engine.infrastructure.db import canonical_text, native_fork_runtime_state as nfs
    from beta_engine.infrastructure.db.models import BranchSavedRevisionModel

    started = time.perf_counter()
    found = {}
    seen = set()
    skipped = []

    def record(obj, path):
        entry = found.get(id(obj))
        if entry is None:
            entry = found[id(obj)] = {"type": type(obj).__name__, "len": len(obj),
                                      "hash": hash(bytes(obj)) if type(obj) is bytearray else hash(obj),
                                      "paths": [], "_obj": obj}
        if len(entry["paths"]) < 6:
            entry["paths"].append(path)
        entry["path_count"] = entry.get("path_count", 0) + 1

    def visit(obj, path, depth):
        if isinstance(obj, (str, bytes, bytearray)):
            if len(obj) >= _LARGE:
                record(obj, path)
            return
        if depth > 9 or id(obj) in seen:
            return
        kind = type(obj)
        if kind in (int, float, bool, type(None)) or isinstance(obj, (type, type(sys))):
            return
        seen.add(id(obj))
        if isinstance(obj, dict):
            if len(obj) > 300000:
                skipped.append((path, len(obj))); return
            for key, value in obj.items():
                visit(value, path + "/" + _short(key), depth + 1)
                if isinstance(key, (str, bytes)) and len(key) >= _LARGE:
                    record(key, path + "/<key>")
        elif isinstance(obj, (list, tuple, set, frozenset)):
            if len(obj) > 300000:
                skipped.append((path, len(obj))); return
            for index, value in enumerate(obj):
                visit(value, f"{path}[{index}]", depth + 1)
        elif isinstance(obj, BranchSavedRevisionModel):
            state = obj.__dict__
            for name in ("payload_json", "change_summary_json"):
                if name in state:
                    visit(state[name], f"{path}<rev seq={state.get('sequence')} id={state.get('revision_id')}>.{name}", depth + 1)
        elif hasattr(obj, "__dict__") and not callable(obj):
            for name, value in vars(obj).items():
                if not name.startswith("_sa_"):
                    visit(value, f"{path}.{name}", depth + 1)
        elif hasattr(type(obj), "__slots__"):
            for name in type(obj).__slots__:
                if name not in ("layout", "__weakref__") and hasattr(obj, name):
                    visit(getattr(obj, name), f"{path}.{name}", depth + 1)

    memo = nfs._proofs.get()
    sessions = []
    if memo is not None:
        for key in memo:
            if isinstance(key, tuple) and len(key) == 2 and key[0] == "native_dependency_physical_rows":
                sessions.append(key[1])
        visit(memo, "proof_memo", 0)
    visit(canonical_text._operation_proofs.get(), "operation_proofs", 0)
    visit(canonical_text.PROOFS._entries, "process_proofs", 0)
    for number, session in enumerate(sessions):
        for instance in list(session.identity_map.values()):
            visit(instance, f"session{number}.identity_map", 0)
    rows = []
    referrer_budget = 16 if label.endswith("!") or label in _REFERRER_LABELS else 0
    for entry in sorted(found.values(), key=lambda e: -e["len"]):
        obj = entry.pop("_obj")
        # Only the local name and the getrefcount argument remain from the walk.
        entry["refcount"] = sys.getrefcount(obj) - 2
        entry["hidden_refs"] = entry["refcount"] - entry["path_count"]
        if referrer_budget and entry["hidden_refs"] > 0:
            referrer_budget -= 1
            entry["referrer_types"] = sorted(type(r).__name__ for r in gc.get_referrers(obj))[:20]
        rows.append(entry)
        del obj
    found.clear()
    total = sum(e["len"] for e in rows)
    print("SAVE_CENSUS " + json.dumps({
        "label": label, "seconds": time.perf_counter() - started, "objects": rows,
        "total_large_bytes": total, "skipped_large_containers": skipped[:20],
        "sessions": len(sessions),
    }, separators=(",", ":")), flush=True)


_REFERRER_LABELS = frozenset(filter(None, os.environ.get("SAVE_PROBE_REFERRERS", "").split(",")))
_original_mark = mark


def mark(label, **extra):  # noqa: F811 - attribution wrapper
    if _ACTIVE and label in _CENSUS_LABELS:
        census(label)
    _original_mark(label, **extra)
