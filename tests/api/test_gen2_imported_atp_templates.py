"""Reproduce the exact Full handoff between Schedule and the W1 Draw."""
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

import pytest

from beta_engine.domain.run_packages import canonical_hash
from beta_engine.experiment_gen2 import managed_profiles
from beta_engine.experiment_gen2.managed_atp_templates import match_template
from beta_engine.experiment_gen2.native_creation import _edition_evidence, _read_edition_document
from beta_engine.experiment_gen2.ordinary_template_package import compile_native_template_package
from tests.api.test_gen2_managed_w52_portable import SNAPSHOT, _compact_rejected, _export, _import
from tests.api.test_gen2_ordinary_template_prior_publication import _generation
from tests.support.atp_template_archive import RECIPES, export, initial, template_case, write
from tests.support.atp_template_seasons import preflight
from tests.support.gen2_http import run_cli, save_request
from tests.support.gen2_managed import call, route, serve_managed
from tests.support.gen2_portable_support import make_managed_registry
from tools.gen2_managed_auto_runner import command_for, position

OPEN = "synthetic-template-open"
FINAL = "synthetic-finals"


@pytest.mark.pr_critical
@pytest.mark.parametrize("case", RECIPES)
def test_transfer_allowlist_binds_the_original_calendar_graph_generation_and_source(case):
    request, players = template_case(case)
    document = compile_native_template_package(request)
    graph = _read_edition_document(document.entities, request.calendar, document.explicit_scope)
    evidence = _edition_evidence(document, graph)
    facts = {"calendar": request.calendar.to_metadata(), "edition_package": evidence}
    runtime = SimpleNamespace(clock=request.calendar, native_qmain=graph)
    template = match_template(runtime, facts)
    assert template and template.profile == "synthetic-w52-atp-" + case + "-finals-v1"
    assert template.generation == canonical_hash(_generation(players).model_dump(mode="json"))
    assert template.generation != canonical_hash(_generation(players + 1).model_dump(mode="json"))
    assert template.profile not in {r["id"] for r in managed_profiles.PROFILES}
    with pytest.raises(ValueError):
        managed_profiles.resolve_profile(template.profile)
    changed = replace(runtime.clock, start_year=1999)
    assert match_template(runtime, {**facts, "calendar": changed.to_metadata()}) is None
    assert match_template(SimpleNamespace(clock=changed, native_qmain=graph), facts) is None
    assert match_template(SimpleNamespace(clock=runtime.clock, native_qmain=None), facts) is None
    assert match_template(SimpleNamespace(clock=runtime.clock, native_qmain=SimpleNamespace(fingerprint="ab")), facts) is None
    for wrong in [None, [], {"source_fingerprint": evidence["source_fingerprint"]},
                  {**evidence, "package_id": "foreign"}, {**evidence, "source_fingerprint": "d" * 64},
                  {**evidence, "finals_reservations": []}]:
        assert match_template(runtime, {**facts, "edition_package": wrong}) is None


def _step(client, url, expected, *, ordinal=1, before_save=None):
    review = call(client, "GET", url, 200)
    view = review.json()
    due = view["pending_auto_entry"]
    assert due["stage"] == due["data"]["stage"] == expected
    assert view["saved"] and due["data"]["ordinal"] == ordinal
    choice = ("resolve-live-entry", None, due["data"], due["command_id"])
    command = command_for(view, choice, 231, position(view)[0])
    preview = call(client, "POST", url + "/preview", 200, data=command, snapshot=review.headers[SNAPSHOT])
    commit = {"command": command, "expected_preview_fingerprint": preview.json()["preview_fingerprint"],
              "explicit_confirmation": True}
    call(client, "POST", url + "/execute", 201, data=commit, snapshot=preview.headers[SNAPSHOT])
    draft = call(client, "GET", url, 200)
    assert not draft.json()["saved"]
    if expected in ("draw", "adopt-draw"):
        assert draft.json()["entry_portfolio"] == view["entry_portfolio"]
        assert draft.json()["pending_auto_entry"] == due
        eid = due["data"]["edition_id"]
        before, = [e for e in view["entry_portfolio"]["edition_lists"] if e["edition_id"] == eid]
        assert before["draw_outcome"] is None
    if before_save is not None:
        before_save(client, url, draft)
    call(client, "POST", url + "/save", 201, data=save_request(draft.json()), snapshot=draft.headers[SNAPSHOT])
    saved = call(client, "GET", url, 200).json()
    assert saved["saved"] and saved["saved_head_revision_id"] != view["saved_head_revision_id"]
    assert saved["imported_w52"] == view["imported_w52"]
    if expected in ("draw", "adopt-draw"):
        after, = [e for e in saved["entry_portfolio"]["edition_lists"] if e["edition_id"] == eid]
        assert after["draw_outcome"] == "drawn"
    return saved


