"""Storage fault classification from REAL SQLite/OS failures on disposable files."""

from __future__ import annotations

import errno
import json
import os
import sqlite3
from contextlib import closing
from pathlib import Path

import pytest
from fastapi import HTTPException
from sqlalchemy import event, text
from sqlalchemy.exc import IntegrityError, OperationalError

from beta_engine.infrastructure.db.engine import DatabaseSettings, create_sqlite_engine
from beta_engine.infrastructure.db.storage_faults import (
    MEMORY_EXHAUSTED,
    STORAGE_BUSY,
    STORAGE_CORRUPT,
    STORAGE_FULL,
    STORAGE_IO_ERROR,
    StorageUnavailableError,
    classify_storage_error,
    is_missing_schema_object,
)
from tests.support.sqlite_reader import read_only_database

pytestmark = pytest.mark.pr_critical


def _raised(action):
    try:
        action()
    except BaseException as exc:  # noqa: BLE001 - the test inspects the real error
        return exc
    raise AssertionError("expected a real SQLite failure")


def _table(path: Path) -> None:
    with closing(sqlite3.connect(path)) as connection:
        connection.execute("CREATE TABLE t (id INTEGER PRIMARY KEY, body BLOB)")
        connection.execute("INSERT INTO t (body) VALUES (zeroblob(8192))")
        connection.commit()


def test_real_sqlite_full_busy_readonly_corrupt_and_unopenable_are_classified(tmp_path):
    full = tmp_path / "full.db"
    _table(full)
    with closing(sqlite3.connect(full)) as connection:
        pages = connection.execute("PRAGMA page_count").fetchone()[0]
        connection.execute(f"PRAGMA max_page_count={pages}")
        exc = _raised(lambda: connection.execute("INSERT INTO t (body) VALUES (zeroblob(65536))"))
    assert classify_storage_error(exc).kind == STORAGE_FULL
    assert classify_storage_error(exc).source == "SQLITE_FULL"

    busy = tmp_path / "busy.db"
    _table(busy)
    with closing(sqlite3.connect(busy, isolation_level=None)) as holder, \
            closing(sqlite3.connect(busy, timeout=0, isolation_level=None)) as waiter:
        holder.execute("BEGIN IMMEDIATE")
        exc = _raised(lambda: waiter.execute("BEGIN IMMEDIATE"))
        holder.execute("ROLLBACK")
    fault = classify_storage_error(exc)
    assert fault.kind == STORAGE_BUSY and fault.retryable and fault.http_status == 503

    with read_only_database(full) as connection:
        exc = _raised(lambda: connection.execute("DELETE FROM t"))
    assert classify_storage_error(exc).kind == STORAGE_IO_ERROR
    assert classify_storage_error(exc).source == "SQLITE_READONLY"

    not_a_database = tmp_path / "garbage.db"
    not_a_database.write_bytes(b"not a database file at all" * 400)
    with closing(sqlite3.connect(not_a_database)) as connection:
        exc = _raised(lambda: connection.execute("SELECT * FROM sqlite_master").fetchall())
    assert classify_storage_error(exc).kind == STORAGE_CORRUPT

    damaged = tmp_path / "damaged.db"
    _table(damaged)
    with closing(sqlite3.connect(damaged)) as connection:
        page_size = connection.execute("PRAGMA page_size").fetchone()[0]
    raw = bytearray(damaged.read_bytes())
    raw[page_size:page_size + 64] = b"\xff" * 64  # the table's b-tree page header
    damaged.write_bytes(bytes(raw))
    with closing(sqlite3.connect(damaged)) as connection:
        exc = _raised(lambda: connection.execute("SELECT count(*) FROM t").fetchall())
    assert classify_storage_error(exc).kind == STORAGE_CORRUPT
    assert classify_storage_error(exc).failed_operation == "unknown_verify_after_restart"

    exc = _raised(lambda: sqlite3.connect(tmp_path / "missing-dir" / "x.db").execute("SELECT 1"))
    assert classify_storage_error(exc).kind == STORAGE_IO_ERROR


