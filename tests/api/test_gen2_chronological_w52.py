"""Both managed W52 recipes must keep their own opening through Save and transfer."""

import json
import os
import subprocess
from pathlib import Path

import pytest

from beta_engine.experiment_gen2 import managed_profiles as profiles
from beta_engine.experiment_gen2 import managed_w52_campaign as recipe
from beta_engine.experiment_gen2.native_creation import _read_edition_document
from tests.api.test_gen2_managed_w52 import DIGEST, KEY, _check_saved_viewer
from tests.api.test_gen2_managed_w52_portable import _compact_rejected, _export, _import
from tests.api.test_gen2_ordinary_template_large_campaign import _campaign
from tests.support.gen2_managed import call, create, route, serve_managed

ORDERED = "synthetic-w52-atp-two-seasons-chronological-v1"
SOURCE = "06338953e9ffcf1b40f263d6e1973e108953a22560e4224fcc9edf2e031696d4"


@pytest.mark.pr_critical
def test_chronological_w52_changes_only_the_explicit_schedule_policy():
    profile = profiles.resolve_profile(ORDERED)
    assert recipe.selection(profile.clock, chronological=True) == _campaign().model_copy(
        update={"schema_version": "synthetic_ordinary_chronological_package.v1"},
    )
    old = profiles.resolve_profile(KEY)
    assert (profile.generation, profile.clock) == (old.generation, old.clock)
    assert profile.capability()["edition_portfolio"] == old.capability()["edition_portfolio"]
    for current, expected in ((old, DIGEST), (profile, SOURCE), (old, DIGEST)):
        document = profiles.package(current)
        assert document.source_fingerprint == expected
        assert document is not profiles.package(current)
        graph = _read_edition_document(document.entities, current.clock, document.explicit_scope)
        order = [spec.edition_id for spec in graph.schedule_sources()]
        reviewed = [row["edition_id"] for row in current.capability()["edition_portfolio"]]
        assert reviewed != sorted(reviewed)
        assert order == (reviewed if current == profile else sorted(reviewed))
    with pytest.raises(ValueError):
        profiles.resolve_profile(ORDERED + "-other")


@pytest.mark.smoke
def test_chronological_managed_preview_restart_full_and_renamed_copy(tmp_path):
    root = tmp_path / "source"
    name = "Chronological W52"
    with serve_managed(root) as (client, _, __):
        capabilities = call(client, "GET", "/admin/gen2/capabilities", 200).json()
        assert capabilities["w52_chronological_profile"] == ORDERED
        assert not {ORDERED, KEY}.intersection(row["id"] for row in capabilities["profiles"])
        for key, digest in ((KEY, DIGEST), (ORDERED, SOURCE)):
            assert call(client, "GET", f"/admin/gen2/profiles/{key}", 200).json()["source_fingerprint"] == digest
        legacy = call(client, "POST", "/admin/gen2/runs/preview", 200,
                      data={"display_name": name, "profile_id": KEY}).json()
        call(client, "POST", "/admin/gen2/runs/confirm", 409,
             data={**legacy, "profile_id": ORDERED, "command_id": "wrong-order"})
        assert not call(client, "GET", "/admin/gen2/runs", 200).json()["runs"]
        run = create(client, name, ORDERED, "ordered-opening")
        assert run["profile_id"] == ORDERED
        path = route(run, "calendar-tour")
        opening = call(client, "GET", path, 200).json()
        assert opening["saved"] and "imported_w52" not in opening
        _compact_rejected(client, run, run["branch_id"])
    database, = root.rglob("career.sqlite")
    with pytest.raises(ValueError, match="reviewed synthetic package"):
        profiles.inspect_identity(database, name, KEY)
    with serve_managed(root) as (client, _, __):
        assert call(client, "GET", path, 200).json() == opening
        archive = _export(client, run)
    for folder, options in (("same", {}), ("renamed", {"target_display_name": "Second copy"})):
        with serve_managed(tmp_path / folder) as (client, _, __):
            restored = _import(client, archive, **options)
            assert restored["profile_id"] == (profiles.IMPORTED_NATIVE if options else ORDERED)
            view = call(client, "GET", route(restored, "calendar-tour"), 200).json()
            assert view["saved_head_revision_id"] == opening["saved_head_revision_id"]
            assert view["tour_fingerprint"] == opening["tour_fingerprint"]
            assert view.get("imported_w52") == ({
                "schema_version": "managed_w52_binding.v1", "profile_id": ORDERED,
                "source_fingerprint": SOURCE, "status": "ready",
            } if options else None)


@pytest.mark.smoke
@pytest.mark.skipif(os.environ.get("SQUASH_MANAGED_BROWSER") != "1", reason="Explicit local Chromium acceptance")
def test_chronological_browser_save_and_reopen(tmp_path):
    root = tmp_path / "managed"
    driver = Path(__file__).resolve().parents[2] / "web/scripts/gen2-managed-browser.mjs"

    def browser(base, phase):
        result = subprocess.run(["node", str(driver), base, phase, ORDERED], check=True,
                                stdout=subprocess.PIPE, text=True, timeout=360)
        return json.loads(result.stdout)

    with serve_managed(root, web=True) as (client, base, _):
        created = browser(base, "tour-atp-create")
        run, = call(client, "GET", "/admin/gen2/runs", 200).json()["runs"]
        assert run["profile_id"] == ORDERED
        url = route(run, "calendar-tour")
        saved = call(client, "GET", url, 200).json()
        assert saved["saved"] and len(saved["state"]["editions"]) == 10
        assert created["saved"] == saved["saved_head_revision_id"]
    with serve_managed(root, web=True) as (client, base, _):
        reopened = browser(base, "tour-atp-reopen")
        assert reopened["writes"] == 0 and reopened["saved"] == created["saved"]
        _check_saved_viewer(client, run, saved)
        assert call(client, "GET", url, 200).json()["tour_fingerprint"] == saved["tour_fingerprint"]
