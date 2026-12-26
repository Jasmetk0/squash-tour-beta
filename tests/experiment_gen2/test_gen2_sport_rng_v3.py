"""Short native W1–W4 prefix. Every phase starts a fresh process."""

import json
import os
import subprocess
import sys
from contextlib import closing
from pathlib import Path

import pytest

MODULE = "tests.experiment_gen2.test_gen2_sport_rng_v3"
ROOT = Path(__file__).resolve().parents[2]
CHILD = "alternative"
VERSION = "sport-rng.v3"
MATH = "sport-math.v3.candidate.1"
SEEDS = {52: 3136, 61: 5267}
BIRTHS = {52: "PR-2030-W02-GER-0001-3253419E52853EB620EA",
          61: "PR-2030-W02-GER-0001-951F4D5A5D37ED5F5644"}


# Full sporting digest including signed source content, development and logs.
COHORT_SPORT = {
    52: "e40ca881f7bb952a61cd7b5cc473d692cc25bca685affbcf7578fb5d9159339b",
    61: "aacbed46a8cb92d1844630c1f1028d6cb0c6da8a7c6317d0cf306baf00be68ad",
}


def _use_native(operation, label):
    if os.getenv("TEST_RNG_V3_INTEGRATION") != "1":
        return False
    return (operation, label) in {("play", "source"), ("resume", "fork")}


def _environment(native, label):
    env = {k: v for k, v in os.environ.items() if not k.startswith(("G2_", "SQUASH_GEN2_"))}
    env.update(PYTHONPATH=str(ROOT / "src"), BETA_ENGINE_MATCH_WORKERS="0",
               PYTHONHASHSEED="13" if label == "other" else "0",
               SQUASH_GEN2_NATIVE="1" if native else "0",
               SQUASH_GEN2_CPP_CANONICAL="verify" if native else "off",
               SQUASH_GEN2_NATIVE_MATCH_RNG="verify" if native else "1")
    return env


def _phase(path, operation, label, owners=()):
    env = _environment(_use_native(operation, label), label)
    return json.loads(subprocess.check_output(
        [sys.executable, "-m", MODULE, operation, str(path), label, *owners],
        cwd=ROOT, env=env, timeout=160,
    ))


@pytest.mark.smoke
@pytest.mark.parametrize("width", (52, 61))
def test_saved_sport_rng(tmp_path, width):
    from tests.experiment_gen2.test_gen2_legacy_saved_rng import _compare

    mode = os.getenv("TEST_RNG_V3_COHORT", "0")
    opening = (str(width), mode)
    path = tmp_path / "source.sqlite"
    owners = _phase(path, "create", "source", opening)
    main = _phase(path, "play", "source", owners)
    fork = _phase(path, "play", "fork", owners)
    restored = _phase(path, "resume", "fork", owners)
    other = tmp_path / "renamed.sqlite"
    renamed = _phase(other, "create", "other", opening)
    assert all(a != b for a, b in zip(owners, renamed, strict=True))
    independent = _phase(other, "play", "other", renamed)
    for name, result in (("fork", fork), ("restore", restored), ("rename", independent)):
        _compare(main["sport"], result["sport"], name)
        assert main["root"] != result["root"]
        assert main["anchors"] != result["anchors"]
    assert main["root"] == restored["parent"]
    _phase(path, "damage", "source", owners)


def _damage(path, run, source):
    import sqlite3
    import zlib

    from tests.support.gen2_legacy_rng import G2IntegrityError, audit

    damaged = path.with_name("damaged.sqlite")
    damaged.write_bytes(path.read_bytes())
    with closing(sqlite3.connect(damaged)) as db:
        header = json.loads(db.execute("SELECT header FROM l5_revisions WHERE sequence=1").fetchone()[0])
        key = header["components"]["initial_world"]
        body, = db.execute("SELECT body FROM l5_blobs WHERE digest=?", (key,)).fetchone()
        text = zlib.decompress(body)
        changed = text.replace(b'"weekly_rng":"sport-rng.v3"', b'"weekly_rng":"logical-week.v2"')
        assert changed != text
        db.execute("UPDATE l5_blobs SET body=? WHERE digest=?", (zlib.compress(changed), key))
        db.commit()
    before = damaged.read_bytes()
    with pytest.raises(G2IntegrityError, match="does not match its digest"):
        audit(damaged, run, source, 10)
    assert damaged.read_bytes() == before


