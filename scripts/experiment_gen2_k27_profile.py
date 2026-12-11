"""EXPERIMENT — DO NOT MERGE. Attribute one real L5 week on a disposable copy.

Run this same script with PYTHONPATH pointing at either tree. Diagnostic only:
split the mixed window SQL query by component, instrument the active validators
and count Python objects separately from the uninstrumented timing experiment.
"""

from __future__ import annotations

import argparse
import contextlib
import hashlib
import io
import json
import os
import shutil
import sys
import tempfile
import time
from collections import Counter
from pathlib import Path
from unittest.mock import patch

from experiment_gen2_season import _Driver, _rss


def graph_bytes(*roots):
    """Approximate reachable Python bytes, count shared identities once.

    Includes models, containers, scalar values and payload copies, excludes
    classes, class attributes, interpreter pools and native allocator slack.
    """
    import gc

    seen, todo, total = set(), list(roots), 0
    while todo:
        value = todo.pop()
        if id(value) in seen or isinstance(value, type):
            continue
        seen.add(id(value))
        total += sys.getsizeof(value)
        if isinstance(value, (tuple, list, dict, set, frozenset)) or hasattr(value, "model_dump"):
            todo.extend(gc.get_referents(value))
    return total


class Attribution:
    def __init__(self):
        self.wall = Counter()
        self.calls = Counter()
        self.raw_bytes = Counter()
        self.by_digest = {}

    @contextlib.contextmanager
    def measure(self, key):
        start = time.perf_counter()
        try:
            yield
        finally:
            self.wall[key] += time.perf_counter() - start
            self.calls[key] += 1

    def snapshot(self):
        data = {"seconds": dict(self.wall), "calls": dict(self.calls), "bytes": dict(self.raw_bytes)}
        self.wall.clear()
        self.calls.clear()
        self.raw_bytes.clear()
        return data

    @contextlib.contextmanager
    def instrument(self):
        from beta_engine.domain.players import calendar_native_ranking_bridge as bridge
        from beta_engine.domain.tournaments import calendar_global_slots as slots
        from beta_engine.domain.tournaments import calendar_native_tour_week as week
        from beta_engine.experiment_gen2.l2 import HEALTH_KEY, LIFECYCLE_KEY
        from beta_engine.experiment_gen2.runtime_l5 import L5Runtime, L5Store

        header, get, batch = L5Store.read_header, L5Store.get_blob, L5Store.get_blobs
        decode, sync = L5Runtime._decode_list, L5Runtime._set_window
        scope, loads = L5Runtime._l5_patches, json.loads
        manifests, texts = {}, {}

        def read_header(store, *args):
            h = header(store, *args)
            manifests.update({h["components"][LIFECYCLE_KEY]: "lifecycle.states",
                              h["components"][HEALTH_KEY]: "health.states"})
            return h

        def get_blob(store, digest):
            if digest not in manifests:
                return get(store, digest)
            name = manifests[digest]
            with self.measure(name + ".manifest"):
                result = get(store, digest)
                for d in loads(result)["seqs"][name]["window"]:
                    self.by_digest[d] = name
                return result

        def get_blobs(store, digests):
            other, grouped, result = [], {}, {}
            for d in digests:
                name = self.by_digest.get(d)
                if name:
                    grouped.setdefault(name, []).append(d)
                else:
                    other.append(d)
            for name, group in grouped.items():
                with self.measure(name + ".sql_inflate_sha"):
                    values = batch(store, group)
                self.raw_bytes[name] += sum(len(s.encode()) for s in values.values())
                texts.update({id(s): name for s in values.values()})
                result.update(values)
            result.update(batch(store, other))
            return result

        def decode_list(rt, part, blobs, name):
            with self.measure(name + ".strict_decode"):
                return decode(rt, part, blobs, name)

        def copy_payload(text, *args, **kwargs):
            # Also runs for schema dispatch. Count just the separate payload copy.
            name = texts.get(id(text))
            if name and (sys._getframe(1).f_code is L5Runtime._decode.__code__ or (
                sys._getframe(1).f_code.co_name == "<listcomp>" and
                sys._getframe(2).f_code is L5Runtime._decode.__code__
            )):
                with self.measure(name + ".payload_json"):
                    return loads(text, *args, **kwargs)
            return loads(text, *args, **kwargs)

        def set_window(rt, name, objects):
            if name in ("lifecycle.states", "health.states"):
                with self.measure(name + ".sync"):
                    return sync(rt, name, objects)
            return sync(rt, name, objects)

        def timed(stack, module, attr, key):
            original = getattr(module, attr)

            def wrapped(*args, **kwargs):
                with self.measure(key):
                    return original(*args, **kwargs)
            stack.enter_context(patch.object(module, attr, wrapped))

        @contextlib.contextmanager
        def step(rt):
            with scope(rt), contextlib.ExitStack() as active:
                timed(active, week, "prepare_native_health_history", "health_validate_carry")
                timed(active, bridge, "verify_calendar_native_birth_history", "birth_validate_proof")
                timed(active, week, "calculate_native_ranking_from_signed_lifecycle", "ranking_incl_birth")
                timed(active, slots, "calculate_match", "match")
                canonical = week.canonical_hash

                def measure_hash(value):
                    if isinstance(value, list):
                        with self.measure("health_list_hash"):
                            return canonical(value)
                    return canonical(value)

                active.enter_context(patch.object(week, "canonical_hash", measure_hash))
                yield

        with (patch.object(L5Store, "read_header", read_header), patch.object(L5Store, "get_blob", get_blob),
              patch.object(L5Store, "get_blobs", get_blobs), patch.object(L5Runtime, "_decode_list", decode_list),
              patch.object(L5Runtime, "_set_window", set_window), patch.object(json, "loads", copy_payload),
              patch.object(L5Runtime, "_l5_patches", step)):
            yield


