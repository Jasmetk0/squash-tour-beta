"""The dense ATP test workload can be recognized only from exact original evidence."""
from types import SimpleNamespace

import pytest

from beta_engine.domain.run_packages import canonical_hash
from beta_engine.experiment_gen2 import managed_profiles
from beta_engine.experiment_gen2.managed_atp_templates import match_template
from beta_engine.experiment_gen2.native_creation import _edition_evidence, _read_edition_document
from beta_engine.experiment_gen2.ordinary_template_package import compile_native_template_package
from tests.api.test_gen2_imported_atp_templates import _step
from tests.api.test_gen2_managed_w52_portable import SNAPSHOT, _compact_rejected, _import
from tests.api.test_gen2_ordinary_template_prior_publication import _generation
from tests.support.atp_dense_archive import build
from tests.support.atp_dense_schedule import campaign
from tests.support.atp_dense_seasons import SOURCE
from tests.support.gen2_managed import call, route, serve_managed
from tools.gen2_managed_auto_runner import command_for

PROFILE = "synthetic-w52-atp-dense-finals-v1"
pytestmark = pytest.mark.smoke


def test_exact_dense_transfer_has_its_own_synthetic_binding():
    _, request, players = campaign()
    document = compile_native_template_package(request)
    graph = _read_edition_document(document.entities, request.calendar, document.explicit_scope)
    evidence = _edition_evidence(document, graph)
    assert evidence["source_fingerprint"] == SOURCE
    facts = {"calendar": request.calendar.to_metadata(), "edition_package": evidence}
    runtime = SimpleNamespace(clock=request.calendar, native_qmain=graph)
    template = match_template(runtime, facts)
    assert template and template.profile == PROFILE and template.seasons == 3
    order = [item.edition_id for item in graph.schedule_sources()]
    dates = [[item.edition_id, item.draw_week.ordinal, item.week.ordinal] for item in graph.editions]
    # Reproduced independently from the web profile, including the S1/S2 boundary.
    assert canonical_hash(order) == "75bbf1f3e1c0b5dad120b916ddbb4edba14f353843ec53df1b5ecc70ca25de75"
    assert canonical_hash(dates) == "ebc6cdd6e7558a1a2c3b9ef580ed9456e82569e780758f696d96d507ac299430"
    assert template.generation == canonical_hash(_generation(players).model_dump(mode="json"))
    assert template.generation != canonical_hash(_generation(players + 1).model_dump(mode="json"))
    with pytest.raises(ValueError):
        managed_profiles.resolve_profile(PROFILE)
    assert match_template(runtime, {**facts, "calendar": None}) is None
    changed = {**facts, "edition_package": {**evidence, "package_id": "changed"}}
    assert match_template(runtime, changed) is None
    runtime.native_qmain = SimpleNamespace(fingerprint="0" * 64)
    assert match_template(runtime, facts) is None


def _partial_slot_rejected(client, url, review):
    view, snapshot = review.json(), review.headers[SNAPSHOT]
    assert view["pending_auto_entry"]["stage"] == "adopt-draw"
    assert view["next_slot"]["remaining"] == (8 if view["saved"] else 24)
    for action in ("next-slot", "next-match"):
        command = command_for(view, (action, None, {}, f"early-{action}"), 231, 0)
        commit = {"command": command, "expected_preview_fingerprint": "e" * 64, "explicit_confirmation": True}
        for suffix, data in (("/preview", command), ("/execute", commit)):
            response = call(client, "POST", url + suffix, 409, data=data, snapshot=snapshot)
            assert "both W1 ATP Draws" in response.json()["detail"]["message"]
    reread = call(client, "GET", url, 200)
    assert reread.headers[SNAPSHOT] == snapshot and reread.json() == view


def test_joint_slot_requires_both_saved_prestart_draws(tmp_path):
    fixture, managed = tmp_path / "source", tmp_path / "managed"
    assert build(fixture, opening_only=True)["revisions"] == 1
    with serve_managed(managed) as (client, _, __):
        run = _import(client, (fixture / "dense.sqg2").read_bytes(), target_display_name="Both sites")
        _compact_rejected(client, run, run["branch_id"])
        url = route(run, "calendar-tour")
        _step(client, url, "schedule")
        first = _step(client, url, "adopt-draw")
        assert first["pending_auto_entry"]["edition_id"] == "synthetic-side"
        _partial_slot_rejected(client, url, call(client, "GET", url, 200))
    with serve_managed(managed) as (client, _, __):
        cold = call(client, "GET", url, 200)
        assert cold.json() == {**first, "draft_version": 0}
        _partial_slot_rejected(client, url, cold)
        _step(client, url, "adopt-draw", before_save=_partial_slot_rejected)
        _step(client, url, "decide")
        ready = _step(client, url, "decide", ordinal=2)
        assert not ready.get("pending_auto_entry") and ready["next_slot"]["remaining"] == 24
        review = call(client, "GET", url, 200)
        for action, count in (("next-slot", 24), ("next-match", 1)):
            command = command_for(ready, (action, None, {}, f"valid-{action}"), 231, 0)
            preview = call(client, "POST", url + "/preview", 200, data=command, snapshot=review.headers[SNAPSHOT])
            assert len(preview.json()["impact"]["selected_match_ids"]) == count
        assert call(client, "GET", url, 200).json() == ready