def _create(path, label, width, cohort=False):
    from beta_engine.application.run_calendar_initial_pool_preview_service import (
        RunCalendarInitialPoolPreviewRequest,
    )
    from beta_engine.domain.calendar.run_calendar import RunCalendar
    from beta_engine.domain.run_packages import CanonicalPackageDocument
    from beta_engine.experiment_gen2.native_creation import create
    from tests.support.gen2_legacy_rng import L5Runtime, L5Store, step
    from tests.support.gen2_native import NativeScenario, RankedMain

    seed = SEEDS[width] if cohort else 803
    scenario = NativeScenario(name="Native cup " + label, population=24, seed=seed,
                              width=width, offset=37 if width == 61 else 1)
    package = RankedMain().document(scenario.calendar)
    inputs = dict(
        name=scenario.name, clock=RunCalendar(width, scenario.offset, 2030, 2),
        generation=RunCalendarInitialPoolPreviewRequest(
            world_package_id="official_fax_world", seed=scenario.seed,
            target_pool_size=scenario.population,
        ),
        edition_package=CanonicalPackageDocument.model_validate_json(json.dumps(package)),
    )
    if cohort:
        inputs.update(cohort_target=14, numerics=MATH)
    preview = create(path, weekly_rng=VERSION, **inputs)
    assert preview["command"]["weekly_rng"] == VERSION
    confirmation = preview["preview_fingerprint"]
    with pytest.raises(ValueError, match="Creation inputs changed"):
        create(path, confirmation=confirmation, weekly_rng=VERSION if cohort else "logical-week.v2",
               **{**inputs, "numerics": None})
    assert not path.exists()
    created = create(path, weekly_rng=VERSION, confirmation=confirmation, **inputs)
    run, source = created["run_id"], created["branch_id"]
    with closing(L5Store(path, run_id=run)) as store, closing(L5Runtime.open(store, run, source)) as rt:
        root = rt.head_id
        assert rt.lifecycle[0].sport_rng.seed == scenario.seed
        step(rt, "create-edition", label + "-schedule", data=package["entities"][0]["payload"])
        rt.save(label + "-scheduled")
        step(rt, "transition", label + "-open2")
        rt.save(label + "-w2")
        if label == "source":
            rt.fork(CHILD, "child-fork")
            with pytest.raises(ValueError, match="not an authenticated ancestor"):
                rt.restore("child-fork", "foreign")
    return run, source, root


def _check_birth(rt):
    newborn = next(p for p in rt.lifecycle[1].players if p.player_id == BIRTHS[rt.clock.weeks_per_year])
    assert newborn.age == 15 and newborn.tour_entry_week is None


def _draw(rt, label):
    from tests.support.gen2_legacy_rng import CUP, step

    assert rt.cp.week.week == 2
    if rt.source is not None:
        _check_birth(rt)
    step(rt, "transition", label + "-open3")
    rt.save(label + "-w3")
    players = [p.player_id for p in rt.lifecycle[2].players if p.tour_entry_week][:4]
    step(rt, "submit", label + "-submit", data={"player_ids": players}, edition_id=CUP)
    for action in ("approve", "draw"):
        step(rt, action, label + "-" + action, edition_id=CUP)
    rt.save(label + "-draw")


def _match(result):
    from tests.support.gen2_legacy_rng import digest

    # These links commit to Run, owner, command and Saved head. Root audit
    # verifies them independently. Keep every sporting field of every event.
    for name in ("rally_log", "timeline_log"):
        log = result[name]
        del log["input_snapshot_hash"], log["match_log_hash"]
        for event in log["events"]:
            del event["previous_event_hash"], event["event_hash"]
            if name == "timeline_log":
                event.pop("rally_event_hash", None)
    health = result["stamina_log"]
    del health["timeline_log_hash"], health["match_log_hash"]
    for change in health["transitions"]:
        del change["source_timeline_event_hash"], change["previous_transition_hash"], change["transition_hash"]
    assert result["rally_log"]["events"]
    return {key: digest(value) if key.endswith("_log") else value for key, value in result.items()}


