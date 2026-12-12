"""Recheck the sealed archive browser outputs independently of their success flags."""
from __future__ import annotations

from contextlib import closing
from pathlib import Path
import sqlite3

from beta_engine.application.run_branch_archive_service import validate_compact_snapshot
from beta_engine.domain.run_branch_archive import (
    Archive, BRANCH_SCOPE, CUSTOM_SCOPE, FULL_RUN_SCOPE, MAX_ARCHIVE_BYTES,
    CompactSnapshot, decode,
)
from beta_engine.infrastructure.db.saved_v2_store import read_payload
from tools.release_calendar_checks import (
    PNG_SIGNATURE, SQLITE_SIGNATURE, check_signature, mapping, require, sqlite_evidence_copy,
)
from tools.release_evidence import json_digest

RESTORE_IMAGES = (
    "import-clean-en.png", "import-clean-cs.png",
    "import-collision-cs.png", "import-restored-cs.png",
)
COMPACT_IMAGES = ("compact-review-en.png", "compact-review-cs.png")
RESTORE_FILES = (
    "valid-browser-source.sqbranch", "collision-browser-source.sqbranch",
    "tampered-browser-source.sqbranch",
)
COMPARISONS = {
    "branch": ("saved-branch-v1.sqbranch", BRANCH_SCOPE),
    "full_run": ("full-run-v1.sqbranch", FULL_RUN_SCOPE),
    "custom": ("custom-run-v1.sqbranch", CUSTOM_SCOPE),
}
COMPACT_FILES = (
    "compact-snapshot-v1.sqsnap", "compact-after-save.sqsnap",
    *(name for name, _ in COMPARISONS.values()),
)


def inventory(root: Path, files: dict, compact: bool) -> dict:
    images = COMPACT_IMAGES if compact else RESTORE_IMAGES
    downloads = COMPACT_FILES if compact else RESTORE_FILES
    database = "source.sqlite" if compact else "target.sqlite"
    required = {database, *images, *downloads, "backend.log", "frontend.log", "evidence.json"}
    allowed = required | {database + "-wal", database + "-shm"}
    directory = root / "browser"
    actual = {p.relative_to(directory).as_posix() for p in directory.rglob("*") if p.is_file()}
    recorded = {p.removeprefix("browser/") for p in files if p.startswith("browser/")}
    require(required <= actual <= allowed and recorded == actual,
            "Incomplete, unexpected or unmanifested archive browser artifacts")
    for name in images:
        check_signature(directory / name, PNG_SIGNATURE, "Missing browser screenshot")
    for name in downloads:
        require(0 < files["browser/" + name]["bytes"] <= MAX_ARCHIVE_BYTES,
                "Invalid archive download size")
    check_signature(directory / database, SQLITE_SIGNATURE, "Missing browser SQLite")
    return files["browser/" + database]


def check_fields(report: dict, expected: dict) -> None:
    for key, value in expected.items():
        require(key in report and json_digest(report[key]) == json_digest(value),
                "Archive browser observation differs: " + key)


def check_heads(db: sqlite3.Connection, run: str, viewer: str, heads: dict) -> None:
    current = db.execute("SELECT official_branch_id FROM runs WHERE run_id=?", (run,)).fetchall()
    require(current == [(viewer,)], "SQLite Viewer differs")
    rows = db.execute(
        "SELECT branch_id, saved_head_revision_id FROM run_branches WHERE run_id=?", (run,),
    ).fetchall()
    require(len(rows) == len(heads) and dict(rows) == heads, "SQLite Branch heads differ")


def check_revisions(db: sqlite3.Connection, run: str, revisions: list) -> None:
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


def check_restore(directory: Path, db: sqlite3.Connection, report: dict, mode: str) -> dict:
    valid, collision, tampered = (directory / name for name in RESTORE_FILES)
    raw = valid.read_bytes()
    archive = Archive(raw)
    scope = {"full": FULL_RUN_SCOPE, "custom": CUSTOM_SCOPE}[mode]
    run = archive.run.run_id
    branches = {b.branch_id: b.saved_head_revision_id for b in archive.branches}
    omitted = archive.envelope.omitted_branch_ids
    require(archive.envelope.scope == scope and len(branches) == 2
            and len(omitted) == int(mode == "custom"), "Browser archive selection differs")
    require(tampered.read_bytes() == raw[:-1] + bytes([raw[-1] ^ 1]),
            "Tamper control differs from the submitted file")
    check_fields(report, {
        "source_run": run, "source_saved_head": archive.envelope.selected_head_revision_id,
        "archive_scope": scope, "archive_sha256": archive.raw_digest, "bytes": len(raw),
        "source_real_match": True, "independent_cold_target": True, "clean_preview": True,
        "tampered_archive_rejected": True, "persisted_name_conflict": True,
        "reopened_conflict": True, "target_sqlite_unchanged_by_previews": True,
        "preview_http_post_count": 5, "blocked_external_requests": [],
        "browser_external_deny_probe": True, "import_confirm_calls": 2,
        "restore_performed": True, "lost_response_exact_retry_without_writes": True,
        "restored_branch_count": len(branches), "restart_preserved_history_and_replay": True,
    })
    other = Archive(collision.read_bytes()).run
    conflicts = db.execute(
        "SELECT run_id FROM runs WHERE display_name=?", (other.display_name,),
    ).fetchall()
    require(len(conflicts) == 1 and conflicts[0][0] not in {other.run_id, run},
            "Independent name collision is missing from the cold target")
    check_heads(db, run, archive.run.viewer_branch_id, branches)
    check_revisions(db, run, archive.revisions)
    return {
        "run_id": run, "scope": scope, "archive_sha256": archive.raw_digest,
        "receipt_command_id": restore_receipt(db, archive), "heads": branches,
        "omitted_branch_ids": omitted, "revision_count": len(archive.revisions),
        "checkpoint_count": len(archive.checkpoints), "original_identity_only": True,
        "history_and_replay_after_restart": True,
    }


