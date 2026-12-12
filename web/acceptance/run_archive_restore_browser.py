"""Confirmed existing-Run recovery in real Chromium and cold SQLite processes.

Reuse the metadata archive and independent copy already exercised by the import
acceptance. Every server response is genuine; routing only loses/forwards it.
"""

from __future__ import annotations

import hashlib
import json
from contextlib import contextmanager
from types import SimpleNamespace
from urllib.parse import parse_qs, urlsplit

from playwright.sync_api import expect

from beta_engine.domain.run_branch_archive import Archive
from beta_engine.infrastructure.db.run_restore_reservations import TABLE as RESERVATIONS
from tests.api.test_run_restore_preparation_api import _follow, _stage_viewer
from tests.application.test_run_archive_metadata_copy_service import _full_export, _histories
from tests.support.run_restore_replacement import (
    assert_immutable_nodes_retained, bundle_bytes, fixture_allocator, run_rows,
)
from tests.support.sqlite_safety_backup import get_json, read_physical_database
from web.acceptance.run_archive_restore_browser_concurrency import queued_restore_confirmation

PREFIX = "/admin/run-archives/restore"
REGIONS = {"en": "Restore existing Run", "cs": "Obnova existujícího Runu"}
LABELS = {
    "en": {
        "prepare": "Prepare backup and restore review",
        "refresh": "Refresh restore review",
        "operator": "Restore operator name",
        "reason": "Restore reason",
        "consent": "I confirm replacing this Run from the reviewed archive.",
        "confirm": "Restore existing Run",
        "return_preview": "Preview return from backup",
        "return_consent": "I confirm returning this Run to its reviewed backup.",
        "return": "Return Run from backup",
        "retry": "Retry the original command",
        "picker": "Select an archive up to 128 MiB",
    },
    "cs": {
        "prepare": "Připravit zálohu a náhled obnovy",
        "refresh": "Znovu ověřit náhled obnovy",
        "operator": "Jméno operátora obnovy",
        "reason": "Důvod obnovy",
        "consent": "Potvrzuji nahrazení tohoto Runu z ověřeného archivu.",
        "confirm": "Obnovit existující Run",
        "return_preview": "Zkontrolovat návrat ze zálohy",
        "return_consent": "Potvrzuji návrat tohoto Runu do ověřené zálohy.",
        "return": "Vrátit Run ze zálohy",
        "retry": "Opakovat původní příkaz",
        "picker": "Vybrat archiv do 128 MiB",
    },
}


def _panel(page, language):
    return page.get_by_role("region", name=REGIONS[language], exact=True)


def _language(page, language):
    page.get_by_role("combobox", name="Language / Jazyk").select_option(language)
    panel = _panel(page, language)
    expect(panel).to_be_visible(timeout=20000)
    return panel


@contextmanager
def _actual_post(page, matches, *, lose=False):
    """Observe actual HTTP bytes before Chromium's response cache can evict them."""
    replies = []

    def forward(route):
        if route.request.method != "POST":
            route.fallback()
            return
        response = route.fetch(max_redirects=0, timeout=120000)
        replies.append({
            "url": route.request.url,
            "request": route.request.post_data,
            "status": response.status,
            "body": response.body(),
        })
        if lose:
            route.abort()
        else:
            route.fulfill(response=response)

    page.route(matches, forward)
    try:
        yield replies
    except Exception:
        for reply in replies:
            print(
                "[Run restore browser] Actual HTTP response: "
                + str(reply["status"]) + " "
                + reply["body"].decode("utf-8", errors="replace")[:6000],
                flush=True,
            )
        raise
    finally:
        page.unroute(matches, forward)
    assert len(replies) == 1, replies


def _wire(reply, status):
    assert reply["status"] == status, reply["body"][:2000]
    return json.loads(reply["body"])


def _pins(prepared):
    return {
        "preparation_fingerprint": prepared["preparation_fingerprint"],
        "expected_preview_fingerprint": prepared["preview"]["preview_fingerprint"],
    }