def _week_three(rt):
    from beta_engine.domain.players.turn_pro_model import verify_turn_pro_decision_evidence

    assert rt.cp.week.week == 3 and not rt.pending
    transition = rt.state.transitions[-1]
    if rt.source is not None or rt.cp.week.calendar.weeks_per_year == 61:
        assert not transition.turn_pro_decisions
        return None
    (decision,) = transition.turn_pro_decisions
    assert decision.player_id == "P-2030-GER-0002"
    assert decision.sport_rng == rt.lifecycle[2].sport_rng
    assert decision.tie_break_token == "cff68d857d2772ca92ec1d64be66551080c95b4b1858400d72b78398d43435f1"
    verify_turn_pro_decision_evidence(decision, policy=transition.turn_pro_model, seed=231)
    stream = decision.sport_rng.model_copy(update={"seed": 804})
    with pytest.raises(ValueError):
        verify_turn_pro_decision_evidence(decision.model_copy(update={"sport_rng": stream}),
                                          policy=transition.turn_pro_model, seed=231)
    return decision.evidence.model_dump(mode="json")


def _reject_mixed_history(rt):
    from beta_engine.experiment_gen2.ledger import G2IntegrityError
    from beta_engine.experiment_gen2.native_creation import NativeSetup, _check_rng_history

    raw = rt.summary["facts"]["native_creation"]["command"]
    setup = NativeSetup.model_validate(raw)
    assert setup.weekly_rng == VERSION and setup.model_dump(mode="json") == raw
    with pytest.raises(ValueError):
        NativeSetup.model_validate({**raw, "weekly_rng": "sport-rng.v4"})
    with pytest.raises(ValueError):
        NativeSetup.model_validate({**raw, "numerics": "sport-math.v3.unknown"})
    other = setup.model_copy(update={"numerics": None if setup.numerics else MATH})
    with pytest.raises(G2IntegrityError, match="lifecycle RNG"):
        _check_rng_history(other, rt.lifecycle.values(), rt.cp.events)
    last = rt.cp.events[-1]
    changed = last.advance.model_copy(update={"weekly_rng": "logical-week.v2"})
    with pytest.raises(G2IntegrityError, match="weekly RNG"):
        _check_rng_history(setup, rt.lifecycle.values(), [last.model_copy(update={"advance": changed})])
    with pytest.raises(G2IntegrityError, match="lifecycle RNG"):
        _check_rng_history(setup, [rt.lifecycle[3].model_copy(update={"sport_rng": None})], rt.cp.events)


def _newcomer(rt):
    from beta_engine.domain.players.turn_pro_model import verify_turn_pro_decision_evidence

    pid = BIRTHS[rt.clock.weeks_per_year]
    transition = rt.state.transitions[-1]
    (decision,) = transition.turn_pro_decisions
    assert decision.player_id == pid and decision.effective_week.ordinal == 3
    assert decision.sport_rng == rt.lifecycle[3].sport_rng
    verify_turn_pro_decision_evidence(decision, policy=transition.turn_pro_model, seed=231)
    player = next(p for p in rt.lifecycle[3].players if p.player_id == pid)
    assert player.tour_entry_week == decision.effective_week
    assert player.tie_break_token == decision.tie_break_token
    return decision.evidence.model_dump(mode="json")


def _roster(rt):
    from tests.support.gen2_legacy_rng import digest

    rows = {r["prospect_id"]: r for r in rt.source.records} if rt.source else {}
    result = []
    for p in rt.lifecycle[3].players:
        data = p.model_dump(mode="json")
        if p.player_id in rows:
            # This link binds the owner-specific prospect source fingerprint.
            # Root Replay checks the link. Compare the entire source row here.
            del data["source_generation_fingerprint"]
        result.append(data)
    return result, digest(rows)


def _finish(rt, prefix):
    from tests.support.gen2_legacy_rng import CUP, check_version, step

    evidence = _week_three(rt)
    ids = []
    for action in ("semis", "final"):
        ids.extend(step(rt, "next-slot", prefix + action)["match_ids"])
    assert len(set(ids)) == 3
    rt.save(prefix + "matches")
    step(rt, "confirm-result", prefix + "confirm", edition_id=CUP)
    rt.save(prefix + "confirmed")
    step(rt, "transition", prefix + "open4")
    rt.save(prefix + "published")
    assert rt.cp.week.week == 4
    check_version(rt.cp.events[-1].advance, VERSION)
    _reject_mixed_history(rt)
    if rt.source:
        evidence = _newcomer(rt)
    return _snapshot(rt, ids, evidence)


