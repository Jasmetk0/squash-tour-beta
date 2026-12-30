"""One real Q/Main campaign with a scheduled opening prospect and a W2 arrival."""

import os
import subprocess
import sys
from contextlib import closing
from pathlib import Path


def test_opening_prospect_survives_automatic_entry_and_play(tmp_path):
    env = {k: v for k, v in os.environ.items() if not k.startswith(("G2_", "SQUASH_GEN2_"))}
    env.update(PYTHONHASHSEED="13", BETA_ENGINE_MATCH_WORKERS="0", SQUASH_GEN2_NATIVE="0")
    subprocess.run([sys.executable, "-m", "tests.experiment_gen2.test_gen2_intake_entry",
                    str(tmp_path / "entry.sqlite")], check=True, env=env, timeout=180)


def _automatic(path):
    from beta_engine.domain.calendar.run_calendar import RunCalendar
    from beta_engine.experiment_gen2.native_auto_entry import reviewed_package
    from beta_engine.experiment_gen2.native_creation import (
        RunCalendarInitialPoolPreviewRequest,
        create,
    )
    from tests.experiment_gen2.test_gen2_v3_contracts import MATH, VERSION, _auto
    from tests.support.gen2_legacy_rng import L5Runtime, L5Store, audit

    # Same seed as the native Entry fixture, with one W1 and one W2 arrival.
    clock = RunCalendar(52, 1, 2030, 2)
    settings = {
        "name": "Automatic", "clock": clock, "edition_package": reviewed_package(clock),
        "generation": RunCalendarInitialPoolPreviewRequest(
            world_package_id="official_fax_world", target_pool_size=72, seed=3136,
        ),
        "weekly_rng": VERSION, "numerics": MATH, "cohort_target": 44,
    }
    preview = create(path, **settings)
    created = create(path, confirmation=preview["preview_fingerprint"], **settings)
    run, branch = created["run_id"], created["branch_id"]
    pid = "PR-2030-W01-GER-0001-BA008C4E6664D443C82A"
    with closing(L5Store(path, run_id=run)) as store, closing(L5Runtime.open(store, run, branch)) as rt:
        assert len(rt.world.players) == 72
        assert pid not in {p.player_id for p in rt.world.players}
        # Existing fixture verifies W2 admission, Turn Pro, eligibility,
        # real Entry decisions, six matches and a published ranking in W8.
        _auto(rt)
        weeks = [rt.history_at(i) for i in range(8)]
        checkpoint_ids = [p.player_id for p in rt.cp.players]
    audit(path, run, branch, 16)
    # A perfectly reproducible history can be incomplete. Compare with the
    # scheduled W1 identity independently of receipt and Replay consistency.
    assert checkpoint_ids.count(pid) == 1
    for ordinal, (life, health) in enumerate(weeks):
        assert [p.player_id for p in life.players].count(pid) == 1
        assert [p.player_id for p in health.players].count(pid) == 1
        assert [p.player_id for p in life.birth_event.births].count(pid) == int(ordinal == 0)


if __name__ == "__main__":
    from beta_engine.experiment_gen2.internal import configure_internal_runtime

    configure_internal_runtime()
    _automatic(Path(sys.argv[1]))
