"""SQLite component controls for the real HTTP W52 fixture's copy boundary."""

import json
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from dataclasses import replace
from hashlib import sha256
from pathlib import Path
from types import SimpleNamespace

import pytest

from tests.api.test_calendar_global_slots import copy_database
from tests.api.test_native_full_simulation_prepared_step import _copy
from tests.support.sqlite_seed import SQLiteSeed, finish_seed_server

pytestmark = pytest.mark.pr_critical


@pytest.fixture
def live(tmp_path):
    path = tmp_path / "live #1.db"
    with closing(sqlite3.connect(path)) as db:
        assert db.execute("PRAGMA journal_mode=WAL").fetchone() == ("wal",)
        db.executescript(
            "CREATE TABLE run_branches(run_id, branch_id, saved_head_revision_id);"
            "CREATE TABLE branch_saved_revisions(run_id, branch_id, revision_id);"
            "INSERT INTO run_branches VALUES('run', 'branch', 'r1');"
            "INSERT INTO branch_saved_revisions VALUES('run', 'branch', 'r1');"
        )
    return path


def version(path):
    with closing(sqlite3.connect(path)) as db:
        return db.execute("PRAGMA user_version").fetchone()[0]


@pytest.mark.parametrize("clone", [copy_database, _copy])
def test_capture_includes_committed_wal_but_later_writes_never_reach_private_consumers(tmp_path, live, clone):
    main = live.read_bytes()
    with closing(sqlite3.connect(live)) as writer:
        writer.execute("PRAGMA wal_autocheckpoint=0")
        writer.execute("PRAGMA user_version=42")
        writer.commit()
        assert live.read_bytes() == main and Path(str(live) + "-wal").stat().st_size
        seed = SQLiteSeed.capture(live, expected_head="r1")
        writer.execute("PRAGMA user_version=122")
        writer.commit()
        assert live.read_bytes() == main and version(live) == 122
        for name in ("left", "right"):
            target = tmp_path / name
            clone(seed, target)
            assert target.read_bytes() == seed.image and version(target) == 42
            with closing(sqlite3.connect(target)) as child:
                child.execute("PRAGMA user_version=99")
                child.commit()
            assert version(target) == 99 and version(live) == 122
    seed.verify()


@pytest.mark.parametrize("sql", [
    "UPDATE run_branches SET saved_head_revision_id='r2'",
    "DELETE FROM branch_saved_revisions",
    "UPDATE branch_saved_revisions SET run_id='other'",
    "UPDATE branch_saved_revisions SET branch_id='other'",
    "INSERT INTO branch_saved_revisions SELECT * FROM branch_saved_revisions",
])
def test_missing_changed_or_ambiguous_saved_head_rejects_capture(live, sql):
    with closing(sqlite3.connect(live)) as db:
        db.execute(sql)
        db.commit()
    with pytest.raises(AssertionError, match="Saved HEAD"):
        SQLiteSeed.capture(live, expected_head="r1")


def test_failed_capture_never_publishes_an_empty_or_partial_input(tmp_path, live):
    with pytest.raises(ValueError):
        SQLiteSeed.capture(live, expected_head="")
    original = live.read_bytes()
    live.write_bytes(b"broken sqlite input")
    with pytest.raises(sqlite3.DatabaseError):
        SQLiteSeed.capture(live, expected_head="r1")
    assert set(tmp_path.iterdir()) == {live}
    live.write_bytes(original)
    SQLiteSeed.capture(live, expected_head="r1").verify()
    missing = tmp_path / "missing.db"
    with pytest.raises(FileNotFoundError):
        SQLiteSeed.capture(missing, expected_head="r1")
    assert not missing.exists()


def test_interrupted_capture_can_retry_unchanged_input(monkeypatch, live):
    original_read = Path.read_bytes

    def interrupt(path):
        if path.name == "backup.db":
            raise InterruptedError("capture interrupted")
        return original_read(path)

    # Even a read-only connection can create empty WAL/SHM sidecars at the
    # live source. Keep a real committed WAL open and prove it survives.
    with closing(sqlite3.connect(live)) as writer:
        writer.execute("PRAGMA user_version=71")
        writer.commit()
        wal = Path(str(live) + "-wal")
        paths = set(live.parent.iterdir())
        before = live.read_bytes(), wal.read_bytes()
        with monkeypatch.context() as patch:
            patch.setattr(Path, "read_bytes", interrupt)
            with pytest.raises(InterruptedError, match="interrupted"):
                SQLiteSeed.capture(live, expected_head="r1")
        assert set(live.parent.iterdir()) == paths
        assert (live.read_bytes(), wal.read_bytes()) == before
        target = live.parent / "retry.db"
        SQLiteSeed.capture(live, expected_head="r1").clone(target)
        assert version(target) == 71


