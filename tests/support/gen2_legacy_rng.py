"""Child-process driver for the pre-v3 Saved regression. Run through the test module."""

import json
import sqlite3
import sys
import zlib
from contextlib import closing
from hashlib import sha256
from pathlib import Path

import pytest

from beta_engine.experiment_gen2.internal import configure_internal_runtime

# These imports read the profile at module initialization.
if __name__ == "__main__":
    configure_internal_runtime()

from beta_engine.application.calendar_tour_service import CalendarTourCommand  # noqa: E402
from beta_engine.domain.players.turn_pro_model import verify_turn_pro_decision_evidence  # noqa: E402
from beta_engine.experiment_gen2.l5audit import replay_audit  # noqa: E402
from beta_engine.experiment_gen2.ledger import G2IntegrityError  # noqa: E402
from beta_engine.experiment_gen2.runtime_l5 import L5Runtime, L5Store  # noqa: E402

CHILD = "cup-child"
CUP = "native-cup"
# Generation stays fixed. These reviewed transition seeds give positive decisions
# at W2 (already in the file) and W4 (computed by the engine being tested).
CASES = {"checkpoint.v1": (52, 814, 409), "logical-week.v2": (61, 599, 24594)}


def digest(value):
    return sha256(
        json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    ).hexdigest()


def command(rt, action, name, **options):
    seed = options.pop("seed", 231)
    data = options.pop("data", None)
    edition_id = options.pop("edition_id", None)
    if options:
        raise TypeError(f"Unknown command fields {tuple(options)}")
    return CalendarTourCommand(
        action=action,
        command_id=name,
        edition_id=edition_id,
        seed=seed,
        expected_saved_head=rt.head_id,
        expected_checkpoint_fingerprint=rt.cp_fp,
        expected_tour_fingerprint=rt.tour_fingerprint,
        operator_label="Admin",
        audit_reason="Legacy Native Cup",
        data=data or {},
    )


def step(rt, *args, **kwargs):
    cmd = command(rt, *args, **kwargs)
    preview = rt.preview(cmd)[0]
    return rt.execute(
        {
            "command": cmd.model_dump(mode="json"),
            "expected_preview_fingerprint": preview["preview_fingerprint"],
            "explicit_confirmation": True,
        }
    )


def freeze(path, mode):
    """Only invoked explicitly on the original engine. Never called by pytest."""
    from beta_engine.application.run_calendar_initial_pool_preview_service import (
        RunCalendarInitialPoolPreviewRequest,
    )
    from beta_engine.domain.calendar.run_calendar import RunCalendar
    from beta_engine.domain.run_packages import CanonicalPackageDocument
    from beta_engine.experiment_gen2.native_creation import create
    from tests.support.gen2_native import NativeScenario, RankedMain

    width, seed, _ = CASES[mode]
    scenario = NativeScenario(name="Legacy Native Cup", width=width, seed=803, population=24)
    package = RankedMain().document(scenario.calendar)
    inputs = dict(
        name=scenario.name,
        clock=RunCalendar(width, 1, 2030, 2),
        generation=RunCalendarInitialPoolPreviewRequest(
            world_package_id="official_fax_world",
            seed=scenario.seed,
            target_pool_size=scenario.population,
        ),
        edition_package=CanonicalPackageDocument.model_validate_json(json.dumps(package)),
        weekly_rng=None if mode == "checkpoint.v1" else mode,
    )
    preview = create(path, **inputs)
    created = create(path, **inputs, confirmation=preview["preview_fingerprint"])
    run, source = created["run_id"], created["branch_id"]
    with closing(L5Store(path, run_id=run)) as store, closing(L5Runtime.open(store, run, source)) as rt:
        step(rt, "create-edition", "schedule", data=package["entities"][0]["payload"])
        rt.save("scheduled")
        step(rt, "transition", "open-2", seed=seed)
        rt.save("week-2")
        step(rt, "transition", "open-3")
        rt.save("week-3")
        players = [p.player_id for p in rt.lifecycle[2].players if p.tour_entry_week][:4]
        step(rt, "submit", "submit", data={"player_ids": players}, edition_id=CUP)
        step(rt, "approve", "approve", edition_id=CUP)
        step(rt, "draw", "draw", edition_id=CUP)
        rt.save("draw")
    return {"run": run, "source": source}


