from __future__ import annotations

from types import SimpleNamespace

import pytest

from beta_engine.application.pre_alpha_fax_acceptance_profile import (
    FAX_ACCEPTANCE_MIN_INITIAL_PLAYERS,
    FAX_ACCEPTANCE_WORLD_TOUR_EDITIONS,
    PreAlphaFaxAcceptanceProfileService,
)
from beta_engine.domain.tournaments.models import SeasonCalendarEvent


@pytest.fixture(autouse=True)
def isolate_saved_authority_for_profile_decision_contracts(monkeypatch):
    # This module mocks persistence; actual Saved proof is exercised by API tests.
    monkeypatch.setattr("beta_engine.application.pre_alpha_fax_acceptance_profile._saved_inputs_match", lambda *a, **kw: True)


class _Session:
    def __init__(self, run, branch):
        self.run = run
        self.branch = branch
        self.draft = SimpleNamespace(run_id="run", status="clean", change_count=0, base_revision_id="saved")

    def execute(self, statement):
        pass

    def scalar(self, statement):
        return self.draft

    def get(self, model, key):
        name = model.__name__
        if name == "RunContainerModel":
            return self.run if key == self.run.run_id else None
        if name == "RunBranchModel":
            return self.branch if key == self.branch.branch_id else None
        raise AssertionError(name)


class _SessionContext:
    def __init__(self, session):
        self.session = session

    def __enter__(self):
        return self.session

    def __exit__(self, exc_type, exc, tb):
        return None


def _service():
    run = SimpleNamespace(
        run_id="run",
        read_only=False,
        timeline_start_season=2000,
        timeline_end_season=2049,
    )
    branch = SimpleNamespace(branch_id="branch", run_id="run", status="active", read_only=False, saved_head_revision_id="saved")
    return PreAlphaFaxAcceptanceProfileService(
        lambda: _SessionContext(_Session(run, branch))
    )


def _calendar(world_count: int, lower_count: int = 0):
    events = [
        SeasonCalendarEvent(
            event_id=f"WT-{index}", season="2000/2001", season_week=1, template_id="test",
            category="TEST", tour_level="WORLD_TOUR", host_country="CZE", region="EUROPE",
            ranking_status="unranked", ranking_configuration_legacy=False,
        )
        for index in range(world_count)
    ] + [
        SimpleNamespace(tour_level="ELITE_TOUR")
        for _ in range(lower_count)
    ]
    return SimpleNamespace(
        run_package_state_fingerprint="a" * 64,
        content_fingerprint="b" * 64,
        calendar=SimpleNamespace(events=events),
    )


@pytest.mark.pr_critical
def test_fax_acceptance_profile_passes_decided_master_v72_scale(monkeypatch) -> None:
    import beta_engine.application.pre_alpha_fax_acceptance_profile as module

    world = SimpleNamespace(
        players=tuple(object() for _ in range(FAX_ACCEPTANCE_MIN_INITIAL_PLAYERS)),
        fingerprint="c" * 64,
        world_package_id="official_fax_world",
    )
    monkeypatch.setattr(module, "get_initial_world", lambda *args, **kwargs: world)
    monkeypatch.setattr(module, "get_run_package_state", lambda *args, **kwargs: SimpleNamespace(package_versions=()))
    monkeypatch.setattr(
        module.CalendarPackageRunAdapter,
        "project_calendar",
        staticmethod(
            lambda *args, **kwargs: _calendar(
                FAX_ACCEPTANCE_WORLD_TOUR_EDITIONS,
                lower_count=12,
            )
        ),
    )

    profile = _service().inspect(run_id="run", branch_id="branch")

    assert profile.ready_for_long_acceptance is True
    assert profile.timeline_season_count == 50
    assert profile.initial_player_count == 1000
    assert profile.world_tour_edition_count == 80
    assert profile.lower_tour_edition_count == 12
    assert not any(issue.code.startswith("FAX_FINALS_") for issue in profile.issues)
    assert [
        issue.code for issue in profile.issues if issue.severity == "error"
    ] == []
    assert len(profile.profile_fingerprint) == 64


def test_fax_acceptance_profile_reports_all_scale_blockers(monkeypatch) -> None:
    import beta_engine.application.pre_alpha_fax_acceptance_profile as module

    world = SimpleNamespace(
        players=tuple(object() for _ in range(999)),
        fingerprint="d" * 64,
        world_package_id="official_fax_world",
    )
    monkeypatch.setattr(module, "get_initial_world", lambda *args, **kwargs: world)
    monkeypatch.setattr(module, "get_run_package_state", lambda *args, **kwargs: SimpleNamespace(package_versions=()))
    monkeypatch.setattr(
        module.CalendarPackageRunAdapter,
        "project_calendar",
        staticmethod(lambda *args, **kwargs: _calendar(79)),
    )

    profile = _service().inspect(run_id="run", branch_id="branch")

    assert profile.ready_for_long_acceptance is False
    assert {
        issue.code for issue in profile.issues if issue.severity == "error"
    } == {
        "FAX_ACCEPTANCE_INITIAL_PLAYER_COUNT_LOW",
        "FAX_ACCEPTANCE_WORLD_TOUR_EDITION_COUNT",
    }


