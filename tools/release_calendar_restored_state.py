"""Compare the retained SQLite graph and receipt with the exact archived Saved rows."""
from __future__ import annotations

import sqlite3

from beta_engine.domain.run_branch_archive import Archive, RevisionSpec, decode
from beta_engine.infrastructure.db.saved_v2_store import read_payload
from tools.release_calendar_checks import check_fields, mapping, require


def check_heads(db: sqlite3.Connection, run: str, viewer: str, heads: dict) -> None:
    current = db.execute("SELECT official_branch_id FROM runs WHERE run_id=?", (run,)).fetchall()
    require(current == [(viewer,)], "SQLite Viewer differs")
    rows = db.execute(
        "SELECT branch_id, saved_head_revision_id FROM run_branches WHERE run_id=?", (run,),
    ).fetchall()
    require(len(rows) == len(heads) and dict(rows) == heads, "SQLite Branch heads differ")


def check_revisions(db: sqlite3.Connection, run: str, revisions: list[RevisionSpec]) -> None:
    rows = db.execute(
        "SELECT revision_id, branch_id, sequence, parent_revision_id, kind, payload_schema_version, "
        "content_hash_algorithm, content_hash, change_summary_json, created_at, payload_json "
        "FROM branch_saved_revisions WHERE run_id=? ORDER BY sequence, revision_id", (run,),
    ).fetchall()
    require(len(rows) == len(revisions), "SQLite revision count differs")
    for row, item in zip(rows, revisions, strict=True):
        expected = (
            item.revision_id, item.branch_id, item.sequence, item.parent_revision_id,
            item.kind, item.payload_schema_version, item.content_hash_algorithm,
            item.content_hash, item.change_summary_json, item.created_at,
        )
        require(row[:-1] == expected and read_payload(db, run, row[-1]) == item.payload_json,
                "SQLite Saved content or lineage differs from downloaded bytes")


def restore_receipt(db: sqlite3.Connection, archive: Archive) -> str:
    receipts = db.execute(
        "SELECT command_id, archive_digest, preview_fingerprint, result_json "
        "FROM run_branch_archive_receipts",
    ).fetchall()
    require(len(receipts) == 1, "Restore and retry must leave one receipt")
    command, digest, fingerprint, raw = receipts[0]
    require(digest == archive.raw_digest, "Restore receipt belongs to a different file")
    result = mapping(decode(raw), "Malformed restore receipt")
    check_fields(result, {
        "schema_version": "run_branch_archive_restore_receipt.v1",
        "command_id": command, "preview_fingerprint": fingerprint,
        "archive_digest": digest, "run_id": archive.run.run_id,
        "viewer_branch_id": archive.run.viewer_branch_id,
        "selected_branch_id": archive.envelope.selected_branch_id,
        "saved_head_revision_id": archive.envelope.selected_head_revision_id,
        "restored_branch_ids": [b.branch_id for b in archive.branches],
        "restored_revision_ids": [r.revision_id for r in archive.revisions],
    })
    return command
