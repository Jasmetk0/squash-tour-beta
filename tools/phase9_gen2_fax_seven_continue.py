"""Continue an authenticated clean history-seven copy on Gen II.

This job restores only a disposable copy using the existing product Restore
service, migrates it, plays W4/W5 through actual HTTP, and audits new L5 steps.
The retained stock W6 artifact is the independent sporting oracle.
"""
from contextlib import closing
import json
import os
from pathlib import Path
import sqlite3
import sys
import time

from beta_engine.application.fax_opening_history import following_plan
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.experiment_gen2.internal import migrate
from beta_engine.infrastructure.db.run_package_state import load_saved_run_package_state
from beta_engine.infrastructure.db.saved_v2_store import read_payload
from tests.api.test_fax_native_following import FOUR_WEEKS, _play_week
from tests.api.test_fax_native_seven import DRAW, PLAY
from tools.gen2_fax_w2 import request, serve
from tools.phase9_gen2_fax_w4_probe import (
    check_evidence, compare_sequence, digest, get, retain_migration_root,
    verify_ledger, verify_reference,
)

RUN = "run-6b0c717050c34bda8fe4df3d3adfb2aa"
BRANCH = "branch-25e1e839a4394832b84b72b17f27a24b"
W4 = "saved-revision-76487e42e599428cab5522f3e32ee3e7"
W6 = "saved-revision-2c25a46cea6f45d2aaf864122d01b3a5"


def saved_payload(path, head, *, clean=False):
    with closing(sqlite3.connect(path.resolve(strict=True).as_uri() + "?mode=ro", uri=True)) as db:
        if clean:
            owner = db.execute(
                "SELECT b.saved_head_revision_id, d.base_revision_id, d.status, d.change_count "
                "FROM run_branches b JOIN branch_working_drafts d "
                "ON b.run_id=d.run_id AND b.branch_id=d.branch_id "
                "WHERE b.run_id=? AND b.branch_id=?", (RUN, BRANCH),
            ).fetchone()
            assert owner == (head, head, "clean", 0), owner
        (raw,) = db.execute(
            "SELECT payload_json FROM branch_saved_revisions "
            "WHERE run_id=? AND branch_id=? AND revision_id=?", (RUN, BRANCH, head),
        ).fetchone()
        return json.loads(read_payload(db, RUN, raw))


def restore(path):
    from beta_engine.api.deps import _new_product_entity_id, build_runtime
    from beta_engine.application.run_saved_revision_restore_service import RunSavedRevisionRestoreService

    runtime = build_runtime(database_url="sqlite:///" + path.as_posix())
    try:
        service = RunSavedRevisionRestoreService(runtime.repository, _new_product_entity_id)
        pre = service.preview_current_branch_restore(
            run_id=RUN, branch_id=BRANCH, target_saved_revision_id=W4,
        )
        print("STOCK_RESTORE_PREFLIGHT", pre.can_restore, [
            (item.code, item.message) for item in pre.blockers
        ], flush=True)
        assert pre.can_restore and pre.saved_head_revision_id == W6
        assert pre.target_saved_revision_id == W4
        result = service.restore_current_branch(
            run_id=RUN, branch_id=BRANCH, target_saved_revision_id=W4,
            expected_head_saved_revision_id=pre.saved_head_revision_id,
            expected_draft_version=pre.draft_version,
            expected_current_viewer_branch_id=pre.current_viewer_branch_id,
            explicit_confirmation=True,
        )
        assert result.previous_saved_head_revision_id == W6
        assert result.target_saved_revision_id == W4
        assert result.safety_checkpoint.saved_revision_id == W6
        revision = result.saved_revision
        assert revision.kind == "branch_restore" and revision.parent_revision_id == W6
        print("STOCK_RESTORED_DISPOSABLE_COPY", W4, revision.revision_id, flush=True)
        return revision.revision_id
    finally:
        runtime.repository._engine.dispose()