@pytest.mark.smoke
@pytest.mark.parametrize("case", RECIPES)
def test_full_import_schedule_another_transfer_and_saved_w1_draw(tmp_path, case):
    stage = "draw" if case == "live" else "adopt-draw"
    order = preflight(template_case(case)[0])[1] if case == "two-seasons" else [OPEN, FINAL]
    opening = order[0]
    birth = initial(case, tmp_path)
    source = birth.opening["edition_package"]["source_fingerprint"]
    with serve_managed(tmp_path / "first") as (client, _, __):
        run = _import(client, export(birth), target_display_name="W52 test " + case)
        assert run["profile_id"] == managed_profiles.IMPORTED_NATIVE
        url = route(run, "calendar-tour")
        fresh = call(client, "GET", url, 200).json()
        binding = fresh.get("imported_w52")
        assert binding and binding["schema_version"] == "managed_w52_template_binding.v1"
        assert binding["profile_id"] == "synthetic-w52-atp-" + case + "-finals-v1"
        assert binding["status"] == "ready" and binding["source_fingerprint"] == source
        assert not fresh["state"]["editions"]
        _compact_rejected(client, run, run["branch_id"])
        scheduled = _step(client, url, "schedule")
        assert [r["edition"]["edition_id"] for r in scheduled["state"]["editions"]] == order[1:]
        assert scheduled["pending_auto_entry"] == {
            "stage": stage, "edition_id": opening, "command_id": "native-portfolio:draw:" + opening,
            "data": {"stage": stage, "edition_id": opening, "ordinal": 1,
                     "schema_version": "native_entry_portfolio_slot.v1"},
        }
        archive = _export(client, run)
    second = tmp_path / "second"
    with serve_managed(second) as (client, _, __):
        target = _import(client, archive, mode="independent_copy", target_display_name="Test copy " + case)
        assert target["profile_id"] == managed_profiles.IMPORTED_NATIVE and target["run_id"] != birth.run
        url = route(target, "calendar-tour")
        resumed = call(client, "GET", url, 200).json()
        assert resumed["saved_head_revision_id"] == scheduled["saved_head_revision_id"]
        assert resumed["imported_w52"] == binding
        assert resumed["pending_auto_entry"] == scheduled["pending_auto_entry"]
        drawn = _step(client, url, stage)
        assert [r["edition"]["edition_id"] for r in drawn["state"]["editions"]] == order
        inputs = drawn["state"]["editions"][0]["canonical_binding"]["draw_input"]
        if stage == "adopt-draw":
            assert drawn["next_slot"]["number"] == 1
            assert len(drawn["next_slot"]["matches"]) == (64 if case == "two-seasons" else 8)
            assert inputs == birth.opening["prestart_draws"][opening]["draw_input"]
        else:
            assert not (drawn.get("next_slot") or {}).get("remaining")  # Live Draw opens Q in W2.
            assert len(inputs["qualification_player_ids"]) == 16
        _compact_rejected(client, target, target["branch_id"])
    with serve_managed(second) as (client, _, __):
        reopened = call(client, "GET", url, 200).json()
        assert reopened == {**drawn, "draft_version": 0}
    db = make_managed_registry(second).open(target["run_id"], target["branch_id"]).path
    audit = run_cli("audit", db, *birth.owner())
    assert audit["anchor"] == "not-used" and audit["started_at"] == birth.root
    assert audit["head"] == drawn["saved_head_revision_id"] and audit["steps"] == 2


def test_synthetic_archive_writer_does_not_replace_existing_files_or_write_inside_the_repo(tmp_path):
    existing = tmp_path / "keep.sqg2"
    existing.write_bytes(b"keep")
    for path in (existing, Path(__file__).parent / "must-not-write.sqg2"):
        with pytest.raises(ValueError, match="new private archive"):
            write("prestart", path)
    assert existing.read_bytes() == b"keep"
