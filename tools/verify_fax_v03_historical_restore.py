"""Verify a historical Finals Restore on a disposable SQLite copy.

Only the generated benchmark database's read-only SQLite connection is used
for the backup. The source Branch is never restored, moved, or opened for
runtime writes. No source match contents or player identities are printed.
"""
from __future__ import annotations

import argparse
from contextlib import closing
import json
import os
from pathlib import Path
import sqlite3
import tempfile

from tools import bench_fax_v03_full_season as bench


def _source_head(connection, branch_id):
    row = connection.execute(
        "SELECT b.head_revision_id, b.head_root FROM l5_branches AS b "
        "JOIN l5_revisions AS r ON r.revision_id=b.head_revision_id "
        "AND r.root=b.head_root AND r.branch_id=b.branch_id WHERE b.branch_id=?",
        (branch_id,),
    ).fetchone()
    if row is None:
        raise ValueError("Source benchmark Branch has no bound HEAD")
    return tuple(row)


def _source_identity(connection, branch_id):
    """Observe HEAD and SQLite data version as one guarded identity.

    data_version changes when another connection commits, even if it did not
    move this Branch HEAD. Sample it before and after the HEAD query so a
    concurrent same-HEAD update cannot become our baseline unnoticed.
    """
    version = connection.execute("PRAGMA data_version").fetchone()
    head = _source_head(connection, branch_id)
    if connection.execute("PRAGMA data_version").fetchone() != version:
        raise ValueError("Source career changed concurrently during verification")
    return head, version


def _require_source_unchanged(connection, branch_id, expected):
    if _source_identity(connection, branch_id) != expected:
        raise ValueError("Source career changed concurrently during verification")


def _require_restored(rt, *, target, revision_id, cutoff, source_finals, pilot_fingerprint):
    if (rt.head_id != revision_id or rt.pending or rt.header["components"] != target["components"]
            or rt.state.week != cutoff or rt.native_qmain.fingerprint != pilot_fingerprint):
        raise ValueError("Restored career differs from the exact selected Saved cutoff")
    if rt.header["change_summary"]["target_saved_revision_id"] != target["revision_id"]:
        raise ValueError("Restore revision does not bind the selected ancestor")

    prior_matches = hidden_matches = 0
    future = set()
    for spec, original in zip(rt.native_qmain.all_finals, source_finals, strict=True):
        if spec.edition_id != original["edition_id"]:
            raise ValueError("Restore changed the owned Finals reservation order")
        observed = bench._saved_finals_summary(rt, spec=spec)
        if spec.cutoff_week.ordinal < cutoff.ordinal:
            if observed != original:
                raise ValueError("Restore changed previously completed Finals evidence")
            prior_matches += len(observed["played_match_ids"])
            continue
        future.add(spec.edition_id)
        if (observed["status"] not in ("planned", "reserved")
                or observed["admission_fingerprint"] is not None
                or observed["source_saved_head"] is not None
                or observed["drawn"] or observed["confirmed"] or observed["played_match_ids"]
                or observed["tournament_fingerprint"] is not None):
            raise ValueError("Restore exposed future Finals authority or results")
        # These match IDs are known to exist physically in the source DB.
        # The restored live Branch must deny each one independently.
        for match_id in original["played_match_ids"]:
            try:
                rt.match_detail(match_id)
            except KeyError as exc:
                if exc.args != (match_id,):
                    raise
            else:
                raise ValueError("Restore exposed a future Finals result")
            hidden_matches += 1

    ranking = rt.ranking_at(cutoff.ordinal)
    if ranking is None:
        raise ValueError("Restored cutoff lacks its official ranking publication")
    if any(result.edition_id in future for row in ranking.rows for result in row.counted_results):
        raise ValueError("Restored official ranking includes a future Finals result")
    rt._check_head()
    return {
        "earlier_finals_matches_preserved": prior_matches,
        "future_finals_matches_hidden": hidden_matches,
        "ranking_fingerprint": ranking.fingerprint,
    }


