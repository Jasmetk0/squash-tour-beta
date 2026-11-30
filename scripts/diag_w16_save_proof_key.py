"""Diagnostic launcher: why does the W16 Save miss the post-command proof?

Installs read-only observers, then runs the #1945 reproduction CLI
(``REPRO_SCRIPT`` = its ``scripts/repro_w16_draw_save.py``) in this process. Observers never change a value or a decision: they record per-component
canonical hashes of (a) every payload the native Working context proves and
remembers and (b) the payload a manual Tour Save hashes into proof_key, plus a
bounded structural diff of the differing components. With
``DIAG_REPLAY_PROBE=1`` the Save's complete replay additionally runs on shallow
variants (key-access trace, trigger component garbage/absent) to show which
components the replay reads. ``DIAG_OUT`` receives the record. Diagnostic only;
never part of pytest or CI. See docs/NATIVE_DRAW_SAVE_W16_PROOF_REUSE_V1.md.
"""
from __future__ import annotations

import json
import os
import runpy
import sys
import threading
import time
from pathlib import Path

REPRO = Path(os.environ["REPRO_SCRIPT"]).resolve()
RECORD: dict = {"context": [], "save": []}
_LAST_CONTEXT_PAYLOAD: dict = {}
_LOCK = threading.Lock()


def _hash(value):
    from beta_engine.domain.run_packages import canonical_hash

    return canonical_hash(value)


def breakdown(payload: dict) -> dict:
    out = {}
    for key, value in payload.items():
        if key == "content":
            continue
        out[key] = _hash(value)
    for key, value in payload.get("content", {}).items():
        out["content." + key] = _hash(value)
    return out


def deep_diff(a, b, path="", out=None, limit=25):
    out = [] if out is None else out
    if len(out) >= limit:
        return out
    if type(a) is not type(b):
        out.append({"path": path, "context": _short(a), "save": _short(b), "kind": "type"})
        return out
    if isinstance(a, dict):
        for key in sorted(set(a) | set(b), key=str):
            if key not in a:
                out.append({"path": f"{path}.{key}", "kind": "only_in_save", "save": _short(b[key])})
            elif key not in b:
                out.append({"path": f"{path}.{key}", "kind": "only_in_context", "context": _short(a[key])})
            elif a[key] != b[key]:
                deep_diff(a[key], b[key], f"{path}.{key}", out, limit)
            if len(out) >= limit:
                break
        return out
    if isinstance(a, list):
        if len(a) != len(b):
            out.append({"path": path, "kind": "length", "context": len(a), "save": len(b)})
        for index, (x, y) in enumerate(zip(a, b)):
            if x != y:
                deep_diff(x, y, f"{path}[{index}]", out, limit)
            if len(out) >= limit:
                break
        return out
    out.append({"path": path, "kind": "value", "context": _short(a), "save": _short(b)})
    return out


def _short(value, n=240):
    text = json.dumps(value, sort_keys=True, default=str)
    return text if len(text) <= n else text[:n] + f"...(+{len(text) - n})"


class TracingContent(dict):
    """content dict that records which component keys a replay reads."""

    def __init__(self, *args, log, **kwargs):
        super().__init__(*args, **kwargs)
        self._log = log

    def __getitem__(self, key):
        self._log.setdefault("getitem", set()).add(key)
        return super().__getitem__(key)

    def get(self, key, default=None):
        self._log.setdefault("get", set()).add(key)
        return super().get(key, default)

    def __contains__(self, key):
        self._log.setdefault("contains", set()).add(key)
        return super().__contains__(key)

    def __iter__(self):
        self._log["iterated"] = self._log.get("iterated", 0) + 1
        return super().__iter__()

    def items(self):
        self._log["items"] = self._log.get("items", 0) + 1
        return super().items()

    def values(self):
        self._log["values"] = self._log.get("values", 0) + 1
        return super().values()

    def keys(self):
        self._log["keys"] = self._log.get("keys", 0) + 1
        return super().keys()

    def copy(self):
        self._log["copy"] = self._log.get("copy", 0) + 1
        return dict(super().items())


