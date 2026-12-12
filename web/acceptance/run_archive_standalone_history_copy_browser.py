"""Ordinary shared-root and Viewer-Save copies in the existing Chromium gate."""

from __future__ import annotations

import hashlib
from time import monotonic
from types import SimpleNamespace

from playwright.sync_api import expect

from beta_engine.domain.run_branch_archive import Archive
from tests.api.test_player_generation_calendar_gate import _dump
from tests.api.test_run_archive_standalone_history_copy_api import _verify_history_copies
from tests.application.test_run_archive_metadata_copy_service import _full_export, _histories
from tests.support.run_archive_standalone_history_assertions import assert_standalone_history_copy_archive
from tests.support.run_archive_standalone_history_copy import HISTORY_ADAPTER
from web.acceptance.run_archive_copy_browser import _copy_preview
from web.acceptance.run_archive_restore_browser_standalone import (
    StandaloneRestoreCase, exercise_standalone_restore,
)
from web.acceptance.run_archive_standalone_copy_browser import _confirm_standalone


_STARTED_AT = monotonic()


def report_history_phase(phase):
    print(f"[standalone-history-v2 +{monotonic() - _STARTED_AT:.2f}s] {phase}", flush=True)


def write_history_archives(source, paths):
    for variant, history_raw in source["archives"].items():
        paths[variant].write_bytes(history_raw)


def _review_history(page, archive_file, source, context):
    page.get_by_role("combobox", name="Language / Jazyk").select_option("en")
    page.goto(context.web + "/admin/archive/import")
    page.get_by_label("Select an archive up to 128 MiB").set_input_files(str(archive_file))
    before = _dump(context.target)
    report_history_phase("ordinary same-Run preview: " + source.run.run_id)
    page.get_by_role("button", name="Validate archive and conflicts").click()
    expect(page.get_by_role(
        "region", name="Saved Branch comparison for the same Run",
    )).to_be_visible(timeout=20000)
    report_history_phase("ordinary preview complete; independent copy preview")
    reviewed = _copy_preview(page, page.get_by_role("button", name="Preview copy"), context.api)
    assert reviewed["copy_adapter"] == HISTORY_ADAPTER
    assert reviewed["candidate"]["branch_count"] == 3
    assert reviewed["candidate"]["revision_count"] == len(source.revisions) + 1
    assert reviewed["candidate"]["selected_branch_id"] != reviewed["candidate"]["viewer_branch_id"]
    assert reviewed["candidate"]["saved_head_revision_id"] != reviewed["candidate"]["boundary_revision_id"]
    expect(page.get_by_label("Copy name")).to_have_value(reviewed["target_display_name"])
    scope = page.locator('[data-copy-adapter="' + HISTORY_ADAPTER + '"]')
    expect(scope).to_contain_text("ordinary Branches sharing the empty initial Save")
    expect(scope).to_contain_text("later Viewer Saves")
    expect(scope).to_contain_text("Native forks and tournament history remain unsupported")
    expect(page.get_by_role("button", name="Import as copy", exact=True)).to_be_disabled()
    assert _dump(context.target) == before
    report_history_phase("copy preview complete: " + reviewed["candidate"]["run_id"])
    return reviewed


def _copy_history(page, archive_file, context):
    report_history_phase("reading source variant: " + archive_file.name)
    raw = archive_file.read_bytes()
    source = Archive(raw)
    reviewed = _review_history(page, archive_file, source, context)
    name = "standalone-history-" + reviewed["candidate"]["run_id"] + "-reviewed-en.png"
    page.screenshot(path=str(context.root / name), full_page=True)
    report_history_phase("explicit copy confirmation")
    receipt = _confirm_standalone(
        page, reviewed, context, "běžné větve sdílející prázdný počáteční Save",
    )
    report_history_phase("confirmation complete; export copied Run")
    server = SimpleNamespace(base_url=context.api)
    copied_raw = _full_export(server, receipt["run_id"], receipt["selected_branch_id"])
    copied = assert_standalone_history_copy_archive(raw, copied_raw, reviewed)
    assert copied.raw_digest == receipt["archive_digest"]
    assert receipt["saved_head_revision_id"] == copied.envelope.selected_head_revision_id
    assert archive_file.read_bytes() == raw
    report_history_phase("copied archive verified; reading all Branch histories")
    histories = _histories(server, copied)
    report_history_phase("copied Branch histories captured")
    return {
        "preview": reviewed, "receipt": receipt, "raw": copied_raw,
        "histories": histories,
    }


def _open_history_copies(page, copies, context):
    for evidence in copies.values():
        receipt = evidence["receipt"]
        page.goto(context.web + "/admin/runs/" + receipt["run_id"])
        expect(page.get_by_text(receipt["display_name"], exact=True).first).to_be_visible(timeout=20000)
        screenshot = "standalone-history-" + receipt["run_id"] + "-opened-after-restart-cs.png"
        page.screenshot(path=str(context.root / screenshot), full_page=True)


def exercise_standalone_history_copy(page, archive_files, replay, context):
    server = SimpleNamespace(base_url=context.api)
    original_source = Archive(archive_files["shared_viewer"].read_bytes())
    report_history_phase("capture original target Run before copies")
    original = _full_export(
        server, original_source.run.run_id, original_source.envelope.selected_branch_id,
    )
    copies = {}
    for variant, archive_file in archive_files.items():
        copies[variant] = _copy_history(page, archive_file, context)
        assert _full_export(
            server, original_source.run.run_id, original_source.envelope.selected_branch_id,
        ) == original
    report_history_phase("verify both warm histories, full exports and exact replay")
    _verify_history_copies(server, {"replay": replay}, copies)
    report_history_phase("warm verification complete; restart target process")
    context.restart()
    report_history_phase("target restarted; verify both cold histories, exports and replay")
    _verify_history_copies(server, {"replay": replay}, copies)
    report_history_phase("cold verification complete")
    assert _full_export(
        server, original_source.run.run_id, original_source.envelope.selected_branch_id,
    ) == original
    report_history_phase("open both copied Runs in Admin after restart")
    _open_history_copies(page, copies, context)
    report_history_phase("both copied Runs opened; all history copy checks passed")
    recovery = exercise_standalone_restore(
        page, StandaloneRestoreCase(
            archive_files["owned_viewer"], replay, copies["owned_viewer"]["raw"],
        ), context,
    )
    assert not (context.root / "source.sqlite").exists()
    return {
        "confirmed_standalone_history_restore": recovery,
        "copy_adapter": HISTORY_ADAPTER,
        "source_archive_sha256": {
            variant: hashlib.sha256(path.read_bytes()).hexdigest()
            for variant, path in archive_files.items()
        },
        "copied_run_ids": {variant: evidence["receipt"]["run_id"] for variant, evidence in copies.items()},
        "source_saved_counts": [3, 4],
        "copied_saved_counts": [4, 5],
        "ordinary_three_branch_shared_root_once": True,
        "owned_empty_viewer_save_and_shared_initial_viewer": True,
        "selected_sporting_head_separate_from_empty_viewer_boundary": True,
        "historical_metadata_summaries_and_audits_preserved": True,
        "source_current_history_preserved": True,
        "source_file_unchanged": True,
        "source_database_deleted": True,
        "copy_preview_target_read_only": True,
        "languages": ["en", "cs"],
        "explicit_confirmation": True,
        "stored_match_replay_without_rng_rerun": True,
        "cold_restart_and_both_admin_runs_open": True,
    }
