"""Transfer the pinned synthetic Run through real Managed Admin and SQLite."""

import os
import sqlite3
import subprocess
from contextlib import closing
from pathlib import Path

import pytest

from beta_engine.experiment_gen2 import managed_profiles, native_creation
from beta_engine.experiment_gen2.portable import standalone
from tests.api.test_gen2_edition_drafts import DRAFT
from tests.api.test_gen2_managed_campaign_browser import browser
from tests.api.test_gen2_managed_portable_9step_e2e_api import _advance_and_save_http
from tests.api.test_gen2_managed_w52 import DIGEST, KEY, _check_saved_viewer
from tests.support.gen2_http import run_cli, save_request
from tests.support.gen2_managed import call, create, route, serve_managed
from tests.support.gen2_portable_support import (
    download_url_http, make_managed_registry, managed_fork_http, upload_archive_http,
)
from tools.gen2_managed_auto_runner import command_for, position, select

ARCHIVES = "/admin/gen2/archives"
LEGACY_BASE = "a67574fa6f28b89820ff3126b68d9f07d05cae7f"
SNAPSHOT = "X-Gen2-Managed-Snapshot"
BINDING = {
    "schema_version": "managed_w52_binding.v1",
    "profile_id": KEY,
    "source_fingerprint": DIGEST,
    "status": "ready",
}


def _export(client, run, **options):
    spec = {"run_id": run["run_id"], "mode": "full_run", **options}
    preview = call(client, "POST", ARCHIVES + "/export/preview", 200, data=spec).json()
    payload = {
        **spec, "expected_branch_heads": preview["expected_branch_heads"],
        "expected_archive_digest": preview["archive_digest"],
    }
    return download_url_http(client, ARCHIVES + "/export", method="POST", payload=payload)


def _import(client, data, *, command_id="transfer-w52", **options):
    _, review = upload_archive_http(client, ARCHIVES + "/import/preview", data, 200, query=options)
    assert review["can_import"]
    _, receipt = upload_archive_http(client, ARCHIVES + "/import/confirm", data, 201, query={
        **options, "command_id": command_id, "expected_preview_fingerprint": review["preview_fingerprint"],
        "explicit_confirmation": "true",
    })
    assert receipt["revision_count"] == review["revision_count"]
    assert receipt["branch_id"] == review["primary_branch_id"]
    assert receipt["display_name"] == review["target_display_name"]
    runs = call(client, "GET", "/admin/gen2/runs", 200).json()["runs"]
    restored, = [r for r in runs if r["run_id"] == receipt["run_id"]]
    return restored


def _compact_rejected(client, run, branch):
    data = {"mode": "compact_snapshot", "run_id": run["run_id"], "branch_id": branch}
    response = call(client, "POST", ARCHIVES + "/export/preview", 409, data=data)
    assert response.json()["detail"]["code"] == "compact_snapshot_requires_saved_ancestry"


def _labelled_archive(tmp_path, seed):
    profile = managed_profiles.SEASON_PROFILE
    source = tmp_path / "source.sqlite"
    setup = dict(name="Full W52", clock=profile.clock, edition_package=managed_profiles.package(profile),
                 generation=profile.generation.model_copy(update={"seed": seed}), weekly_rng="sport-rng.v3")
    review = native_creation.create(source, **setup)
    opening = native_creation.create(source, confirmation=review["preview_fingerprint"], **setup)
    preview = standalone.preview_full_export(source, profile_key=KEY)
    _, data = standalone.export_full_archive(
        source, profile_key=KEY, expected_branch_heads=preview["expected_branch_heads"],
        expected_archive_digest=preview["archive_digest"],
    )
    return source, setup["name"], opening, data