def replay_probe(original_replay, payload, args, kwargs):
    """Run the replay twice more on shallow variants; never touches ``payload``."""
    out = {}
    log: dict = {}
    traced = {**payload, "content": TracingContent(payload["content"], log=log)}
    t0 = time.perf_counter()
    try:
        result = original_replay(traced, *args, **kwargs)
        out["traced"] = {"ok": True, "result_type": type(result).__name__}
        baseline = result
    except Exception as exc:  # noqa: BLE001
        out["traced"] = {"ok": False, "error": repr(exc)[:400]}
        baseline = None
    out["traced"]["wall_s"] = time.perf_counter() - t0
    out["reads"] = {k: (sorted(v) if isinstance(v, set) else v) for k, v in log.items()}
    for label, value in (("triggers_garbage", {"garbage": True}),
                         ("triggers_absent", None)):
        content = dict(payload["content"])
        if value is None:
            content.pop("player_tour_entry_triggers", None)
        else:
            content["player_tour_entry_triggers"] = value
        variant = {**payload, "content": content}
        t0 = time.perf_counter()
        try:
            result = original_replay(variant, *args, **kwargs)
            out[label] = {"ok": True, "result_equal_to_traced": result == baseline}
        except Exception as exc:  # noqa: BLE001
            out[label] = {"ok": False, "error": repr(exc)[:400]}
        out[label]["wall_s"] = time.perf_counter() - t0
    return out


def install():
    import beta_engine.application.calendar_native_tour_context as ctx_module
    import beta_engine.infrastructure.db.repositories as repositories

    original_signature = ctx_module.working_proof_signature

    def observed_signature(revision, payload):
        signature = original_signature(revision, payload)
        t0 = time.perf_counter()
        row = {"at": time.perf_counter(), "thread": threading.current_thread().name,
               "signature": list(signature), "components": breakdown(payload)}
        row["observer_s"] = time.perf_counter() - t0
        with _LOCK:
            RECORD["context"].append(row)
            _LAST_CONTEXT_PAYLOAD["payload"] = payload  # reference only, never mutated
        print("DIAG context signature", signature[1][:16], file=sys.stderr, flush=True)
        return signature

    ctx_module.working_proof_signature = observed_signature

    original_replay = repositories.load_saved_calendar_sources

    def observed_replay(payload, *args, **kwargs):
        caller = sys._getframe(1).f_code.co_name
        if caller == "save_viewer_branch_selection_atomically":
            repository = sys._getframe(1).f_locals.get("self")
            state = sys._getframe(1).f_locals.get("state")
            components = breakdown(payload)
            with _LOCK:
                contexts = list(RECORD["context"])
                context_payload = _LAST_CONTEXT_PAYLOAD.get("payload")
            last = contexts[-1] if contexts else None
            differing = sorted(k for k in set(components) | set(last["components"] if last else {})
                               if last is None or components.get(k) != last["components"].get(k))
            cache = dict(getattr(repository, "_global_working_proofs", {}))
            row = {"at": time.perf_counter(), "thread": threading.current_thread().name,
                   "saved_head_revision_id": state.saved_head_revision_id,
                   "proof_key": [state.saved_head_revision_id, _hash(payload)],
                   "cache_keys": [list(k) for k in cache],
                   "differing_components_vs_last_context": differing,
                   "components": components}
            if context_payload is not None:
                diffs = {}
                for key in differing:
                    if key.startswith("content."):
                        name = key[len("content."):]
                        a = context_payload.get("content", {}).get(name, "<absent>")
                        b = payload.get("content", {}).get(name, "<absent>")
                    else:
                        a, b = context_payload.get(key, "<absent>"), payload.get(key, "<absent>")
                    diffs[key] = deep_diff(a, b, key)
                row["diff"] = diffs
            if os.environ.get("DIAG_REPLAY_PROBE"):
                row["probe"] = replay_probe(original_replay, payload, args, kwargs)
            with _LOCK:
                RECORD["save"].append(row)
            print("DIAG save differing", differing, file=sys.stderr, flush=True)
        return original_replay(payload, *args, **kwargs)

    repositories.load_saved_calendar_sources = observed_replay


def main():
    out = Path(os.environ["DIAG_OUT"])
    install()
    sys.argv = [str(REPRO), *sys.argv[1:]]
    try:
        runpy.run_path(str(REPRO), run_name="__main__")
    finally:
        out.write_text(json.dumps(RECORD, indent=2) + "\n")


if __name__ == "__main__":
    main()