def test_fax_acceptance_profile_requires_run_owned_calendar(monkeypatch) -> None:
    import beta_engine.application.pre_alpha_fax_acceptance_profile as module

    monkeypatch.setattr(module, "get_initial_world", lambda *args, **kwargs: None)
    monkeypatch.setattr(module, "get_run_package_state", lambda *args, **kwargs: None)

    profile = _service().inspect(run_id="run", branch_id="branch")

    assert profile.ready_for_long_acceptance is False
    assert {
        issue.code for issue in profile.issues if issue.severity == "error"
    } == {
        "FAX_ACCEPTANCE_INITIAL_WORLD_MISSING",
        "FAX_ACCEPTANCE_CALENDAR_PACKAGE_MISSING",
    }


@pytest.mark.pr_critical
@pytest.mark.parametrize("damage", ["calendar", "absent", "negative", "boolean", "explicit_zero"])
def test_fax_scale_does_not_hide_incomplete_ranking_points(monkeypatch, tmp_path, damage):
    import beta_engine.application.pre_alpha_fax_acceptance_profile as module

    world = SimpleNamespace(
        players=tuple(object() for _ in range(1000)), fingerprint="c" * 64,
        world_package_id="official_fax_world",
    )
    calendar = _calendar(80)
    if damage == "calendar":
        calendar.calendar.events[0] = SeasonCalendarEvent.model_validate({
            **calendar.calendar.events[0].model_dump(mode="json"),
            "ranking_status": "ranked", "main_draw_size": 8,
        })
    else:
        from tests.application.test_pre_alpha_fax_acceptance_calendar_source import _source

        gold = _source(tmp_path).build_calendar().events[0]
        table = {stage: 0 for stage in gold.required_ranking_point_stages}
        assert "round_of_32" not in table
        if damage != "absent":
            table["round_of_32"] = {"negative": -1, "boolean": False, "explicit_zero": 0}[damage]
        event = gold.model_copy(update={"ranking_points_table": table})
        assert event.points_table_complete
        calendar.calendar.events[0] = event
    monkeypatch.setattr(module, "get_initial_world", lambda *a, **kw: world)
    monkeypatch.setattr(module, "get_run_package_state", lambda *a, **kw: SimpleNamespace(package_versions=()))
    monkeypatch.setattr(module.CalendarPackageRunAdapter, "project_calendar", staticmethod(lambda *a, **kw: calendar))

    profile = _service().inspect(run_id="run", branch_id="branch")
    assert profile.initial_player_count == 1000
    assert profile.world_tour_edition_count == 80
    if damage == "explicit_zero":
        assert profile.ready_for_long_acceptance
        return
    assert not profile.ready_for_long_acceptance
    assert [issue.code for issue in profile.issues if issue.severity == "error"] == [
        "FAX_ACCEPTANCE_RANKING_POINTS_INCOMPLETE"
    ]


@pytest.mark.parametrize("damage", ["read_only", "dirty", "stale", "missing", "foreign", "pending_changes"])
def test_prepared_scale_requires_writable_saved_context(monkeypatch, damage):
    import beta_engine.application.pre_alpha_fax_acceptance_profile as module
    service = _service()
    session = service._session_factory().session
    service._session_factory = lambda: _SessionContext(session)
    if damage == "read_only": session.branch.read_only = True
    elif damage == "dirty": session.draft.status = "dirty"
    elif damage == "stale": session.draft.base_revision_id = "old"
    elif damage == "missing": session.draft = None
    elif damage == "foreign": session.draft.run_id = "foreign"
    else: session.draft.change_count = 1
    monkeypatch.setattr(module, "get_initial_world", lambda *a, **kw: SimpleNamespace(players=tuple(range(1000)), fingerprint="c"*64, world_package_id="fax"))
    monkeypatch.setattr(module, "get_run_package_state", lambda *a, **kw: SimpleNamespace(package_versions=()))
    monkeypatch.setattr(module.CalendarPackageRunAdapter, "project_calendar", staticmethod(lambda *a, **kw: _calendar(80)))
    profile = service.inspect(run_id="run", branch_id="branch")
    assert not profile.ready_for_long_acceptance
    assert [i.code for i in profile.issues if i.severity == "error"] == [
        "FAX_ACCEPTANCE_BRANCH_READ_ONLY" if damage == "read_only" else "FAX_ACCEPTANCE_SAVED_DRAFT_REQUIRED"
    ]