def audit(path, run, pointer, steps):
    before = sha256(path.read_bytes()).digest()
    stat = path.stat()
    with closing(L5Store.inspection_reader(str(path), run, (stat.st_dev, stat.st_ino))) as store:
        report = replay_audit(store, run, pointer, from_anchor=False)
        chain = store.authenticated_lineage(run, pointer)
        assert report == dict(
            started_at=chain[-1][0],
            head=chain[0][0],
            steps=steps,
            revisions=len(chain) - 1,
            anchor="not-used",
        )
        assert store.db.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
        assert not store.db.execute("SELECT 1 FROM l5_drafts").fetchall()
        revisions = {
            rid: dict(
                owner=h["branch_id"],
                parent=h["parent_revision_id"],
                root=root,
                tour=h["tour_fingerprint"],
                checkpoint=h["checkpoint_fingerprint"],
            )
            for rid, root, h in reversed(chain)
        }
    assert sha256(path.read_bytes()).digest() == before
    return {"audit": report, "revisions": revisions}


def check_version(model, mode):
    dumped = model.model_dump(mode="json")
    if mode == "checkpoint.v1":
        assert "weekly_rng" not in dumped
    else:
        assert dumped["weekly_rng"] == mode
    return dumped


def turn_pro(rt, week, seed):
    receipt = rt.history_receipt(f"open-{week}") if week < rt.cp.week.week else None
    if receipt is not None:
        impact = receipt.result["impact"]
        from beta_engine.domain.players.turn_pro import PlayerTurnProDecision
        from beta_engine.domain.players.turn_pro_model import TurnProModelPolicy

        model = TurnProModelPolicy.model_validate_json(json.dumps(impact["turn_pro_model"]))
        (decision,) = [
            PlayerTurnProDecision.model_validate_json(json.dumps(d)) for d in impact["turn_pro_decisions"]
        ]
    else:
        transition = rt.state.transitions[-1]
        model = transition.turn_pro_model
        (decision,) = transition.turn_pro_decisions
    assert decision.evidence and decision.effective_week.week == week
    verify_turn_pro_decision_evidence(decision, policy=model, seed=seed)
    player = next(p for p in rt.lifecycle[rt.cp.week.ordinal].players if p.player_id == decision.player_id)
    assert player.tour_entry_week == decision.effective_week
    assert player.tie_break_token == decision.tie_break_token
    return {**decision.model_dump(mode="json"), "tie_break_token": player.tie_break_token}


def _development(advance):
    development = {}
    for before, after in zip(advance["completed_players"], advance["developed_players"], strict=True):
        assert before["player_id"] == after["player_id"]
        changes = {}
        for (name, old), (key, new) in zip(before["attributes"], after["attributes"], strict=True):
            assert name == key
            if old != new:
                changes[name] = [old, new]
        if changes:
            development[before["player_id"]] = changes
    return development


def _matches(rt):
    matches = {}
    for cmd in ("semis", "final"):
        for mid in rt.history_receipt(cmd).result["match_ids"]:
            match = rt.match_detail(mid).model_dump(mode="json")
            result = match["result"]
            rallies = result["rally_log"]["events"]
            assert rallies
            matches[mid] = {
                "winner": result["winner_player_id"],
                "sets": result["sets"],
                "rallies": len(rallies),
                "rally_log": digest(result["rally_log"]),
                "full_detail": digest(match),
            }
    assert len(matches) == 3
    return matches


def sport(rt, mode):
    width, opening, publication = CASES[mode]
    assert rt.cp.week.calendar.weeks_per_year == width
    assert rt.world.bootstrap_seed == 803 and len(rt.world.players) == 24
    check_version(rt.world, mode)
    advance = check_version(rt.cp.events[-1].advance, mode)
    life = rt.lifecycle[rt.cp.week.ordinal]
    snapshot = {
        "week": rt.cp.week.week,
        "turn_pro_w2": turn_pro(rt, 2, opening),
        "entry_and_draw": digest(rt.history_edition(CUP).model_dump(mode="json")),
        "players": {p.player_id: digest(p.model_dump(mode="json")) for p in rt.cp.players},
        "lifecycle": digest(life.model_dump(mode="json")),
        "ranking": [[row.player_id, row.points] for row in rt.state.rankings[-1].rows],
        "development": _development(advance),
        "advance": digest(advance),
    }
    if rt.cp.week.week == 4:
        snapshot["turn_pro_w4"] = turn_pro(rt, 4, publication)
        snapshot["matches"] = _matches(rt)
        assert [points for _, points in snapshot["ranking"] if points] == [100, 60, 30, 30]
    return snapshot