def compact_file(path: Path) -> CompactSnapshot:
    raw = path.read_bytes()
    validation = validate_compact_snapshot(raw)
    require(validation["verified_uses"] == ["read_and_validate_from_file_bytes"]
            and "cold_restore" in validation["unsupported_uses"],
            "Compact bytes cannot prove recovery")
    return CompactSnapshot(raw)


def comparisons(directory: Path, report: dict, snapshot: CompactSnapshot) -> Archive:
    sizes = {}
    archives = {}
    for mode, (name, scope) in COMPARISONS.items():
        archive = Archive((directory / name).read_bytes())
        require(archive.envelope.scope == scope and archive.run.run_id == snapshot.run.run_id
                and archive.envelope.selected_branch_id == snapshot.head.branch_id
                and archive.envelope.selected_head_revision_id == snapshot.head.revision_id
                and snapshot.head in archive.revisions, "Same-state archive comparison failed")
        sizes[mode] = {"bytes": archive.size, "revisions": len(archive.revisions),
                       "branches": len(archive.branches)}
        archives[mode] = archive
    check_fields(report, {"existing_archives_same_state": sizes})
    full = archives["full_run"]
    require(len(full.branches) == 3 and len(full.revisions) == 4
            and full.run.viewer_branch_id != snapshot.head.branch_id,
            "Compact proof must use the non-Viewer fixture")
    require(len(archives["custom"].envelope.selected_branch_ids) == 2,
            "Comparison lacks the explicit custom pair")
    return full


def check_compact(directory: Path, db: sqlite3.Connection, report: dict) -> dict:
    before, after = (compact_file(directory / name) for name in COMPACT_FILES[:2])
    old, new = before.head, after.head
    require(old.sequence == 3 and new.sequence == 4 and new.revision_id != old.revision_id
            and new.parent_revision_id == old.revision_id
            and (new.run_id, new.branch_id) == (old.run_id, old.branch_id),
            "Compact download is not the next explicit Save on the same Branch")
    full = comparisons(directory, report, before)
    check_fields(report, {
        "run_id": old.run_id, "selected_branch_id": old.branch_id,
        "viewer_branch_id": full.run.viewer_branch_id, "compact_head": old.revision_id,
        "compact_head_sequence": old.sequence, "compact_content_hash": old.content_hash,
        "compact_bytes": before.size, "compact_sha256": before.raw_digest,
        "fresh_head": new.revision_id, "unsaved_blocked_download": True,
        "head_change_required_new_preview": True, "played_match": True,
        "sqlite_unchanged_by_preview_and_download": True,
        "standalone_validation": ["read_and_validate_from_file_bytes"],
    })
    heads = {b.branch_id: b.saved_head_revision_id for b in full.branches}
    heads[new.branch_id] = new.revision_id
    check_heads(db, new.run_id, new.branch_id, heads)
    revisions = sorted([*full.revisions, new], key=lambda item: (item.sequence, item.revision_id))
    check_revisions(db, new.run_id, revisions)
    return {
        "run_id": old.run_id, "branch_id": old.branch_id,
        "compact_head": old.revision_id, "fresh_head": new.revision_id,
        "compact_sha256": before.raw_digest, "fresh_sha256": after.raw_digest,
        "standalone_validation": True, "playable_recovery": False,
    }


def validate_archive_browser(root: Path, files: dict, mode: str) -> dict:
    compact = mode == "compact"
    database = inventory(root, files, compact)
    directory = root / "browser"
    report = mapping(decode((directory / "evidence.json").read_bytes()),
                     "Invalid archive browser report")
    check_fields(report, {"languages": ["en", "cs"], "page_errors": []})
    with sqlite_evidence_copy(root, database, files) as copy:
        with closing(sqlite3.connect(copy.as_uri() + "?mode=ro", uri=True)) as db:
            require(db.execute("PRAGMA quick_check").fetchall() == [("ok",)],
                    "Invalid SQLite browser evidence")
            result = (check_compact(directory, db, report) if compact
                      else check_restore(directory, db, report, mode))
    return {**result, "database_sha256": database["sha256"]}
