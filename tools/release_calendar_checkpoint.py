"""Independently verify one safety checkpoint and its immutable restore audit."""
from __future__ import annotations

from contextlib import closing
from pathlib import Path
import sqlite3

from beta_engine.domain.run_branch_archive import Archive, FULL_RUN_SCOPE, MAX_ARCHIVE_BYTES, decode
from tools.release_calendar_checks import check_fields, require, sqlite_evidence_copy
from tools.release_calendar_restored_state import check_heads, check_revisions, restore_receipt


def _check_lineage(archive: Archive) -> None:
    checkpoint = archive.checkpoints[0]
    before = checkpoint.saved_revision_id
    initial = checkpoint.target_saved_revision_id
    restored = checkpoint.restore_saved_revision_id
    revisions = {r.revision_id: r for r in archive.revisions}
    required = {before, initial, restored}
    require(len(required) == 3 and required <= revisions.keys(),
            "Checkpoint requires three distinct retained revisions")
    require(revisions[restored].kind == "branch_restore"
            and revisions[restored].parent_revision_id == before
            and revisions[before].parent_revision_id == initial,
            "Checkpoint must retain the saved change and the initial target")


def _check_restore_event(archive: Archive) -> None:
    checkpoint = archive.checkpoints[0]
    audits = [a for a in archive.audits if a.saved_revision_id == checkpoint.restore_saved_revision_id]
    require(len(audits) == 1 and audits[0].event_kind == "branch_restored",
            "Checkpoint restore audit is missing")
    check_fields(decode(audits[0].payload_json), {"checkpoint_id": checkpoint.checkpoint_id})


def check_checkpoint_graph(archive: Archive) -> dict:
    require(archive.envelope.scope == FULL_RUN_SCOPE and len(archive.branches) == 2,
            "Expected one complete two-Branch Run")
    require(len(archive.checkpoints) == 1, "Expected exactly one pre-restore checkpoint")
    checkpoint = archive.checkpoints[0]
    heads = {b.branch_id: b.saved_head_revision_id for b in archive.branches}
    owner = archive.run.viewer_branch_id
    require(checkpoint.branch_id == owner and heads.get(owner) == checkpoint.restore_saved_revision_id,
            "Restored head differs from its checkpoint")
    require(checkpoint.viewer_branch_id in heads.keys() - {owner},
            "Checkpoint lost the previous Viewer")
    _check_lineage(archive)
    _check_restore_event(archive)
    return heads


def check_checkpoint_rows(db: sqlite3.Connection, archive: Archive) -> None:
    run = (archive.run.run_id,)
    checkpoints = db.execute(
        "SELECT * FROM branch_saved_revision_checkpoints WHERE run_id=?", run,
    )
    audits = db.execute(
        "SELECT * FROM branch_revision_audit_events WHERE run_id=? ORDER BY audit_event_id", run,
    )
    for cursor, records in ((checkpoints, archive.checkpoints), (audits, archive.audits)):
        columns = [field[0] for field in cursor.description]
        actual = [dict(zip(columns, row, strict=True)) for row in cursor]
        require(len(actual) == len(records), "Checkpoint or audit count differs")
        for installed, expected in zip(actual, records, strict=True):
            check_fields(installed, expected.model_dump())


def validate_checkpoint(root: Path, files: dict, database: str) -> dict:
    sibling = Path(database).with_name("checkpoint.sqbranch").as_posix()
    require(sibling in files and 0 < files[sibling]["bytes"] <= MAX_ARCHIVE_BYTES,
            "Checkpoint download missing or out of bounds")
    require(not list((root / "pytest").rglob("source.db*")), "Checkpoint source still present")
    archive = Archive((root / sibling).read_bytes())
    heads = check_checkpoint_graph(archive)
    run = archive.run
    with sqlite_evidence_copy(root, files[database], files) as copy:
        with closing(sqlite3.connect(copy.as_uri() + "?mode=ro", uri=True)) as db:
            require(db.execute("PRAGMA quick_check").fetchall() == [("ok",)],
                    "Invalid checkpoint SQLite evidence")
            check_heads(db, run.run_id, run.viewer_branch_id, heads)
            check_revisions(db, run.run_id, archive.revisions)
            check_checkpoint_rows(db, archive)
            command = restore_receipt(db, archive)
    return {
        "run_id": run.run_id, "archive_sha256": archive.raw_digest,
        "receipt_command_id": command, "audit_count": len(archive.audits),
        "checkpoint": archive.checkpoints[0].model_dump(), "heads": heads,
        "revision_count": len(archive.revisions),
    }
