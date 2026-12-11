"""Metadata archive-copy phase of the existing real Chromium acceptance."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from pathlib import Path
from types import SimpleNamespace
from typing import Callable
from urllib.parse import parse_qs, urlsplit

from playwright.sync_api import expect

from beta_engine.domain.run_branch_archive import Archive
from tests.api.test_full_run_archive_api import create_branch, full_preview
from tests.api.test_player_generation_calendar_gate import _dump
from tests.api.test_run_branch_archive_api import confirm, upload_preview
from tests.api.test_saved_revision_history_api import _request
from tests.application.test_run_archive_copy_planning_service import _save_viewer
from tests.application.test_run_archive_metadata_copy_service import _full_export, _histories


@dataclass(frozen=True)
class CopyBrowserContext:
    api: str
    web: str
    root: Path
    target: Path
    restart: Callable[[], None]


def create_copy_source(server, path):
    status, run = _request(
        "POST", server.base_url + "/run-containers",
        {"display_name": "Browser independent copy source"},
    )
    assert status == 201, run
    run_id, initial = run["run_id"], run["viewer_branch_id"]
    preview, _ = full_preview(server, run_id, initial)
    root = preview["selected_head_revision_id"]
    branch = create_branch(server, run_id, initial, root)
    shared = create_branch(server, run_id, initial, root)
    _save_viewer(server, run_id, branch, branch)
    _save_viewer(server, run_id, initial, shared)
    raw = _full_export(server, run_id, initial)
    archive = Archive(raw)
    assert len(archive.branches) == 3
    assert len(archive.revisions) == 3
    path.write_bytes(raw)


def _prepare_target(server, raw):
    source = Archive(raw)
    review = upload_preview(server, raw)
    status, receipt = confirm(server, raw, review, command_id="browser-copy-original")
    assert status == 201, receipt
    # Deliberately keep a newer local history; the copy must still use the file.
    _save_viewer(
        server, source.run.run_id, source.envelope.selected_branch_id,
        source.envelope.selected_branch_id,
    )
    original = _full_export(
        server, source.run.run_id, source.envelope.selected_branch_id,
    )
    assert original != raw
    status, reserved = _request(
        "POST", server.base_url + "/run-containers",
        {"display_name": source.run.display_name + " (copy)"},
    )
    assert status == 201, reserved
    return source, original


def _copy_preview(page, button):
    with page.expect_response(
        lambda response: response.request.method == "POST"
        and "/admin/run-archives/import/copy/preview?" in response.url,
        timeout=120000,
    ) as pending:
        button.click()
    response = pending.value
    assert response.status == 200, response.text()[:2000]
    return response.json()


def _review_copy(page, archive_file, source, context):
    page.goto(context.web + "/admin/archive/import")
    page.get_by_label("Select an archive up to 128 MiB").set_input_files(str(archive_file))
    page.get_by_role("button", name="Validate archive and conflicts").click()
    comparison = page.get_by_role("region", name="Saved Branch comparison for the same Run")
    expect(comparison).to_be_visible(timeout=20000)
    expect(comparison.locator('[data-comparison-status="different"]').first).to_be_visible()
    before = _dump(context.target)
    first = _copy_preview(page, page.get_by_role("button", name="Preview copy"))
    assert first["target_display_name"] == source.run.display_name + " (copy 2)"
    assert _dump(context.target) == before
    name = page.get_by_label("Copy name")
    expect(name).to_have_value(first["target_display_name"])
    name.fill("Browser reviewed copy")
    expect(page.get_by_role("button", name="Import as copy", exact=True)).to_have_count(0)
    reviewed = _copy_preview(page, page.get_by_role("button", name="Preview copy"))
    assert reviewed["target_display_name"] == "Browser reviewed copy"
    assert reviewed["command_id"] == first["command_id"]
    assert reviewed["created_at"] == first["created_at"]
    assert reviewed["preview_fingerprint"] != first["preview_fingerprint"]
    assert reviewed["candidate"]["run_id"] == first["candidate"]["run_id"]
    assert _dump(context.target) == before
    page.screenshot(path=str(context.root / "copy-reviewed-en.png"), full_page=True)
    return reviewed


def _confirm_copy_with_lost_reply(page, reviewed, context):
    confirm_url = context.api + "/admin/run-archives/import/copy/confirm?"
    committed = []
    sent = []

    def lose_first_reply(route):
        if route.request.method != "POST" or committed:
            route.continue_()
            return
        response = route.fetch(max_redirects=0, timeout=120000)
        committed.append(response.status)
        route.abort()

    def capture(request):
        if request.method == "POST" and request.url.startswith(confirm_url):
            sent.append(request.url)

    page.on("request", capture)
    matches_confirm = lambda url: url.startswith(confirm_url)
    page.route(matches_confirm, lose_first_reply)
    page.get_by_role("combobox", name="Language / Jazyk").select_option("cs")
    page.get_by_label("Jméno operátora kopie").fill("Archive copy browser")
    page.get_by_label("Důvod vytvoření kopie").fill("Ověřená nezávislá kopie")
    button = page.get_by_role("button", name="Importovat jako kopii", exact=True)
    expect(button).to_be_disabled()
    baseline = _dump(context.target)
    page.get_by_role("checkbox", name="Potvrzuji vytvoření tohoto Runu jako samostatné kopie.").check()
    button.click()
    retry = page.get_by_role("button", name="Ověřit výsledek opakováním kopie")
    expect(retry).to_be_enabled(timeout=120000)
    assert committed == [201], committed
    after_first = _dump(context.target)
    assert after_first != baseline
    expect(page.get_by_label("Vybrat archiv do 128 MiB")).to_be_disabled()
    expect(page.get_by_label("Název kopie")).to_be_disabled()
    with page.expect_response(
        lambda response: response.request.method == "POST"
        and response.url.startswith(confirm_url),
        timeout=120000,
    ) as replay:
        retry.click()
    assert replay.value.status == 201, replay.value.text()[:2000]
    receipt = replay.value.json()
    link = page.get_by_role("link", name="Otevřít kopii Runu")
    expect(link).to_have_attribute("href", "/admin/runs/" + reviewed["candidate"]["run_id"])
    assert len(sent) == 2, sent
    assert parse_qs(urlsplit(sent[0]).query) == parse_qs(urlsplit(sent[1]).query)
    assert _dump(context.target) == after_first
    page.screenshot(path=str(context.root / "copy-confirmed-cs.png"), full_page=True)
    page.unroute(matches_confirm, lose_first_reply)
    page.remove_listener("request", capture)
    return receipt


def _verify_reopened_copy(page, receipt, source_state, context):
    raw, original = source_state
    source = Archive(raw)
    server = SimpleNamespace(base_url=context.api)
    copied_raw = _full_export(server, receipt["run_id"], receipt["selected_branch_id"])
    copied = Archive(copied_raw)
    assert copied.raw_digest == receipt["archive_digest"]
    assert len(copied.revisions) == len(source.revisions) + 1
    assert len(copied.branches) == len(source.branches)
    assert len(copied.audits) == len(source.audits) + 1
    histories = _histories(server, copied)
    assert _full_export(
        server, source.run.run_id, source.envelope.selected_branch_id,
    ) == original
    context.restart()
    assert _histories(server, copied) == histories
    assert _full_export(server, receipt["run_id"], receipt["selected_branch_id"]) == copied_raw
    assert _full_export(
        server, source.run.run_id, source.envelope.selected_branch_id,
    ) == original
    page.goto(context.web + "/admin/runs/" + receipt["run_id"])
    expect(page.get_by_text("Browser reviewed copy", exact=True).first).to_be_visible(timeout=20000)
    page.screenshot(path=str(context.root / "copy-opened-after-restart-cs.png"), full_page=True)


def exercise_copy(page, archive_file, context):
    raw = archive_file.read_bytes()
    server = SimpleNamespace(base_url=context.api)
    source, original = _prepare_target(server, raw)
    reviewed = _review_copy(page, archive_file, source, context)
    receipt = _confirm_copy_with_lost_reply(page, reviewed, context)
    _verify_reopened_copy(page, receipt, (raw, original), context)
    assert archive_file.read_bytes() == raw
    return {
        "source_archive_sha256": hashlib.sha256(raw).hexdigest(),
        "source_run_id": source.run.run_id,
        "copied_run_id": receipt["run_id"],
        "source_current_history_preserved": True,
        "source_file_unchanged": True,
        "source_database_deleted": True,
        "saved_v2_logical_source": True,
        "three_branches_and_shared_ancestry": True,
        "unique_name_suggestion_and_edit": True,
        "copy_preview_target_read_only": True,
        "preview_http_post_count": 3,
        "copy_confirm_calls": 2,
        "languages": ["en", "cs"],
        "explicit_confirmation": True,
        "lost_response_exact_retry_without_writes": True,
        "cold_restart_and_admin_open": True,
    }
