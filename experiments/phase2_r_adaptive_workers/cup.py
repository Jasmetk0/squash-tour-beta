"""Disposable, ranked L5 fixture on the project's existing NativeScenario contract."""

import json
from contextlib import ExitStack, closing
from hashlib import sha256
from time import perf_counter

from .prepare import require


def digest(value):
    return sha256(
        json.dumps(
            value, sort_keys=True, separators=(",", ":"), allow_nan=False
        ).encode()
    ).hexdigest()


def ms(start):
    return round(1000 * (perf_counter() - start), 4)


def create_cup(path, seed, size, players):
    from beta_engine.application.run_calendar_initial_pool_preview_service import (
        RunCalendarInitialPoolPreviewRequest,
    )
    from beta_engine.domain.calendar.run_calendar import RunCalendar
    from beta_engine.domain.run_packages import CanonicalPackageDocument
    from beta_engine.experiment_gen2.native_creation import create
    from tests.support.gen2_native import NativeScenario, RankedMain

    scenario = NativeScenario(seed=seed, population=players, width=52)
    doc = RankedMain(size=size).document(scenario.calendar)
    fields = dict(
        name="Phase R Cup",
        clock=RunCalendar(52, 1, 2030, 2),
        generation=RunCalendarInitialPoolPreviewRequest(
            world_package_id="official_fax_world", seed=seed, target_pool_size=players
        ),
        edition_package=CanonicalPackageDocument.model_validate_json(json.dumps(doc)),
        weekly_rng="logical-week.v2",
    )
    plan = create(path, **fields)
    require(not path.exists() and plan["preview_only"], "creation preview wrote state")
    opening = create(path, confirmation=plan["preview_fingerprint"], **fields)
    return opening, doc["entities"][0]["payload"]


def identity(rt):
    return [rt.head_id, rt.head_root, rt.cp_fp, rt.tour_fingerprint]


def details(rt, ids):
    matches = [rt.match_detail(i).model_dump(mode="json") for i in ids]
    logs = [m["result"]["rally_log"]["events"] for m in matches]
    require(
        all(logs) and len(set(ids)) == len(matches),
        "empty rally log or duplicate match",
    )
    return dict(
        detail=digest(matches),
        result=digest([m["result"] for m in matches]),
        logs=digest(logs),
        rng=digest([[e["rally_seed"] for e in events] for events in logs]),
        rallies=sum(map(len, logs)),
    )


def execute(rt, action, name, data, edition, probe, *, repeat=False, cached=False):
    from tests.support.gen2_legacy_rng import command

    tick = perf_counter()
    before = identity(rt)
    cmd = command(rt, action, name, data=data, edition_id=edition)
    preview = rt.preview_payload(cmd) if cached else rt.preview(cmd)[0]
    require(before == identity(rt) and not rt.pending, "mutating preview")
    request = dict(
        command=cmd.model_dump(mode="json"),
        expected_preview_fingerprint=preview["preview_fingerprint"],
        explicit_confirmation=True,
    )
    mid = perf_counter()
    response = rt.execute(request)
    end = perf_counter()
    require(rt.head_id == before[0] and rt.pending, "premature publication")
    if repeat:
        snapshot = identity(rt), len(rt.pending), rt.store.db.total_changes
        require(digest(response) == digest(rt.execute(request)), "duplicate receipt")
        require(
            snapshot == (identity(rt), len(rt.pending), rt.store.db.total_changes),
            "duplicate side effect",
        )
    save = perf_counter()
    rt.save("r-save-" + name)
    require(
        not rt.pending and rt.header["parent_revision_id"] == before[0], "save lineage"
    )
    elapsed = dict(
        preview_command_ms=round((mid - tick) * 1000, 4),
        execute_ms=round((end - mid) * 1000, 4),
        save_ms=ms(save),
        wall_ms=ms(tick),
    )
    ids = response["match_ids"] if action == "next-slot" else []
    probe.finish(len(ids), elapsed)
    return ids, digest([request, response, identity(rt)])


def run(path, case, seed, probe):
    from tests.support.gen2_legacy_rng import CUP, L5Runtime, L5Store, audit

    start = perf_counter()
    size = 4 if case in {"cup", "recovery"} else 8
    opening, payload = create_cup(path, seed, size, 8 if size == 4 else 48)
    run_id, branch = opening["run_id"], opening["branch_id"]
    states, ids, ops = [], [], {}
    with ExitStack() as stack:
        store = stack.enter_context(closing(L5Store(path, run_id=run_id)))
        rt = stack.enter_context(closing(L5Runtime.open(store, run_id, branch)))
        require(
            rt.head_root == opening["root"]
            and rt.world.weekly_rng == "logical-week.v2",
            "wrong opening",
        )
        setup = ms(start)
        sequence = [
            "create-edition",
            "transition",
            "transition",
            "submit",
            "approve",
            "draw",
        ]
        sequence.extend(["next-slot"] * (size.bit_length() - 1))
        for index, action in enumerate(sequence):
            data, edition = (payload if action == "create-edition" else None), None
            if action in ("submit", "approve", "draw"):
                edition = CUP
            if action == "submit":
                entrants = [
                    p.player_id for p in rt.lifecycle[2].players if p.tour_entry_week
                ][:size]
                require(len(entrants) == size, "insufficient eligible players")
                data = {"player_ids": entrants}
            probe.begin()
            mids, state = execute(
                rt,
                action,
                f"step-{index}",
                data,
                edition,
                probe,
                repeat=case == "recovery",
            )
            states.append(state)
            ops[str(index) + "-" + action] = probe.last
            if action == "draw":
                draw = identity(rt)
            if action == "next-slot":
                require(len(mids) == (size >> (index - 5)), "unexpected round width")
                ids.extend(mids)
        saved = identity(rt)
        evidence = details(rt, ids)
        if case == "recovery":
            rt.fork("r-child", "r-fork")
    with closing(L5Store(path, run_id=run_id)) as store:
        with closing(L5Runtime.open(store, run_id, branch)) as reopened:
            require(
                identity(reopened) == saved and details(reopened, ids) == evidence,
                "history changed",
            )
        if case == "recovery":
            with closing(
                L5Runtime.open(store, run_id, branch, pointer="r-child")
            ) as child:
                require(details(child, ids) == evidence, "fork mismatch")
                child.restore(draw[0], "r-restore")
                require(identity(child)[2:] == draw[2:], "restore mismatch")
                require(
                    tuple(store.branch_head(run_id, branch)) == tuple(saved[:2]),
                    "source changed",
                )
                states.append(identity(child))
    if case == "recovery":
        worker_count = probe.spawned, probe.accepted
        states.append(audit(path, run_id, branch, len(sequence)))
        require(worker_count == (probe.spawned, probe.accepted), "pool in replay")
    return dict(
        matches=len(ids),
        signature=digest([states, evidence]),
        evidence=evidence,
        setup_ms=setup,
        operation_ms=sum(o["wall_ms"] for o in ops.values()),
        commands=ops,
        history=digest(states),
        career_ms=ms(start),
    )