@pytest.mark.smoke
@pytest.mark.parametrize("seed", [802, 803])
def test_full_w52_profile_name_cannot_certify_a_different_generation(tmp_path, seed):
    profile = managed_profiles.SEASON_PROFILE
    source, name, opening, data = _labelled_archive(tmp_path, seed)
    with serve_managed(tmp_path / "target") as (client, _, __):
        run = _import(client, data)
        assert run["profile_id"] == (KEY if seed == profile.seed else managed_profiles.IMPORTED_NATIVE)
        view = call(client, "GET", route(run, "calendar-tour"), 200).json()
        assert view["saved_head_revision_id"] == opening["revision_id"]
        assert view.get("imported_w52") == (
            None if seed == profile.seed else {**BINDING, "status": "unreviewed_generation"}
        )
    if seed != profile.seed:
        with pytest.raises(ValueError, match="generation"):
            managed_profiles.inspect_identity(source, name, KEY, require_reviewed_generation=True)
    with serve_managed(tmp_path / "renamed") as (client, _, __):
        renamed = _import(client, data, target_display_name="Renamed")
        assert renamed["profile_id"] == managed_profiles.IMPORTED_NATIVE
        view = call(client, "GET", route(renamed, "calendar-tour"), 200).json()
        assert view.get("imported_w52") == (
            BINDING if seed == profile.seed else {**BINDING, "status": "unreviewed_generation"}
        )


@pytest.mark.smoke
def test_w52_compact_requires_original_saved_before_scheduling_even_on_fork(tmp_path):
    with serve_managed(tmp_path / "source") as (client, _, __):
        run = create(client, "ATP Compact", KEY, "source")
        tour = route(run, "calendar-tour")
        initial = call(client, "GET", tour, 200).json()
        assert not initial["state"]["editions"] and "imported_w52" not in initial
        fork = managed_fork_http(client, tour, command_id="fork", display_name="Second path",
                                 target_rev=initial["saved_head_revision_id"])
        _compact_rejected(client, run, run["branch_id"])
        _compact_rejected(client, run, fork["branch_id"])
        assert call(client, "GET", tour, 200).json() == initial
        custom = _export(client, run, mode="custom_branches", selected_branch_ids=[fork["branch_id"]])
    with serve_managed(tmp_path / "other") as (client, _, __):
        renamed = _import(client, custom, target_display_name="Renamed W52")
        assert renamed["profile_id"] == "imported-native-v1"
        branch_url = route({**renamed, "branch_id": fork["branch_id"]}, "calendar-tour")
        assert call(client, "GET", branch_url, 200).json()["imported_w52"] == BINDING
        _advance_and_save_http(client, branch_url)
        assert len(call(client, "GET", branch_url, 200).json()["state"]["editions"]) == 10
        _compact_rejected(client, renamed, fork["branch_id"])
        assert not call(client, "GET", route(renamed, "calendar-tour"), 200).json()["state"]["editions"]


def _copy(client):
    run = create(client, "Portable ATP", KEY, "source")
    original = call(client, "GET", route(run, "calendar-tour"), 200).json()
    copied = _import(client, _export(client, run), mode="independent_copy", target_display_name="ATP W52 Copy")
    assert copied["profile_id"] == "imported-native-v1"
    assert copied["run_id"] != run["run_id"] and copied["branch_id"] == run["branch_id"]
    copy = call(client, "GET", route(copied, "calendar-tour"), 200).json()
    assert copy["imported_w52"] == BINDING and copy["tour_fingerprint"] == original["tour_fingerprint"]
    return run, original, copied


