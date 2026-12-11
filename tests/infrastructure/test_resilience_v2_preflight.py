"""V2: the advisory operational preflight detects problems without changing them.

Real SQLite engine schema. The interrupted bootstrap row is written directly
(the state V1's P2-1 crash leaves); the WAL anomaly is produced for real by a
reader that holds its snapshot while a writer keeps committing.
"""

from __future__ import annotations

import sqlite3
from contextlib import closing

import pytest
from sqlalchemy import text

from beta_engine.application.operational_preflight import operational_preflight
from beta_engine.infrastructure.db.engine import DatabaseSettings, create_session_factory, create_sqlite_engine
from beta_engine.infrastructure.db.models import Base
from tests.support.storage_faults import logical_dump

pytestmark = [pytest.mark.pr_critical, pytest.mark.smoke]


def _engine_database(path):
    engine = create_sqlite_engine(DatabaseSettings(url=f"sqlite:///{path}"))
    Base.metadata.create_all(engine)
    return engine, create_session_factory(engine)


def _codes(report):
    return [finding["code"] for finding in report["findings"]]


def test_preflight_is_read_only_and_names_an_interrupted_bootstrap(tmp_path):
    database = tmp_path / "engine.db"
    engine, factory = _engine_database(database)
    assert _codes(operational_preflight(factory, database)) == []
    with engine.begin() as connection:
        connection.execute(text(
            "INSERT INTO simulation_runs (run_id, season, seed, source_type) "
            "VALUES ('child', 2028, 7, 'rollover_bootstrap')"
        ))
    before = logical_dump(database)
    report = operational_preflight(factory, database)
    assert _codes(report) == ["interrupted_season_bootstrap"]
    assert report["findings"][0]["details"] == {"run_id": "child"}
    assert report["status"] in {"warning", "critical"} and report["advisory_only"] is True
    assert logical_dump(database) == before
    engine.dispose()


def test_preflight_detects_a_wal_that_cannot_checkpoint(tmp_path):
    database = tmp_path / "engine.db"
    engine, factory = _engine_database(database)
    with closing(sqlite3.connect(database, isolation_level=None)) as reader, \
            closing(sqlite3.connect(database, isolation_level=None)) as writer:
        writer.execute("CREATE TABLE ballast (body BLOB)")
        reader.execute("BEGIN")
        reader.execute("SELECT count(*) FROM ballast").fetchone()  # held snapshot
        for _ in range(70):
            writer.execute("INSERT INTO ballast VALUES (randomblob(1048576))")
        report = operational_preflight(factory, database)
        assert "wal_not_checkpointing" in _codes(report)
        reader.execute("COMMIT")
        writer.execute("DROP TABLE ballast")
        writer.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    assert "wal_not_checkpointing" not in _codes(operational_preflight(factory, database))
    engine.dispose()
