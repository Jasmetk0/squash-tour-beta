"""Independent production HTTP and SQLite history for the native Fork scenario."""

import json

from beta_engine.application.native_fork_runtime_reducer import source_inputs, tour_fingerprint
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.infrastructure.db.models import BranchRevisionAuditEventModel, BranchSavedRevisionCheckpointModel
from beta_engine.infrastructure.db.native_fork_runtime_state import load_runtime, native_read_proof_scope
from tests.api.test_calendar_tour_flow import command
from tests.api.test_saved_revision_history_api import _request


def execute_and_save_stock(server, tour, clean_version, next_command, stale, collision, prepared, original_runtime, manifest):
    assert tour.view()["draft_version"] == clean_version
    status, stock_preview = _request("POST", tour.url + "/preview", next_command)
    assert status == 200 and stock_preview == prepared["preview"]
    for invalid in (stale, collision):
        code, _ = _request("POST", tour.url + "/preview", invalid)
        assert 400 <= code < 500
    commit = {"command": next_command, "expected_preview_fingerprint": stock_preview["preview_fingerprint"],
              "explicit_confirmation": True}
    status, result = _request("POST", tour.url + "/execute", commit)
    assert status == 201 and result == prepared["result"]
    view = tour.view()
    assert view["draft_version"] == clean_version + 1 and not view["saved"]
    assert view["checkpoint_fingerprint"] == prepared["candidate_checkpoint_fingerprint"]
    save_status, stock_save = _request("POST", tour.url + "/save", {
        "expected_draft_version": view["draft_version"],
        "expected_calendar_tour_fingerprint": view["tour_fingerprint"],
    })
    assert save_status == 201, stock_save
    saved = stock_save["saved_revision"]
    stock_saved_view = tour.view()
    assert stock_saved_view["saved"] and stock_saved_view["saved_head_revision_id"] == saved["revision_id"]
    assert stock_saved_view["draft_version"] == clean_version + 2
    stock_repo = server.app.state.runtime.repository
    stock_record = stock_repo.get_branch_saved_revision(revision_id=saved["revision_id"])
    signed = load_runtime(stock_record.payload)
    assert signed.journal[:-1] == original_runtime.journal
    assert signed.journal[-1].request == commit and signed.journal[-1].result == result
    assert signed.journal[-1].draft_version_before == clean_version
    assert signed.tour.receipts[:-1] == original_runtime.tour.receipts
    receipt = signed.tour.receipts[-1]
    assert receipt.command_id == next_command["command_id"]
    assert receipt.request == commit and receipt.result == result
    before_confirmation = signed.model_copy(update={
        "journal": original_runtime.journal,
        "tour": signed.tour.model_copy(update={"receipts": signed.tour.receipts[:-1]}),
    })
    assert before_confirmation.tour.fingerprint == prepared["candidate_tour_fingerprint"]
    assert before_confirmation.fingerprint == prepared["candidate_runtime_fingerprint"]
    assert view["tour_fingerprint"] == tour_fingerprint(signed, clean_version + 1)
    with stock_repo._session_factory() as session, native_read_proof_scope():
        stock_cp = source_inputs(stock_record, stock_repo, session).checkpoint
        stock_matches = [{"match_id": m.match_id, "branch_id": m.branch_id,
                          "content_hash": canonical_hash(m.model_dump(mode="json"))}
                         for m in stock_cp.played_continuations]
    assert stock_matches == prepared["matches"]
    assert manifest["restore_scope"]["draft_id"] == stock_save["working_draft"]["draft_id"]
    assert manifest["restore_scope"]["viewer_branch_id"] == stock_save["viewer_branch_id"]
    return commit, result, view, stock_save, saved, stock_saved_view, stock_record, signed, stock_matches


def restore_stock_base(server, tour, nested_id, nested_head, clean_version, original_runtime):
    # Actual independent production HTTP preflight and Restore on the
    # stock ORACLE only, after capturing the previously verified Save.
    stock_repo = server.app.state.runtime.repository
    restore_url = server.base_url + f"/run-containers/run/branches/{nested_id}/saved-revisions/{nested_head}"
    restore_status, stock_restore_review = _request("GET", restore_url + "/restore-preflight")
    assert restore_status == 200 and stock_restore_review["can_restore"], stock_restore_review
    restore_status, stock_restored = _request("POST", restore_url + "/restore", {
        "expected_head_saved_revision_id": stock_restore_review["saved_head_revision_id"],
        "expected_draft_version": stock_restore_review["draft_version"],
        "expected_current_viewer_branch_id": stock_restore_review["current_viewer_branch_id"],
        "explicit_confirmation": True,
    })
    assert restore_status == 201, stock_restored
    stock_restored_view = tour.view()
    restored_revision = stock_restored["saved_revision"]
    assert stock_restored_view["saved_head_revision_id"] == restored_revision["revision_id"]
    assert stock_restored_view["saved"] and stock_restored_view["draft_version"] == clean_version + 3
    restored_stock_record = stock_repo.get_branch_saved_revision(revision_id=restored_revision["revision_id"])
    assert load_runtime(restored_stock_record.payload).fingerprint == original_runtime.fingerprint
    # Restore HTTP returns the checkpoint projection and audit ID. Read the
    # actual rows on the disposable oracle for full deterministic equality.
    with stock_repo._session_factory() as session:
        audit_row = session.get(BranchRevisionAuditEventModel, stock_restored["audit_event_id"])
        checkpoint_row = session.get(BranchSavedRevisionCheckpointModel, stock_restored["safety_checkpoint"]["checkpoint_id"])
        assert audit_row is not None and checkpoint_row is not None
        stock_restore_audit = {key: getattr(audit_row, key) for key in (
            "audit_event_id", "run_id", "branch_id", "saved_revision_id", "event_kind")}
        stock_restore_audit["payload"] = json.loads(audit_row.payload_json)
        stock_restore_checkpoint = {key: getattr(checkpoint_row, key) for key in (
            "checkpoint_id", "run_id", "branch_id", "saved_revision_id", "target_saved_revision_id",
            "restore_saved_revision_id", "kind", "draft_id", "draft_version", "viewer_branch_id",
            "content_hash_algorithm", "content_hash")}
        assert {k: stock_restore_checkpoint[k] for k in stock_restored["safety_checkpoint"]} == stock_restored["safety_checkpoint"]
    return (stock_restore_review, stock_restored, stock_restored_view, restored_revision,
            restored_stock_record, stock_restore_audit, stock_restore_checkpoint)


