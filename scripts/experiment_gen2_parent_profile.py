"""EXPERIMENT — DO NOT MERGE. Parent spans or cProfile, both separate from clean measurements."""
from __future__ import annotations

import argparse
import cProfile
import json
import os
import pstats
import resource
import shutil
import subprocess
import sys
import tempfile
import time
from contextlib import contextmanager
from pathlib import Path

from experiment_gen2_slot_matrix import FLAGS, ROOT, digest, emit, file_sha, state

PLANS = {"late": ("s1w6", 1, 64), "semi": ("s0w11", 2, 32), "partial": ("s0w6", 1, 3)}
BASE = dict(FLAGS, G2_PARALLEL_INPUT="compact", G2_SLOT_RANKING="1")


def command(rt, name):
    from beta_engine.application.calendar_tour_service import CalendarTourCommand

    view = rt.tour_view()
    return CalendarTourCommand.model_validate({
        "action": "next-slot", "command_id": name, "edition_id": None,
        "expected_saved_head": view["saved_head_revision_id"],
        "expected_checkpoint_fingerprint": view["checkpoint_fingerprint"],
        "expected_tour_fingerprint": view["tour_fingerprint"], "seed": 231, "operator_label": "Admin",
        "audit_reason": "Reviewed actual configured native Tour operation", "data": {}})


def mark():
    return time.perf_counter(), time.process_time(), resource.getrusage(resource.RUSAGE_SELF).ru_maxrss


def elapsed(start, end):
    return {"wall": end[0] - start[0], "cpu": end[1] - start[1], "hwm_kib": end[2]}


def functions(profile):
    """pstats uses cc/nc for nodes and nc/cc for incoming edges. All times are seconds."""
    def key(item):
        filename, line, name = item
        return f"{Path(filename).name}:{line}:{name}"

    stats = pstats.Stats(profile).stats
    return {key(k): [nc, cc, own, total,
                     {key(owner): values for owner, values in parents.items() if values[3] >= 0.003}]
            for k, (cc, nc, own, total, parents) in stats.items() if total >= 0.003 or own >= 0.001}


class Trace:
    def __init__(self, mode):
        self.mode = mode
        self.stack, self.rows, self.inputs, self.events = [], [], [], []
        self.active = False

    @contextmanager
    def span(self, name):
        if not self.active:
            yield
            return
        start = mark()
        row = {"name": name, "depth": len(self.stack), "at": start[0], "nested_wall": 0., "nested_cpu": 0.}
        self.rows.append(row)
        self.stack.append(row)
        try:
            yield
        finally:
            row.update(elapsed(start, mark()))
            self.stack.pop()
            for field in ("wall", "cpu"):
                row["self_" + field] = row[field] - row["nested_" + field]
                if self.stack:
                    self.stack[-1]["nested_" + field] += row[field]

    def phase(self, name, fn, *args):
        self.active = True
        self.rows = []
        prof = cProfile.Profile() if self.mode == "calls" else None
        with self.span(name):
            result = prof.runcall(fn, *args) if prof else fn(*args)
        self.active = False
        emit("phase", name=name, spans=self.rows, calls=functions(prof) if prof else {})
        return result


