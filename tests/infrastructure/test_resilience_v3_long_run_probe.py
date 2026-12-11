"""V3: the experimental season-boundary probe is cheap, read-only and catches trends."""

from __future__ import annotations

import sqlite3

import pytest

from beta_engine.infrastructure.db import DatabaseSettings, create_sqlite_engine
from beta_engine.infrastructure.db.models import Base
from tests.support.fault_kit import logical_dump
from tools.resilience import long_run_probe

pytestmark = [pytest.mark.pr_critical]


@pytest.fixture
def database(tmp_path):
    path = tmp_path / "engine.db"
    engine = create_sqlite_engine(DatabaseSettings(url=f"sqlite:///{path}"))
    Base.metadata.create_all(engine)
    engine.dispose()
    with sqlite3.connect(path) as connection:
        connection.execute("CREATE TABLE season_payload (body BLOB)")
    return path


def test_probe_is_read_only_bounded_and_clean_on_a_healthy_database(database):
    before = logical_dump(database)
    result = long_run_probe.probe(database)
    assert result["advisory_only"] is True
    assert result["record"]["quick_check_ok"] is True
    assert not [f for f in result["findings"] if f["severity"] != "info"], result["findings"]
    assert result["record"]["probe_seconds"] < long_run_probe.QUICK_CHECK_BUDGET_SECONDS
    assert logical_dump(database) == before


def test_growth_trend_projects_a_space_shortfall_before_it_happens(database):
    first = long_run_probe.probe(database)["record"]
    with sqlite3.connect(database) as connection:
        connection.executemany("INSERT INTO season_payload VALUES (randomblob(65536))", [()] * 32)
    # A volume this run would outgrow at this growth per season.
    result = long_run_probe.probe(database, previous=first, remaining_seasons=10**7)
    codes = {f["code"] for f in result["findings"]}
    assert "projected_space_shortfall" in codes
    assert result["record"]["growth_bytes_since_previous"] > 0


def test_a_wal_that_keeps_growing_between_boundaries_is_reported(database, monkeypatch):
    monkeypatch.setattr(long_run_probe, "_WAL_STARVED_BYTES", 1024 * 1024)
    with sqlite3.connect(database) as connection:
        connection.execute("PRAGMA journal_mode=WAL")
    first = long_run_probe.probe(database, include_preflight=False)["record"]
    reader = sqlite3.connect(database)
    reader.execute("BEGIN")
    reader.execute("SELECT count(*) FROM season_payload").fetchall()  # holds a snapshot
    try:
        with sqlite3.connect(database) as writer:
            for _ in range(4):
                writer.execute("INSERT INTO season_payload VALUES (randomblob(1048576))")
                writer.commit()
        result = long_run_probe.probe(database, previous=first, include_preflight=False)
    finally:
        reader.close()
    assert "wal_growing_between_boundaries" in {f["code"] for f in result["findings"]}