def _operation_url(context, prepared, action):
    return context.api + PREFIX + "/operations/" + prepared["operation_id"] + "/" + action


def _other_unchanged(before, after, run_id):
    assert run_rows(before, run_id, excluded=(RESERVATIONS,)) == run_rows(
        after, run_id, excluded=(RESERVATIONS,),
    )


def _setup_metadata_state(server, archive, other_run_id):
    run_id = archive.run.run_id
    selected = archive.envelope.selected_branch_id
    # Export requires clean Drafts; preserve the Saved witness before staging.
    original = Archive(_full_export(server, run_id, selected))
    assert len(original.revisions) > len(archive.revisions)
    draft_path = _stage_viewer(
        server, run_id, selected, archive.run.viewer_branch_id,
    )
    _follow(server, run_id, False)
    _follow(server, other_run_id, False)
    paths = [draft_path, f"/admin/runs/{run_id}/follows"]
    original_views = {path: get_json(server, path) for path in paths}
    assert original_views[draft_path]["status"] == "dirty"
    return {
        "original": original,
        "views": original_views,
        "histories": _histories(server, original),
        "draft_path": draft_path,
    }


def _prepare_review(page, archive_file, archive, context):
    page.goto(context.web + "/admin/archive/import")
    page.get_by_role("combobox", name="Language / Jazyk").select_option("en")
    page.get_by_label(LABELS["en"]["picker"]).set_input_files(str(archive_file))
    page.get_by_role("button", name="Validate archive and conflicts", exact=True).click()
    comparison = page.get_by_role("region", name="Saved Branch comparison for the same Run")
    expect(comparison).to_be_visible(timeout=20000)
    expect(comparison.locator('[data-comparison-status="different"]').first).to_be_visible()
    panel = _panel(page, "en")
    before = read_physical_database(context.target)
    prepare_url = context.api + PREFIX + "/prepare?"
    with _actual_post(page, lambda url: url.startswith(prepare_url)) as replies:
        panel.get_by_role("button", name=LABELS["en"]["prepare"], exact=True).click()
        expect(panel.get_by_role("checkbox", name=LABELS["en"]["consent"], exact=True)).to_be_enabled(
            timeout=120000,
        )
    prepared = _wire(replies[0], 201)
    assert prepared["schema_version"] == "admin_run_restore_preparation.v1"
    assert prepared["preview"]["can_replace"] is True
    assert prepared["preview"]["blockers"] == []
    assert prepared["preview"]["run_id"] == archive.run.run_id
    assert prepared["preview"]["same_run_comparison"]["status"] == "different"
    assert replies[0]["request"].encode("utf-8") == archive_file.read_bytes()
    query = parse_qs(urlsplit(replies[0]["url"]).query)
    assert query == {
        "target_run_id": [archive.run.run_id],
        "prepare_request_id": [prepared["prepare_request_id"]],
    }
    assert read_physical_database(context.target) == before
    operation = context.target.with_name(
        context.target.name + ".run-restore-operations"
    ) / prepared["operation_id"]
    assert (operation / "operation.json").is_file()
    bundle = operation / "preparation"
    assert (bundle / "source.sqbranch").read_bytes() == archive_file.read_bytes()
    assert read_physical_database(bundle / "backup" / "engine.db") == before
    page.screenshot(path=str(context.root / "restore-prepared-en.png"), full_page=True)
    return prepared, bundle


