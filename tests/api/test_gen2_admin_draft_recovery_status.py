"""Recovered draft notice across an actual stopped managed-native server."""

from types import SimpleNamespace

from beta_engine.experiment_gen2.native_draft_recovery_status import (
    admin_draft_recovery_status,
)
from tests.api.test_gen2_managed_profiles import _operate, _save
from tests.support.gen2_http import run_cli
from tests.support.gen2_managed import call, create, route, serve_managed


def test_only_current_recovery_is_a_visible_redacted_admin_notice(tmp_path):
    root = tmp_path / "owned"
    with serve_managed(root) as (client, _, server):
        career = create(client, "Actual recovered W2 transition", "synthetic-w52-two-round-q-v1", "night-recovery-admin")
        url = route(career, "calendar-tour")
        birth = call(client, "GET", url, 200).json()
        _operate(client, url, "unsaved-w2", "transition")
        draft = call(client, "GET", url, 200).json()
        assert draft["saved"] is False and "draft_recovery" not in draft
        server.kill()
        server.wait(timeout=10)

    with serve_managed(root) as (client, _, _):
        recovered = call(client, "GET", url, 200).json()
        assert recovered["saved"] is False and recovered["tour_fingerprint"] == draft["tour_fingerprint"]
        assert recovered["draft_recovery"] == {
            "schema_version": "gen2_admin_draft_recovery.v1", "status": "verified_working_draft", "entries": 1,
            "saved_head_revision_id": birth["saved_head_revision_id"],
        }
        saved = _save(client, url)
        assert saved["saved"] is True and "draft_recovery" not in saved
        _operate(client, url, "new-w3", "transition")
        new = call(client, "GET", url, 200).json()
        assert new["saved"] is False and "draft_recovery" not in new
        last = _save(client, url)
    database, = root.rglob("career.sqlite")
    replay = run_cli("audit", database, "--run", career["run_id"], "--branch", career["branch_id"])
    assert replay["anchor"] == "not-used" and replay["steps"] == 2 and replay["head"] == last["saved_head_revision_id"]


def test_rejected_status_never_includes_raw_journal_or_exception():
    runtime = SimpleNamespace(
        recovery={"status": "rejected", "entries": 1, "reason": "internal diagnostic must not be sent"},
        recovery_saved_identity=("head", "root"), head_id="head", head_root="root", pending=[],
    )
    view = {"saved": True}
    assert admin_draft_recovery_status(runtime, view) == {
        "schema_version": "gen2_admin_draft_recovery.v1", "status": "journal_requires_review", "entries": 1,
        "saved_head_revision_id": "head",
    }
    runtime.head_id = "different"
    assert admin_draft_recovery_status(runtime, view) is None


def test_rejected_disposable_journal_blocks_runner_before_new_review(tmp_path):
    import sqlite3
    from contextlib import closing

    from tools.gen2_managed_auto_runner import (
        ManagedTour,
        Policy,
        Stop,
        run,
        verified_persisted_receipt,
    )

    root = tmp_path / "owned"
    receipts = tmp_path / "private"
    receipts.mkdir(mode=0o700)
    with serve_managed(root) as (client, _, __):
        career = create(client, "Disposable broken journal", "synthetic-w52-two-round-q-v1", "night-reject-recovery")
        url = route(career, "calendar-tour")
        birth = call(client, "GET", url, 200).json()
        raw = call(client, "GET", url, 200)
        command = {"command_id": "original-w2", "action": "transition",
                   "operator_label": "Verified synthetic Admin", "audit_reason": "Inspect stale working recovery",
                   "data": {}, "seed": 231, "edition_id": None, "expected_saved_head": birth["saved_head_revision_id"],
                   "expected_checkpoint_fingerprint": birth["checkpoint_fingerprint"],
                   "expected_tour_fingerprint": birth["tour_fingerprint"]}
        preview = call(client, "POST", url + "/preview", 200, data=command,
                       snapshot=raw.headers["X-Gen2-Managed-Snapshot"]).json()
        reviewed = {"command": preview["command"], "expected_preview_fingerprint": preview["preview_fingerprint"],
                    "explicit_confirmation": True}
        _operate(client, url, "unsaved-w2", "transition")
        assert call(client, "GET", url, 200).json()["saved"] is False
    database, = root.rglob("career.sqlite")
    # Only the unsaved link in this generated negative fixture; the signed source isn't edited.
    with closing(sqlite3.connect(database)) as store:
        assert store.execute("UPDATE l5_drafts SET link=?", ("0" * 64,)).rowcount == 1
        store.commit()
    from tests.support.gen2_http import call as direct_call
    from tests.support.gen2_http import serve

    with serve_managed(root) as (client, origin, _):
        display = call(client, "GET", url, 409).json()
        assert display == {"detail": "Working Draft recovery requires review before writing"}
        requests, checkpoints = [], []

        class InspectOnly(ManagedTour):
            def request(self, operation="", payload=None, *, snapshot=None):
                requests.append(operation)
                return super().request(operation, payload, snapshot=snapshot)

        tour = InspectOnly(origin, career["run_id"], career["branch_id"])
        outcome = run(tour, Policy(birth["saved_head_revision_id"], 3, 5, 231, True), checkpoint=checkpoints.append)
        assert outcome["reason"] == "http_rejected" and outcome["steps"] == []
        assert outcome["detail_code"] == "working_draft_recovery_requires_review"
        assert not checkpoints and requests == [""]
        try:
            verified_persisted_receipt(tour, receipts, 231)
        except Stop as stop:
            assert stop.reason == "http_rejected" and stop.details["detail_code"] == outcome["detail_code"]
        else:
            raise AssertionError("Rejected journal was accepted for persisted resume")
        assert requests == ["", ""]
        assert call(client, "POST", url + "/execute", 409, data=reviewed).json() == display
    # The internal adapter has a legacy direct path without Managed headers.
    # It must hit the same locked native write boundary.
    with serve(database, "--run", career["run_id"], "--branch", career["branch_id"]) as (origin, _):
        direct_path = url.replace("/admin/gen2/", "/admin/", 1)
        rejected = direct_call("POST", origin + direct_path + "/execute", 409, reviewed)
        assert "Working Draft recovery requires review before writing" in str(rejected)
    with closing(sqlite3.connect(database)) as store:
        assert store.execute("SELECT COUNT(*) FROM l5_revisions").fetchone() == (1,)
        assert store.execute("SELECT seq, link FROM l5_drafts").fetchall() == [(1, "0" * 64)]