def profile(args):
    from beta_engine.domain.tournaments.calendar_global_slots import GlobalSlot
    from beta_engine.experiment_gen2 import runtime_l5
    from beta_engine.experiment_gen2.parallel_slots import SlotPool

    assert Path(runtime_l5.__file__).resolve().is_relative_to(ROOT)
    trace = Trace(args.mode)

    class Pool(SlotPool):
        def accept_slot(self, *a, **kw):
            with trace.span("pool.accept_slot"):
                return super().accept_slot(*a, **kw)

        def compute(self, *a, **kw):
            with trace.span("pool.compute"):
                return super().compute(*a, **kw)

        def _run_chunks(self, *a, **kw):
            with trace.span("pool.chunks"):
                return super()._run_chunks(*a, **kw)

    class Runtime(runtime_l5.L5Runtime):
        def _slot_decoder(self):
            decode = super()._slot_decoder()

            def observed(cls, text):
                if cls is GlobalSlot:
                    trace.inputs.append(text)
                with trace.span("decode." + cls.__name__):
                    return decode(cls, text)

            return observed

        def _preview_slot(self, *a):
            with trace.span("preview_slot"):
                return super()._preview_slot(*a)

        def _apply_slot(self, *a):
            with trace.span("apply_slot"):
                return super()._apply_slot(*a)

        def _accept(self, *a):
            with trace.span("accept"):
                return super()._accept(*a)

        def _validate_tour(self, *a, **kw):
            with trace.span("validate_tour"):
                return super()._validate_tour(*a, **kw)

        def _sync_lists(self):
            with trace.span("sync_lists"):
                return super()._sync_lists()

        def _journal(self, *a):
            with trace.span("journal"):
                return super()._journal(*a)

        def cp_fingerprint(self, cp):
            with trace.span("cp_fingerprint"):
                return super().cp_fingerprint(cp)

        def tour_fingerprint_of(self, value):
            with trace.span("tour_fingerprint"):
                return super().tour_fingerprint_of(value)

        def _event_text(self, event):
            with trace.span("event_text." + type(event).__name__):
                text = super()._event_text(event)
            if trace.active and type(event) is GlobalSlot:
                trace.events.append((event, text))
            return text

        def digest_of(self, obj, *, put=False):
            if type(obj) is GlobalSlot and trace.active:
                with trace.span("digest_slot." + ("known" if id(obj) in self._digests else "new")):
                    return super().digest_of(obj, put=put)
            return super().digest_of(obj, put=put)

    def opened():
        store = runtime_l5.L5Store(args.db)
        store.slot_pool = Pool(4)
        return Runtime.open(store, "run", "branch", semantic=True)

    def close(rt):
        rt.store.slot_pool.close()
        rt.close()
        rt.store.close()

    if args.reopen:
        rt = trace.phase("restart", opened)
        assert not rt.recovery and state(rt) == json.loads(args.reopen)
        emit("reopened", state=state(rt), io=rt.store.counters.as_dict())
        close(rt)
        return
    rt = opened()
    assert not rt.recovery and rt.slot_ranking and rt.store.slot_pool.compact_input
    name, number, count = PLANS[args.plan]
    emit("open", state=state(rt))
    cmd = command(rt, f"{name}-slot-{number}")
    preview = trace.phase("preview", rt.preview, cmd)[0]
    result = trace.phase("execute", rt.execute, {
        "command": cmd.model_dump(mode="json"), "explicit_confirmation": True,
        "expected_preview_fingerprint": preview["preview_fingerprint"]})
    pool = rt.store.slot_pool.stats
    assert pool["matches"] == count and pool["restarts"] == pool["parent_fallback"] == 0
    assert result["checkpoint_fingerprint"] == rt.cp_fp
    # Compare only after the Execute clock stops. The references come from the actual
    # K-24 callback and the actual staged L5 blob, not a reconstruction of their inputs.
    event = rt.cp.events[-1]
    matches = event.accepted
    assert len(trace.events) == 1 and trace.events[0][0] is event
    canonical = trace.events[0][1]
    key = rt.windows["cp.events"].digests[-1]
    staged = rt.sink.pending[key]
    assert staged == canonical and digest(canonical) == key
    assert len(trace.inputs) == 3 and trace.inputs[0] == trace.inputs[1] == trace.inputs[2]
    assert [m.match_id for m in matches] == preview["impact"]["selected_match_ids"]
    assert all(m.result.stamina_log and m.result.timeline_log and m.result.rally_log.events for m in matches)
    emit("boundary", frozen=[len(trace.inputs[0].encode()), digest(trace.inputs[0])],
         canonical=[len(canonical.encode()), key], same_text_object=canonical is staged,
         matches=[[m.match_id, len(m.model_dump_json().encode()), len(m.result.rally_log.events),
                   len(m.result.rally_log.model_dump_json().encode())] for m in matches],
         preview=preview["preview_fingerprint"], pool=pool)
    trace.phase("save", rt.save, f"g2-drive-{rt.store.revision_numbering() + 1:06d}")
    saved = state(rt)
    assert rt.store.get_blob(key) == canonical
    emit("saved", state=saved)
    close(rt)


def series(args):
    sha = file_sha(args.db)
    flags = dict(BASE, G2_SLOT_TEXT=args.arm)
    env = {k: v for k, v in os.environ.items() if not k.startswith(("G2_", "BETA_ENGINE_"))}
    env.update(flags, PYTHONPATH=os.pathsep.join(map(str, (ROOT / "src", ROOT / "scripts", ROOT))))
    pin = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    emit("input", pin=pin, sha=sha, plan=args.plan, flags=flags, mode=args.mode, script=file_sha(Path(__file__)))
    with tempfile.TemporaryDirectory() as temp:
        db = shutil.copyfile(args.db, Path(temp) / "copy.sqlite")
        assert file_sha(db) == sha
        cmd = [sys.executable, __file__, args.plan, str(db), "--child", "--mode", args.mode, "--arm", args.arm]
        first = subprocess.check_output(cmd, cwd=ROOT, env=env)
        print(first.decode().rstrip(), flush=True)
        saved = json.loads(first.splitlines()[-1])["state"]
        assert not Path(str(db) + "-wal").exists()
        subprocess.run([*cmd, "--reopen", json.dumps(saved)], cwd=ROOT, env=env, check=True)
    assert file_sha(args.db) == sha


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plan", choices=("late", "semi"))
    parser.add_argument("db", type=Path)
    parser.add_argument("--mode", choices=("calls", "spans"), default="spans")
    parser.add_argument("--arm", choices=("0", "1"), default="0")
    parser.add_argument("--child", action="store_true")
    parser.add_argument("--reopen")
    args = parser.parse_args()
    args.db = args.db.resolve()
    if not __debug__ or Path(str(args.db) + "-wal").exists():
        parser.error("Use assertions and a checkpointed file")
    if args.child:
        profile(args)
    else:
        series(args)
