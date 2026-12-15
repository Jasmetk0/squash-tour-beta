"""SQLite component tests for the W6 storage-fault input and its private VACUUM copies."""

import json
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from dataclasses import replace
from hashlib import sha256
from pathlib import Path
from types import SimpleNamespace

import pytest

from beta_engine.api import deps
from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.infrastructure.db.saved_v2_hooks import ENVIRONMENT_VARIABLE
from beta_engine.infrastructure.db.saved_v2_store import FORMAT
from tests.api import conftest
from tests.api import test_storage_fault_resilience_http as faults
from tests.support.sqlite_seed import SQLiteSeed
from tests.support.storage_faults import compact_copy, logical_dump

pytestmark = pytest.mark.pr_critical


@pytest.fixture
def live(tmp_path, monkeypatch):
    monkeypatch.delenv(ENVIRONMENT_VARIABLE, raising=False)
    path = tmp_path / "live #1.db"
    with closing(sqlite3.connect(path)) as db:
        assert db.execute("PRAGMA journal_mode=WAL").fetchone() == ("wal",)
        db.executescript(
            "CREATE TABLE runs(run_id, metadata_json);"
            "CREATE TABLE run_branches(run_id, branch_id, saved_head_revision_id);"
            "CREATE TABLE branch_saved_revisions(run_id, branch_id, revision_id);"
            "CREATE TABLE run_saved_storage_formats(run_id, storage_format);"
            "INSERT INTO run_branches VALUES('run', 'branch', 'r1');"
            "INSERT INTO branch_saved_revisions VALUES('run', 'branch', 'r1');"
            "CREATE TABLE ballast AS SELECT zeroblob(65536);"
            "DROP TABLE ballast;"
        )
        data = {"run_calendar": RunCalendar(6, 1, 2030, 2).to_metadata()}
        db.execute("INSERT INTO runs VALUES('run', ?)", (json.dumps(data),))
        db.commit()
        assert db.execute("PRAGMA freelist_count").fetchone()[0] > 0
    return path


def _version(path):
    with closing(sqlite3.connect(path.resolve(strict=True).as_uri() + "?mode=ro", uri=True)) as db:
        assert db.execute("PRAGMA freelist_count").fetchone() == (0,)
        assert db.execute("PRAGMA journal_mode").fetchone() == ("wal",)
        return db.execute("PRAGMA user_version").fetchone()[0]


def test_committed_wal_cannot_flow_into_later_storage_fault_copies(live, tmp_path):
    main = live.read_bytes()
    with closing(sqlite3.connect(live)) as writer:
        writer.execute("PRAGMA wal_autocheckpoint=0")
        writer.execute("PRAGMA user_version=7")
        seed = SQLiteSeed.capture(live, expected_head="r1")
        writer.execute("PRAGMA user_version=122")
        assert live.read_bytes() == main and Path(str(live) + "-wal").stat().st_size
        before, after = tmp_path / "old.db", tmp_path / "private #1.db"
        # Unsealed per-test inputs must still include all committed pages.
        compact_copy(live, before)
        assert _version(before) == 122
        compact_copy(faults.prepared.__wrapped__(seed), after)
        assert _version(after) == 7 and logical_dump(after) == logical_dump(before)
        assert live.read_bytes() == main
    seed.verify()


def test_parallel_storage_fault_copies_stay_independent_after_one_failure(live, tmp_path):
    seed = SQLiteSeed.capture(live, expected_head="r1")

    def consume(number):
        target = tmp_path / f"private-{number}.db"
        compact_copy(seed, target)
        assert _version(target) == 0
        with closing(sqlite3.connect(target)) as writer:
            writer.execute(f"PRAGMA user_version={number}")
        if number == 3:
            raise RuntimeError("stop after the write")
        return _version(target)

    with ThreadPoolExecutor(max_workers=4) as pool:
        futures = [pool.submit(consume, i) for i in (4, 3, 1, 2)]
        with pytest.raises(RuntimeError, match="after the write"):
            futures[1].result()
        assert [futures[i].result() for i in (0, 2, 3)] == [4, 1, 2]
    assert consume(5) == 5
    seed.verify()