def test_wrapped_chain_os_and_memory_faults_and_genuine_non_faults(tmp_path):
    engine = create_sqlite_engine(DatabaseSettings(url=f"sqlite:///{tmp_path / 'wrapped.db'}"))
    with engine.begin() as connection:
        connection.execute(text("CREATE TABLE u (id INTEGER PRIMARY KEY)"))
        connection.execute(text("INSERT INTO u VALUES (1)"))

    @event.listens_for(engine, "before_cursor_execute")
    def _limit(conn, *_args):
        driver = conn.connection.driver_connection
        driver.execute(f"PRAGMA max_page_count={driver.execute('PRAGMA page_count').fetchone()[0]}")

    def grow():
        with engine.begin() as connection:
            connection.execute(text("CREATE TABLE grow (body BLOB)"))
            connection.execute(text("INSERT INTO grow VALUES (zeroblob(100000))"))

    wrapped = _raised(grow)
    assert isinstance(wrapped, OperationalError)
    try:
        raise HTTPException(status_code=500, detail="internal") from wrapped
    except HTTPException as http_error:
        assert classify_storage_error(http_error).kind == STORAGE_FULL
    event.remove(engine, "before_cursor_execute", _limit)

    def insert_duplicate():
        with engine.begin() as connection:
            connection.execute(text("INSERT INTO u VALUES (1)"))

    duplicate = _raised(insert_duplicate)
    assert isinstance(duplicate, IntegrityError)
    assert classify_storage_error(duplicate) is None
    missing = _raised(lambda: engine.connect().execute(text("SELECT * FROM absent_table")))
    assert classify_storage_error(missing) is None and is_missing_schema_object(missing)
    assert not is_missing_schema_object(wrapped)
    engine.dispose()

    assert classify_storage_error(OSError(errno.ENOSPC, "No space left on device")).kind == STORAGE_FULL
    assert classify_storage_error(OSError(errno.EIO, "Input/output error")).kind == STORAGE_IO_ERROR
    assert classify_storage_error(FileNotFoundError(errno.ENOENT, "missing")) is None
    memory_fault = classify_storage_error(MemoryError())
    assert memory_fault.kind == MEMORY_EXHAUSTED
    assert memory_fault.failed_operation == "unknown_verify_after_restart"
    assert memory_fault.retryable is False
    assert classify_storage_error(ValueError("stale fingerprint")) is None
    unavailable = StorageUnavailableError(classify_storage_error(MemoryError()), "Saved v2 read")
    assert not isinstance(unavailable, ValueError)  # never a 409 conflict in routers
    assert classify_storage_error(unavailable).kind == MEMORY_EXHAUSTED


def test_engine_pins_full_synchronous_durability_in_wal_mode(tmp_path):
    engine = create_sqlite_engine(DatabaseSettings(url=f"sqlite:///{tmp_path / 'durable.db'}"))
    try:
        for _ in range(2):  # every pooled connection, not only the first
            with engine.connect() as connection:
                assert connection.exec_driver_sql("PRAGMA journal_mode").scalar() == "wal"
                assert connection.exec_driver_sql("PRAGMA synchronous").scalar() == 2
    finally:
        engine.dispose()


