"""Actual parentless L5 reference ownership, not a FAX playability claim."""
import json
from pathlib import Path
import subprocess

import pytest

from beta_engine.application.fax_reference_v03_entry_plan import FAX_V03_DESIGN_FINGERPRINT
from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.new_run_package_snapshot import snapshot_new_run_packages
from beta_engine.experiment_gen2 import native_fax_v03_reference as source
from tests.support.gen2_http import call, invoke, run_cli, save_request
from tests.support.gen2_native import NativeCareer

DESIGN = Path(__file__).resolve().parents[1] / "support/fax_reference_season_v03.json"


@pytest.fixture
def document():
    return source.build_document(
        design=json.loads(DESIGN.read_text(encoding="utf-8")),
        clock=RunCalendar.fax_default(start_year=1999, season_count=2),
        target_season_index=1,
    )


@pytest.mark.pr_critical
def test_reference_rebuild_checks_exact_reviewed_document_and_owned_entities(document):
    clock = RunCalendar.fax_default(start_year=1999, season_count=2)
    reference = source.validate_document(document, clock)
    summary = reference.evidence()
    assert summary["design_fingerprint"] == FAX_V03_DESIGN_FINGERPRINT
    assert len(summary["planned_edition_ids"]) == 76
    assert summary["potential_match_count"] == 5258
    assert not summary["sporting_execution_ready"]
    entity, = document.entities
    assert len(entity.payload["ordinary_rounds"]) == 75
    assert entity.payload["publication_plan"]["planned_announcement"]["season_index"] == 0
    assert "public_event" not in entity.payload

    state = snapshot_new_run_packages((document,), "run", "branch")
    version, = state.package_versions
    owned, = state.entities
    def read(v=version, e=owned):
        return source.read_owned_reference(v, (e,), clock=clock, run_id="run", branch_id="branch")
    assert read() == reference
    for altered in (
        entity.model_copy(update={"payload": {**entity.payload, "potential_match_count": 1}}),
        entity.model_copy(update={"source_entity_id": "foreign"}),
        entity.model_copy(update={"valid": False}),
    ):
        with pytest.raises(ValueError):
            source.validate_document(document.model_copy(update={"entities": (altered,)}), clock)
    with pytest.raises(ValueError):
        read(v=version.model_copy(update={"source_fingerprint": "0" * 64}))
    with pytest.raises(ValueError):
        read(e=owned.model_copy(update={"provenance": "manual"}))
    with pytest.raises(ValueError):
        read(e=owned.model_copy(update={"source_package_fingerprint": "0" * 64}))
    with pytest.raises(ValueError):
        source.validate_document(document, RunCalendar.fax_default(start_year=1998, season_count=2))
    with pytest.raises(ValueError, match="preceding"):
        source.build_document(design=entity.payload["design"], clock=clock, target_season_index=0)


@pytest.mark.smoke
def test_reference_is_owned_by_real_native_root_and_cold_reopens_without_source(document, tmp_path):
    path = tmp_path / "source.json"
    db = tmp_path / "reference.sqlite"
    path.write_text(document.model_dump_json(), encoding="utf-8")
    args = (
        "create", db, "--name", "FAX v03 source checkpoint", "--world", "official_fax_world",
        "--players", "8", "--seed", "802", "--year", "1999",
        "--weeks", "61", "--offset", "37", "--seasons", "2", "--edition-package", path,
    )
    preview = run_cli(*args)
    assert preview["preview_only"] and not db.exists()
    assert preview["edition_package"] == source.NativeFaxV03Reference(document).evidence()
    rejected = subprocess.run(
        invoke(*args, "--confirm", "0" * 64), capture_output=True, text=True, timeout=120,
    )
    assert rejected.returncode and not db.exists()
    opening = run_cli(*args, "--confirm", preview["preview_fingerprint"])
    assert opening == {**preview, "preview_only": False, "root": opening["root"]}
    path.unlink()  # No mutable external source consulted on cold reopen.
    career = NativeCareer(db, opening)
    with career.serve() as tour:
        before = tour.view()
        assert before["saved_head_revision_id"] == career.root
        assert before["state"]["editions"] == []
        assert before["state"]["transitions"] == []
        assert before["saved"]
        assert before["fax_reference_source"] == opening["edition_package"]
        assert source.BLOCKER in before["transition_blockers"]
        # Direct Execute (not merely Preview) and Save cannot change the root.
        command = {
            "action": "transition", "command_id": "forged-transition",
            "expected_saved_head": before["saved_head_revision_id"],
            "expected_checkpoint_fingerprint": before["checkpoint_fingerprint"],
            "expected_tour_fingerprint": before["tour_fingerprint"],
            "seed": 231, "operator_label": "Admin", "audit_reason": "Negative control",
            "data": {},
        }
        error = tour.execute({
            "command": command, "expected_preview_fingerprint": "0" * 64,
            "explicit_confirmation": True,
        }, expected=409)
        assert source.BLOCKER in str(error)
        # A clean opening has draft version zero (invalid for Save); a
        # syntactically valid forged version is rejected as stale.
        call("POST", tour.url + "/save", 422, save_request(before))
        save_error = call("POST", tour.url + "/save", 409, {
            **save_request(before), "expected_draft_version": 1,
        })
        assert "Working Draft changed" in str(save_error)
        error = tour.review("transition", "blocked-reference", expected=409)
        assert source.BLOCKER in str(error)
        tour.review("next-slot", "blocked-slot", expected=409)
        assert tour.view() == before
    with career.serve() as tour:
        assert tour.view() == before
        error = tour.review("transition", "blocked-after-restart", expected=409)
        assert source.BLOCKER in str(error)
    assert career.audit()["started_at"] == career.root
