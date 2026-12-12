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
from tools.release_calendar_checks import (
    PNG_SIGNATURE, SQLITE_SIGNATURE, check_fields, check_signature, mapping, require,
    sqlite_evidence_copy,
)
from tools.release_calendar_restored_state import check_heads, check_revisions, restore_receipt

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
    images, downloads, database = (
        (COMPACT_IMAGES, COMPACT_FILES, "source.sqlite") if compact
        else (RESTORE_IMAGES, RESTORE_FILES, "target.sqlite")
    )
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


def played_head(archive: Archive) -> None:
    heads = {r.revision_id: r for r in archive.revisions}
    selected = heads[archive.envelope.selected_head_revision_id]
    content = decode(selected.payload_json)["content"]
    require({"initial_world", "simulation_slot_match_state", "player_sporting_state"} <= set(content),
            "Downloaded Saved head lacks the played-match components")


def check_restore(directory: Path, db: sqlite3.Connection, report: dict, mode: str) -> dict:
    valid, collision, tampered = (directory / name for name in RESTORE_FILES)
    raw = valid.read_bytes()
    archive = Archive(raw)
    scope = {"full": FULL_RUN_SCOPE, "custom": CUSTOM_SCOPE}[mode]
    run = archive.run.run_id
    branches = {b.branch_id: b.saved_head_revision_id for b in archive.branches}
    omitted = archive.envelope.omitted_branch_ids
    require((archive.envelope.scope, len(branches), len(omitted))
            == (scope, 2, int(mode == "custom")), "Browser archive selection differs")
    played_head(archive)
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
        envelope = archive.envelope
        actual = (envelope.scope, archive.run.run_id, envelope.selected_branch_id,
                  envelope.selected_head_revision_id)
        require(actual == (scope, snapshot.run.run_id, snapshot.head.branch_id, snapshot.head.revision_id)
                and snapshot.head in archive.revisions, "Same-state archive comparison failed")
        sizes[mode] = {"bytes": archive.size, "revisions": len(archive.revisions),
                       "branches": len(archive.branches)}
        archives[mode] = archive
    check_fields(report, {"existing_archives_same_state": sizes})
    full = archives["full_run"]
    played_head(full)
    require((len(full.branches), len(full.revisions)) == (3, 4)
            and full.run.viewer_branch_id != snapshot.head.branch_id,
            "Compact proof must use the non-Viewer fixture")
    require(len(archives["custom"].envelope.selected_branch_ids) == 2,
            "Comparison lacks the explicit custom pair")
    return full


def check_compact(directory: Path, db: sqlite3.Connection, report: dict) -> dict:
    before, after = (compact_file(directory / name) for name in COMPACT_FILES[:2])
    old, new = before.head, after.head
    require((old.sequence, new.sequence) == (3, 4) and new.revision_id != old.revision_id,
            "Compact proof must contain two distinct consecutive heads")
    require((new.run_id, new.branch_id, new.parent_revision_id)
            == (old.run_id, old.branch_id, old.revision_id),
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
