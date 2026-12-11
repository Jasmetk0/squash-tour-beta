"""Real Chromium phase for one saved manually supplied standalone match."""

from __future__ import annotations

import hashlib
import json
from types import SimpleNamespace

from playwright.sync_api import expect

from beta_engine.domain.run_branch_archive import Archive
from tests.api.test_player_generation_calendar_gate import _dump
from tests.application.test_run_archive_metadata_copy_service import _full_export, _histories
from tests.support.run_archive_standalone_copy import (
    STANDALONE_ADAPTER, assert_standalone_copy_archive, assert_standalone_copy_replay,
)
from web.acceptance.run_archive_copy_browser import _copy_preview


def _review_standalone(page, archive_file, context):
    page.get_by_role("combobox", name="Language / Jazyk").select_option("en")
    page.goto(context.web + "/admin/archive/import")
    page.get_by_label("Select an archive up to 128 MiB").set_input_files(str(archive_file))
    before = _dump(context.target)
    page.get_by_role("button", name="Validate archive and conflicts").click()
    expect(page.get_by_role(
        "region", name="Saved Branch comparison for the same Run",
    )).to_be_visible(timeout=20000)
    reviewed = _copy_preview(page, page.get_by_role("button", name="Preview copy"), context.api)
    assert reviewed["copy_adapter"] == STANDALONE_ADAPTER
    assert reviewed["candidate"]["branch_count"] == 1
    assert reviewed["candidate"]["revision_count"] == 3
    assert reviewed["can_copy"] is True
    expect(page.get_by_label("Copy name")).to_have_value(reviewed["target_display_name"])
    scope = page.locator('[data-copy-adapter="' + STANDALONE_ADAPTER + '"]')
    expect(scope).to_contain_text("One saved standalone match between two manual players")
    expect(scope).to_contain_text("one unforked Branch")
    expect(scope).to_contain_text("original engine input, result and replay logs")
    expect(page.get_by_role("button", name="Import as copy", exact=True)).to_be_disabled()
    assert _dump(context.target) == before
    page.screenshot(path=str(context.root / "standalone-copy-reviewed-en.png"), full_page=True)
    return reviewed


def _confirm_standalone(page, reviewed, context, scope_description="v jedné nerozvětvené větvi"):
    page.get_by_role("combobox", name="Language / Jazyk").select_option("cs")
    scope = page.locator('[data-copy-adapter="' + reviewed["copy_adapter"] + '"]')
    expect(scope).to_contain_text("Jeden uložený samostatný zápas dvou ručně zadaných hráčů")
    expect(scope).to_contain_text(scope_description)
    page.get_by_label("Jméno operátora kopie").fill("Standalone copy browser")
    page.get_by_label("Důvod vytvoření kopie").fill("Přenesení jednoho uloženého ručního zápasu")
    button = page.get_by_role("button", name="Importovat jako kopii", exact=True)
    expect(button).to_be_disabled()
    page.get_by_role("checkbox", name="Potvrzuji vytvoření tohoto Runu jako samostatné kopie.").check()
    matches = lambda url: url.startswith(context.api + "/admin/run-archives/import/copy/confirm?")
    observed = []

    def forward_actual_reply(route):
        if route.request.method != "POST":
            route.fallback()
            return
        response = route.fetch(max_redirects=0, timeout=120000)
        observed.append((response.status, response.body()))
        route.fulfill(response=response)

    page.route(matches, forward_actual_reply)
    try:
        with page.expect_response(
            lambda response: response.request.method == "POST" and matches(response.url),
            timeout=120000,
        ) as pending:
            button.click()
        assert len(observed) == 1, observed
        status, body = observed[0]
        assert pending.value.status == status == 201, body[:2000]
        receipt = json.loads(body)
        expect(page.get_by_role("link", name="Otevřít kopii Runu")).to_have_attribute(
            "href", "/admin/runs/" + reviewed["candidate"]["run_id"],
        )
        screenshot = "standalone-copy-confirmed-cs.png"
        if reviewed["copy_adapter"] != STANDALONE_ADAPTER:
            screenshot = "standalone-history-" + receipt["run_id"] + "-confirmed-cs.png"
        page.screenshot(path=str(context.root / screenshot), full_page=True)
        return receipt
    finally:
        page.unroute(matches, forward_actual_reply)


def _verify_standalone_restart(page, state, receipt, context):
    raw, original, original_replay = state
    source = Archive(raw)
    server = SimpleNamespace(base_url=context.api)
    copied_raw = _full_export(server, receipt["run_id"], receipt["selected_branch_id"])
    copied = assert_standalone_copy_archive(raw, copied_raw)
    assert copied.raw_digest == receipt["archive_digest"]
    histories = _histories(server, copied)
    assert_standalone_copy_replay(server, copied, original_replay)
    assert _full_export(server, source.run.run_id, source.envelope.selected_branch_id) == original
    context.restart()
    assert _histories(server, copied) == histories
    assert _full_export(server, receipt["run_id"], receipt["selected_branch_id"]) == copied_raw
    assert_standalone_copy_replay(server, copied, original_replay)
    assert _full_export(server, source.run.run_id, source.envelope.selected_branch_id) == original
    page.goto(context.web + "/admin/runs/" + receipt["run_id"])
    expect(page.get_by_text(receipt["display_name"], exact=True).first).to_be_visible(timeout=20000)
    page.screenshot(path=str(context.root / "standalone-copy-opened-after-restart-cs.png"), full_page=True)


def exercise_standalone_copy(page, archive_file, original_replay, context):
    raw = archive_file.read_bytes()
    source = Archive(raw)
    server = SimpleNamespace(base_url=context.api)
    original = _full_export(server, source.run.run_id, source.envelope.selected_branch_id)
    # The target already has the source Run plus later branch/Viewer changes.
    # This file deliberately predates those changes and still owns the copy.
    assert original != raw
    reviewed = _review_standalone(page, archive_file, context)
    receipt = _confirm_standalone(page, reviewed, context)
    _verify_standalone_restart(page, (raw, original, original_replay), receipt, context)
    assert archive_file.read_bytes() == raw
    assert not (context.root / "source.sqlite").exists()
    return {
        "copy_adapter": STANDALONE_ADAPTER,
        "source_archive_sha256": hashlib.sha256(raw).hexdigest(),
        "source_run_id": source.run.run_id,
        "copied_run_id": receipt["run_id"],
        "one_unforked_branch_two_manual_players_one_saved_match": True,
        "initial_match_and_copy_boundary_three_revisions": True,
        "inner_engine_input_result_effects_and_replay_logs_preserved": True,
        "new_owner_and_rebuilt_outer_fingerprints": True,
        "source_current_history_preserved": True,
        "source_file_unchanged": True,
        "source_database_deleted": True,
        "copy_preview_target_read_only": True,
        "languages": ["en", "cs"],
        "explicit_confirmation": True,
        "replay_without_rng_rerun": True,
        "cold_restart_and_admin_open": True,
    }
