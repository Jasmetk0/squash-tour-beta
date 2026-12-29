"""Opt-in two-year reference comparison reads one actual Saved ATP snapshot."""
from dataclasses import replace
from urllib.parse import urlencode

import pytest

from beta_engine.application.atp_earth_w52_reference import ATP_WINDOWS, SETUP, _saved_setup, saved_w52_reference
from beta_engine.application.atp_saved_snapshot_week_preview import build_saved_atp_reference_week_mapping
from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.run_packages import RunPackageState, canonical_hash
from test_simulation_api import ApiServer
from tests.api.test_atp_reference_draft_recovery import _add_unrelated, _call, _command
from tests.api.test_atp_saved_run_week_preview_api import _make_run

pytestmark = pytest.mark.pr_critical


def _url(packages, head, *, years=(2000, 2001), verify=True):
    return packages + "/saved-source-atp-reference-calendar/run-week-preview?" + urlencode({
        "w52_reference_head": head, "year": years,
        "validate_tour_bindings": verify, "report_outside_horizon": True,
    }, doseq=True)


def _check_altered_children(installed):
    state = RunPackageState.model_validate(installed["state"])
    _saved_setup(state)
    setup, = [v for v in state.package_versions if v.source_fingerprint == SETUP]
    for changed in (
        setup.model_copy(update={"applied_entity_ids": setup.applied_entity_ids[:-1]}),
        setup.model_copy(update={"frozen_child_versions": tuple(reversed(setup.frozen_child_versions))}),
        setup.model_copy(update={"source_fingerprint": "1" * 64}),
    ):
        versions = tuple(changed if v is setup else v for v in state.package_versions)
        with pytest.raises(ValueError, match="Setup"):
            _saved_setup(state.model_copy(update={"package_versions": versions}))
    first, *rest = state.entities
    for replacement in [first.model_copy(update={"provenance": "manual"}),
                        first.model_copy(update={"source_baseline_fingerprint": "1" * 64})]:
        with pytest.raises(ValueError, match="changed"):
            _saved_setup(state.model_copy(update={"entities": (replacement, *rest)}))


def test_w52_combined_projection_is_pinned_to_saved_head_not_dirty_packages(tmp_path):
    uri = f"sqlite:///{tmp_path / 'reference.sqlite'}"
    with ApiServer(database_url=uri) as server:
        run, branch = _make_run(server, name="W52 diagnostic", start=2000, count=3)
        root = f"/admin/runs/{run}/branches/{branch}/packages"
        draft = f"/run-containers/{run}/branches/{branch}/working-draft"
        packages = server.base_url + root
        route = packages + "/source-atp-reference-calendar"
        view = _call("POST", route + "/preview", {})
        installed = _call("POST", route + "/confirm", _command(view, "reference-v7"))
        _check_altered_children(installed)
        _call("GET", _url(packages, view["saved_head_revision_id"]), expected=409)
        saved = _call("POST", server.base_url + draft + "/save", {"expected_draft_version": 1}, 201)
        head = saved["saved_revision"]["revision_id"]
        _add_unrelated(packages)
    with ApiServer(database_url=uri) as server:
        packages = server.base_url + root
        dirty = _call("GET", server.base_url + draft)
        assert dirty["status"] == "dirty" and dirty["base_saved_revision_id"] == head
        assert _call("GET", packages)["fingerprint"] != installed["state_fingerprint"]
        _call("GET", _url(packages, "another"), expected=409)
        _call("GET", _url(packages, head, years=(2001,)), expected=409)
        _call("GET", _url(packages, head, verify=False), expected=409)
        result = _call("GET", _url(packages, head))
        assert result["saved_head_revision_id"] == head
        assert not result["run_mutated"] and not result["working_draft_mutated"]
        assert result["no_sporting_install"] and result["uses_saved_run_package_snapshot"]
        assert result["selected_atp_years"] == [2000, 2001] and result["outside_horizon"] == []
        assert result["summary"]["mapped_occurrences"] == len(result["events"]) == 130
        assert result["summary"]["distinct_run_weeks"] == 72
        ref = result["w52_reference"]
        assert ref["setup_fingerprint"] == SETUP
        assert ref["saved_source_state_fingerprint"] == installed["state_fingerprint"]
        frozen = RunPackageState.model_validate(installed["state"])
        mapping = build_saved_atp_reference_week_mapping(frozen)
        assert canonical_hash(mapping) == result["source_mapping_fingerprint"]
        clock = RunCalendar.earth_default(start_year=2000, season_count=3)
        for key, wrong in (
            ("source_origin", "latest"), ("source_only_no_sporting_authority", False),
            ("saved_calendar_package_fingerprint", "a" * 64), ("saved_source_state_fingerprint", "b" * 64),
        ):
            other = {**mapping, key: wrong}
            with pytest.raises(ValueError, match="same immutable Saved ATP source"):
                saved_w52_reference(state=frozen, calendar=clock, mapping=other,
                                    report={**result, "source_mapping_fingerprint": canonical_hash(other)})
        with pytest.raises(ValueError, match="same immutable Saved ATP source"):
            saved_w52_reference(state=frozen, calendar=clock, mapping=mapping,
                                report={**result, "source_mapping_fingerprint": "c" * 64})
        with pytest.raises(ValueError, match="pinned W52 projection"):
            saved_w52_reference(state=frozen, calendar=clock, mapping=mapping,
                                report={**result, "events": [*result["events"], result["events"][0]]})
        boundary, = [e for e in result["events"] if "compressed_boundary_iso_week" in e["review_flags"]]
        assert len(boundary["run_weeks"]) == 1
        # A dropped Sunday keeps the projected week, the catalogue count and the mapping receipt.
        for change in ({"source_start_date": boundary["source_end_date"]}, {"review_flags": []}):
            events = [{**e, **change} if e is boundary else e for e in result["events"]]
            with pytest.raises(ValueError, match="original ATP dates"):
                saved_w52_reference(state=frozen, calendar=clock, mapping=mapping,
                                    report={**result, "events": events})
        assert ref["atp_profiles_in_scope"] == ref["historical_edition_credit"] == 0
        assert ref["rights_verified"] is False and ref["sporting_approval_verified"] is False
        selected = result["source_tour_bindings"]["selected_occurrences"]
        assert canonical_hash([{
            "category": selected[row["source_identity"]]["category_id"], "id": row["source_identity"],
            "weeks": [week["season_week"] for week in row["run_weeks"]], "year": row["atp_season_year"],
        } for row in result["events"]]) == ATP_WINDOWS == ref["atp_windows_sha256"]
        assert _call("GET", server.base_url + draft) == dirty


@pytest.mark.parametrize("clock", [
    {"season_start_year_week": 37}, {"start_year": 1999}, {"weeks_per_year": 61}, {"season_count": 2},
])
def test_combined_reference_rejects_wrong_clock_or_horizon_without_inspecting_entities(clock):
    reference = RunCalendar.earth_default(start_year=2000, season_count=3)
    with pytest.raises(ValueError, match="W52 milestone"):
        saved_w52_reference(state=None, calendar=replace(reference, **clock), mapping=None, report=None)