def _reopen_unconfirmed_review(page, prepared, context):
    panel = _panel(page, "en")
    panel.get_by_label(LABELS["en"]["operator"], exact=True).fill("Archive recovery browser")
    panel.get_by_label(LABELS["en"]["reason"], exact=True).fill("Review before page reload")
    panel.get_by_role("checkbox", name=LABELS["en"]["consent"], exact=True).check()
    expect(panel.get_by_role("button", name=LABELS["en"]["confirm"], exact=True)).to_be_enabled()
    before = read_physical_database(context.target)
    page.reload()
    panel = _panel(page, "en")
    refresh = panel.get_by_role("button", name=LABELS["en"]["refresh"], exact=True)
    expect(refresh).to_be_enabled(timeout=20000)
    url = _operation_url(context, prepared, "review")
    with _actual_post(page, lambda value: value == url) as replies:
        refresh.click()
        expect(panel.get_by_role("checkbox", name=LABELS["en"]["consent"], exact=True)).to_be_enabled(
            timeout=120000,
        )
    assert _wire(replies[0], 200) == prepared
    assert json.loads(replies[0]["request"]) == _pins(prepared)
    consent = panel.get_by_role("checkbox", name=LABELS["en"]["consent"], exact=True)
    expect(consent).not_to_be_checked()
    expect(panel.get_by_role("button", name=LABELS["en"]["confirm"], exact=True)).to_be_disabled()
    assert read_physical_database(context.target) == before
    return _language(page, "cs")


def _confirm_lost_reply(page, prepared, context):
    panel = _panel(page, "cs")
    labels = LABELS["cs"]
    panel.get_by_label(labels["operator"], exact=True).fill("Archive recovery browser")
    panel.get_by_label(labels["reason"], exact=True).fill("Obnovit přesně ověřenou starší historii")
    button = panel.get_by_role("button", name=labels["confirm"], exact=True)
    expect(button).to_be_disabled()
    panel.get_by_role("checkbox", name=labels["consent"], exact=True).check()
    url = _operation_url(context, prepared, "confirm")
    with queued_restore_confirmation(page, context, labels, prepared["operation_id"]) as competition:
        with _actual_post(page, lambda value: value == url, lose=True) as replies:
            competition.confirm_pair(button)
            expect(panel.get_by_role("button", name=labels["retry"], exact=True)).to_be_enabled(
                timeout=120000,
            )
            competition.assert_loser_rejected(context.root)
    wire = _wire(replies[0], 201)
    result = wire["result"]
    fields = json.loads(replies[0]["request"])
    assert result["mode"] == "replace_existing_run"
    assert result["status"] == "restored"
    assert result["command_id"] == fields["command_id"]
    assert fields == {
        **_pins(prepared),
        "reviewed_at": prepared["preview"]["reviewed_at"],
        "command_id": result["command_id"],
        "operator_label": "Archive recovery browser",
        "audit_reason": "Obnovit přesně ověřenou starší historii",
        "explicit_confirmation": True,
    }
    expect(page.get_by_label(labels["picker"])).to_be_disabled()
    page.screenshot(path=str(context.root / "restore-uncertain-cs.png"), full_page=True)
    return replies[0]


def _retry_after_reload(page, prepared, first, context):
    before = read_physical_database(context.target)
    context.restart()
    page.reload()
    panel = _panel(page, "cs")
    retry = panel.get_by_role("button", name=LABELS["cs"]["retry"], exact=True)
    expect(retry).to_be_enabled(timeout=20000)
    expect(page.get_by_label(LABELS["cs"]["picker"])).to_be_disabled()
    url = first["url"]
    assert url in {
        _operation_url(context, prepared, "confirm"),
        _operation_url(context, prepared, "return"),
    }
    with _actual_post(page, lambda value: value == url) as replies:
        with page.expect_response(
            lambda response: response.request.method == "POST" and response.url == url,
            timeout=120000,
        ):
            retry.click()
        expect(retry).to_have_count(0, timeout=20000)
    wire = _wire(replies[0], 201)
    assert wire == _wire(first, 201)
    assert replies[0]["request"] == first["request"]
    assert read_physical_database(context.target) == before
    return wire["result"]