def test_unsealed_or_damaged_seed_cannot_vacuum_an_existing_target(live, tmp_path):
    seed = SQLiteSeed.capture(live, expected_head="r1")
    with pytest.raises(TypeError, match="immutable"):
        faults.prepared.__wrapped__(live)
    target = tmp_path / "private.db"
    with pytest.raises(AssertionError, match="seed changed"):
        compact_copy(replace(seed, image=seed.image[:-1]), target)
    assert not target.exists()
    for suffix in ("-wal", "-shm", "-journal", ""):
        existing = target.with_name(target.name + suffix)
        existing.write_bytes(b"do not overwrite")
        with pytest.raises(FileExistsError):
            compact_copy(seed, target)
        assert existing.read_bytes() == b"do not overwrite"
        existing.unlink()


@pytest.mark.parametrize("damage", ["calendar", "format", "opt-in"])
def test_unrelated_or_misconfigured_storage_seed_cannot_be_used(live, tmp_path, monkeypatch, damage):
    with closing(sqlite3.connect(live)) as db:
        if damage == "calendar":
            data = {"run_calendar": RunCalendar(52, 1, 2030, 2).to_metadata()}
            db.execute("UPDATE runs SET metadata_json=?", (json.dumps(data),))
        if damage == "format":
            db.execute("INSERT INTO run_saved_storage_formats VALUES('run', ?)", (FORMAT,))
        db.commit()
    seed = SQLiteSeed.capture(live, expected_head="r1")
    if damage == "opt-in":
        monkeypatch.setenv(ENVIRONMENT_VARIABLE, "saved_v2")
    with pytest.raises(AssertionError, match="calendar|Saved format"):
        compact_copy(seed, tmp_path / "wrong.db")


@pytest.mark.parametrize("phase", ["enter", "ready", "inspect"])
def test_interrupted_preparation_restores_ids_and_disposes_the_server(tmp_path, monkeypatch, phase):
    original = deps.uuid4
    disposed = []

    def interrupt(where):
        assert isinstance(deps.uuid4, faults.Ids)
        if phase == where:
            raise InterruptedError(where)

    class Server:
        def __enter__(self):
            interrupt("enter")
            return self

        def __exit__(self, *_):
            return None

    server = Server()
    server.thread = SimpleNamespace(is_alive=lambda: False)
    engine = SimpleNamespace(dispose=lambda: disposed.append(True))
    runtime = SimpleNamespace(repository=SimpleNamespace(_engine=engine))
    server.app = SimpleNamespace(state=SimpleNamespace(runtime=runtime))
    monkeypatch.setattr(faults, "ApiServer", lambda database_url: server)
    monkeypatch.setattr(faults, "ready", lambda *_: interrupt("ready"))
    monkeypatch.setattr(faults, "inspect", lambda *_: interrupt("inspect"))
    with pytest.raises(InterruptedError, match=phase):
        faults.build_storage_fault_seed(tmp_path)
    assert deps.uuid4 is original and disposed == [True] and not (tmp_path / "base.db").exists()


def test_teardown_detects_replacement_even_with_an_updated_digest(live, tmp_path, monkeypatch):
    seed = SQLiteSeed.capture(live, expected_head="r1")
    monkeypatch.setattr(faults, "build_storage_fault_seed", lambda _: seed)
    factory = SimpleNamespace(mktemp=lambda _: tmp_path)
    generator = conftest.storage_fault_seed.__wrapped__(factory)
    assert next(generator) is seed
    replacement = seed.image[:60] + (122).to_bytes(4, "big") + seed.image[64:]
    object.__setattr__(seed, "image", replacement)
    object.__setattr__(seed, "digest", sha256(replacement).digest())
    seed.verify()
    with pytest.raises(AssertionError, match="replaced"):
        generator.close()