def test_corrupt_or_mutable_input_never_opens_target(live, tmp_path):
    seed = SQLiteSeed.capture(live, expected_head="r1")
    path = tmp_path / "working.db"
    for broken in (replace(seed, digest=b"other"), replace(seed, image=seed.image[:-1]),
                   replace(seed, image=bytearray(seed.image)), replace(seed, digest=bytearray(seed.digest))):
        with pytest.raises(AssertionError, match="seed changed"):
            broken.clone(path)
        assert not path.exists()
    seed.clone(path)
    assert sha256(path.read_bytes()).digest() == seed.digest


@pytest.mark.parametrize("suffix", ["", "-wal", "-shm", "-journal"])
def test_preexisting_database_or_sidecar_is_preserved_and_refused(live, tmp_path, suffix):
    seed = SQLiteSeed.capture(live, expected_head="r1")
    target = tmp_path / "consumer.db"
    existing = target.with_name(target.name + suffix)
    existing.write_bytes(b"existing private evidence")
    with pytest.raises(FileExistsError):
        seed.clone(target)
    assert existing.read_bytes() == b"existing private evidence"
    assert target.exists() == (suffix == "")


def test_torn_clone_is_rejected_and_fresh_target_is_safe(tmp_path, live, monkeypatch):
    seed = SQLiteSeed.capture(live, expected_head="r1")
    bad = tmp_path / "partial.db"
    original_open = Path.open

    def damaged(path, mode="r", *args, **kwargs):
        if mode == "rb" and path == bad:
            path.write_bytes(b"torn")
        return original_open(path, mode, *args, **kwargs)

    with monkeypatch.context() as patch:
        patch.setattr(Path, "open", damaged)
        with pytest.raises(AssertionError, match="clone differs"):
            seed.clone(bad)
    with pytest.raises(FileExistsError):
        seed.clone(bad)
    good = tmp_path / "fresh.db"
    seed.clone(good)
    assert good.read_bytes() == seed.image


def test_parallel_consumers_and_failed_writer_cannot_change_each_other(live, tmp_path):
    seed = SQLiteSeed.capture(live, expected_head="r1")

    def independent(index):
        path = tmp_path / f"private-{index}.db"
        seed.clone(path)
        assert version(path) == 0
        with closing(sqlite3.connect(path)) as db:
            db.execute(f"PRAGMA user_version={index}")
            db.commit()
        if index == 2:
            raise RuntimeError("consumer stopped after commit")
        return version(path)

    with ThreadPoolExecutor(max_workers=4) as pool:
        futures = [pool.submit(independent, index) for index in (4, 2, 1, 3)]
        with pytest.raises(RuntimeError, match="stopped"):
            futures[1].result()
        assert [futures[i].result() for i in (0, 2, 3)] == [4, 1, 3]
    assert independent(5) == 5
    seed.verify()


@pytest.mark.parametrize("damage", ["truncated", "header", "version", "mutable"])
def test_failed_backup_read_cannot_authenticate_itself(tmp_path, live, monkeypatch, damage):
    original_read = Path.read_bytes

    def corrupt(path):
        image = original_read(path)
        if path.name != "backup.db":
            return image
        if damage == "truncated":
            return image[:-4096]
        if damage == "header":
            return b"!" + image[1:]
        if damage == "version":
            return image[:60] + (122).to_bytes(4, "big") + image[64:]
        return bytearray(image)

    with monkeypatch.context() as patch:
        patch.setattr(Path, "read_bytes", corrupt)
        with pytest.raises(AssertionError, match="seed changed"):
            SQLiteSeed.capture(live, expected_head="r1")
    target = tmp_path / "correct.db"
    SQLiteSeed.capture(live, expected_head="r1").clone(target)
    assert version(target) == 0