def check_position(view, head, week, draws):
    assert view["saved"] and view["sporting_saved"]
    assert view["saved_head_revision_id"] == head
    assert (view["state"]["week"]["season_index"], view["state"]["week"]["week"]) == (0, week)
    assert {b for b in view["transition_blockers"] if b.startswith("saved_draw_required:")} == {
        "saved_draw_required:" + eid for eid in draws
    }
    if week == 6:
        # Match the original stock _cold acceptance, not only the subset
        # of Draw blockers. A new unrelated blocker is not a W6 parity pass.
        assert view["transition_blockers"] == ["saved_draw_required:FAX-ACCEPT-WT-008"]


def play_actual(target, head, w4_state, w4_matches, w4_editions, w6_state, w6_matches, w6_editions):
    os.environ["SQUASH_GEN2_READ_V2"] = "1"
    with serve(target, RUN, BRANCH) as base:
        url = base + "/calendar-tour"
        view = get(url, "seven-w4-cold")
        check_position(view, head, 4, DRAW[3])
        # Future, already adopted Draws are not completed sporting evidence.
        seen = {**view, "edition_evidence": {
            eid: row for eid, row in view["edition_evidence"].items() if eid in w4_editions
        }}
        check_evidence(seen, w4_matches, w4_editions, w4_state)
        for week in (4, 5):
            started = time.monotonic()
            check_position(view, head, week, DRAW[week - 1])
            # Use the original reference helper, including real preview,
            # execute-with-inspection, explicit Save and independent GETs.
            head = _play_week(url, view, week, PLAY[week - 1], expected=DRAW[week - 1])
            view = get(url, f"seven-saved-w{week+1}")
            print("GEN2_WEEK_SECONDS", week, round(time.monotonic() - started, 3), head, flush=True)
        check_position(view, head, 6, ("FAX-ACCEPT-WT-008",))
        check_evidence(view, w6_matches, w6_editions, w6_state)
    with serve(target, RUN, BRANCH) as base:
        fresh = get(base + "/calendar-tour", "seven-w6-fresh-process")
        check_position(fresh, head, 6, ("FAX-ACCEPT-WT-008",))
        check_evidence(fresh, w6_matches, w6_editions, w6_state)
        for key in ("edition_evidence", "contributions", "checkpoint_fingerprint", "tour_fingerprint"):
            assert fresh[key] == view[key], key
    return head


def ranking_rows(rows):
    # Compare sporting outcomes across different technically owned Saved heads.
    # Fingerprints/ownership of the actual L5 results are independently replayed.
    return [
        (r["player_id"], r["rank"], r["points"],
         sorted((c["edition_id"], c["qualification_points"], c["main_points"])
                for c in r["counted_results"]))
        for r in rows
    ]


def audit(target, migration_head, head, oracle, expected_matches):
    from beta_engine.experiment_gen2.l5audit import audit_checkpoint, lineage, replay_audit
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime, L5Store

    with closing(L5Store(target, run_id=RUN)) as store:
        with closing(L5Runtime.open(store, RUN, BRANCH, semantic=True)) as rt:
            assert rt.head_id == head and not rt.pending and rt.cp.week.week == 6
            assert rt.state.rankings[-1].week.week == 6
            # Migration-root checks cover W1-W4. Independently compare every
            # lifecycle and Health row at W6 as well, including the two new
            # Week Transitions, not just the current sporting players or an
            # internally consistent replay. These source models bind the Run,
            # Branch, calendar, predecessor and domain evidence, not the
            # technically distinct Gen II Saved revision IDs.
            compare_sequence(rt, "lifecycle.states", oracle["player_lifecycle"]["states"])
            compare_sequence(rt, "health.states", oracle["player_health_state"]["states"])
            for source in oracle["calendar_tour_authority"]["state"]["rankings"]:
                week = source["week"]["week"]
                actual = rt.ranking_at(week - 1).model_dump(mode="json")
                assert ranking_rows(actual["rows"]) == ranking_rows(source["rows"]), week
            stored = rt.closed["cp.events"].element_digests(store) + list(rt.windows["cp.events"].digests)
            actual_matches = {}
            for key in stored:
                event = store.get_json(key)
                for match in event.get("accepted", ()):
                    mid = match["match_id"]
                    assert mid not in actual_matches
                    actual_matches[mid] = canonical_hash(match["result"])
            assert actual_matches == {mid: canonical_hash(result) for mid, result in expected_matches.items()}
            native_terminal = oracle["calendar_player_sporting_checkpoint"]["state"]["events"][-1]["advance"]
            assert native_terminal["target_week"] == rt.cp.week.model_dump(mode="json")
            assert canonical_hash([p.model_dump(mode="json") for p in rt.cp.players]) == canonical_hash(native_terminal["target_players"])
            audited = audit_checkpoint(store, RUN, head, rt.head_root)
            assert audited["fingerprint"] == rt.cp_fp
        history = lineage(store, RUN, BRANCH)
        assert history[0][0] == migration_head and history[-1][0] == head
        report = replay_audit(store, RUN, BRANCH, from_anchor=False)
        assert report["started_at"] == migration_head and report["head"] == head
        # W4 007 adoption, eight W4 and seven W5 slots, three confirmations,
        # two transitions. Historical native commands are not L5 replay steps.
        assert report["steps"] == 21 and report["revisions"] == 8, report
        assert store.db.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
        assert store.db.execute("SELECT COUNT(*) FROM l5_drafts").fetchone() == (0,)
        print("GEN2_W6_REPLAY", json.dumps(report), flush=True)


