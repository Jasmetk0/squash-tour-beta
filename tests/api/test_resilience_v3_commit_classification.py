"""V3: commit-boundary classification at every write path, not only ORM statements.

V2 counted a request's committed writes from the SQL text SQLAlchemy sent
(``INSERT``/``UPDATE``/...). Two real gaps, reproduced here:

* A transaction that writes only through statements whose text does not
  start with a DML verb (a raw driver cursor, a ``WITH ... INSERT`` common
  table expression, a leading comment) was not counted. A later fault in the
  same request would have been answered "rolled back, repeat" although the
  write was committed: the one misclassification that must never happen.
* Commits into a disposable validation database (Run/Branch archive import)
  were counted as the request's writes. When the real import then failed and
  SQLite rolled it back, the Admin was told the import "may have taken
  effect" and not to repeat it.

Now SQLite's own change counter of the connection decides (plus the DDL
verbs), and a disposable engine is excluded from request tracking.
"""

from __future__ import annotations

import json
import sqlite3

import pytest
from sqlalchemy import text

from beta_engine.infrastructure.db.commit_tracking import (
    exclude_from_request_tracking,
    new_tracker,
    request_write_tracker,
)
from beta_engine.infrastructure.db.engine import DatabaseSettings, create_session_factory, create_sqlite_engine
from tests.api.test_saved_revision_history_api import ApiServer
from tests.api.test_storage_fault_resilience_http import call
from tests.support.fault_kit import logical_dump

pytestmark = [pytest.mark.pr_critical]


@pytest.fixture
def factory(tmp_path):
    engine = create_sqlite_engine(DatabaseSettings(url=f"sqlite:///{tmp_path / 'tracked.db'}"))
    with engine.begin() as connection:
        connection.execute(text("CREATE TABLE t (n INTEGER)"))
    yield create_session_factory(engine)
    engine.dispose()


def _raw_driver_insert(session):
    session.connection().connection.driver_connection.execute("INSERT INTO t VALUES (1)")


def _cte_insert(session):
    session.execute(text("WITH v(n) AS (SELECT 2) INSERT INTO t SELECT n FROM v"))


def _commented_insert(session):
    session.execute(text("/* audit */ INSERT INTO t VALUES (3)"))


def _orm_text_insert(session):
    session.execute(text("INSERT INTO t VALUES (4)"))


@pytest.mark.parametrize("write", [_raw_driver_insert, _cte_insert, _commented_insert, _orm_text_insert])
def test_every_committed_write_is_counted_whatever_its_sql_text(factory, write):
    with request_write_tracker(new_tracker()) as tracker:
        with factory.begin() as session:
            write(session)
        assert tracker["committed_writes"] == 1


def test_read_only_and_rolled_back_transactions_are_not_counted(factory):
    with request_write_tracker(new_tracker()) as tracker:
        with factory.begin() as session:
            session.execute(text("SELECT count(*) FROM t")).all()
        with pytest.raises(RuntimeError), factory.begin() as session:
            _raw_driver_insert(session)
            raise RuntimeError("abort before COMMIT")
        assert tracker["committed_writes"] == 0


def test_a_disposable_engine_never_counts_as_the_request_committing(tmp_path, factory):
    disposable = create_sqlite_engine(DatabaseSettings(url=f"sqlite:///{tmp_path / 'scratch.db'}"))
    exclude_from_request_tracking(disposable)
    try:
        with request_write_tracker(new_tracker()) as tracker:
            with disposable.begin() as connection:
                connection.execute(text("CREATE TABLE scratch (n INTEGER)"))
                connection.execute(text("INSERT INTO scratch VALUES (1)"))
            assert tracker["committed_writes"] == 0
            with factory.begin() as session:
                _orm_text_insert(session)
            assert tracker["committed_writes"] == 1
    finally:
        disposable.dispose()


def test_busy_isolated_archive_validation_is_reported_as_nothing_committed(tmp_path, monkeypatch):
    """Preview writes nothing to the target; its scratch validation DB had committed its schema.

    Synthetic (labelled): SQLITE_BUSY at the validation engine's first INSERT
    (DBAPI level, SQLite's own error code), the same injection point V1 used
    for its full-scratch-volume test. (I/O errors are always "verify after
    restart" by design, so a lock error is the case that can say "rolled back".)
    """
    from sqlalchemy import event

    from beta_engine.infrastructure.db import engine as engine_module
    from tests.api.test_run_branch_archive_api import archive_root, export, raw_request

    with ApiServer(database_url=f"sqlite:///{tmp_path / 'source.db'}") as source:
        status, run, _ = call("POST", source.base_url + "/run-containers", {"display_name": "Archived"})
        assert status == 201, run
        raw, _ = export(source, run["run_id"], run["viewer_branch_id"])

    original_create = engine_module.create_sqlite_engine

    def validation_engine_with_busy_scratch(settings):
        created = original_create(settings)
        if "run-branch-archive-" in settings.url:
            @event.listens_for(created, "before_cursor_execute")
            def _busy(_conn, _cursor, statement, *_args):
                if statement.lstrip().upper().startswith("INSERT"):
                    exc = sqlite3.OperationalError("database is locked")
                    exc.sqlite_errorcode, exc.sqlite_errorname = 5, "SQLITE_BUSY"
                    raise exc
        return created

    target_db = tmp_path / "target.db"
    with ApiServer(database_url=f"sqlite:///{target_db}") as target:
        before = logical_dump(target_db)
        monkeypatch.setattr(engine_module, "create_sqlite_engine", validation_engine_with_busy_scratch)
        status, body = raw_request(archive_root(target) + "/import/preview", raw)
        monkeypatch.setattr(engine_module, "create_sqlite_engine", original_create)
        detail = json.loads(body)["detail"]
        assert status == 503, detail
        assert detail["code"] == "storage_busy"
        assert detail["failed_operation"] == "not_committed_rolled_back", detail
        assert detail["retryable"] is True
        assert logical_dump(target_db) == before
        status, body = raw_request(archive_root(target) + "/import/preview", raw)
        assert status == 200, body[:2000]