@pytest.mark.smoke
def test_w52_copy_confirmation_cannot_write_the_identical_source(tmp_path):
    with serve_managed(tmp_path / "managed") as (client, _, __):
        run, initial, copied = _copy(client)
        source, copy = (route(row, "calendar-tour") for row in (run, copied))
        original, clone = (call(client, "GET", url, 200) for url in (source, copy))
        assert clone.json()["saved_head_revision_id"] == initial["saved_head_revision_id"]
        ordinal, last, _ = position(clone.json())
        choice = select(clone.json(), ordinal=ordinal, last_week=last, confirm_results=True)
        command = command_for(clone.json(), choice, 231, ordinal)
        preview = call(client, "POST", copy + "/preview", 200, data=command, snapshot=clone.headers[SNAPSHOT])
        commit = {"command": command, "expected_preview_fingerprint": preview.json()["preview_fingerprint"],
                  "explicit_confirmation": True}
        token = preview.headers[SNAPSHOT]
        call(client, "POST", source + "/execute", 409, data=commit, snapshot=token)
        assert call(client, "GET", source, 200).json() == initial
        call(client, "POST", copy + "/execute", 409, data=commit, snapshot=original.headers[SNAPSHOT])
        first = call(client, "POST", copy + "/execute", 201, data=commit, snapshot=token).json()
        assert call(client, "POST", copy + "/execute", 201, data=commit, snapshot=token).json() == first
        # Even with identical Drafts, Save must address the reviewed local Run.
        original_preview = call(client, "POST", source + "/preview", 200, data=command,
                                snapshot=original.headers[SNAPSHOT])
        own = {**commit, "expected_preview_fingerprint": original_preview.json()["preview_fingerprint"]}
        call(client, "POST", source + "/execute", 201, data=own, snapshot=original_preview.headers[SNAPSHOT])
        a, b = (call(client, "GET", url, 200) for url in (source, copy))
        save = save_request(b.json())
        assert save == save_request(a.json()) and a.headers[SNAPSHOT] != b.headers[SNAPSHOT]
        call(client, "POST", source + "/save", 409, data=save, snapshot=b.headers[SNAPSHOT])
        call(client, "POST", copy + "/save", 409, data=save, snapshot=a.headers[SNAPSHOT])
        for url, inspected, target in [(source, a, run), (copy, b, copied)]:
            receipt = call(client, "POST", url + "/save", 201, data=save, snapshot=inspected.headers[SNAPSHOT])
            assert receipt.json()["run_id"] == target["run_id"]


@pytest.mark.smoke
def test_w52_independent_copy_schedules_and_keeps_origin_across_restart(tmp_path):
    root = tmp_path / "managed"
    with serve_managed(root) as (client, _, __):
        run, original, copied = _copy(client)
        url = route(copied, "calendar-tour")
        _compact_rejected(client, copied, copied["branch_id"])
        _advance_and_save_http(client, url)
        _advance_and_save_http(client, url)
        saved = call(client, "GET", url, 200).json()
        assert saved["saved"] and len(saved["state"]["editions"]) == 10
    with serve_managed(root) as (client, _, __):
        # The in-process Draft counter resets on a cold Saved open.
        assert saved["draft_version"] == 2
        assert call(client, "GET", url, 200).json() == {**saved, "draft_version": 0}
        _check_saved_viewer(client, copied, saved)
        assert call(client, "GET", route(run, "calendar-tour"), 200).json() == original
        assert call(client, "GET", url, 200).json()["imported_w52"] == BINDING
    database = make_managed_registry(root).open(copied["run_id"], copied["branch_id"]).path
    replay = run_cli("audit", database, "--run", run["run_id"], "--branch", copied["branch_id"])
    assert replay["anchor"] == "not-used" and replay["steps"] == 2
    assert replay["head"] == saved["saved_head_revision_id"]


