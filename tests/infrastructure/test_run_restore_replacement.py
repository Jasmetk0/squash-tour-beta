"""Actual SQLite recovery/identity guards with cheap production metadata Runs."""

from __future__ import annotations

from contextlib import closing
from dataclasses import dataclass
import sqlite3

import pytest
from sqlalchemy import text

from beta_engine.application.run_container_creation_service import RunContainerCreationService
from beta_engine.application.run_working_draft_service import RunWorkingDraftService
from beta_engine.domain.run_branch_archive import Archive, pack
from beta_engine.infrastructure.db.engine import (
    DatabaseSettings, create_session_factory, create_sqlite_engine,
)
from beta_engine.infrastructure.db.repositories import SimulationPersistenceRepository
from beta_engine.infrastructure.db import run_restore_replacement as writer
from beta_engine.infrastructure.db.run_branch_archive import collect_archive, conflicts
from beta_engine.infrastructure.db.run_restore_inventory import read_run_restore_inventory
from beta_engine.infrastructure.db.run_restore_inventory_records import (
    canonical_bytes, quote_identifier, sqlite_cell,
)
from beta_engine.infrastructure.db.run_restore_projection import (
    PROJECTION_TABLES, read_metadata_projection,
)
from beta_engine.infrastructure.db.run_restore_reservations import (
    TABLE, ReservedIdentity, declared_objects, ensure_reservations, reserve_identities,
)

pytestmark = pytest.mark.pr_critical
REVIEWED_AT = "2026-12-12 12:00:00"


def _id(prefix):
    return lambda kind: f"{prefix}.{kind}"


def _repository(path, storage):
    engine = create_sqlite_engine(DatabaseSettings(
        url=f"sqlite:///{path}", new_run_saved_storage=storage,
    ))
    return engine, SimulationPersistenceRepository(
        engine=engine, session_factory=create_session_factory(engine),
    )


def _fork(repository, name):
    return repository.create_branch_from_saved_revision_atomically(
        run_id="A.run", source_branch_id="A.branch", source_revision_id="A.saved-revision",
        branch_id=f"A.{name}", working_draft_id=f"A.{name}.draft",
        requested_display_name=name,
    )


def _export(repository):
    with repository._session_factory() as session:
        session.execute(text("BEGIN"))
        return collect_archive(
            repository, session, run_id="A.run", branch_id="A.branch", full_run=True,
        )


def _advance(repository):
    service = RunWorkingDraftService(repository, _id("A.new"))
    draft = service.stage_viewer_branch(
        run_id="A.run", branch_id="A.branch", viewer_branch_id="A.Second",
        expected_draft_version=0,
    )
    saved = service.save(run_id="A.run", branch_id="A.branch", expected_draft_version=draft.draft_version)
    service.stage_viewer_branch(
        run_id="A.run", branch_id="A.branch", viewer_branch_id="A.Discarded",
        expected_draft_version=saved.working_draft.draft_version,
    )


@pytest.fixture(scope="module", params=("v1", "saved_v2"))
def template(tmp_path_factory, request):
    path = tmp_path_factory.mktemp("metadata-restore") / "template.db"
    engine, repository = _repository(path, request.param)
    try:
        repository.bootstrap_schema()
        for prefix in ("A", "B"):
            RunContainerCreationService(repository, _id(prefix)).create_empty_run(display_name=f"Run {prefix}")
        _fork(repository, "Second")
        raw = _export(repository)
        _fork(repository, "Discarded")
        _advance(repository)
    finally:
        engine.dispose()
    with closing(sqlite3.connect(path)) as connection:
        connection.execute("INSERT INTO run_follows VALUES ('A.run','player','p1',1)")
        connection.execute("INSERT INTO run_notification_states VALUES ('A.run','A.branch','n1','seen',1)")
        connection.execute(
            "INSERT INTO run_package_identity_allocators VALUES ('A.run',17) "
            "ON CONFLICT(run_id) DO UPDATE SET next_run_local_id=max(next_run_local_id,17)"
        )
        connection.commit()
    return path, raw, request.param


