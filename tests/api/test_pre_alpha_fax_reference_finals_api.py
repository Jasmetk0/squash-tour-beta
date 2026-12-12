"""Production HTTP/SQLite. Inspect the planned FAX Finals without advancing the Run."""

import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from beta_engine.application.calendar_package_run_adapter import CalendarPackageRunAdapter
from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.calendar.run_week_position import RunWeekPosition
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.domain.tournaments.native_canonical_knockout import (
    canonical_announcement_week,
    validate_ranked_publication_week,
)
from beta_engine.infrastructure.db.run_package_state import load_saved_run_package_state
from tests.api.fax_reference_points import configure_fax_test_points
from tests.api.test_player_generation_calendar_gate import _dump
from tests.api.test_pre_alpha_fax_reference_preparation_api import _configured_server
from tests.api.test_saved_revision_history_api import _request
from tests.support.fax_reference import (
    FAX_REFERENCE_V1_SOURCE_TREE_HASH,
    compute_source_tree_hash,
    copy_reference_source,
    fax_finals_plan,
    fax_opening_plan,
)

pytestmark = pytest.mark.pr_critical


def _check_exact_schedule(projection, clock, finals):
    path = Path(__file__).resolve().parents[1] / "support/fax_reference_finals_editions_v1.json"
    expected = json.loads(path.read_text(encoding="utf-8"))
    events = projection.calendar.events
    assert len(events) == len({e.event_id for e in events}) == 80
    assert all(e.tour_level == "WORLD_TOUR" and e.points_table_complete for e in events)
    assert all(e.calendar_fingerprint == projection.calendar.metadata.build_fingerprint for e in events)
    assert {e.season_week for e in events} == set(range(1, 62))
    assert {e.event_id for e in events if e.season_week == 1} == set(fax_opening_plan()["edition_ids"])
    assert clock.label(0) == projection.season
    actual = [
        {"edition_id": e.event_id, "week": e.end_season_week}
        for e in sorted(events, key=lambda e: (e.end_season_week, e.event_id))
    ]
    assert expected == {
        "weeks_per_season": clock.weeks_per_year,
        "seasons": [{"season_label": projection.season, "editions": actual}],
    }
    (event,) = [e for e in events if e.category == "FINALS"]
    assert event.event_id == finals["finals_event_id"]
    assert event.event_level_overrides["fax_reference_finals"] == finals
    notice = canonical_announcement_week(SimpleNamespace(source_event=event, calendar=clock))
    assert notice == RunWeekPosition(calendar=clock, season_index=0, week=60)
    assert (event.season_week, event.calendar_year, event.year_week) == (61, 2001, 36)
    assert (event.main_draw_size, event.seeds_count, event.qualification_draw_size) == (8, 2, 0)
    assert not (event.wild_cards or event.qualifier_spots or event.byes)
    validate_ranked_publication_week(
        RunWeekPosition(calendar=clock, season_index=0, week=event.end_season_week)
    )
    publication = clock.advance_weeks(0, event.end_season_week, 1)
    assert (publication.season_index, publication.season_week) == (1, 1)
    assert (publication.calendar_year, publication.year_week) == (2001, 37)
    assert event.ranking_points_table == finals["ranking_points_table"]
    assert set(event.required_ranking_point_stages) == set(event.ranking_points_table)


def _check_no_early_qualification(branch, plan, db_path):
    before = _dump(db_path)
    race = branch + "/finals-race/0"
    field = branch + "/finals-participants/0"
    code, missing = _request("POST", race + "/configuration", {
        "finals_event_id": plan["finals_event_id"], "best_n": plan["race_best_n"],
        "eligible_categories": plan["eligible_categories"],
        "cutoff_week": {"season_index": 0, "week": plan["cutoff_week"]},
        "command_id": "no-future-publication",
    })
    assert code == 409 and "published Official Ranking" in missing["detail"]["message"], missing
    code, denied = _request("POST", field + "/configuration", {
        "direct_entry_event_ids": plan["direct_entry_event_ids"], "command_id": "no-early-field",
    })
    assert code == 409 and "Race authority" in denied["detail"]["message"], denied
    for url in (race, field):
        assert _request("POST", url + "/snapshot")[0] == 409
        code, current = _request("GET", url)
        assert code == 200 and current["configuration"] is None and current["snapshot"] is None
    assert _dump(db_path) == before


