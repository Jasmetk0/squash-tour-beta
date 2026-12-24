"""A tour step that SQLite refuses to store leaves no trace in later Saved revisions."""

from contextlib import closing
import json
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys

import pytest

ROOT = Path(__file__).resolve().parents[2]
CUP = "refused-cup"
# Finish the two prepared tournaments, reach week 6 and play one more there.
STEPS = (
    ("create-edition", None), ("next-slot", None), ("next-slot", None),
    ("confirm-result", "parallel-a"), ("confirm-result", "parallel-b"), ("transition", None), ("transition", None),
    ("submit", CUP), ("approve", CUP), ("draw", CUP), ("next-slot", None), ("next-slot", None),
    ("confirm-result", CUP), ("transition", None),
)


@pytest.mark.pr_critical
def test_refused_step_leaves_no_trace_in_saved_revisions(prepared_slots_w52, tmp_path):
    from tests.api.test_calendar_global_slots import copy_database
    from tests.api.test_gen2_internal import invoke

    seed, before = prepared_slots_w52
    source, career = tmp_path / "source.sqlite", tmp_path / "career.sqlite"
    copy_database(seed, source)
    subprocess.run(invoke("migrate", source, career, "--run", "run", "--branch", "branch",
                          "--saved-head", before["saved_head_revision_id"]), check=True, timeout=120)
    players = [player["player_id"] for player in before["players"]]
    child = subprocess.run(
        [sys.executable, "-m", "tests.api.test_gen2_refused_step_write", str(career), *players],
        cwd=ROOT, capture_output=True, text=True, timeout=200,
    )
    assert child.returncode == 0, child.stderr
    roots = json.loads(child.stdout.splitlines()[-1])
    assert len(roots["undisturbed"]) == len(STEPS)
    # Every step is refused once and then repeated unchanged.
    assert roots["repeated"] == roots["undisturbed"]
    # The refused applications never return; four other players enter instead.
    assert roots["others after refusal"] == roots["others"]
    assert roots["quota retry"] == roots["undisturbed"]
    assert roots["quota replacement"] == roots["others"]


def _request(runtime, number, entrants, *, name=None):
    from beta_engine.application.calendar_tour_service import CalendarTourCommand
    from tests.api.test_calendar_tour_flow import command

    action, edition_id = STEPS[number]
    data = {"player_ids": entrants} if action == "submit" else None
    if action == "create-edition":
        week = runtime.state.week.model_dump(mode="json")
        data = {
            "schema_version": "calendar_tournament_edition.v2",
            "simulation_seed": 891,
            "edition_id": CUP,
            "name": "Refused Cup",
            "week": {**week, "week": 6},
            "announcement_week": {**week, "week": 5},
            "start_slot": 1,
            "main_entrant_count": 4,
            "ranked": True,
            "validity_weeks": 52,
            "point_table": {"champion": 100, "finalist": 60, "semifinal": 30},
        }
    reviewed = CalendarTourCommand.model_validate(command(
        runtime.tour_view(), action, name=name or f"step-{number}", edition_id=edition_id, data=data,
    ))
    return {
        "command": reviewed.model_dump(mode="json"),
        "expected_preview_fingerprint": runtime.preview(reviewed)[0]["preview_fingerprint"],
        "explicit_confirmation": True,
    }


def _refuse(runtime, database, request):
    """Execute while another connection owns the write lock, so the journal cannot store the step."""
    before = runtime.tour_fingerprint, runtime.cp_fp, runtime.draft_version, len(runtime.pending)
    runtime.store.db.execute("PRAGMA busy_timeout = 0")
    with closing(sqlite3.connect(database, isolation_level=None)) as other:
        other.execute("BEGIN IMMEDIATE")
        with pytest.raises(sqlite3.OperationalError, match="locked"):
            runtime.execute(request)
        other.execute("ROLLBACK")
    assert (runtime.tour_fingerprint, runtime.cp_fp, runtime.draft_version, len(runtime.pending)) == before


def _full(runtime, request):
    """SQLite's real pager limit forces SQLITE_FULL without filling the host filesystem."""
    db = runtime.store.db
    before = runtime.tour_fingerprint, runtime.cp_fp, runtime.draft_version, len(runtime.pending), runtime.draft_link
    assert not db.in_transaction
    original = db.execute("PRAGMA max_page_count").fetchone()[0]
    db.execute("CREATE TABLE quota_probe (padding BLOB)")
    size = db.execute("PRAGMA page_size").fetchone()[0]
    pages = db.execute("PRAGMA page_count").fetchone()[0]
    amount = (db.execute("PRAGMA freelist_count").fetchone()[0] + 8) * size
    assert amount <= 16 * 1024 * 1024
    db.execute(f"""CREATE TEMP TRIGGER force_full AFTER INSERT ON main.l5_drafts
                  BEGIN INSERT INTO quota_probe VALUES (zeroblob({amount})); END""")
    try:
        assert db.execute(f"PRAGMA max_page_count={pages}").fetchone()[0] == pages
        with pytest.raises(sqlite3.OperationalError) as err:
            runtime.execute(request)
        assert err.value.sqlite_errorcode == sqlite3.SQLITE_FULL, repr(err.value)
        assert not db.in_transaction
        assert db.execute("SELECT COUNT(*) FROM l5_drafts").fetchone() == (0,)
        assert db.execute("SELECT COUNT(*) FROM quota_probe").fetchone() == (0,)
    finally:
        db.execute(f"PRAGMA max_page_count={original}")
        db.execute("DROP TRIGGER force_full")
        db.execute("DROP TABLE quota_probe")
    assert (runtime.tour_fingerprint, runtime.cp_fp, runtime.draft_version, len(runtime.pending), runtime.draft_link) == before


def _play(database, entrants, *, refuse_all=False, refused_entrants=None, quota=None):
    """Play and save every step; return the Saved root after each one."""
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime, L5Store

    roots = {}
    with closing(L5Store(database, run_id="run")) as store, closing(L5Runtime.open(store, "run", "branch")) as runtime:
        for number, (action, _) in enumerate(STEPS):
            if action == "submit" and refused_entrants:
                _refuse(runtime, database, _request(runtime, number, refused_entrants, name="refused"))
            request = _request(runtime, number, entrants)
            if action == "submit" and quota is not None:
                _full(runtime, request if entrants == quota else _request(runtime, number, quota, name="quota"))
            if refuse_all:
                _refuse(runtime, database, request)
            runtime.execute(request)
            runtime.save(f"saved-{number}")
            roots[f"{number} {action}"] = runtime.head_root
    return roots


def _main(career, *players):
    from beta_engine.experiment_gen2.internal import configure_internal_runtime

    configure_internal_runtime()
    first, second = list(players[:4]), list(players[4:8])

    def copy(name):
        return Path(shutil.copy(career, career.with_name(f"{name}.sqlite")))

    print(json.dumps({
        "quota retry": _play(copy("quota-retry"), first, quota=first),
        "quota replacement": _play(copy("quota-replacement"), second, quota=first),
        "undisturbed": _play(copy("undisturbed"), first),
        "repeated": _play(copy("repeated"), first, refuse_all=True),
        "others": _play(copy("others"), second),
        "others after refusal": _play(copy("others-after-refusal"), second, refused_entrants=first),
    }))


if __name__ == "__main__":
    _main(Path(sys.argv[1]), *sys.argv[2:])