@dataclass
class Database:
    repository: object
    path: object
    replacement: object
    original: object


def _projection(path):
    with closing(sqlite3.connect(path)) as connection:
        connection.execute("BEGIN")
        return read_metadata_projection(connection, "A.run")


@pytest.fixture
def database(template, tmp_path):
    path = tmp_path / "target.db"
    source_path, raw, storage = template
    with closing(sqlite3.connect(source_path.as_uri() + "?mode=ro", uri=True)) as source:
        with closing(sqlite3.connect(path)) as target:
            source.backup(target)
    # A recorded format must survive even if today's NEW Run setting differs.
    engine, repository = _repository(path, "saved_v2" if storage == "v1" else "v1")
    try:
        yield Database(repository, path, writer.MetadataReplacement(Archive(raw), REVIEWED_AT), _projection(path))
    finally:
        engine.dispose()


def _apply(database):
    with database.repository._session_factory.begin() as session:
        session.execute(text("BEGIN IMMEDIATE"))
        return writer.apply_metadata_replacement(database.repository, session, database.replacement)


def _return(database):
    with database.repository._session_factory.begin() as session:
        session.execute(text("BEGIN IMMEDIATE"))
        return writer.return_metadata_projection(database.repository, session, database.original)


def _read_inventory(path, run_id):
    with closing(sqlite3.connect(path)) as connection:
        connection.execute("BEGIN")
        return read_run_restore_inventory(connection, run_id)


def _row_bytes(rows):
    return tuple(sorted(canonical_bytes([sqlite_cell(value) for value in row]) for row in rows))


def _dump(path):
    with closing(sqlite3.connect(path)) as connection:
        catalog = connection.execute(
            "SELECT type,name,tbl_name,sql FROM main.sqlite_schema ORDER BY type,name"
        ).fetchall()
        tables = {}
        for kind, name, _owner, _sql in catalog:
            if kind == "table":
                tables[name] = _row_bytes(connection.execute(f"SELECT * FROM main.{quote_identifier(name)}"))
        return catalog, tables


def _rows(table):
    return _row_bytes(table.rows)


def _reserved(path):
    with closing(sqlite3.connect(path)) as connection:
        return set(connection.execute(f"SELECT namespace,identity,run_id FROM main.{TABLE}"))


def _insert_raw(connection, table, row):
    columns = ", ".join(quote_identifier(name) for name in row)
    marks = ", ".join("?" for _ in row)
    connection.execute(
        f"INSERT INTO main.{quote_identifier(table)}({columns}) VALUES({marks})", tuple(row.values()),
    )


def test_review_does_not_create_guards_or_modify_the_read_snapshot(database):
    before = _dump(database.path)
    with database.repository._session_factory() as session:
        session.execute(text("BEGIN"))
        raw = session.connection().connection.driver_connection
        changes = raw.total_changes
        review = writer.review_metadata_replacement(database.repository, session, database.replacement)
        assert review == {"can_replace": True, "blockers": [], "target_fingerprint": database.original.fingerprint}
        assert raw.total_changes == changes
    assert _dump(database.path) == before


