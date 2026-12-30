"""Disposable L5 command probe. Use as a subprocess. Never open an existing career."""
from __future__ import annotations

import json
import os
from collections import Counter
from contextlib import ExitStack, closing
from functools import wraps
from hashlib import sha256
from pathlib import Path
from time import perf_counter_ns
from unittest.mock import patch


def configure():
    # Keep the Y comparator and command grammar, execute I1 engine code.
    for key in list(os.environ):
        if key.startswith(("G2_", "SQUASH_GEN2_")):
            del os.environ[key]
    os.environ.update(SQUASH_GEN2_PROFILE="off", SQUASH_GEN2_CPP_CANONICAL="off",
                      SQUASH_GEN2_MATCH_WORKERS="0", BETA_ENGINE_MATCH_WORKERS="0")
    from beta_engine.experiment_gen2.internal import configure_internal_runtime
    configure_internal_runtime()


class Probe:
    def __init__(self):
        self.wall = Counter()
        self.per_command = {}
        self.calls = Counter()
        self.inputs = []
        self.snapshots = []
        self.adoptions = []

    def measure(self, key, fn, observe=None):
        @wraps(fn)
        def timed(*args, **kw):
            t = perf_counter_ns()
            result = fn(*args, **kw)
            self.wall[key] += perf_counter_ns() - t
            self.calls[key] += 1
            if observe is not None:
                observe(kw, result)
            return result
        return timed

    def install(self, stack, variant):
        from beta_engine.domain.players import calendar_native_ranking_bridge as bridge
        from beta_engine.domain.rankings import calendar_official as official
        from beta_engine.domain.tournaments import calendar_native_tour_week as week
        from beta_engine.experiment_gen2.runtime_l5 import L5Runtime
        from .inputs import pack
        from .reference import canonical
        from .variants import resolve

        fn = resolve(variant)
        if variant == "native":
            from . import native
            if not native.available():
                raise RuntimeError("native build required for native evidence")
            stack.enter_context(patch.object(native, "_strict", self.measure("strict_proof", native._strict)))

        def snapshot(kw, value):
            if variant == "ledger":
                self.calls["ledger_" + fn.reason] += 1
            self.inputs.append(pack(kw))
            self.snapshots.append(canonical(value))

        def proof(kw, pair):
            self.adoptions.append([canonical(model).decode() for model in pair])

        # Outside L5's own context so its K-22 composition still sees the complete call.
        method = "calculate_calendar_official_ranking"
        stack.enter_context(patch.object(official, method, self.measure("pure", fn, snapshot)))
        for module, name, key, observer in (
            (week, "calculate_native_ranking_from_signed_lifecycle", "bridge", proof),
            (bridge, "result_source_fingerprints", "receipts", None),
            (bridge, "native_ranking_players", "players", None),
            (bridge, "validate_previous_ranking_owner", "owner", None),
            (L5Runtime, "ranking_input", "k22", None),
            (L5Runtime, "ranking_results", "source", None),
        ):
            stack.enter_context(patch.object(module, name, self.measure(key, getattr(module, name), observer)))


def play(folder, variant, width, players=8, short=False):
    from .__main__ import check_engine
    check_engine()
    configure()
    from experiments.phase2_y_differential.worker import Cup
    from experiments.phase2_y_differential.compare import Trace, digest
    from experiments.phase2_y_differential.scenario import CHAIN

    ops = list(CHAIN[:3] if short else CHAIN)
    if width == 4 and not short:
        ops.append("season-transition")
    ops.append("reopen")
    case = dict(version=1, seed=802, weeks=width, players=players,
                rng="logical-week.v2", operations=ops)
    folder.mkdir()
    probe = Probe()
    timings = {}
    with (ExitStack() as stack, closing(Cup(folder / "lab.sqlite", case)) as cup,
          Trace(folder / "trace", digest(case), byte_limit=128 << 20) as trace):
        probe.install(stack, variant)
        for i, op in enumerate(ops):
            current = probe.wall.copy()
            probe.adoptions.clear()
            probe.snapshots.clear()
            start = perf_counter_ns()
            reply = cup.apply(op, i, None)
            timings[op] = perf_counter_ns() - start
            probe.per_command[op] = dict(probe.wall - current)
            frame = cup.capture(op, reply)
            frame["proofs"] = probe.adoptions
            frame["candidates"] = [s.decode() for s in probe.snapshots]
            trace.add(op, frame)
        if variant == "native" and probe.calls["strict_proof"] != probe.calls["pure"]:
            raise AssertionError("native declined a ranking")
        if not probe.inputs or not probe.calls["bridge"] or not probe.calls["k22"]:
            raise AssertionError("instrumentation missed the real ranking path")
        for i, data in enumerate(probe.inputs):
            (folder / f"case{i}.json").write_bytes(data)
        return dict(case=case, variant=variant, ns=timings, inclusive_ns=dict(probe.wall),
                    per_command_ns=probe.per_command, calls=dict(probe.calls), matches=cup.matches, rallies=cup.rallies,
                    head_root=cup.rt.head_root, ranking=cup.rt.state.rankings[-1].fingerprint,
                    inputs=[sha256(data).hexdigest() for data in probe.inputs])


if __name__ == "__main__":
    import sys

    result = play(Path(sys.argv[1]), sys.argv[2], int(sys.argv[3]), int(sys.argv[4]),
                  len(sys.argv) > 5)
    print(json.dumps(result))
