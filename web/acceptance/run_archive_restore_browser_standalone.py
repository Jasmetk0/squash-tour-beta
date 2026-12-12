"""Confirmed same-match Saved-history recovery in the existing Chromium gate.

The original authentic standalone result is unchanged. Reuse the already
created archive/copies; no new match is simulated for this recovery scenario.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path
from types import SimpleNamespace

from playwright.sync_api import expect

from beta_engine.domain.run_branch_archive import Archive
from tests.api.test_run_restore_preparation_api import _follow, _stage_viewer
from tests.support.run_archive_standalone_copy import assert_standalone_copy_replay
from tests.support.run_restore_replacement import bundle_bytes, run_rows
from tests.support.sqlite_safety_backup import get_json, read_physical_database
from web.acceptance.run_archive_restore_browser import (
    LABELS, _actual_post, _assert_replaced, _assert_returned, _language,
    _operation_url, _other_unchanged, _pins, _prepare_review, _retry_after_reload,
    _return_lost_reply, _return_review, _setup_metadata_state, _wire,
)

PROFILE = "standalone_same_match_existing_run_restore.v1"
RUNTIME_TABLES = (
    "initial_world_states", "player_lifecycle_week_states",
    "player_health_week_states", "player_sporting_week_states",
    "simulation_slots", "simulation_event_groups", "authoritative_simulation_commands",
)


@dataclass(frozen=True)
class StandaloneRestoreCase:
    archive_file: Path
    original_replay: dict
    other_archive: bytes


def _runtime_rows(snapshot, run_id):
    owned = run_rows(snapshot, run_id)
    result = {name: owned[name] for name in RUNTIME_TABLES}
    assert all(value["rows"] for value in result.values())
    return result


def _confirm_same_match(page, prepared, context):
    panel = _language(page, "cs")
    labels = LABELS["cs"]
    expect(panel.locator('[data-restore-profile="' + PROFILE + '"]')).to_contain_text(
        "téhož původního ručního standalone zápasu",
    )
    operator = "Archive same-match recovery browser"
    reason = "Obnovit starší Saved historii se stejným původním zápasem"
    panel.get_by_label(labels["operator"], exact=True).fill(operator)
    panel.get_by_label(labels["reason"], exact=True).fill(reason)
    consent = panel.get_by_role("checkbox", name=labels["consent"], exact=True)
    expect(consent).not_to_be_checked()
    button = panel.get_by_role("button", name=labels["confirm"], exact=True)
    expect(button).to_be_disabled()
    consent.check()
    url = _operation_url(context, prepared, "confirm")
    with _actual_post(page, lambda value: value == url) as replies:
        button.click()
        expect(panel).to_have_attribute("data-restore-state", "restored", timeout=120000)
    wire = _wire(replies[0], 201)
    result = wire["result"]
    fields = {
        **_pins(prepared),
        "reviewed_at": prepared["preview"]["reviewed_at"],
        "command_id": result["command_id"],
        "explicit_confirmation": True,
        "operator_label": operator,
        "audit_reason": reason,
    }
    assert json.loads(replies[0]["request"]) == fields
    assert result["mode"] == "replace_existing_run"
    assert result["status"] == "restored"
    assert result["review"]["profile"] == PROFILE
    assert result["after_fingerprint"] == prepared["preview"]["candidate_fingerprint"]
    page.screenshot(path=str(context.root / "standalone-restored-cs.png"), full_page=True)
    return result


def _stage_other_change(server, other):
    selected_branch_id = other.envelope.selected_branch_id
    current_viewer_id = other.run.viewer_branch_id
    assert selected_branch_id != current_viewer_id
    # The sporting Branch owns a match Saved with Viewer A. Its copied Run
    # currently selects empty Branch C, so changing A\'s Draft to C is real.
    path = _stage_viewer(
        server, other.run.run_id, selected_branch_id, current_viewer_id,
    )
    assert get_json(server, path)["status"] == "dirty"


def _replay_with_empty_viewer(server, archive, replay):
    run = get_json(server, f"/run-containers/{archive.run.run_id}")
    assert run["viewer_branch_id"] == archive.run.viewer_branch_id
    assert run["viewer_branch_id"] != archive.envelope.selected_branch_id
    # The explicit sporting Branch still exposes its original result and stored
    # rally events while the Run selects a different, empty-content Viewer.
    assert_standalone_copy_replay(
        server, archive, replay, branch_id=archive.envelope.selected_branch_id,
    )


def exercise_standalone_restore(page, case, context):
    raw = case.archive_file.read_bytes()
    incoming = Archive(raw)
    other = Archive(case.other_archive)
    server = SimpleNamespace(base_url=context.api)
    print("[Same-match restore browser] Capture newer genuine Save, dirty Draft and backup", flush=True)
    original_state = _setup_metadata_state(server, incoming, other.run.run_id)
    original_state["physical"] = read_physical_database(context.target)
    runtime = _runtime_rows(original_state["physical"], incoming.run.run_id)
    prepared, bundle = _prepare_review(page, case.archive_file, incoming, context)
    assert prepared["preview"]["profile"] == PROFILE
    expect(page.locator('[data-restore-profile="' + PROFILE + '"]')).to_contain_text(
        "same original manual standalone match",
    )
    frozen_bundle = bundle_bytes(bundle)
    _follow(server, other.run.run_id, True)
    before_replace = read_physical_database(context.target)

    print("[Same-match restore browser] Confirm older history; retain exact sporting rows", flush=True)
    replacement = _confirm_same_match(page, prepared, context)
    after_replace = read_physical_database(context.target)
    _other_unchanged(before_replace, after_replace, other.run.run_id)
    assert _runtime_rows(after_replace, incoming.run.run_id) == runtime
    context.restart()
    page.reload()
    panel = _language(page, "cs")
    expect(panel).to_have_attribute("data-restore-state", "restored", timeout=20000)
    expect(panel.locator('[data-restore-profile="' + PROFILE + '"]')).to_be_visible()
    _assert_replaced(server, incoming, original_state)
    _replay_with_empty_viewer(server, incoming, case.original_replay)

    print("[Same-match restore browser] Preview selective return after another Run changes", flush=True)
    _stage_other_change(server, other)
    _return_review(page, prepared, replacement, context)
    before_return = read_physical_database(context.target)
    print("[Same-match restore browser] Lose real return response, restart and retry exact command", flush=True)
    first_return = _return_lost_reply(page, prepared, replacement, context)
    returned = _retry_after_reload(page, prepared, first_return, context)
    assert returned["review"]["profile"] == PROFILE
    _assert_returned(page, server, original_state, context)
    after_return = read_physical_database(context.target)
    _other_unchanged(before_return, after_return, other.run.run_id)
    assert _runtime_rows(after_return, incoming.run.run_id) == runtime
    _replay_with_empty_viewer(server, original_state["original"], case.original_replay)
    assert case.archive_file.read_bytes() == raw
    assert bundle_bytes(bundle) == frozen_bundle
    print("[Same-match restore browser] Original result, replay, dirty Draft and other Run verified", flush=True)
    return {
        "profile": PROFILE,
        "operation_id": prepared["operation_id"],
        "replacement_command_id": replacement["command_id"],
        "return_command_id": returned["command_id"],
        "source_archive_sha256": hashlib.sha256(raw).hexdigest(),
        "run_id": incoming.run.run_id,
        "other_run_id": other.run.run_id,
        "source_saved_count": len(incoming.revisions),
        "original_target_saved_count": len(original_state["original"].revisions),
        "languages": ["en", "cs"],
        "original_match_and_seven_runtime_tables_unchanged": True,
        "cold_stored_replay_with_empty_viewer_after_replace_and_return": True,
        "return_lost_real_201_reload_restart_exact_retry": True,
        "original_dirty_draft_and_preferences_returned": True,
        "other_run_later_preferences_and_dirty_draft_preserved": True,
        "source_archive_and_preparation_unchanged": True,
    }