def test_selective_replace_and_raw_return_preserve_other_run_format_floor_and_dirty_draft(database):
    result = _apply(database)
    assert result.coverage_complete
    replaced = _projection(database.path)
    assert len(replaced.archive.revisions) == 1
    assert len(replaced.archive.branches) == 2
    assert {row["updated_at"] for row in replaced.table("branch_working_drafts").dictionaries()} == {REVIEWED_AT}
    for table in ("run_follows", "run_notification_states", "run_saved_storage_formats"):
        assert _rows(replaced.table(table)) == _rows(database.original.table(table))
    with closing(sqlite3.connect(database.path)) as connection:
        connection.execute("INSERT INTO run_follows VALUES ('B.run','player','after-preview',1)")
        connection.commit()
    before_b = _read_inventory(database.path, "B.run").fingerprint
    returned = _return(database)
    assert returned.coverage_complete
    restored = _projection(database.path)
    for name in PROJECTION_TABLES:
        if name != "saved_revision_nodes":
            assert _rows(restored.table(name)) == _rows(database.original.table(name)), name
    assert set(_rows(database.original.table("saved_revision_nodes"))) <= set(_rows(restored.table("saved_revision_nodes")))
    assert _read_inventory(database.path, "B.run").fingerprint == before_b
    assert ("run_branches", "A.Discarded", "A.run") in _reserved(database.path)
    assert ("branch_saved_revisions", "A.new.saved-revision", "A.run") in _reserved(database.path)
    assert ("branch_revision_audit_events", "A.new.revision-audit-event", "A.run") in _reserved(database.path)


@pytest.mark.parametrize("hook", ("delete_metadata", "install_archive", "_finish"))
def test_failure_rolls_back_rows_and_first_time_guard_ddl(database, monkeypatch, hook):
    before = _dump(database.path)
    real = getattr(writer, hook)

    def fail_after_actual_operation(*args, **kwargs):
        real(*args, **kwargs)
        raise RuntimeError("injected after actual recovery step")

    with monkeypatch.context() as patch:
        patch.setattr(writer, hook, fail_after_actual_operation)
        with pytest.raises(RuntimeError, match="injected"):
            _apply(database)
    assert _dump(database.path) == before
    assert _apply(database).coverage_complete


def test_return_failure_rolls_back_scoped_rows_and_released_reservations(database, monkeypatch):
    _apply(database)
    before = _dump(database.path)
    real = writer.restore_projection_rows

    def fail_after_rows(*args, **kwargs):
        real(*args, **kwargs)
        raise RuntimeError("return after raw rows")

    with monkeypatch.context() as patch:
        patch.setattr(writer, "restore_projection_rows", fail_after_rows)
        with pytest.raises(RuntimeError, match="return after raw rows"):
            _return(database)
    assert _dump(database.path) == before
    assert _return(database).coverage_complete


@pytest.mark.parametrize("table,identity", (
    ("run_branches", "A.Discarded"),
    ("branch_states", "A.Discarded"),
    ("branch_working_drafts", "A.Discarded.draft"),
    ("branch_saved_revisions", "A.new.saved-revision"),
    ("branch_revision_audit_events", "A.new.revision-audit-event"),
))
def test_ordinary_sql_insert_cannot_recycle_removed_global_id(database, table, identity):
    _apply(database)
    key = {
        "run_branches": "branch_id", "branch_states": "branch_id",
        "branch_working_drafts": "draft_id", "branch_saved_revisions": "revision_id",
        "branch_revision_audit_events": "audit_event_id",
    }[table]
    row = next(row for row in database.original.table(table).dictionaries() if row[key] == identity)
    row["run_id"] = "B.run"
    before = _dump(database.path)
    with closing(sqlite3.connect(database.path)) as connection:
        with pytest.raises(sqlite3.IntegrityError, match="run_restore_identity_reserved"):
            _insert_raw(connection, table, row)
        connection.rollback()
    assert _dump(database.path) == before


def _with_incoming_branch(archive):
    branches = [row.model_dump() for row in archive.branches]
    branches.append({
        "branch_id": "incoming-only", "display_name": "Incoming", "status": "active",
        "branch_seed": None, "forked_from_branch_id": "A.branch",
        "forked_from_saved_revision_id": "A.saved-revision",
        "saved_head_revision_id": "A.saved-revision", "metadata_json": "{}", "role": "included",
    })
    return Archive(pack(
        run=archive.run.model_dump(), branches=sorted(branches, key=lambda row: row["branch_id"]),
        revisions=[row.model_dump() for row in archive.revisions],
        audits=[row.model_dump() for row in archive.audits], checkpoints=[], allocator=archive.allocator,
        selected_branch_id=archive.envelope.selected_branch_id,
        selected_head_revision_id=archive.envelope.selected_head_revision_id,
        omitted_branch_ids=[], full_run=True,
    ))