def verify_historical_finals_restore(db: Path, *, season_index: int | None = None):
    """Select an exact confirmed Finals cutoff, verify Restore and cold reopen.

    At least two confirmed Finals are required. By default select the earliest,
    which must hide results of both the restored Edition and all later Finals.
    Selecting a later cutoff also verifies preservation of earlier archived
    Finals. The only modified database is a private temporary SQLite copy.
    """
    os.environ.setdefault("SQUASH_GEN2_CPP_CANONICAL", "on")
    bench.configure_internal_runtime()
    owner = bench._resume_metadata(db)
    if owner is None:
        raise FileNotFoundError("Existing benchmark database and metadata are required")
    run_id, branch_id = owner["run_id"], owner["branch_id"]
    with (tempfile.TemporaryDirectory(prefix="fax-historical-restore-") as directory,
          closing(sqlite3.connect(db.resolve().as_uri() + "?mode=ro", uri=True)) as source):
        source.execute("PRAGMA query_only=ON")
        source_identity = _source_identity(source, branch_id)
        source_head, _ = source_identity
        copy_path = Path(directory) / "restore.sqlite"
        with closing(sqlite3.connect(copy_path)) as destination:
            source.backup(destination)
        # Reject changes already observed during backup before the expensive
        # semantic open/Restore. Repeat after cold reopen as well.
        _require_source_unchanged(source, branch_id, source_identity)

        with (closing(bench.L5Store(copy_path, run_id=run_id)) as store,
              closing(bench.L5Runtime.open(store, run_id, branch_id)) as rt):
            if (rt.head_id, rt.head_root) != source_head or rt.pending:
                raise ValueError("Backup is outside the clean measured source HEAD")
            specs = tuple(rt.native_qmain.all_finals)
            finals = tuple(bench._saved_finals_summary(rt, spec=spec) for spec in specs)
            confirmed = [(spec, row) for spec, row in zip(specs, finals, strict=True) if row["confirmed"]]
            if len(confirmed) < 2:
                raise ValueError("Historical Restore acceptance requires two confirmed Finals")
            if season_index is None:
                selected, evidence = confirmed[0]
            else:
                matches = [(s, row) for s, row in confirmed if s.week.season_index == season_index]
                if len(matches) != 1:
                    raise ValueError("Requested season does not own exactly one confirmed Finals")
                selected, evidence = matches[0]
            target_id = evidence["source_saved_head"]
            target_root = dict(rt.ancestors()).get(target_id)
            if target_root is None:
                raise ValueError("Selected Finals cutoff is not a reachable Saved ancestor")
            target = store.read_header(run_id, target_id, target_root)
            pilot_fingerprint = rt.native_qmain.fingerprint
            revision_id = f"acceptance-historical-restore-{rt.header['sequence'] + 1:06d}"
            rt.restore(target_id, revision_id,
                       previous_viewer_branch_id=branch_id, restored_viewer_branch_id=branch_id)
            restored_root = rt.head_root
            arguments = dict(target=target, revision_id=revision_id, cutoff=selected.cutoff_week,
                             source_finals=finals, pilot_fingerprint=pilot_fingerprint)
            checks = _require_restored(rt, **arguments)

        with (closing(bench.L5Store(copy_path, run_id=run_id)) as store,
              closing(bench.L5Runtime.open(store, run_id, branch_id)) as rt):
            if rt.head_root != restored_root or _require_restored(rt, **arguments) != checks:
                raise ValueError("Cold reopened Restore differs from the verified copy")

        _require_source_unchanged(source, branch_id, source_identity)
        return {
            "scope": "read_only_source_isolated_sqlite_restore",
            "source_head_id": source_head[0],
            "source_head_root": source_head[1],
            "target_season_index": selected.week.season_index,
            "target_revision_id": target_id,
            "target_root": target_root,
            "restored_head_id": revision_id,
            "restored_head_root": restored_root,
            "source_confirmed_finals": len(confirmed),
            **checks,
            "cold_reopen_verified": True,
            "source_unchanged": True,
        }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, required=True)
    parser.add_argument("--season-index", type=int)
    args = parser.parse_args()
    print("HISTORICAL_FINALS_RESTORE", json.dumps(
        verify_historical_finals_restore(args.db, season_index=args.season_index),
        sort_keys=True,
    ), flush=True)


if __name__ == "__main__":
    main()