def _development(rt):
    from tests.support.gen2_legacy_rng import digest

    return {
        event.advance.target_week.ordinal: digest([
            p.model_dump(mode="json") for p in event.advance.developed_players
        ])
        for event in rt.cp.events if hasattr(event, "advance")
    }


def _ranking(rt):
    ranking = [[row.player_id, row.points] for row in rt.state.rankings[-1].rows]
    assert [points for _, points in ranking if points] == [100, 60, 30, 30]
    return ranking


def _snapshot(rt, ids, evidence):
    from tests.support.gen2_legacy_rng import digest

    results = {mid: rt.match_detail(mid).model_dump(mode="json")["result"] for mid in ids}
    anchors = [r["rally_log"]["input_snapshot_hash"] for r in results.values()]
    ranking = _ranking(rt)
    sport = dict(
        evidence=evidence, opening=rt.world.initial_turn_pro.professional_player_ids,
        matches={mid: _match(result) for mid, result in results.items()},
        lifecycle=_roster(rt),
        players={p.player_id: digest(p.model_dump(mode="json")) for p in rt.cp.players},
        ranking=ranking,
    )
    sport["development"] = _development(rt)
    assert sport["development"]
    if rt.source is not None:
        assert digest(sport) == COHORT_SPORT[rt.clock.weeks_per_year]
    return sport, anchors


def _check_choice(rt):
    assert rt.world.weekly_rng == VERSION
    if rt.source is None:
        assert rt.world.bootstrap_seed == 803 and rt.world.numerics is None
    else:
        assert rt.world.bootstrap_seed == SEEDS[rt.clock.weeks_per_year]
        assert rt.world.numerics == MATH


def _observe():
    from beta_engine.experiment_gen2.match_rng import NativeSportMatches

    calls = []
    make = NativeSportMatches.__call__

    def observe(self, seed):
        calls.append("native" if self.verify else "python" if self.make is self.reference else "other")
        return make(self, seed)

    NativeSportMatches.__call__ = observe
    return calls


def _play_branch(rt, label, resume, calls):
    _check_choice(rt)
    if resume:
        assert rt.head_id == "child-restore"
    else:
        _draw(rt, label)
    calls.clear()
    sport, anchors = _finish(rt, "again-" if resume else label + "-")
    expected = "native" if os.environ["SQUASH_GEN2_NATIVE_MATCH_RNG"] == "verify" else "python"
    assert len(calls) >= 3 and set(calls) == {expected}, calls
    return sport, anchors


def _continue(path, operation, label, identity):
    from tests.support.gen2_legacy_rng import L5Runtime, L5Store, audit

    calls = _observe()
    run, source, root = identity
    pointer = CHILD if label == "fork" else source
    resume = operation == "resume"
    with closing(L5Store(path, run_id=run)) as store:
        parent = store.branch_head(run, source)
        with closing(L5Runtime.open(store, run, source, pointer=pointer)) as rt:
            assert rt.header["branch_id"] == pointer and rt.header["sporting_branch_id"] == source
            sport, anchors = _play_branch(rt, label, resume, calls)
            head = rt.head_id
            if pointer == CHILD and not resume:
                rt.restore("fork-draw", "child-restore")
        if pointer == CHILD:
            assert store.branch_head(run, source) == parent
    calls.clear()
    revisions = audit(path, run, pointer, 14 if resume else 10)["revisions"]
    assert len(calls) >= 3 and set(calls) == {"python"}, calls
    assert revisions[head]["owner"] == pointer
    assert revisions[root]["owner"] == source
    return dict(sport=sport, anchors=anchors, root=revisions[head]["root"], parent=parent[1])


if __name__ == "__main__":
    from beta_engine.experiment_gen2.internal import configure_internal_runtime

    configure_internal_runtime()
    op, database, case, *identity = sys.argv[1:]
    file = Path(database)
    if op == "create":
        result = _create(file, case, int(identity[0]), identity[1] == "1")
    elif op == "damage":
        result = _damage(file, identity[0], identity[1])
    else:
        result = _continue(file, op, case, identity)
    print(json.dumps(result))
