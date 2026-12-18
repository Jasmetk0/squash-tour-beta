"""Audit an exact approved local copy of a Phase 11A experimental FAX ledger.

This cannot create authority, play a command, or alter the source ledger.
It re-executes only the signed commands in the selected bounded audit mode,
using the existing replay implementation and a query-only temporary copy.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import stat
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

_SHA256 = re.compile(r"[0-9a-f]{64}")
_MODES = ("first-slot", "w1", "w2", "terminal-restore")
_OPENING_PROFILE_SCOPE = "phase11a-generated-fax-saved-audit.v1"


def _closed_digest(path: Path) -> str:
    if not stat.S_ISREG(path.stat().st_mode):
        raise ValueError("The audit input must be a regular closed SQLite file")
    for suffix in ("-wal", "-shm", "-journal"):
        sidecar = Path(f"{path}{suffix}")
        if sidecar.exists() or sidecar.is_symlink():
            raise ValueError("Use a closed SQLite snapshot without WAL, SHM or journal sidecars")
    with path.open("rb") as inp:
        digest = hashlib.file_digest(inp, "sha256").hexdigest()
    for suffix in ("-wal", "-shm", "-journal"):
        sidecar = Path(f"{path}{suffix}")
        if sidecar.exists() or sidecar.is_symlink():
            raise ValueError("Audit source gained a live sidecar while being read")
    return digest


def audit_local_saved_pilot(
    path: Path, *, expected_sha256: str, run_id: str, branch_id: str,
    expected_head: tuple[str, str], mode: str,
) -> dict:
    if not _SHA256.fullmatch(expected_sha256):
        raise ValueError("An exact primary file SHA-256 is required")
    if len(expected_head) != 2 or not expected_head[0] or not _SHA256.fullmatch(expected_head[1]):
        raise ValueError("An exact Saved revision and root are required")
    if not run_id or not branch_id or mode not in _MODES:
        raise ValueError("Choose exact Run/Branch owners and a bounded audit mode")
    path = path.resolve(strict=True)
    identity = path.stat()
    if _closed_digest(path) != expected_sha256:
        raise ValueError("Source file does not match the reviewed SHA-256")
    with TemporaryDirectory(prefix="gen2-fax-saved-audit-") as dirname:
        copied = Path(dirname) / "snapshot.sqlite"
        shutil.copyfile(path, copied)
        if _closed_digest(copied) != expected_sha256:
            raise ValueError("Temporary copy does not match the reviewed SHA-256")
        report = _query_only_replay(copied, run_id, branch_id, expected_head, mode)
        with copied.open("rb") as data:
            # SQLite may create scratch WAL-index sidecars; the primary file
            # must remain immutable and the source never acquires sidecars.
            if hashlib.file_digest(data, "sha256").hexdigest() != expected_sha256:
                raise ValueError("Read-only audit unexpectedly changed the temporary primary")
    if (path.stat().st_dev, path.stat().st_ino) != (identity.st_dev, identity.st_ino):
        raise ValueError("The audited source was replaced during verification")
    if _closed_digest(path) != expected_sha256:
        raise ValueError("The source changed during verification")
    if (report["head"], report["root"]) != expected_head or report["anchor"] != "not-used":
        raise ValueError("The independent audit did not reproduce the requested Saved head")
    return {"schema": _OPENING_PROFILE_SCOPE, "mode": mode, "input_sha256": expected_sha256,
            "audit": report}


def _query_only_replay(path, run_id, branch_id, expected_head, mode):
    from beta_engine.experiment_gen2.internal import configure_internal_runtime

    configure_internal_runtime()

    from beta_engine.experiment_gen2 import l5audit
    from beta_engine.experiment_gen2.fax_w2_terminal_restore import (
        audit_fax_w2_terminal_restore,
    )
    from beta_engine.experiment_gen2.l5store import L5Store

    dispatch = {
        "first-slot": l5audit.audit_fax_w1_pilot,
        "w1": l5audit.audit_fax_w1_completion,
        "w2": l5audit.audit_fax_w2_publication,
        "terminal-restore": audit_fax_w2_terminal_restore,
    }
    info = path.stat()
    with closing(L5Store.inspection_reader(path, run_id, (info.st_dev, info.st_ino))) as store:
        store.db.execute("PRAGMA query_only=ON")
        previous = store.db.total_changes
        report = dispatch[mode](store, run_id, branch_id, expected_head=expected_head)
        if store.db.total_changes != previous or store.db.in_transaction:
            raise ValueError("Independent audit did not leave the store query-only and closed")
        return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, required=True, help="Closed, authorized input copy")
    parser.add_argument("--sha256", required=True, help="Expected input primary SHA-256")
    parser.add_argument("--run", required=True)
    parser.add_argument("--branch", required=True)
    parser.add_argument("--revision", required=True)
    parser.add_argument("--root", required=True)
    parser.add_argument("--mode", choices=_MODES, required=True)
    args = parser.parse_args()
    try:
        report = audit_local_saved_pilot(
            args.db, expected_sha256=args.sha256, run_id=args.run,
            branch_id=args.branch, expected_head=(args.revision, args.root),
            mode=args.mode,
        )
    except (OSError, ValueError) as exc:
        parser.exit(2, f"Audit failed: {exc}\n")
    print(json.dumps(report, sort_keys=True))


if __name__ == "__main__":
    main()
