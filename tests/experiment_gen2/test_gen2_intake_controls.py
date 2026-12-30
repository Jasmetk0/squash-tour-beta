"""MA-09-0009 controls. A Run without a planned cohort has no birthdays to adopt."""

import json
import os
import subprocess
import sys
from contextlib import closing
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
MODULE = "tests.experiment_gen2.test_gen2_intake_controls"
V2 = "logical-week.v2"
V3 = "sport-rng.v3"
# Native opening on buuk ecdf78ffa25f32352c27218dd91f1fd3f3369db0.
V2_ROOTS = {
    52: "ddb2282cf7856207181384f9e67b5aad489b25e79c7dfcd14e82fa3131106bb0",
    61: "74e12e4bc26e4656cbde8339dde78e7028b2a3c9280aa6f4d4941e3f6062a30a",
}


@pytest.mark.smoke
@pytest.mark.parametrize("width, offset", [(52, 1), (61, 37)])
def test_no_planned_cohort(tmp_path, width, offset):
    # Native creation configures process-wide switches. Start a clean interpreter
    # both for creation and for the cold replay of the exact SQLite files.
    env = {k: v for k, v in os.environ.items() if not k.startswith(("G2_", "SQUASH_GEN2_"))}
    env.update(PYTHONPATH=str(ROOT / "src"), BETA_ENGINE_MATCH_WORKERS="0", SQUASH_GEN2_NATIVE="0")
    args = [sys.executable, "-m", MODULE, str(tmp_path), str(width), str(offset)]
    saved = subprocess.check_output(args, cwd=ROOT, env=dict(env, PYTHONHASHSEED="0"), timeout=90)
    evidence = json.loads(saved)
    assert evidence["default"] == evidence[V2]
    assert evidence[V2]["opening"][1] == V2_ROOTS[width]
    assert evidence[V3]["run"] != evidence[V2]["run"]
    subprocess.run([*args, "reopen"], cwd=ROOT, env=dict(env, PYTHONHASHSEED="13"),
                   input=saved, check=True, timeout=90)


def _check(rt, mode, ordinal, players):
    assert rt.cp.week.ordinal == rt.signed.week.ordinal == ordinal
    assert rt.world.weekly_rng == (V2 if mode == "default" else mode)
    assert rt.source is None and not rt.pending and not rt.sink.pending
    origin = rt.summary["facts"]["native_creation"]
    assert "cohort_target" not in origin["command"] and "future_cohort" not in origin
    life = rt.lifecycle[ordinal]
    assert len(set(players)) == len(players) == 24
    for roster in (rt.world, life, rt.cp, rt.health):
        assert sorted(p.player_id for p in roster.players) == players
    for state in (life, rt.health):
        assert getattr(state, "birth_event", None) is None


def _save(path, mode, clock):
    from beta_engine.experiment_gen2.native_creation import (
        RunCalendarInitialPoolPreviewRequest,
        create,
    )
    from tests.support.gen2_legacy_rng import L5Runtime, L5Store, step

    generation = RunCalendarInitialPoolPreviewRequest(
        world_package_id="official_fax_world", target_pool_size=24, seed=3136,
    )
    inputs = {"name": "control", "clock": clock, "generation": generation}
    if mode != "default":
        inputs["weekly_rng"] = mode
    if mode != V3:
        with pytest.raises(ValueError, match="Explicit sport-rng.v3"):
            create(path, cohort_target=200, **inputs)
        assert not path.exists()
    preview = create(path, **inputs)
    assert not path.exists()
    created = create(path, confirmation=preview["preview_fingerprint"], **inputs)
    run, branch = created["run_id"], created["branch_id"]
    with closing(L5Store(path, run_id=run)) as store, closing(L5Runtime.open(store, run, branch)) as rt:
        players = sorted(p.player_id for p in rt.world.players)
        opening = rt.head_id, rt.head_root
        assert opening == (created["revision_id"], created["root"])
        _check(rt, mode, 0, players)
        step(rt, "transition", "transition")
        rt.save("W2")
        _check(rt, mode, 1, players)
        return {"run": run, "branch": branch, "opening": opening, "w2": rt.head_root, "players": players}


def _reopen(path, mode, saved):
    from beta_engine.experiment_gen2.runtime_l5 import (
        L5Runtime,
        L5Store,
        historical_reader,
    )
    from tests.support.gen2_legacy_rng import audit

    run, branch = saved["run"], saved["branch"]
    audit(path, run, branch, steps=1)
    with closing(L5Store(path, run_id=run)) as store, closing(L5Runtime.open(store, run, branch)) as rt:
        head = ("W2", saved["w2"])
        assert (rt.head_id, rt.head_root) == head
        _check(rt, mode, 1, saved["players"])
        opening = tuple(saved["opening"])
        chain = store.authenticated_lineage(run, branch, expected_head=head)
        assert len(chain) == 2 and chain[1][:2] == opening
        changes = store.db.total_changes
        with historical_reader(rt, branch, branch, opening, semantic=True) as prior:
            assert (prior.head_id, prior.head_root) == opening
            _check(prior, mode, 0, saved["players"])
        assert store.db.total_changes == changes
        assert tuple(store.branch_head(run, branch)) == head


if __name__ == "__main__":
    from beta_engine.experiment_gen2.internal import configure_internal_runtime

    configure_internal_runtime()
    from beta_engine.domain.calendar.run_calendar import RunCalendar

    directory = Path(sys.argv[1])
    if sys.argv[-1] == "reopen":
        for label, saved in json.load(sys.stdin).items():
            _reopen(directory / f"{label}.sqlite", label, saved)
    else:
        clock = RunCalendar(int(sys.argv[2]), int(sys.argv[3]), 2030, 2)
        print(json.dumps({label: _save(directory / f"{label}.sqlite", label, clock)
                          for label in ("default", V2, V3)}))