def _assert_replaced(server, archive, original_state):
    installed = Archive(_full_export(
        server, archive.run.run_id, archive.envelope.selected_branch_id,
    ))
    assert installed.run == archive.run
    assert installed.branches == archive.branches
    assert installed.revisions == archive.revisions
    assert installed.audits == archive.audits
    assert installed.allocator >= archive.allocator
    draft = get_json(server, original_state["draft_path"])
    assert draft["status"] == "clean"
    assert draft["base_saved_revision_id"] == archive.envelope.selected_head_revision_id
    follows = f"/admin/runs/{archive.run.run_id}/follows"
    assert get_json(server, follows) == original_state["views"][follows]


def _advance_other_run(server, other_run_id):
    run = get_json(server, f"/run-containers/{other_run_id}")
    other = Archive(_full_export(server, other_run_id, run["viewer_branch_id"]))
    alternative = next(
        branch.branch_id for branch in other.branches
        if branch.branch_id != other.run.viewer_branch_id
    )
    _stage_viewer(
        server, other_run_id, other.envelope.selected_branch_id, alternative,
    )


def _return_review(page, prepared, replacement, context):
    panel = _language(page, "en")
    button = panel.get_by_role("button", name=LABELS["en"]["return_preview"], exact=True)
    expect(button).to_be_enabled()
    before = read_physical_database(context.target)
    url = _operation_url(context, prepared, "return-preview")
    with _actual_post(page, lambda value: value == url) as replies:
        button.click()
        expect(panel.get_by_role(
            "checkbox", name=LABELS["en"]["return_consent"], exact=True,
        )).to_be_enabled(timeout=120000)
    wire = _wire(replies[0], 200)
    assert wire["schema_version"] == "admin_run_restore_return_preview.v1"
    preview = wire["preview"]
    assert preview["can_return"] is True
    assert preview["blockers"] == []
    assert preview["current_target_fingerprint"] == replacement["after_fingerprint"]
    assert json.loads(replies[0]["request"]) == {
        **_pins(prepared),
        "replacement_command_id": replacement["command_id"],
        "expected_current_fingerprint": replacement["after_fingerprint"],
    }
    expect(panel.get_by_role(
        "checkbox", name=LABELS["en"]["return_consent"], exact=True,
    )).not_to_be_checked()
    assert read_physical_database(context.target) == before
    page.screenshot(path=str(context.root / "return-reviewed-en.png"), full_page=True)


def _return_lost_reply(page, prepared, replacement, context):
    panel = _language(page, "cs")
    labels = LABELS["cs"]
    panel.get_by_label(labels["operator"], exact=True).fill("Archive recovery browser")
    panel.get_by_label(labels["reason"], exact=True).fill("Vrátit původní historii a rozpracovaný Draft")
    button = panel.get_by_role("button", name=labels["return"], exact=True)
    expect(button).to_be_disabled()
    panel.get_by_role("checkbox", name=labels["return_consent"], exact=True).check()
    url = _operation_url(context, prepared, "return")
    with _actual_post(page, lambda value: value == url, lose=True) as replies:
        button.click()
        expect(panel.get_by_role("button", name=labels["retry"], exact=True)).to_be_enabled(
            timeout=120000,
        )
    result = _wire(replies[0], 201)["result"]
    fields = json.loads(replies[0]["request"])
    assert result["mode"] == "return_run_backup"
    assert result["status"] == "returned"
    assert result["after_fingerprint"] == prepared["preview"]["return_fingerprint"]
    assert fields == {
        **_pins(prepared),
        "replacement_command_id": replacement["command_id"],
        "expected_current_fingerprint": replacement["after_fingerprint"],
        "command_id": result["command_id"],
        "operator_label": "Archive recovery browser",
        "audit_reason": "Vrátit původní historii a rozpracovaný Draft",
        "explicit_confirmation": True,
    }
    return replies[0]