@pytest.mark.smoke
def test_w52_restore_copy_reschedules_and_replays_after_another_full_transfer(tmp_path):
    with serve_managed(tmp_path / "source") as (client, _, __):
        source, original, copied = _copy(client)
        url = route(copied, "calendar-tour")
        _advance_and_save_http(client, url)
        history = call(client, "GET", url + "/saved-revisions", 200).json()
        target, scheduled = history["saved_revisions"]
        assert target["revision_id"] == original["saved_head_revision_id"]
        assert scheduled["tour_fingerprint"] != target["tour_fingerprint"]
        suffix = "/saved-revisions/" + target["revision_id"] + "/restore"
        review = call(client, "GET", url + suffix + "-preflight", 200)
        token = review.headers[SNAPSHOT]
        payload = {**review.json()["review"], "explicit_confirmation": True}
        other = route(source, "calendar-tour")
        call(client, "POST", other + suffix, 409, data=payload, snapshot=token)
        # Switching the active Run cold-opens the copy. Its in-memory
        # Draft counter reset, so refresh the otherwise identical review.
        stale = call(client, "POST", url + suffix, 409, data=payload, snapshot=token)
        assert "Refresh the current Saved/Draft position" in stale.json()["detail"]
        assert call(client, "GET", url, 200).json()["saved_head_revision_id"] == scheduled["revision_id"]
        fresh = call(client, "GET", url + suffix + "-preflight", 200)
        assert fresh.headers[SNAPSHOT] != token
        token = fresh.headers[SNAPSHOT]
        payload = {**fresh.json()["review"], "explicit_confirmation": True}
        receipt = call(client, "POST", url + suffix, 201, data=payload, snapshot=token).json()
        assert receipt["saved_revision"]["run_id"] == copied["run_id"]
        restored = call(client, "GET", url, 200).json()
        assert restored["tour_fingerprint"] == target["tour_fingerprint"]
        assert restored["saved_head_revision_id"] == receipt["saved_revision"]["revision_id"]
        assert not restored["state"]["editions"] and restored["imported_w52"] == BINDING
        call(client, "POST", url + suffix, 409, data=payload, snapshot=token)
        assert call(client, "GET", url, 200).json() == restored
        _advance_and_save_http(client, url)
        _advance_and_save_http(client, url)
        saved = call(client, "GET", url, 200).json()
        assert saved["saved"] and position(saved)[0] == 1 and len(saved["state"]["editions"]) == 10
        assert call(client, "GET", other, 200).json() == original
        data = _export(client, copied)
    target_root = tmp_path / "target"
    with serve_managed(target_root) as (client, _, __):
        transferred = _import(client, data)
        assert transferred["run_id"] == copied["run_id"]
        read = call(client, "GET", route(transferred, "calendar-tour"), 200).json()
        assert read == {**saved, "draft_version": 0}
        _check_saved_viewer(client, transferred, read)
    database = make_managed_registry(target_root).open(transferred["run_id"], transferred["branch_id"]).path
    proof = run_cli("audit", database, "--run", source["run_id"], "--branch", copied["branch_id"])
    assert proof["anchor"] == "not-used" and proof["started_at"] == target["revision_id"]
    assert proof["head"] == saved["saved_head_revision_id"]
    assert (proof["steps"], proof["revisions"]) == (3, 4)


def _legacy_source():
    if not os.environ.get("SQUASH_W52_LEGACY_SOURCE"):
        pytest.skip("Requires an unmodified baseline checkout")
    checkout = Path(os.environ["SQUASH_W52_LEGACY_SOURCE"]).resolve(strict=True)
    assert subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=checkout, text=True).strip() == LEGACY_BASE
    subprocess.run(["git", "diff", "--quiet", "HEAD", "--", "src"], cwd=checkout, check=True)
    return checkout / "src"


@pytest.mark.smoke
def test_legacy_w52_label_with_other_generation_remains_inspectable_and_transferable(tmp_path, monkeypatch):
    checkout = _legacy_source()
    _, _, opening, data = _labelled_archive(tmp_path, 803)
    installed = tmp_path / "installed"
    with monkeypatch.context() as environment:
        environment.setenv("PYTHONPATH", str(checkout), prepend=os.pathsep)
        with serve_managed(installed) as (client, _, __):
            legacy = _import(client, data)
            assert legacy["profile_id"] == KEY
    with serve_managed(installed) as (client, _, __):
        before = call(client, "GET", route(legacy, "calendar-tour"), 200).json()
        assert before["saved_head_revision_id"] == opening["revision_id"]
        assert before["imported_w52"] == {**BINDING, "status": "unreviewed_generation"}
        migrated = _export(client, legacy)
    with serve_managed(tmp_path / "new") as (client, _, __):
        current = _import(client, migrated)
        assert current["profile_id"] == managed_profiles.IMPORTED_NATIVE
        assert call(client, "GET", route(current, "calendar-tour"), 200).json() == before