def test_interrupted_api_startup_must_finish_before_pool_disposal():
    # Component test for cleanup ordering. The W52 source still uses ApiServer.
    state = SimpleNamespace(should_exit=False)
    calls = []

    def joined(timeout):
        assert timeout == 10 and state.should_exit
        calls.append("joined")

    thread = SimpleNamespace(is_alive=lambda: not calls, join=joined)
    engine = SimpleNamespace(dispose=lambda: calls.append("disposed"))
    runtime = SimpleNamespace(repository=SimpleNamespace(_engine=engine))
    app = SimpleNamespace(state=SimpleNamespace(runtime=runtime))
    server = SimpleNamespace(thread=thread, server=state, app=app)
    finish_seed_server(server)
    assert calls == ["joined", "disposed"]
    thread.is_alive = lambda: True
    with pytest.raises(RuntimeError, match="did not stop"):
        finish_seed_server(server)
    assert calls == ["joined", "disposed", "joined"]


@pytest.fixture
def w52_receipt(live):
    calendar = {
        "schema_version": "run_calendar.v1", "weeks_per_year": 52,
        "season_start_year_week": 1, "start_year": 2030, "season_count": 2,
    }
    with closing(sqlite3.connect(live)) as db:
        db.execute("CREATE TABLE runs(run_id, metadata_json)")
        db.execute("INSERT INTO runs VALUES('run', ?)", (json.dumps({"run_calendar": calendar}),))
        db.commit()
    return {
        "saved": True, "run_id": "run", "branch_id": "branch", "saved_head_revision_id": "r1",
        "run_calendar": calendar,
        "state": {"week": {"calendar": calendar.copy(), "season_index": 0, "week": 4}},
        "players": [{"player_id": str(number)} for number in range(8)],
    }


@pytest.mark.parametrize(("field", "wrong"), [
    ("saved", 1), ("saved", "false"), ("run_id", "other"), ("branch_id", "other"),
    ("saved_head_revision_id", "wrong"),
])
def test_w52_needs_the_exact_clean_saved_branch(live, w52_receipt, field, wrong):
    with pytest.raises(AssertionError, match="W52|Saved HEAD"):
        SQLiteSeed.capture_w52(live, {**w52_receipt, field: wrong})


@pytest.mark.parametrize(("field", "wrong"), [
    ("weeks_per_year", 6), ("season_start_year_week", True), ("season_count", 1),
    ("start_year", 2000), ("schema_version", "other"),
])
def test_w52_inspect_and_position_cannot_choose_a_different_calendar(live, w52_receipt, field, wrong):
    for clock in (w52_receipt["run_calendar"], w52_receipt["state"]["week"]["calendar"]):
        original = clock[field]
        clock[field] = wrong
        with pytest.raises(AssertionError, match="calendar"):
            SQLiteSeed.capture_w52(live, w52_receipt)
        clock[field] = original
    SQLiteSeed.capture_w52(live, w52_receipt).verify()


@pytest.mark.parametrize(("field", "wrong"), [("season_index", False), ("week", 4.0), ("week", 3)])
def test_w52_requires_the_prepared_week(live, w52_receipt, field, wrong):
    w52_receipt["state"]["week"][field] = wrong
    with pytest.raises(AssertionError, match="week four"):
        SQLiteSeed.capture_w52(live, w52_receipt)


@pytest.mark.parametrize("replacement", ["0", "", None])
def test_w52_rejects_duplicate_or_missing_players(live, w52_receipt, replacement):
    w52_receipt["players"][-1]["player_id"] = replacement
    with pytest.raises(AssertionError, match="player"):
        SQLiteSeed.capture_w52(live, w52_receipt)


def test_matching_head_cannot_hide_a_shorter_calendar_in_the_wal(live, w52_receipt):
    SQLiteSeed.capture_w52(live, w52_receipt).verify()
    original = live.read_bytes()
    with closing(sqlite3.connect(live)) as writer:
        writer.execute("PRAGMA wal_autocheckpoint=0")
        writer.execute("UPDATE runs SET metadata_json=json_set(metadata_json, '$.run_calendar.weeks_per_year', 6)")
        writer.commit()
        assert live.read_bytes() == original
        assert writer.execute("SELECT saved_head_revision_id FROM run_branches").fetchall() == [("r1",)]
        with pytest.raises(AssertionError, match="calendar"):
            SQLiteSeed.capture_w52(live, w52_receipt)
