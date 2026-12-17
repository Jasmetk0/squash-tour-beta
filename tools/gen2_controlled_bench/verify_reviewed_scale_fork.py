"""Optional generated-campaign postflight on a disposable SQLite copy only."""

import argparse
import hashlib
import json
import sqlite3
import time
from contextlib import closing
from pathlib import Path

from tests.support.gen2_native import NativeCareer
from tests.support.gen2_native_qmain import same_sporting_state

from .reviewed_three_seasons import hash_file, qualifier_witness, schedule


def qualifier_proof(view, windows=None):
    res = {}
    for window in schedule(1, False, review_eight=True) if windows is None else windows:
        ids = [member.edition_id for member, _ in window.members()]
        played = {eid: view["edition_evidence"][eid]["matches"] for eid in ids}
        for eid, (qualifiers, q_count, main_count) in qualifier_witness(window, played).items():
            for qualifier in qualifiers:
                awards = view["edition_evidence"][eid]["results"]
                assert next(r for r in awards if r["player_id"] == qualifier)["qualification_points"] == 7
            res[eid] = (q_count, main_count, len(qualifiers))
    assert set(res) == set(view["edition_evidence"])
    return {
        "editions": len(res),
        "qualification_games": sum(r[0] for r in res.values()),
        "main_games": sum(r[1] for r in res.values()),
        "qualifiers": sum(r[2] for r in res.values()),
        "signed_outcome_projection_sha256": hashlib.sha256(
            json.dumps(view["edition_evidence"], sort_keys=True, separators=(",", ":")).encode(),
        ).hexdigest(),
    }