def test_foreign_retired_key_without_live_row_is_checked_before_release(database):
    with closing(sqlite3.connect(database.path)) as connection:
        connection.execute("BEGIN IMMEDIATE")
        ensure_reservations(connection)
        reserve_identities(connection, {ReservedIdentity("run_branches", "incoming-only", "B.run")})
        connection.commit()
    archive = _with_incoming_branch(database.replacement.archive)
    database.replacement = writer.MetadataReplacement(archive, REVIEWED_AT)
    before = _dump(database.path)
    with pytest.raises(writer.MetadataRestoreError) as raised:
        _apply(database)
    assert raised.value.code == "restore_identity_conflict"
    assert _dump(database.path) == before


def test_external_archive_cannot_relabel_same_run_retired_immutable_ids_but_verified_return_can(database):
    _apply(database)
    database.replacement = writer.MetadataReplacement(database.original.archive, REVIEWED_AT)
    before = _dump(database.path)
    with pytest.raises(writer.MetadataRestoreError) as raised:
        _apply(database)
    assert raised.value.code == "retired_restore_identity"
    assert {item["table"] for item in raised.value.blockers} >= {
        "run_branches", "branch_saved_revisions", "branch_revision_audit_events",
    }
    assert _dump(database.path) == before
    assert _return(database).coverage_complete


def test_absent_extension_inventory_stays_exact_and_partial_guard_group_blocks(database):
    before = _read_inventory(database.path, "A.run")
    with closing(sqlite3.connect(database.path)) as connection:
        connection.execute("BEGIN")
        reread = read_run_restore_inventory(connection, "A.run")
        assert reread.to_dict() == before.to_dict()
        connection.rollback()
        connection.execute("BEGIN IMMEDIATE")
        # A partial group is deliberately malformed: no writer is called.
        connection.execute(declared_objects()[("table", TABLE)])
        connection.commit()
    incomplete = _read_inventory(database.path, "A.run")
    assert not incomplete.coverage_complete
    assert incomplete.fingerprint != before.fingerprint
    snapshot = _dump(database.path)
    with pytest.raises(writer.MetadataRestoreError, match="coverage"):
        _apply(database)
    assert _dump(database.path) == snapshot


def test_cold_import_preview_also_reports_spent_metadata_ids(database):
    _apply(database)
    with database.repository._session_factory() as session:
        session.execute(text("BEGIN"))
        found = conflicts(session, database.original.archive)
    reserved = {(row["area"], row["identity"]) for row in found if row["code"] == "original_identity_reserved"}
    assert ("run_branches", "A.Discarded") in reserved
    assert ("branch_saved_revisions", "A.new.saved-revision") in reserved
    assert ("branch_revision_audit_events", "A.new.revision-audit-event") in reserved


def _name_collision_archive(path):
    engine, repository = _repository(path, "v1")
    identities = {
        "run": "A.run", "branch": "A.branch",
        "saved-revision": "name-candidate.saved", "working-draft": "name-candidate.draft",
    }
    try:
        repository.bootstrap_schema()
        RunContainerCreationService(repository, identities.__getitem__).create_empty_run(display_name="Run B")
        return Archive(_export(repository))
    finally:
        engine.dispose()


def test_name_taken_by_another_run_is_rechecked_in_the_writer_snapshot(database):
    # A legitimate separate source has another initial Saved ID and an original
    # name witness. The target's B already owns that name; no UNIQUE is bypassed.
    archive = _name_collision_archive(database.path.parent / "name-source.db")
    database.replacement = writer.MetadataReplacement(archive, REVIEWED_AT)
    before = _dump(database.path)
    with pytest.raises(writer.MetadataRestoreError, match="another Run"):
        _apply(database)
    assert _dump(database.path) == before
