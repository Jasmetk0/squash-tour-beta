"""Audit an exact approved local copy of a Phase 11A experimental FAX ledger.

This cannot create authority, play a command, or alter the source ledger.
It re-executes only the signed commands in the selected bounded audit mode,
using the existing replay implementation and a query-only temporary copy.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import sqlite3
import stat
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

_SHA256 = re.compile(r"[0-9a-f]{64}")
_PAIR_MODES = {
    "first-slot": "audit_fax_w1_pilot",
    "w1": "audit_fax_w1_completion",
    "w2": "audit_fax_w2_publication",
}
_FOUR_SETUP_HEADS = (
    (5, "FAX_SETUP_FOUR_PRESTART_HISTORY"),
    (6, "FAX_SETUP_FOUR_PRESTART_ENTRY"),
    (7, "FAX_SETUP_FOUR_PRESTART_DRAW"),
    (8, "FAX_SETUP_FOUR_FRESH_HEALTH"),
    (9, "FAX_SETUP_FOUR_OPENING_FRAME"),
)
# The CLI names verified checkpoints, not any intermediate prefix that the
# underlying development replay might also accept.
_FOUR_MILESTONES = {
    "four-w1-first-slot": (
        13,
        "FAX_FOUR_W1_PILOT_SAVE",
        "audit_fax_four_w1_first_slot",
    ),
    "four-w1-completion": (
        22,
        "FAX_FOUR_W1_COMPLETION_SAVE",
        "audit_fax_four_w1_completion",
    ),
    "four-w2-publication": (
        23,
        "FAX_FOUR_W2_PUBLICATION_SAVE",
        "audit_fax_four_w2_publication",
    ),
    "four-w2-first-slot": (
        25,
        "FAX_FOUR_W2_FIRST_PLAY_SAVE",
        "audit_fax_four_w2_first_slot",
    ),
    "four-w2-completion": (
        32,
        "FAX_FOUR_W2_COMPLETION_SAVE",
        "audit_fax_four_w2_completion",
    ),
    "four-w3-publication": (
        33,
        "FAX_FOUR_W3_PUBLICATION_SAVE",
        "audit_fax_four_w3_publication",
    ),
    "four-w3-completion": (
        42,
        "FAX_FOUR_W3_COMPLETION_SAVE",
        "audit_fax_four_w3_completion",
    ),
}
_W3_RESTORE_MODES = {
    "four-w3-restored": "FAX_FOUR_W3_RESTORE_SAVE",
    "four-w3-resumed": "FAX_FOUR_W3_RESUME_SAVE",
}
_MODES = (*_PAIR_MODES, "terminal-restore", "four-setup", *_FOUR_MILESTONES, *_W3_RESTORE_MODES)
_OPENING_PROFILE_SCOPE = "phase11a-generated-fax-saved-audit.v1"


def _closed_digest(path: Path) -> str:
    if not stat.S_ISREG(path.stat().st_mode):
        raise ValueError("The audit input must be a regular closed SQLite file")
    for suffix in ("-wal", "-shm", "-journal"):
        sidecar = Path(f"{path}{suffix}")
        if sidecar.exists() or sidecar.is_symlink():
            raise ValueError(
                "Use a closed SQLite snapshot without WAL, SHM or journal sidecars"
            )
    with path.open("rb") as inp:
        digest = hashlib.file_digest(inp, "sha256").hexdigest()
    for suffix in ("-wal", "-shm", "-journal"):
        sidecar = Path(f"{path}{suffix}")
        if sidecar.exists() or sidecar.is_symlink():
            raise ValueError("Audit source gained a live sidecar while being read")
    return digest


def audit_local_saved_pilot(
    path: Path,
    *,
    expected_sha256: str,
    run_id: str,
    branch_id: str,
    expected_head: tuple[str, str],
    mode: str,
    activation_sources: tuple[str, str] | None = None,
) -> dict:
    if not isinstance(expected_sha256, str) or not _SHA256.fullmatch(expected_sha256):
        raise ValueError("An exact primary file SHA-256 is required")
    if (
        not isinstance(expected_head, tuple)
        or len(expected_head) != 2
        or not all(isinstance(part, str) and part for part in expected_head)
        or not _SHA256.fullmatch(expected_head[1])
    ):
        raise ValueError("An exact Saved revision and root are required")
    if not run_id or not branch_id or mode not in _MODES:
        raise ValueError("Choose exact Run/Branch owners and a bounded audit mode")
    if activation_sources is not None and (
        mode not in ("four-setup", *_FOUR_MILESTONES, *_W3_RESTORE_MODES)
        or not isinstance(activation_sources, tuple)
        or len(activation_sources) != 2
        or not all(isinstance(digest, str) and _SHA256.fullmatch(digest)
                   for digest in activation_sources)
    ):
        raise ValueError("Activation preflight needs exact reviewed World and Calendar source digests")
    path = path.resolve(strict=True)
    identity = path.stat()
    if _closed_digest(path) != expected_sha256:
        raise ValueError("Source file does not match the reviewed SHA-256")
    with TemporaryDirectory(prefix="gen2-fax-saved-audit-") as dirname:
        copied = Path(dirname) / "snapshot.sqlite"
        shutil.copyfile(path, copied)
        if _closed_digest(copied) != expected_sha256:
            raise ValueError("Temporary copy does not match the reviewed SHA-256")
        if activation_sources is None:
            report = _query_only_replay(copied, run_id, branch_id, expected_head, mode)
        else:
            report = _query_only_replay(
                copied, run_id, branch_id, expected_head, mode,
                activation_sources=activation_sources,
            )
        with copied.open("rb") as data:
            # SQLite may create scratch WAL-index sidecars; the primary file
            # must remain immutable and the source never acquires sidecars.
            if hashlib.file_digest(data, "sha256").hexdigest() != expected_sha256:
                raise ValueError(
                    "Read-only audit unexpectedly changed the temporary primary"
                )
    if (path.stat().st_dev, path.stat().st_ino) != (identity.st_dev, identity.st_ino):
        raise ValueError("The audited source was replaced during verification")
    if _closed_digest(path) != expected_sha256:
        raise ValueError("The source changed during verification")
    if (report["head"], report["root"]) != expected_head or report[
        "anchor"
    ] != "not-used":
        raise ValueError(
            "The independent audit did not reproduce the requested Saved head"
        )
    if activation_sources is not None:
        return {
            "schema": "phase11b-fax-activation-preflight.v1",
            "mode": mode,
            "input_sha256": expected_sha256,
            "preflight": report,
        }
    return {
        "schema": _OPENING_PROFILE_SCOPE,
        "mode": mode,
        "input_sha256": expected_sha256,
        "audit": report,
    }


def _select_replay(mode, header):
    from beta_engine.experiment_gen2 import l5audit, l5store

    if mode in _PAIR_MODES or mode == "terminal-restore":
        four_symbols = {name for _, name in _FOUR_SETUP_HEADS} | {
            name for _, name, _ in _FOUR_MILESTONES.values()
        }
        if header.get("kind") in {getattr(l5store, name) for name in (*four_symbols, *_W3_RESTORE_MODES.values())}:
            raise ValueError(
                f"Four-Edition Saved header cannot use paired {mode} audit"
            )
    if mode in _PAIR_MODES:
        return getattr(l5audit, _PAIR_MODES[mode])
    if mode == "terminal-restore":
        from importlib import import_module

        module_name = "beta_engine.experiment_gen2.fax_w2_terminal_restore"
        try:
            restored = import_module(module_name)
        except ModuleNotFoundError as exc:
            if exc.name != module_name:
                raise
            raise ValueError(
                "This checkout does not support paired terminal Restore audit"
            ) from exc
        return restored.audit_fax_w2_terminal_restore
    if mode in _W3_RESTORE_MODES:
        if (header.get("payload_schema_version") != l5store.FAX_SETUP_SCHEMA
                or header.get("kind") != getattr(l5store, _W3_RESTORE_MODES[mode])
                or type(header.get("sequence")) is not int
                or not 35 <= header["sequence"] <= l5store.FAX_FOUR_W3_MAX_SEQUENCE):
            raise ValueError(f"Saved header does not match the exact {mode} audit checkpoint")
        return l5audit.audit_fax_four_w3_completion
    allowed = (
        _FOUR_SETUP_HEADS if mode == "four-setup" else (_FOUR_MILESTONES[mode][:2],)
    )
    if (
        header.get("payload_schema_version") != l5store.FAX_SETUP_SCHEMA
        or type(header.get("sequence")) is not int
        or (header["sequence"], header.get("kind"))
        not in {(sequence, getattr(l5store, name)) for sequence, name in allowed}
    ):
        raise ValueError(
            f"Saved header does not match the exact {mode} audit checkpoint"
        )
    if mode == "four-setup":
        from beta_engine.experiment_gen2.fax_neutral_setup import audit_setup

        return audit_setup
    return getattr(l5audit, _FOUR_MILESTONES[mode][2])


def _activation_preflight(store, run_id, branch_id, expected_head, sources):
    """Check exact signed ancestry and reviewed sources, never grant activation."""
    from beta_engine.experiment_gen2.fax_neutral_setup import _audit_setup_prefix
    from beta_engine.experiment_gen2.l5store import (
        FAX_FOUR_W3_COMPLETION_SAVE, FAX_FOUR_W3_RESUME_SAVE, FAX_SETUP_SOURCES,
    )

    if store.db.execute("SELECT 1 FROM l5_drafts LIMIT 1").fetchone():
        raise ValueError("Activation preflight requires a closed Saved source without drafts")
    chain = store.authenticated_lineage(run_id, branch_id, expected_head=expected_head)
    ascending = list(reversed(chain))
    if len(ascending) < 2:
        raise ValueError("Activation preflight needs independently reviewed Signed sources")
    rid, root, source = ascending[1]
    if source["kind"] != FAX_SETUP_SOURCES or len(source["steps"]) != 1:
        raise ValueError("Missing canonical FAX source admission receipt")
    receipt = json.loads(store.get_blob(source["steps"][0]))
    observed = (receipt.get("world_document"), receipt.get("calendar_document"))
    if observed != sources:
        raise ValueError("Saved FAX sources differ from the operator's reviewed digests")
    setup = _audit_setup_prefix(store, run_id, branch_id, list(reversed(ascending[:9])))
    head, head_root = expected_head
    blockers = ["ordinary-managed-fax-writer-and-restore-not-supported"]
    if chain[0][2]["kind"] in (FAX_FOUR_W3_COMPLETION_SAVE, FAX_FOUR_W3_RESUME_SAVE):
        blockers.append("authenticated-successor-input-not-verified")
    else:
        blockers.append("four-edition-w3-completion-not-present")
    return {
        "head": head, "root": head_root, "anchor": "not-used",
        "source_revision": rid, "source_root": root,
        "world_document": sources[0], "calendar_document": sources[1],
        "authenticated_revisions": len(chain),
        "replayed_setup_head": setup["head"],
        "sporting_replay_performed": False,
        "activation_allowed": False,
        "blockers": blockers,
    }


def _query_only_replay(path, run_id, branch_id, expected_head, mode, *, activation_sources=None):
    from beta_engine.experiment_gen2 import performance_profile
    from beta_engine.experiment_gen2.internal import configure_internal_runtime

    performance_profile.leave_out(os.environ)
    configure_internal_runtime()

    from beta_engine.experiment_gen2.l5store import L5Store

    info = path.stat()
    with closing(
        L5Store.inspection_reader(path, run_id, (info.st_dev, info.st_ino))
    ) as store:
        store.db.execute("PRAGMA query_only=ON")
        previous = store.db.total_changes
        if store.branch_head(run_id, branch_id) != expected_head:
            raise ValueError(
                "The Saved revision or root does not match the reviewed pin"
            )
        header = store.read_header(run_id, *expected_head)
        if (header["run_id"], header["branch_id"]) != (run_id, branch_id):
            raise ValueError("The Saved header does not match the reviewed owners")
        replay = _select_replay(mode, header)
        if activation_sources is not None:
            report = _activation_preflight(
                store, run_id, branch_id, expected_head, activation_sources,
            )
        else:
            report = replay(store, run_id, branch_id, expected_head=expected_head)
        if (
            store.db.total_changes != previous
            or store.db.in_transaction
            or store.db.execute("PRAGMA query_only").fetchone() != (1,)
        ):
            raise ValueError(
                "Independent audit did not leave the store query-only and closed"
            )
        return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--db", type=Path, required=True, help="Closed, authorized input copy"
    )
    parser.add_argument(
        "--sha256", required=True, help="Expected input primary SHA-256"
    )
    parser.add_argument("--run", required=True)
    parser.add_argument("--branch", required=True)
    parser.add_argument("--revision", required=True)
    parser.add_argument("--root", required=True)
    parser.add_argument("--mode", choices=_MODES, required=True)
    parser.add_argument("--activation-sources", nargs=2, metavar=("WORLD_SHA256", "CALENDAR_SHA256"),
                        help="Check activation prerequisites; this never grants writer access")
    args = parser.parse_args()
    try:
        report = audit_local_saved_pilot(
            args.db,
            expected_sha256=args.sha256,
            run_id=args.run,
            branch_id=args.branch,
            expected_head=(args.revision, args.root),
            mode=args.mode,
            activation_sources=tuple(args.activation_sources) if args.activation_sources else None,
        )
    except (OSError, ValueError, sqlite3.DatabaseError) as exc:
        parser.exit(2, f"Audit failed: {exc}\n")
    print(json.dumps(report, sort_keys=True))


if __name__ == "__main__":
    main()