def test_provenance_reads_raise_storage_faults_instead_of_returning_no_provenance(tmp_path):
    from beta_engine.infrastructure.db import (
        SimulationPersistenceRepository,
        create_session_factory,
    )

    engine = create_sqlite_engine(DatabaseSettings(url=f"sqlite:///{tmp_path / 'provenance.db'}"))
    repository = SimulationPersistenceRepository(engine=engine, session_factory=create_session_factory(engine))
    repository.bootstrap_schema()
    assert repository.list_generated_player_provenance(run_id="run") == []

    def io_error_on_provenance(_conn, _cursor, statement, *_args):
        if "FROM run_generated_player_provenance" in statement:
            exc = sqlite3.OperationalError("disk I/O error")
            exc.sqlite_errorcode, exc.sqlite_errorname = 10, "SQLITE_IOERR"
            raise exc

    event.listen(engine, "before_cursor_execute", io_error_on_provenance)
    with pytest.raises(OperationalError, match="disk I/O error"):
        repository.list_generated_player_provenance(run_id="run")
    with pytest.raises(OperationalError, match="disk I/O error"):
        repository.list_generated_player_provenance_history(season_lt=2100)
    event.remove(engine, "before_cursor_execute", io_error_on_provenance)

    # An older database genuinely without the optional table still reads as empty.
    with engine.begin() as connection:
        connection.execute(text("DROP TABLE run_generated_player_provenance"))
    assert repository.list_generated_player_provenance(run_id="run") == []
    engine.dispose()


def _legacy_service(path):
    from beta_engine.application.api_services import SimulationApiService
    from beta_engine.infrastructure.db import SimulationPersistenceRepository, create_session_factory

    engine = create_sqlite_engine(DatabaseSettings(url=f"sqlite:///{path}"))
    repository = SimulationPersistenceRepository(engine=engine, session_factory=create_session_factory(engine))
    return engine, repository, SimulationApiService(repository=repository)


def _child_evidence(repository, service):
    state = repository.load_season_state(run_id="run-child")
    return {
        "provenance": sorted(map(repr, service.list_generated_player_provenance(run_id="run-child"))),
        "players": sorted(map(repr, repository.list_next_season_players(run_id="run-child", to_season=2028))),
        "state": state.model_dump() if state is not None else None,
        "plan": repr(repository.get_run_talent_plan(run_id="run-child")),
    }


@pytest.mark.smoke
def _bootstrap(service):
    return service.bootstrap_next_season_run(run_id="run-parent", child_run_id="run-child")


def _parent_copies(tmp_path, names):
    parent_db = tmp_path / "parent.db"
    engine, _repository, service = _legacy_service(parent_db)
    service.initialize_run(run_id="run-parent", season=2027, seed=6767, config_version=None, config_fingerprint=None)
    service.simulate_full_season(run_id="run-parent")
    service.rollover_to_next_season(run_id="run-parent")
    engine.dispose()
    copies = {name: tmp_path / f"{name}.db" for name in names}
    for path in copies.values():
        with closing(sqlite3.connect(parent_db)) as source, closing(sqlite3.connect(path)) as target:
            source.backup(target)
    return copies


def _uninterrupted_control(path):
    engine, repository, service = _legacy_service(path)
    _bootstrap(service)
    control = _child_evidence(repository, service)
    parent = {row.player_id: row for row in service.list_generated_player_provenance(run_id="run-parent")}
    carried = [row for row in service.list_generated_player_provenance(run_id="run-child")
               if row.source_type == "rollover_carried"]
    assert carried and all(row.origin_source_type is not None for row in carried)
    assert all(row.origin_season == parent[row.player_id].origin_season for row in carried)
    engine.dispose()
    return control


def _is_parent_provenance_read(statement, parameters):
    return "FROM run_generated_player_provenance" in statement and "run-parent" in repr(parameters)


def _io_error_on_parent_provenance(armed):
    def listener(_conn, _cursor, statement, parameters, *_args):
        if armed["on"] and _is_parent_provenance_read(statement, parameters):
            exc = sqlite3.OperationalError("disk I/O error")
            exc.sqlite_errorcode, exc.sqlite_errorname = 10, "SQLITE_IOERR"
            raise exc
    return listener


