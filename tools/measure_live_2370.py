"""One private FAX backup, one real live Preview/Execute/Save per fresh process."""
import gc
import hashlib
import json
import shutil
import sys
import tempfile
import threading
from contextlib import closing, contextmanager, nullcontext
from pathlib import Path
from time import perf_counter as clock
from unittest.mock import patch

from beta_engine.domain.tournaments import calendar_global_slots as slots
from tools import bench_fax_v03_full_season as bench
from tools.bench_match_engine import build_cases
from tools.live_match_2370 import Pool, pack


def eligible(rt, command, journal, slot, observer):
    encoding = getattr(observer, "__self__", None)
    scope = slots._replay_projections.get()
    return (
        journal is True and not rt._replay and command.action == "next-slot"
        and command.expected_saved_head == rt.head_id and rt._native_writer is not None
        and encoding is not None and encoding is rt._slot_encoding and encoding.owner is rt
        and encoding.source is slot and not slot.accepted and not slot.walkovers
        and (slot.run_id, slot.branch_id) == (rt.run_id, rt.branch_id)
        and scope is not None and "match_results" not in scope and 4 <= len(slot.remaining) <= 128
        and not slots.pending_group_walkovers(rt.cp, slot)
    )


@contextmanager
def instrument(rt, pool, metrics, identity):
    """CLI only. Intercept the existing live loop *after* accept_slot's checks."""
    original = slots.calculate_match
    execute = rt.execute
    preview = rt.preview_payload
    owner = threading.get_ident()
    matches = hashlib.sha256()
    observed = hashlib.sha256()

    def capture_preview(command):
        result = preview(command)
        identity["preview"] = bench.canonical_hash(result)
        return result

    def live(request, *, journal=True):
        if not journal or rt._replay or not pool or not isinstance(request, bench.CalendarTourCommit):
            return execute(request, journal=journal)
        command = request.command
        binding = bench.canonical_hash(request.model_dump(mode="json"))
        batch = None
        results = None
        index = 0

        def calculate(slot, item, *, _observe_match=None, _effect_roster=None):
            nonlocal batch, results, index
            if threading.get_ident() != owner or not eligible(rt, command, journal, slot, _observe_match):
                return original(slot, item, _observe_match=_observe_match, _effect_roster=_effect_roster)
            if batch is None:
                scheduled = slot.remaining
                batch = [slots._prepare_match_inputs(slot, match) for match in scheduled]
                requests = tuple(pack(
                    (binding, slot.run_id, slot.branch_id, inputs["request_fingerprint"]),
                    ctx, match.seed, anchor, match.health)
                    for match, (ctx, inputs, anchor) in zip(scheduled, batch, strict=True))
                results = pool.ordered(requests)
            if slot.remaining[index] is not item:
                raise ValueError("Unexpected live order")
            ctx, inputs, anchor = batch[index]
            result = next(results)
            index += 1
            return slots._finalize_slot_match(slot, ctx, inputs, anchor, result,
                                              _observe_match=_observe_match, _effect_roster=_effect_roster)

        try:
            with patch.object(slots, "calculate_match", calculate):
                return execute(request, journal=journal)
        finally:
            if results is not None:
                # A partially consumed iterator cancels its bounded child processes.
                if index == len(batch):
                    next(results, None)
                results.close()

    finalize = slots._finalize_slot_match
    simulate = slots._simulate_slot_match
    prepare = slots._prepare_match_inputs

    def measured_finalize(*args, _observe_match=None, **kwargs):
        def observe(match, snapshot):
            observed.update(hashlib.sha256(snapshot[1]).digest())
            _observe_match(match, snapshot)

        start = clock()
        match = finalize(*args, _observe_match=observe if _observe_match else None, **kwargs)
        metrics["effects"] += clock() - start
        # Exact raw model bytes checked outside the timed method below.
        metrics["n"] += 1
        return match

    def timed(fn, key):
        def call(*args, **kwargs):
            start = clock()
            result = fn(*args, **kwargs)
            metrics[key] += clock() - start
            return result
        return call

    with (patch.object(rt, "preview_payload", capture_preview), patch.object(rt, "execute", live),
          patch.object(slots, "_simulate_slot_match", timed(simulate, "serial")),
          patch.object(slots, "_prepare_match_inputs", timed(prepare, "prepare")),
          patch.object(slots, "_finalize_slot_match", measured_finalize)):
        yield
    for match in rt.cp.events[-1].accepted:
        matches.update(hashlib.sha256(match.model_dump_json().encode()).digest())
    identity.update(matches=matches.hexdigest(), observed=observed.hexdigest())