@pytest.mark.smoke
@pytest.mark.parametrize("use_fork", [False, True])
def test_legacy_compact_is_blocked_before_replacement_or_draft(tmp_path, monkeypatch, use_fork):
    """Create the old bytes with an actual unmodified server. No simulated manifests."""
    checkout = _legacy_source()
    source, installed = tmp_path / "source", tmp_path / "installed"
    with monkeypatch.context() as environment:
        environment.setenv("PYTHONPATH", str(checkout), prepend=os.pathsep)
        with serve_managed(source) as (client, _, __):
            run = create(client, "Original W52", KEY, "legacy-source")
            url = route(run, "calendar-tour")
            initial = call(client, "GET", url, 200).json()
            branch = run["branch_id"]
            if use_fork:
                fork = managed_fork_http(client, url, command_id="legacy-fork", display_name="Fork",
                                         target_rev=initial["saved_head_revision_id"])
                branch = fork["branch_id"]
            raw = _export(client, run, mode="compact_snapshot", branch_id=branch)
        with serve_managed(installed) as (client, _, __):
            legacy = _import(client, raw)
            url = route(legacy, "calendar-tour")
            before = call(client, "GET", url, 200)
            view = before.json()
            ordinal, last, _ = position(view)
            choice = select(view, ordinal=ordinal, last_week=last, confirm_results=True)
            command = command_for(view, choice, 231, ordinal)
            preview = call(client, "POST", url + "/preview", 200, data=command,
                           snapshot=before.headers["X-Gen2-Managed-Snapshot"]).json()
    with serve_managed(source) as (client, _, __):
        _, error = upload_archive_http(client, ARCHIVES + "/import/preview", raw, 409,
                                       query={"mode": "replace_existing"})
        assert error["detail"]["code"] == "compact_snapshot_requires_saved_ancestry"
        assert call(client, "GET", route(run, "calendar-tour"), 200).json() == initial
    with serve_managed(installed) as (client, _, __):
        opened = call(client, "GET", url, 200)
        assert opened.json() == {**view, "imported_w52": {**BINDING, "status": "saved_ancestry_required"}}
        for options in (dict(mode="full_run"),
                        dict(mode="custom_branches", selected_branch_ids=[legacy["branch_id"]])):
            response = call(client, "POST", ARCHIVES + "/export/preview", 409,
                            data={"run_id": legacy["run_id"], **options})
            assert response.json()["detail"]["code"] == "compact_snapshot_requires_saved_ancestry"
        commit = {"command": command, "expected_preview_fingerprint": preview["preview_fingerprint"],
                  "explicit_confirmation": True}
        authorship = call(client, "GET", url + "/edition-drafts", 200).json()
        private = {"command_id": "edit-compact", "draft": DRAFT, "position": authorship["position"]}
        for action, data in [("preview", command), ("execute", commit), ("edition-drafts/preview", private)]:
            response = call(client, "POST", url + "/" + action, 409, data=data,
                            snapshot=opened.headers["X-Gen2-Managed-Snapshot"])
            assert "Full or Custom" in response.json()["detail"]
    database, = installed.rglob("career.sqlite")
    with closing(sqlite3.connect(database.as_uri() + "?mode=ro", uri=True)) as db:
        assert db.execute("SELECT COUNT(*) FROM l5_revisions").fetchone() == (1,)
        assert db.execute("SELECT COUNT(*) FROM l5_drafts").fetchone() == (0,)
    with serve_managed(installed) as (client, _, __):
        assert call(client, "GET", url, 200).json() == opened.json()
        ranking = call(client, "GET", f"/viewer/gen2/runs/{legacy['run_id']}/ranking", 200).json()
        assert ranking["revision_id"] == view["saved_head_revision_id"]


@pytest.mark.smoke
@pytest.mark.skipif(os.environ.get("SQUASH_MANAGED_BROWSER") != "1", reason="Explicit local Chromium acceptance")
def test_w52_browser_can_schedule_an_independent_copy(tmp_path):
    root = tmp_path / "managed"
    with serve_managed(root, web=True) as (client, base, _):
        run, original, copied = _copy(client)
        saved = browser(base, "tour-atp-copy")
        copy = call(client, "GET", route(copied, "calendar-tour"), 200).json()
        assert saved["saved"] == copy["saved_head_revision_id"] and saved["writes"]
        assert copy["saved"] and len(copy["state"]["editions"]) == 10
    with serve_managed(root, web=True) as (client, base, _):
        cold = browser(base, "tour-atp-copy-reopen")
        assert cold["saved"] == saved["saved"] and not cold["writes"]
        _check_saved_viewer(client, copied, copy)
        assert call(client, "GET", route(run, "calendar-tour"), 200).json() == original
