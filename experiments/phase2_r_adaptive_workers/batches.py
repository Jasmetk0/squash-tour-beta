"""Frozen BO5 inputs through stock MatchWorkers. No sporting transaction here."""

from hashlib import sha256
from time import perf_counter, sleep
from types import SimpleNamespace

from .cup import ms, digest
from .prepare import require

SIZES = {
    "ladder": (1, 2, 4, 8, 16, 32, 64, 128),
    "reverse": (128, 64, 32, 16, 8, 4, 2, 1),
    "burst": (64, 8, 2, 1, 16, 32, 8, 2),
    "pause": (32, 16, 2, 32, 4),
    "large": (128,),
    "medium": (64,),
    "stress": (64,) + (16, 4, 2, 1) * 6,
    "small": (1, 2, 4, 8, 16, 32),
}


class Runtime(SimpleNamespace):
    pass


class Owner:
    pass


def run(plan, probe):
    from beta_engine.experiment_gen2 import match_workers as mw
    from beta_engine.experiment_gen2.match_rng import active_match_rng
    from beta_engine.experiment_gen2.native_encoding import (
        active_writer,
        configured_writer,
    )
    from tools.bench_match_engine import build_cases

    case, seed = plan["case"], plan["seed"]
    sizes = SIZES[case]
    start = perf_counter()
    require(seed in (802, 803, 804), "select a disjoint batch bank")
    offset = (seed - 802) * 128
    snapshots = build_cases(max(sizes) + offset)[offset:]
    owner = Owner()
    rt = Runtime(
        store=owner,
        _replay=False,
        world=SimpleNamespace(weekly_rng=None),
        _field_sets=None,
    )
    writer = configured_writer(SimpleNamespace(serial_encoding_stats={}))
    setup = ms(start)
    signature, rng, logs = (sha256() for _ in range(3))
    total = 0
    operation = 0.0
    sequence = []
    try:
        with active_writer(writer), active_match_rng():
            for n, size in enumerate(sizes):
                if case == "pause" and n == 3:
                    sleep(1.1)
                probe.begin()
                tick = perf_counter()
                mw.prepare(rt)
                items = tuple(
                    SimpleNamespace(
                        seed=s.simulation_seed,
                        health=s.effective_match_health,
                        match_id=s.context.match_id,
                        source=s,
                    )
                    for s in snapshots[:size]
                )
                slot = SimpleNamespace(remaining=items)

                def prepare(slot, item):
                    return item.source.context, {}, item.source.snapshot_hash

                controller = getattr(probe, "controller", None)
                if controller and case == "stress":
                    controller.limit = [2, 2, 1, 0, 2][n % 5]
                selected = controller is None or controller.select(rt, slot)
                pool = mw._WORKERS
                if selected and pool and pool.children and size >= 2:
                    pool.begin(slot, items, prepare)
                if selected and case == "pause" and n == 1 and pool and pool.children:
                    # An equivalent but distinct preview cannot claim the first one's results.
                    slot = SimpleNamespace(remaining=items)
                    pool.begin(slot, items, prepare)
                results = [None] * size
                order = []
                with mw.active_match_workers(rt) as active:
                    if active and size >= 2:
                        played = pool.play(slot, items, prepare, verify=plan["verify"])
                        for index, _, result in played:
                            require(results[index] is None, "duplicate")
                            results[index] = result
                            order.append(index)
                    else:
                        results = [
                            mw._play(*task)
                            for task in mw._tasks(
                                items, [prepare(slot, i) for i in items]
                            )
                        ]
                wall = ms(tick)
                operation += wall
                retained = perf_counter()
                for item, result in zip(items, results, strict=True):
                    require(
                        result.match_id == item.match_id
                        and result.rally_log.events
                        and result.rally_log.input_snapshot_hash
                        == item.source.snapshot_hash,
                        "wrong job",
                    )
                    signature.update(sha256(result.model_dump_json().encode()).digest())
                    logs.update(
                        sha256(result.rally_log.model_dump_json().encode()).digest()
                    )
                    rng.update(
                        digest(
                            [
                                str(item.seed),
                                item.source.snapshot_hash,
                                [str(e.rally_seed) for e in result.rally_log.events],
                            ]
                        ).encode()
                    )
                    total += len(result.rally_log.events)
                sequence.append(digest(order))
                probe.finish(
                    size,
                    dict(
                        wall_ms=wall,
                        retain_ms=ms(retained),
                        gap_ms=1100 if case == "pause" and n == 3 else 0,
                        cancel_preview=case == "pause" and n == 1,
                    ),
                )
                del results
    finally:
        mw.release(owner)
    evidence = dict(
        result=signature.hexdigest(),
        logs=logs.hexdigest(),
        rng=rng.hexdigest(),
        rallies=total,
    )
    return dict(
        matches=sum(sizes),
        signature=digest(evidence),
        evidence=evidence,
        setup_ms=setup,
        operation_ms=operation,
        completion=digest(sequence),
        career_ms=ms(start),
    )