def _assert_read_fault_fails_closed_then_completes(path, control):
    """(1) Disk I/O error while reading the parent's provenance."""
    engine, repository, service = _legacy_service(path)
    armed = {"on": True}
    event.listen(engine, "before_cursor_execute", _io_error_on_parent_provenance(armed))
    with pytest.raises(OperationalError, match="disk I/O error"):
        _bootstrap(service)
    assert repository.load_season_state(run_id="run-child") is None
    assert repository.list_generated_player_provenance(run_id="run-child") == []
    armed["on"] = False
    assert _bootstrap(service).already_bootstrapped is False
    assert _child_evidence(repository, service) == control
    assert _bootstrap(service).already_bootstrapped is True
    assert _child_evidence(repository, service) == control
    engine.dispose()


def _exhaust_pages(engine):
    with engine.connect() as connection:
        driver = connection.connection.driver_connection
        pages = driver.execute("PRAGMA page_count").fetchone()[0]
        driver.execute(f"PRAGMA max_page_count={pages}")
        try:
            driver.execute("CREATE TABLE exhausted (body BLOB)")
            driver.execute("INSERT INTO exhausted VALUES (zeroblob(1000000))")
        finally:
            driver.execute("PRAGMA max_page_count=4294967294")


def _assert_disk_full_after_provenance_then_completes(path, control):
    """(2) Real SQLITE_FULL after provenance was committed, before players/state."""
    engine, repository, service = _legacy_service(path)
    real_replace = repository.replace_next_season_players

    def disk_full(**kwargs):
        if kwargs.get("run_id") == "run-child":
            _exhaust_pages(engine)
        return real_replace(**kwargs)

    repository.replace_next_season_players = disk_full
    with pytest.raises(sqlite3.OperationalError) as raised:
        _bootstrap(service)
    assert classify_storage_error(raised.value).kind == STORAGE_FULL
    assert repository.load_season_state(run_id="run-child") is None
    repository.replace_next_season_players = real_replace
    _bootstrap(service)
    assert _child_evidence(repository, service) == control
    engine.dispose()


def test_interrupted_legacy_next_season_bootstrap_fails_closed_and_the_same_command_completes_it_exactly(tmp_path):
    """Before: an I/O error silently dropped every carried origin, and any crash
    after the child Run row blocked the child forever ("no season state")."""
    copies = _parent_copies(tmp_path, ("control", "read-fault", "write-fault"))
    control = _uninterrupted_control(copies["control"])
    _assert_read_fault_fails_closed_then_completes(copies["read-fault"], control)
    _assert_disk_full_after_provenance_then_completes(copies["write-fault"], control)


def test_atomic_json_replacement_is_durable_and_disk_full_keeps_original(tmp_path, monkeypatch):
    from beta_engine.infrastructure import atomic_json_file

    target = tmp_path / "countries.json"
    target.write_text(json.dumps({"version": 1}), encoding="utf-8")
    synced = []
    real_fsync = os.fsync
    monkeypatch.setattr(atomic_json_file.os, "fsync", lambda fd: (synced.append(fd), real_fsync(fd)))
    atomic_json_file.replace_json_file(target, {"version": 2})
    assert json.loads(target.read_text(encoding="utf-8")) == {"version": 2}
    assert len(synced) == (1 if os.name == "nt" else 2)  # staged file, then directory

    class FullDiskFile:
        def __init__(self, handle):
            self.handle = handle

        def __getattr__(self, name):
            return getattr(self.handle, name)

        def __enter__(self):
            self.handle.__enter__()
            return self

        def __exit__(self, *args):
            return self.handle.__exit__(*args)

        def write(self, _payload):
            raise OSError(errno.ENOSPC, "No space left on device")

    named = atomic_json_file.tempfile.NamedTemporaryFile
    monkeypatch.setattr(atomic_json_file.tempfile, "NamedTemporaryFile",
                        lambda *a, **k: FullDiskFile(named(*a, **k)))
    with pytest.raises(OSError) as raised:
        atomic_json_file.replace_json_file(target, {"version": 3})
    assert classify_storage_error(raised.value).kind == STORAGE_FULL
    assert json.loads(target.read_text(encoding="utf-8")) == {"version": 2}
    assert sorted(p.name for p in tmp_path.iterdir()) == ["countries.json"]