def diagnose(progress, output):
    rows = [json.loads(line) for line in progress.read_text().splitlines()]
    assert rows[-1]["stage"] == "independent_audit", "Finish the source audit first"
    origin = rows[0]
    opening = next(r for r in rows if r["stage"] == "created")
    terminal = [r for r in rows if r["stage"] == "season_cold_verified"][-1]
    earlier = next(r for r in rows if r["stage"] == "window_saved")
    assert origin["generated_only"]
    population, years = opening["population"], terminal["completed"]
    assert (population, years) in {(1000, 1), (256, 2)}
    windows = (schedule(1, False, review_eight=True) if years == 1
               else schedule(2, False, stagger_two=True))
    assert terminal["match_count"] == (130 if years == 1 else 158)
    assert terminal["edition_count"] == 16
    assert rows[-1]["audit"]["head"] == terminal["saved_revision"]
    assert rows[-1]["audit"]["anchor"] == "not-used"
    directory = Path(origin["directory"])
    assert directory.parent == Path("/tmp") and directory.name.startswith("generated-multi-seasons-")
    assert directory.is_dir() and not directory.is_symlink()
    source = directory / "career.sqlite"
    assert source.is_file() and not source.is_symlink()
    wal = source.with_suffix(".sqlite-wal")
    assert not wal.exists() or (not wal.is_symlink() and wal.stat().st_size == 0)
    assert hash_file(source) == terminal["sqlite_sha256"]
    assert output.resolve() != source.resolve()
    for sidecar in (output.with_name(output.name + suffix) for suffix in ("-wal", "-shm", "-journal")):
        if sidecar.exists() or sidecar.is_symlink():
            raise FileExistsError(sidecar)
    output.touch(mode=0o600, exist_ok=False)
    with (
        closing(sqlite3.connect(f"{source.as_uri()}?mode=ro&immutable=1", uri=True)) as src,
        closing(sqlite3.connect(output)) as backup,
    ):
        src.backup(backup)
    with closing(sqlite3.connect(output)) as backup:
        assert backup.execute("PRAGMA quick_check").fetchall() == [("ok",)]
        [(pointer, head, root)] = backup.execute(
            "SELECT branch_id, head_revision_id, head_root FROM l5_branches",
        ).fetchall()
        assert (head, root) == (terminal["saved_revision"], terminal["saved_root_sha256"])
        headers = backup.execute(
            "SELECT revision_id,root,header FROM l5_revisions WHERE branch_id=? ORDER BY sequence", (pointer,),
        ).fetchall()
        assert len(headers) == terminal["revisions"]
    career = NativeCareer(output, {"revision_id": opening["saved_revision"],
                                  "run_id": opening["run"], "branch_id": pointer})

    start = time.monotonic()
    with career.serve() as tour:
        view = tour.view()
        assert view["saved_head_revision_id"] == head
        source_view_s = time.monotonic() - start
        qualifiers = qualifier_proof(view, windows)
        assert qualifiers["qualification_games"] + qualifiers["main_games"] == terminal["match_count"]
        assert qualifiers["qualifiers"] == (24 if years == 1 else 30)
        assert tour.revision(earlier["saved_revision"])["revision_id"] == earlier["saved_revision"]
        assert tour.lineage()["native_root_revision_id"] == career.root
        editions = view["edition_evidence"]
        signed_points = {(award["player_id"], eid): (award["qualification_points"], award["main_points"])
                         for eid, value in editions.items() for award in value["results"]}
        ranking_rows = view["state"]["rankings"][-1]["rows"]
        rankings = {(row["player_id"], award["edition_id"]): (award["qualification_points"], award["main_points"])
                    for row in ranking_rows for award in row["counted_results"]}
        live_ids = {member.edition_id for window in windows if window.season == years - 1
                    for member, _ in window.members()}
        live = {k: v for k, v in signed_points.items() if k[1] in live_ids}
        assert rankings == live
        assert len(rankings) == terminal["published_rows"]
        expired = {(pid, item["edition_id"]) for pid, contributions in view["contributions"].items()
                   for item in contributions if item["status"] == "expired"}
        assert set(signed_points).difference(live) == expired
        qualifiers["ranking_rows"] = len(ranking_rows)
        qualifiers["expired_awards"] = len(expired)
        qualifiers["total_published_points"] = sum(sum(pair) for pair in live.values())
        qualifiers["rallies"] = sum(row["rally_count"] for item in editions.values() for row in item["matches"])
        print(json.dumps({"postflight_stage": "projection_verified", **qualifiers}), flush=True)

    child, fork_revision = "scale-w4-restore-proof", "scale-terminal-branch-proof"
    career.fork(branch=child, revision=fork_revision)
    with career.serve(branch=child) as tour:
        assert tour.view()["saved_head_revision_id"] == fork_revision
        receipt = tour.restore(earlier["saved_revision"])
        assert receipt["saved_revision"]["parent_revision_id"] == fork_revision
        restored_head = receipt["saved_revision"]["revision_id"]
        restored = tour.view()
        assert restored["state"]["week"]["week"] == 4
        first_ids = {member.edition_id for member, _ in windows[0].members()}
        assert restored["edition_evidence"] == {eid: view["edition_evidence"][eid] for eid in first_ids}
        assert sum(len(e["matches"]) for e in restored["edition_evidence"].values()) == 12
    start_reopen = time.monotonic()
    with career.serve(branch=child) as tour:
        reopened = tour.view()
        child_cold_view_s = time.monotonic() - start_reopen
        assert reopened["saved_head_revision_id"] == restored_head
        same_sporting_state(reopened, restored)
    with career.serve() as tour:
        assert tour.view()["saved_head_revision_id"] == head
        tour.revision(restored_head, expected=409)

    previous_players = {row["player_id"]: row for row in restored["players"]}
    terminal_players = {row["player_id"]: row for row in view["players"]}
    shared = previous_players.keys() & terminal_players.keys()
    retention = {
        "source_players": len(previous_players),
        "terminal_players": len(terminal_players),
        "shared_players": len(shared),
        "terminal_retired_players": sum(row["status"] == "retired" for row in terminal_players.values()),
        "became_retired": sum(previous_players[pid]["status"] == "active"
                              and terminal_players[pid]["status"] == "retired" for pid in shared),
    }

    with closing(career.sqlite()) as db:
        assert db.execute("PRAGMA quick_check").fetchall() == [("ok",)]
        assert db.execute("SELECT COUNT(*) FROM l5_drafts").fetchone() == (0,)
        assert db.execute(
            "SELECT revision_id,root,header FROM l5_revisions WHERE branch_id=? ORDER BY sequence", (pointer,),
        ).fetchall() == headers
    assert hash_file(source) == terminal["sqlite_sha256"]
    return {
        "unchanged_source_headers_on_fork_restore_copy": len(headers),
        "authenticated_source_head": head,
        "authenticated_source_root": root,
        "source_projection_cold_start_and_read_s": round(source_view_s, 3),
        "qualifiers": qualifiers,
        "player_retention": retention,
        "fork_revision": fork_revision,
        "restored_from": earlier["saved_revision"],
        "restored_child_head": restored_head,
        "child_cold_start_and_read_s": round(child_cold_view_s, 3),
        "postflight_wall_s": round(time.monotonic() - start, 3),
        "source_sqlite_bytes_unchanged": True,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-progress", type=Path, required=True)
    parser.add_argument("--copy", type=lambda p: Path(p).absolute(), required=True)
    args = parser.parse_args()
    if not __debug__:
        parser.error("Evidence verification needs Python assertions enabled")
    print(json.dumps(diagnose(args.source_progress, args.copy), indent=2))


if __name__ == "__main__":
    main()