@pytest.mark.parametrize("with_opening", [True, False])
def test_fax_finals_copy_binds_the_exact_season_before_race_and_reopens(tmp_path, with_opening):
    source = copy_reference_source(
        repository_root=Path(__file__).resolve().parents[2],
        destination=tmp_path / "world-packages/official_fax_world",
    )
    path = tmp_path / "fax-finals.db"
    db = f"sqlite:///{path}"
    points = tmp_path / "fax-test-points-v1.json"
    plan = fax_finals_plan()
    with _configured_server(db, source.root.parent, points) as server:
        configure_fax_test_points(server, tmp_path)
        base = server.base_url + "/run-containers/pre-alpha/fax-reference"
        request = {
            "display_name": "FAX Finals test", "world_package_id": source.world_id,
            "seed": 200001, "target_pool_size": 1000,
        }
        if with_opening:
            request["opening_plan"] = fax_opening_plan()
        code, original = _request("POST", base + "/preview", request)
        assert code == 200 and "finals_plan" not in original["request"], original
        code, review = _request("POST", base + "/preview", {**request, "finals_plan": plan})
        assert code == 200 and review["ready_to_materialize"], review
        assert review["request"]["finals_plan"] == plan
        assert review["world_source_fingerprint"] == original["world_source_fingerprint"]
        assert review["calendar_source_fingerprint"] != original["calendar_source_fingerprint"]
        for replacement in (
            original["request"], {**request, "finals_plan": {**plan, "race_best_n": 12}},
        ):
            code, stale = _request("POST", base + "/materialize", {
                "request": replacement, "expected_preview_fingerprint": canonical_hash(review),
            })
            assert code == 409 and "changed since review" in stale["detail"]["message"], stale
        assert server.app.state.runtime.repository.list_run_containers() == []
        code, created = _request("POST", base + "/materialize", {
            "request": review["request"], "expected_preview_fingerprint": canonical_hash(review),
        })
        assert code == 201, created
        profile = created["acceptance_profile"]
        assert profile["initial_player_count"] == 1000 and profile["world_tour_edition_count"] == 80
        assert not profile["ready_for_long_acceptance"]
        assert "FAX_FINALS_PLANNED" in {i["code"] for i in profile["issues"]}
        expected = {"FAX_FINALS_MAIN_ONLY_UNSUPPORTED"}
        if with_opening:
            expected.add("FAX_PRESTART_EVIDENCE_REQUIRED")
        assert {i["code"] for i in profile["issues"] if i["severity"] == "error"} == expected
        branch = f"/admin/runs/{created['run_id']}/branches/{created['branch_id']}"
        _check_no_early_qualification(server.base_url + branch, plan, path)

    with _configured_server(db, source.root.parent, points) as reopened:
        repo = reopened.app.state.runtime.repository
        saved_id = created["saved_revision_id"]
        assert repo.get_branch_revision_state(branch_id=created["branch_id"]).saved_head_revision_id == saved_id
        assert repo.verify_branch_saved_revision_hash(revision_id=saved_id)
        saved = repo.get_branch_saved_revision(revision_id=saved_id)
        state = load_saved_run_package_state(
            saved.payload, run_id=created["run_id"], branch_id=created["branch_id"],
        )
        package_id = profile["calendar_package_id"]
        (version,) = [v for v in state.package_versions if v.package_id == package_id]
        assert version.provenance["fax_reference_finals"] == plan
        assert version.provenance.get("fax_reference_opening") == request.get("opening_plan")
        assert version.source_fingerprint == review["calendar_source_fingerprint"]
        projection = CalendarPackageRunAdapter.project_calendar(state, package_id=package_id)
        clock = RunCalendar.from_metadata(saved.payload["run"]["run_calendar"])
        _check_exact_schedule(projection, clock, plan)
        if with_opening:
            _check_notice_source(saved.payload, created, projection.calendar.events)
        url = reopened.base_url + branch
        assert _request("GET", url + "/authoritative-simulation/pre-alpha/fax-acceptance-profile") == (200, profile)
        before = _dump(path)
        standings = url + "/finals-race/0/fax-standings"
        assert _request("GET", standings + "?week=1")[0] == 422
        params = f"?expected_revision_id={saved_id}&week=1"
        assert _request("GET", url + "/finals-race/1/fax-standings" + params)[0] == 409
        # The Calendar alone cannot be used to manufacture a native publication.
        code, error = _request("GET", standings + params)
        assert code == 409, error
        assert _dump(path) == before
        _check_no_early_qualification(url, plan, path)
        assert repo.get_branch_saved_revision(revision_id=saved_id) == saved
    assert compute_source_tree_hash(source.root) == FAX_REFERENCE_V1_SOURCE_TREE_HASH


def _check_notice_source(payload, created, events):
    """Project the notice from the reopened Calendar with an isolated target clock."""
    from beta_engine.application.fax_finals_notice import publish_finals_notice
    from beta_engine.application.pre_alpha_fax_reference_finals import FaxReferenceFinalsPlan

    target = FaxReferenceFinalsPlan.planned_announcement()
    tour = SimpleNamespace(
        run_id=created["run_id"], branch_id=created["branch_id"],
        opening_finals_race=SimpleNamespace(best_n=15), transitions=(), editions=(),
    )
    event = next(e for e in events if e.category == "FINALS")
    public = {"announced_edition_ids": ["other"]}
    for week in (59, 61):
        publish_finals_notice(tour, payload, target.model_copy(update={"week": week}), public)
        assert public == {"announced_edition_ids": ["other"]}
    publish_finals_notice(tour, payload, target, public)
    assert public["announced_edition_ids"] == ["other", event.event_id]
    assert public["fax_finals_notice"] == {
        "edition_id": event.event_id, "name": event.event_name,
        "season_index": 0, "play_week": 61,
        "source_event_fingerprint": canonical_hash(event.model_dump(mode="json")),
    }
    tour.transitions = (SimpleNamespace(public_event=public),)
    with pytest.raises(ValueError, match="Duplicate"):
        publish_finals_notice(tour, payload, target, {"announced_edition_ids": []})