def measure(folder, workers, reply_codec="raw"):
    import psutil
    bench.configure_benchmark_runtime()
    from beta_engine.experiment_gen2.l5audit import audit_checkpoint
    from beta_engine.experiment_gen2.native_encoding import active_writer
    from tools.gen2_benchmark_runner import safe_probe
    from tools.measure_gen2_runner_reference import digest_identity

    if workers not in (1, 2, 4) or reply_codec not in ("raw", "zlib1") or (workers == 1 and reply_codec != "raw"):
        raise ValueError("Invalid worker count or reply codec")
    ids = json.loads((folder / "probe.meta.json").read_text())
    command, save = json.loads((folder / "command.json").read_text())
    identity = {}
    metrics = {"serial": 0., "effects": 0., "prepare": 0., "n": 0, "gc_s": 0., "rss": 0, "parent": 0}
    before = safe_probe()
    with tempfile.TemporaryDirectory() as temp:
        path = Path(temp) / "copy.sqlite"
        shutil.copyfile(folder / "dense.sqlite", path)
        with (closing(bench.L5Store(path, run_id=ids["run_id"])) as store,
              closing(bench.L5Runtime.open(store, **ids)) as rt):
            parent = psutil.Process()
            cases = build_cases(4)
            start = clock()
            with (Pool(workers, reply_codec=reply_codec) if workers > 1 else nullcontext()) as pool:
                children = [psutil.Process(c.pid) for c in pool.children] if pool else []
                with active_writer(rt._native_writer):
                    if pool:
                        list(pool.ordered(tuple(pack("warm", c.context, c.simulation_seed, c.snapshot_hash,
                                                     c.effective_match_health) for c in cases)))
                        pool.matches = pool.sent = pool.received = pool.decoded_received = 0
                        pool.validation = 0.
                    else:
                        for c in cases:
                            slots._simulate_slot_match(c.context, seed=c.simulation_seed, anchor=c.snapshot_hash,
                                                       health=c.effective_match_health)
                if any(c.children() for c in children):
                    raise RuntimeError("Unexpected worker descendants")
                metrics["warm"] = clock() - start
                gc.collect()
                stop = threading.Event()

                sampling_errors = []

                def sample():
                    try:
                        while True:
                            rss = parent.memory_info().rss
                            metrics["parent"] = max(metrics["parent"], rss)
                            metrics["rss"] = max(metrics["rss"], rss + sum(c.memory_info().rss for c in children))
                            if stop.wait(.01):
                                break
                    except Exception as exc:
                        sampling_errors.append(exc)
                        stop.set()

                def cpu(process):
                    info = process.cpu_times()
                    return info.user + info.system

                def counters():
                    return [cpu(parent), sum(cpu(c) for c in children), parent.io_counters().write_bytes]

                def collect(phase, _):
                    nonlocal last
                    if phase == "start":
                        last = clock()
                    else:
                        metrics["gc_s"] += clock() - last

                last = 0
                timers = {}
                thread = threading.Thread(target=sample)
                with instrument(rt, pool, metrics, identity):
                    thread.start()
                    gc.callbacks.append(collect)
                    try:
                        initial = counters()
                        start = clock()
                        result = bench._exec_and_save(rt, "next-slot", command, save_id=save, timers=timers)
                        metrics["wall"] = clock() - start
                        metrics["cpu"], metrics["child_cpu"], metrics["write"] = [
                            a - b for a, b in zip(counters(), initial, strict=True)]
                    finally:
                        gc.callbacks.remove(collect)
                        stop.set()
                        thread.join()
                if sampling_errors:
                    raise RuntimeError("Incomplete process-tree memory measurement") from sampling_errors[0]
                if not metrics["rss"]:
                    raise RuntimeError("Missing process-tree memory measurement")
                identity.update(result=bench.canonical_hash(result), head=[rt.head_id, rt.head_root],
                                receipt=bench.canonical_hash(rt.receipt_ids.get(command).model_dump(mode="json")))
                stats = store.serial_encoding_stats
                metrics.update(timers, mode=workers, reply_codec=reply_codec, reused=stats.get("reused_results"),
                               sent=pool.sent if pool else 0, received=pool.received if pool else 0,
                               decoded_received=pool.decoded_received if pool else 0,
                               validated=pool.validation if pool else 0, active=pool.matches if pool else 0)
                if (stats.get("fallback") or not stats.get("calls") or metrics["reused"] != 2 * metrics["n"]
                        or (pool and not metrics["child_cpu"]) or metrics["n"] != 32 or metrics["active"] != (32 if pool else 0)):
                    raise RuntimeError("Incomplete live observation")
        start = clock()
        with (closing(bench.L5Store(path, run_id=ids["run_id"])) as store,
              closing(bench.L5Runtime.open(store, **ids)) as rt):
            if [rt.head_id, rt.head_root] != identity["head"] or rt.recovery:
                raise RuntimeError("Reopen differs")
            audit_checkpoint(store, rt.run_id, rt.head_id, rt.head_root)
        metrics.update(reopen_audit=clock()-start, disk=path.stat().st_size)
    print(json.dumps({"metrics": metrics, "digest": digest_identity(identity),
                          "runner_before": before, "runner_after": safe_probe()}))


if __name__ == "__main__":
    measure(Path(sys.argv[1]), int(sys.argv[2]), *sys.argv[3:])