def profile(args):
    from beta_engine.experiment_gen2.l2 import HEALTH_KEY, LIFECYCLE_KEY

    timer = Attribution()
    log = io.StringIO()
    with tempfile.TemporaryDirectory() as tmp:
        if Path(str(args.input) + "-wal").exists():
            raise ValueError("Close and checkpoint the fixture first")
        args.store = shutil.copyfile(args.input, Path(tmp) / "week.sqlite")
        with args.input.open("rb") as src:
            sha = hashlib.file_digest(src, "sha256").hexdigest()
        with timer.instrument():
            with timer.measure("open_incl_driver"):
                driver = _Driver(args, log)
            rt = driver.rt
            opening = timer.snapshot()
            rss = _rss()
            states = [rt.payload["content"][k]["states"] for k in (LIFECYCLE_KEY, HEALTH_KEY)]
            graphs = {"lifecycle": graph_bytes(rt._saved_life), "health": graph_bytes(rt._saved_health),
                      "payload": graph_bytes(states), "combined": graph_bytes(*states, rt._saved_life, rt._saved_health)}
            counts = [len(rt._saved_life), len(rt._saved_health)]
            with timer.measure("week_incl_save"):
                week = driver.play_week()
            if week is None:
                raise RuntimeError("Week blocked")
            result = timer.snapshot()
            rt.close()
            driver.store.close()
    records = [json.loads(line) for line in log.getvalue().splitlines()]
    result["seconds"]["save"] = sum(rec.get("save", 0) for rec in records)
    result["seconds"]["ranking_excl_birth"] = (
        result["seconds"]["ranking_incl_birth"] - result["seconds"]["birth_validate_proof"]
    )
    return {"input_sha256": sha, "start": [week["season_index"], week["week"]], "window": counts,
            "open": opening, "open_memory_kib": rss, "reachable_bytes": graphs, "week": result,
            "end_memory_kib": _rss(), "checkpoint": rt.cp_fp}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("--editions", type=int, default=2)
    parser.add_argument("--size", type=int, default=4)
    if os.getenv("G2_L5") != "1" or int(os.getenv("G2_PARALLEL", "0")):
        parser.error("Use G2_L5=1 and sequential matches for attribution")
    print(json.dumps(profile(parser.parse_args())))