RESTORE_KEYS = (
    "calendar_tour_authority", "calendar_player_sporting_checkpoint",
    "player_lifecycle", "player_health_state",
)
SOURCE_DB_SHA = "e616e2f5732fcb4d78e165f2c95e8e934680c49fe8cf9ff7fd54c95c5567d73e"
SOURCE_ARTIFACT = 16938737190
SOURCE_ARTIFACT_DIGEST = "sha256:cfecbf5f4526bb45e9a638c4fd8046c761e07d6e7d65990c66b6d2a38a64348c"


def component_hashes(content):
    return {key: canonical_hash(content[key]) for key in RESTORE_KEYS}


def retain_restored_w4(root, source, restored, w4, w6, w4_matches, w6_matches):
    """Portable retained checkpoint; only the private disposable copy is used."""
    from shutil import copyfile

    directory = root / "retained-w4"
    directory.mkdir()
    target = directory / "pair.db"
    source_uri = source.resolve(strict=True).as_uri() + "?mode=ro"
    with closing(sqlite3.connect(source_uri, uri=True)) as original:
        with closing(sqlite3.connect(target)) as backup:
            original.backup(backup)
    # Reopen the backup independently, not the original live connection.
    expected_w4, expected_w6 = component_hashes(w4), component_hashes(w6)
    assert component_hashes(saved_payload(target, restored, clean=True)["content"]) == expected_w4
    assert component_hashes(saved_payload(target, W4)["content"]) == expected_w4
    assert component_hashes(saved_payload(target, W6)["content"]) == expected_w6
    with closing(sqlite3.connect(target.as_uri() + "?mode=ro", uri=True)) as db:
        row = db.execute(
            "SELECT kind, parent_revision_id FROM branch_saved_revisions "
            "WHERE run_id=? AND branch_id=? AND revision_id=?", (RUN, BRANCH, restored),
        ).fetchone()
        assert row == ("branch_restore", W6), row
    # The backup is a standalone SQLite file, not a live WAL-dependent copy.
    for suffix in ("-wal", "-journal"):
        sidecar = Path(str(target) + suffix)
        assert not sidecar.exists() or sidecar.stat().st_size == 0, suffix
    config = directory / "fax-test-points-v1.json"
    copyfile(source.parent / config.name, config)
    manifest = {
        "schema": "phase9.native_restore_checkpoint.v1",
        "source_artifact_id": SOURCE_ARTIFACT,
        "source_artifact_digest": SOURCE_ARTIFACT_DIGEST,
        "source_db_sha256": SOURCE_DB_SHA,
        "production_head": os.environ["SOURCE_HEAD"],
        "diagnostic_head": os.environ["GITHUB_SHA"],
        "run_id": RUN,
        "branch_id": BRANCH,
        "w4_source_head": W4,
        "w6_source_head": W6,
        "restored_w4_head": restored,
        "retained_db_sha256": digest(target),
        "retained_db_bytes": target.stat().st_size,
        "point_table_sha256": digest(config),
        "w4_component_hashes": expected_w4,
        "w6_component_hashes": expected_w6,
        "w4_match_results_hash": canonical_hash(w4_matches),
        "w6_match_results_hash": canonical_hash(w6_matches),
        "w4_matches": len(w4_matches),
        "w6_matches": len(w6_matches),
    }
    (directory / "manifest.json").write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n")
    print("RESTORED_W4_RETAINED", json.dumps(manifest, sort_keys=True), flush=True)