def _usage(free):
    import shutil

    return shutil._ntuple_diskusage(total=1_000 * 1024**3, used=0, free=free)


def _data_files(directory):
    # The -shm wal-index is volatile shared memory every WAL reader updates
    # (read marks) and SQLite rebuilds; the database and WAL are the data.
    return {p.name: (p.stat().st_size, p.stat().st_mtime_ns, p.read_bytes())
            for p in directory.iterdir() if not p.name.endswith("-shm")}


def _free_space(monkeypatch, free_bytes):
    from beta_engine.infrastructure.db import storage_health

    monkeypatch.setattr(storage_health.shutil, "disk_usage", lambda _p: _usage(free_bytes))


def _reason_codes(report):
    return [reason["code"] for reason in report["reasons"]]


def _healthy_wal_database(path):
    _table(path)
    connection = sqlite3.connect(path)
    connection.execute("PRAGMA journal_mode=WAL")
    connection.execute("INSERT INTO t (body) VALUES (zeroblob(4096))")
    connection.commit()
    return connection  # kept open so the WAL is not checkpointed away


def test_storage_health_reports_free_space_without_writing(tmp_path, monkeypatch):
    from beta_engine import storage_check
    from beta_engine.infrastructure.db.storage_health import inspect_storage

    healthy = tmp_path / "healthy.db"
    with closing(_healthy_wal_database(healthy)):
        files = _data_files(tmp_path)
        _free_space(monkeypatch, 100 * 1024**3)
        for mode in ("quick", "full"):
            report = inspect_storage(healthy, integrity=mode)
            assert report["status"] == "ok" and report["reasons"] == []
            assert report["integrity"] == {"mode": mode, "ok": True, "messages": ["ok"]}
            assert report["sqlite"]["journal_mode"] == "wal"
            assert report["database"]["wal_bytes"] > 0
        # Read-only: no byte, size or timestamp of the database or its WAL changed.
        assert _data_files(tmp_path) == files

        _free_space(monkeypatch, 1024**3)
        report = inspect_storage(healthy)
        assert report["status"] == "warning" and _reason_codes(report) == ["free_space_low"]
        _free_space(monkeypatch, 100 * 1024**2)
        report = inspect_storage(healthy)
        assert report["status"] == "critical" and report["reasons"][0]["message_cs"]
        assert storage_check.main([str(healthy), "--integrity", "quick"]) == 2

    _free_space(monkeypatch, 100 * 1024**3)
    assert storage_check.main([str(healthy)]) == 0


def _damage_first_btree_page(path):
    _table(path)
    with closing(sqlite3.connect(path)) as connection:
        page_size = connection.execute("PRAGMA page_size").fetchone()[0]
    raw = bytearray(path.read_bytes())
    raw[page_size:page_size + 64] = b"\xff" * 64
    path.write_bytes(bytes(raw))


def test_storage_health_reports_physical_damage_and_missing_database(tmp_path, monkeypatch):
    from beta_engine import storage_check
    from beta_engine.infrastructure.db.storage_health import inspect_storage

    _free_space(monkeypatch, 100 * 1024**3)
    damaged = tmp_path / "damaged.db"
    _damage_first_btree_page(damaged)
    report = inspect_storage(damaged, integrity="full")
    assert report["status"] == "critical" and report["integrity"]["ok"] is False
    assert _reason_codes(report) == ["integrity_failed"]
    assert storage_check.main([str(damaged)]) == 2

    garbage = tmp_path / "garbage.db"
    garbage.write_bytes(b"x" * 8192)
    assert _reason_codes(inspect_storage(garbage, integrity="quick")) == ["integrity_failed"]
    missing = inspect_storage(tmp_path / "absent" / "engine.db")
    assert missing["status"] == "critical" and _reason_codes(missing) == ["database_missing"]
