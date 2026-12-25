"""Privately verify a closed, exact parentless Gen II Saved snapshot.

No server, migration, Restore, or upload. The default checks SQLite, authenticated
headers and the selected checkpoint fingerprint. --replay additionally invokes
the existing anchor-free sporting replay, which can take as long as simulation.
Neither mode grants writer authority or asserts that a season is complete.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import sqlite3
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

from tools.audit_gen2_fax_saved_pilot import _SHA256, _closed_digest


def audit_native_saved(
    path: Path, *, expected_sha256: str, run_id: str, branch_id: str,
    expected_head: tuple[str, str], replay: bool = False,
) -> dict:
    if not isinstance(expected_sha256, str) or not _SHA256.fullmatch(expected_sha256):
        raise ValueError("An exact primary file SHA-256 is required")
    if (not isinstance(expected_head, tuple) or len(expected_head) != 2
            or not all(isinstance(part, str) and part for part in expected_head)
            or not _SHA256.fullmatch(expected_head[1])):
        raise ValueError("An exact Saved revision and root are required")
    if not run_id or not branch_id or type(replay) is not bool:
        raise ValueError("Exact Run/Branch owners and a boolean replay choice are required")

    source = path.resolve(strict=True)
    identity = source.stat()
    if _closed_digest(source) != expected_sha256:
        raise ValueError("Source file does not match the reviewed SHA-256")
    with TemporaryDirectory(prefix="gen2-native-saved-audit-") as dirname:
        copied = Path(dirname) / "snapshot.sqlite"
        shutil.copyfile(source, copied)
        if _closed_digest(copied) != expected_sha256:
            raise ValueError("Temporary copy does not match the reviewed SHA-256")
        report = _query_only_audit(copied, run_id, branch_id, expected_head, replay)
        # Some read-only SQLite helpers may produce temporary WAL index sidecars.
        # The primary must not change, even on a disposable copy.
        import hashlib

        with copied.open("rb") as data:
            if hashlib.file_digest(data, "sha256").hexdigest() != expected_sha256:
                raise ValueError("Read-only audit unexpectedly changed the temporary primary")
    if (source.stat().st_dev, source.stat().st_ino) != (identity.st_dev, identity.st_ino):
        raise ValueError("The audited source was replaced during verification")
    if _closed_digest(source) != expected_sha256:
        raise ValueError("The source changed during verification")
    if (report["head"], report["root"]) != expected_head:
        raise ValueError("Audit did not reproduce the requested Saved head")
    return {"schema": "gen2-native-local-saved-audit.v1",
            "input_sha256": expected_sha256, **report}


def _query_only_audit(path, run_id, branch_id, expected_head, replay):
    from beta_engine.experiment_gen2 import performance_profile
    from beta_engine.experiment_gen2.internal import configure_internal_runtime

    performance_profile.leave_out(os.environ)
    configure_internal_runtime()
    from beta_engine.experiment_gen2 import l5audit
    from beta_engine.experiment_gen2.l5store import L5Store, NATIVE_SCHEMA

    info = path.stat()
    with closing(L5Store.inspection_reader(
        path, run_id, (info.st_dev, info.st_ino), immutable=True,
    )) as store:
        store.db.execute("PRAGMA query_only=ON")
        previous = store.db.total_changes
        if store.db.execute("PRAGMA quick_check").fetchall() != [("ok",)]:
            raise ValueError("SQLite quick_check failed")
        if store.db.execute("SELECT 1 FROM l5_drafts LIMIT 1").fetchone():
            raise ValueError("Audit requires a closed Saved source without drafts")
        chain = store.authenticated_lineage(run_id, branch_id, expected_head=expected_head)
        if any(header.get("payload_schema_version") != NATIVE_SCHEMA for _, _, header in chain):
            raise ValueError("Only ordinary parentless native Gen II Saved lineage is supported")
        head, root, _ = chain[0]
        fingerprint = l5audit.audit_checkpoint(store, run_id, head, root)
        if fingerprint["revision_id"] != head:
            raise ValueError("Checkpoint verification did not match the reviewed revision")
        replay_result = None
        if replay:
            replay_result = l5audit.replay_audit(
                store, run_id, branch_id, from_anchor=False, anchor=False,
            )
            if (replay_result["head"] != head or replay_result["anchor"] != "not-used"
                    or replay_result["revisions"] != len(chain) - 1
                    or replay_result["started_at"] != chain[-1][0]):
                raise ValueError("Anchor-free replay did not cover the reviewed lineage")
        if (store.branch_head(run_id, branch_id) != expected_head
                or store.db.total_changes != previous or store.db.in_transaction
                or store.db.execute("PRAGMA query_only").fetchone() != (1,)):
            raise ValueError("Audit did not leave the store query-only and closed")
        return {
            "head": head, "root": root, "sqlite_quick_check": "ok",
            "authenticated_revisions": len(chain),
            "checkpoint": fingerprint,
            "sporting_replay": replay_result,
            "scope": "checkpoint-and-replay" if replay else "checkpoint-only",
        }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, required=True)
    parser.add_argument("--sha256", required=True)
    parser.add_argument("--run", required=True)
    parser.add_argument("--branch", required=True)
    parser.add_argument("--revision", required=True)
    parser.add_argument("--root", required=True)
    parser.add_argument("--replay", action="store_true", help="Also re-execute the entire signed lineage")
    args = parser.parse_args()
    try:
        report = audit_native_saved(
            args.db, expected_sha256=args.sha256, run_id=args.run,
            branch_id=args.branch, expected_head=(args.revision, args.root),
            replay=args.replay,
        )
    except (OSError, ValueError, sqlite3.DatabaseError) as exc:
        parser.exit(2, f"Audit failed: {exc}\n")
    print(json.dumps(report, sort_keys=True))


if __name__ == "__main__":
    main()