def main(root, *, restore_only=False):
    (source,) = root.glob("test_native_*0/pair.db")
    source = source.resolve(strict=True)
    # This file was downloaded from the immutable private diagnostic artifact;
    # all Restore writes below affect only that disposable extraction.
    source_sha = digest(source)
    assert source_sha == SOURCE_DB_SHA, source_sha
    print("STOCK_DISPOSABLE_INPUT", source_sha, source.stat().st_size, flush=True)
    config = json.loads((source.parent / "fax-test-points-v1.json").read_text())
    tables = {r["category"]: r["ranking_points_table"] for r in config["seasons"]["2000/2001"]}
    w6 = saved_payload(source, W6, clean=True)["content"]
    w6_state, w6_matches, w6_editions = verify_reference(w6, tables, PLAY, head=W6)
    w4_payload = saved_payload(source, W4)
    plan = following_plan(load_saved_run_package_state(w4_payload, run_id=RUN, branch_id=BRANCH))
    assert plan is not None
    assert plan["editions"]["FAX-ACCEPT-WT-007"] == {"draw": 4, "play": 5}
    w4 = w4_payload["content"]
    w4_state, w4_matches, w4_editions = verify_reference(w4, tables, FOUR_WEEKS, head=W4)
    # Reproduce the exact omitted-owner shape observed before the guard fix.
    for content in (w4, w6):
        assert "calendar_standalone_match" not in content
        assert {"calendar_tour_authority", "calendar_player_sporting_checkpoint"} <= set(content)
    print("NATIVE_ONLY_RESTORE_REGRESSION", W6, W4, flush=True)
    try:
        restored = restore(source)
    except Exception:
        # The original immutable Actions artifact is untouched. Check that the
        # disposable database still exposes the original clean Saved owner.
        after_failure = saved_payload(source, W6, clean=True)["content"]
        for key in ("calendar_tour_authority", "calendar_player_sporting_checkpoint",
                    "player_lifecycle", "player_health_state"):
            assert canonical_hash(after_failure[key]) == canonical_hash(w6[key]), key
        print("FAILED_RESTORE_SAVED_OWNER_PRESERVED", W6, flush=True)
        raise
    restored_content = saved_payload(source, restored, clean=True)["content"]
    for key in ("calendar_tour_authority", "calendar_player_sporting_checkpoint",
                "player_lifecycle", "player_health_state"):
        assert canonical_hash(restored_content[key]) == canonical_hash(w4[key]), key
    print("NATIVE_ONLY_RESTORE_COMPONENT_PARITY_PASS", restored, flush=True)
    if restore_only:
        retain_restored_w4(root, source, restored, w4, w6, w4_matches, w6_matches)
        return
    target = root / "gen2-seven.db"
    started = time.monotonic()
    evidence = migrate(
        source, target, run_id=RUN, branch_id=BRANCH, expected_head=restored,
        saved_draw_events=(("2000/2001", "FAX-ACCEPT-WT-007"),),
    )
    print("GEN2_SEVEN_MIGRATED", round(time.monotonic() - started, 3), evidence, flush=True)
    retain_migration_root(target, root / "gen2-migration-root.db", run=RUN, branch=BRANCH, head=restored)
    verify_ledger(target, restored_content, w4_state, run=RUN, branch=BRANCH, head=restored)
    head = play_actual(target, restored, w4_state, w4_matches, w4_editions, w6_state, w6_matches, w6_editions)
    audit(target, restored, head, w6, w6_matches)
    retain_migration_root(target, root / "gen2-verified-w6.db", run=RUN, branch=BRANCH, head=head)
    print("GEN2_W4_TO_W6_PASS", head, flush=True)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("The diagnostic requires enabled assertions")
    if len(sys.argv) != 3 or sys.argv[2] != "--restore-only":
        raise SystemExit("usage: phase9_gen2_fax_seven_continue ROOT --restore-only")
    main(Path(sys.argv[1]).resolve(), restore_only=True)