def _assert_returned(page, server, original_state, context):
    original = original_state["original"]
    run_id = original.run.run_id
    # A returned dirty Draft must stay dirty. Full export correctly refuses it.
    # Check the raw Run-owned state and production history readers instead.
    before = original_state["physical"]
    after = read_physical_database(context.target)
    retained = (RESERVATIONS, "saved_revision_nodes", "run_package_identity_allocators")
    assert run_rows(before, run_id, excluded=retained) == run_rows(
        after, run_id, excluded=retained,
    )
    assert_immutable_nodes_retained(before, after, run_id)
    assert fixture_allocator(context.target, run_id) >= original.allocator
    assert _histories(server, original) == original_state["histories"]
    for path, expected in original_state["views"].items():
        assert get_json(server, path) == expected
    page.goto(context.web + "/admin/runs/" + run_id)
    expect(page.get_by_text(original.run.display_name, exact=True).first).to_be_visible(timeout=20000)
    page.screenshot(path=str(context.root / "returned-run-opened-cs.png"), full_page=True)


def exercise_metadata_restore(page, archive_file, other_run_id, context):
    raw = archive_file.read_bytes()
    archive = Archive(raw)
    server = SimpleNamespace(base_url=context.api)
    print("[Run restore browser] Prepare actual dirty metadata target and complete backup", flush=True)
    original_state = _setup_metadata_state(server, archive, other_run_id)
    original_state["physical"] = read_physical_database(context.target)
    prepared, bundle = _prepare_review(page, archive_file, archive, context)
    frozen_bundle = bundle_bytes(bundle)
    print("[Run restore browser] Reload unconfirmed review; fresh explicit consent required", flush=True)
    _reopen_unconfirmed_review(page, prepared, context)
    # This change occurs after the backup and must survive both writes to A.
    _follow(server, other_run_id, True)
    before_replace = read_physical_database(context.target)
    print("[Run restore browser] Replace, lose actual 201, reload, restart and retry", flush=True)
    first = _confirm_lost_reply(page, prepared, context)
    _assert_replaced(server, archive, original_state)
    _other_unchanged(before_replace, read_physical_database(context.target), other_run_id)
    replacement = _retry_after_reload(page, prepared, first, context)
    _assert_replaced(server, archive, original_state)
    _advance_other_run(server, other_run_id)
    print("[Run restore browser] Read-only return preview preserves later other-Run edits", flush=True)
    _return_review(page, prepared, replacement, context)
    before_return = read_physical_database(context.target)
    print("[Run restore browser] Return, lose actual 201, reload, restart and retry", flush=True)
    first_return = _return_lost_reply(page, prepared, replacement, context)
    _other_unchanged(before_return, read_physical_database(context.target), other_run_id)
    returned = _retry_after_reload(page, prepared, first_return, context)
    _assert_returned(page, server, original_state, context)
    _other_unchanged(before_return, read_physical_database(context.target), other_run_id)
    assert archive_file.read_bytes() == raw
    assert bundle_bytes(bundle) == frozen_bundle
    print("[Run restore browser] Original history, dirty Draft and preferences verified after restart", flush=True)
    return {
        "source_archive_sha256": hashlib.sha256(raw).hexdigest(),
        "run_id": archive.run.run_id,
        "other_run_id": other_run_id,
        "operation_id": prepared["operation_id"],
        "replacement_command_id": replacement["command_id"],
        "return_command_id": returned["command_id"],
        "metadata_profile_only": True,
        "languages": ["en", "cs"],
        "prepared_backup_matches_complete_target": True,
        "review_and_return_preview_target_read_only": True,
        "unconfirmed_reload_revokes_consent": True,
        "replacement_real_lost_201_reload_restart_exact_retry": True,
        "two_real_tabs_native_lock_keeps_winner_and_rejects_stale_command": True,
        "return_real_lost_201_reload_restart_exact_retry": True,
        "no_file_needed_for_pending_command_retry": True,
        "other_run_later_preferences_and_dirty_draft_preserved": True,
        "original_saved_history_dirty_draft_and_preferences_returned": True,
        "source_archive_and_preparation_unchanged": True,
        "returned_run_opened_after_cold_restart": True,
    }