def continue_stock(server, tour, stock_restored_view, clean_version, expected_matches):
    # An independent second stock HTTP cycle from the restored Saved HEAD.
    stock_repo = server.app.state.runtime.repository
    continued_command = command(stock_restored_view, "next-match", name="after-restored-next-match")
    status, continued_preview = _request("POST", tour.url + "/preview", continued_command)
    assert status == 200, continued_preview
    continued_commit = {"command": continued_command,
                        "expected_preview_fingerprint": continued_preview["preview_fingerprint"],
                        "explicit_confirmation": True}
    status, continued_result = _request("POST", tour.url + "/execute", continued_commit)
    assert status == 201, continued_result
    continued_view = tour.view()
    assert continued_view["draft_version"] == clean_version + 4 and not continued_view["saved"]
    status, continued_stock_save = _request("POST", tour.url + "/save", {
        "expected_draft_version": continued_view["draft_version"],
        "expected_calendar_tour_fingerprint": continued_view["tour_fingerprint"],
    })
    assert status == 201, continued_stock_save
    continued_saved = continued_stock_save["saved_revision"]
    continued_saved_view = tour.view()
    assert continued_saved_view["saved"] and continued_saved_view["draft_version"] == clean_version + 5
    continued_record = stock_repo.get_branch_saved_revision(revision_id=continued_saved["revision_id"])
    continued_signed = load_runtime(continued_record.payload)
    with stock_repo._session_factory() as session, native_read_proof_scope():
        continued_cp = source_inputs(continued_record, stock_repo, session).checkpoint
        continued_matches = [{"match_id": m.match_id, "branch_id": m.branch_id,
                              "content_hash": canonical_hash(m.model_dump(mode="json"))}
                             for m in continued_cp.played_continuations]
    assert continued_matches[:-1] == expected_matches and len(continued_matches) == 4
    return (continued_command, continued_preview, continued_commit, continued_result, continued_view,
            continued_stock_save, continued_saved, continued_saved_view, continued_record,
            continued_signed, continued_matches)


def restore_stock_successor(server, tour, nested_id, saved, clean_version, signed):
    # Restore an earlier postmigration native Saved revision, not the
    # original migration base. The oracle keeps all intervening history.
    stock_repo = server.app.state.runtime.repository
    later_restore_url = server.base_url + f"/run-containers/run/branches/{nested_id}/saved-revisions/{saved['revision_id']}"
    status, later_review = _request("GET", later_restore_url + "/restore-preflight")
    assert status == 200 and later_review["can_restore"], later_review
    status, later_restore = _request("POST", later_restore_url + "/restore", {
        "expected_head_saved_revision_id": later_review["saved_head_revision_id"],
        "expected_draft_version": later_review["draft_version"],
        "expected_current_viewer_branch_id": later_review["current_viewer_branch_id"],
        "explicit_confirmation": True,
    })
    assert status == 201, later_restore
    later_view = tour.view()
    later_revision = later_restore["saved_revision"]
    assert later_view["saved"] and later_view["draft_version"] == clean_version + 6
    later_record = stock_repo.get_branch_saved_revision(revision_id=later_revision["revision_id"])
    assert load_runtime(later_record.payload).fingerprint == signed.fingerprint
    with stock_repo._session_factory() as session:
        later_audit_row = session.get(BranchRevisionAuditEventModel, later_restore["audit_event_id"])
        later_cp_row = session.get(BranchSavedRevisionCheckpointModel, later_restore["safety_checkpoint"]["checkpoint_id"])
        later_audit = {key: getattr(later_audit_row, key) for key in (
            "audit_event_id", "run_id", "branch_id", "saved_revision_id", "event_kind")}
        later_audit["payload"] = json.loads(later_audit_row.payload_json)
        later_checkpoint = {key: getattr(later_cp_row, key) for key in (
            "checkpoint_id", "run_id", "branch_id", "saved_revision_id", "target_saved_revision_id",
            "restore_saved_revision_id", "kind", "draft_id", "draft_version", "viewer_branch_id",
            "content_hash_algorithm", "content_hash")}
    return later_review, later_restore, later_view, later_revision, later_record, later_audit, later_checkpoint