def play(rt, prefix, mode):
    assert rt.cp.week.week == 3 and not rt.pending
    semis = step(rt, "next-slot", "semis")
    final = step(rt, "next-slot", "final")
    assert len(semis["match_ids"]) == 2 and len(final["match_ids"]) == 1
    rt.save(prefix + "-matches")
    step(rt, "confirm-result", "confirm", edition_id=CUP)
    rt.save(prefix + "-confirmed")
    control = rt.preview(command(rt, "transition", "open-4"))[0]
    assert not control["impact"]["turn_pro_decisions"]
    step(rt, "transition", "open-4", seed=CASES[mode][2])
    rt.save(prefix + "-published")
    assert rt.cp.week.week == 4


def source_play(path, mode, run, source):
    from beta_engine.experiment_gen2.native_creation import NativeSetup

    initial = audit(path, run, source, 6)
    with closing(L5Store(path, run_id=run)) as store:
        with closing(L5Runtime.open(store, run, source)) as rt:
            origin = store.authenticated_lineage(run, source)[-1][2]["change_summary"]["native_creation"]
            setup = origin["command"]
            # A new default on decode must not leak into legacy serialization.
            assert check_version(NativeSetup.model_validate(setup), mode) == setup
            initial["sport"] = sport(rt, mode)
            play(rt, "source", mode)
            before = store.branch_head(run, source)
            rt.fork(CHILD, "child-fork")
            with pytest.raises(ValueError, match="not an authenticated ancestor"):
                rt.restore("child-fork", "foreign")
        with closing(L5Runtime.open(store, run, source, pointer=CHILD)) as child:
            assert child.head_id == "child-fork"
            child.restore("draw", "child-restore")
            assert store.branch_head(run, source) == before
    return initial


def child_play(path, mode, run, source):
    with closing(L5Store(path, run_id=run)) as store:
        before = store.branch_head(run, source)
        with closing(L5Runtime.open(store, run, source, pointer=CHILD)) as child:
            assert child.head_id == "child-restore" and child.pointer_id == CHILD
            restored = sport(child, mode)
            play(child, "child", mode)
            assert store.branch_head(run, source) == before
    return restored


def verify(path, mode, run, source):
    results = {}
    for pointer, steps in ((source, 10), (CHILD, 14)):
        result = audit(path, run, pointer, steps)
        with (
            closing(L5Store(path, run_id=run)) as store,
            closing(L5Runtime.open(store, run, source, pointer=pointer)) as rt,
        ):
            assert rt.header["branch_id"] == pointer and rt.header["sporting_branch_id"] == source
            result["sport"] = sport(rt, mode)
        results[pointer] = result
    assert set(results[CHILD]["revisions"]) - set(results[source]["revisions"]) == {
        "child-fork",
        "child-restore",
        "child-matches",
        "child-confirmed",
        "child-published",
    }
    for rid, row in results[source]["revisions"].items():
        inherited = results[CHILD]["revisions"].pop(rid)
        assert inherited == row
    return results


def corruptions(original, run, source):
    path = original.with_name("damaged.sqlite")
    with path.open("xb") as out:
        out.write(original.read_bytes())
    with closing(sqlite3.connect(path)) as db:
        header = json.loads(db.execute("SELECT header FROM l5_revisions WHERE sequence=1").fetchone()[0])
        key = header["components"]["initial_world"]
        body = db.execute("SELECT body FROM l5_blobs WHERE digest=?", (key,)).fetchone()[0]
        changed = zlib.decompress(body).replace(b'"bootstrap_seed":803', b'"bootstrap_seed":804')
        assert changed != zlib.decompress(body)
        db.execute("UPDATE l5_blobs SET body=? WHERE digest=?", (zlib.compress(changed), key))
        db.commit()
    damaged = path.read_bytes()
    with pytest.raises(G2IntegrityError, match="does not match its digest"):
        audit(path, run, source, 6)
    assert path.read_bytes() == damaged
    path.write_bytes(original.read_bytes())
    with closing(sqlite3.connect(path)) as db:
        db.execute("UPDATE l5_revisions SET root=? WHERE revision_id='week-2'", ("0" * 64,))
        db.commit()
    damaged = path.read_bytes()
    with pytest.raises(G2IntegrityError, match="does not match its bound root"):
        audit(path, run, source, 6)
    assert path.read_bytes() == damaged


if __name__ == "__main__":
    _, phase, filename, mode, *owners = sys.argv
    path = Path(filename).resolve()
    if phase == "freeze":
        result = freeze(path, mode)
    elif phase == "corrupt":
        result = corruptions(path, *owners)
    else:
        result = {"source": source_play, "child": child_play, "verify": verify}[phase](path, mode, *owners)
    print(json.dumps(result))
