from __future__ import annotations

from types import SimpleNamespace

import pytest

from beta_engine.application.pre_alpha_fax_current_entry_decisions import (
    PreAlphaFaxCurrentEntryDecisionApplyRequest,
    PreAlphaFaxCurrentEntryDecisionService,
)
from beta_engine.domain.rankings.official import RankingWeek


pytestmark = pytest.mark.pr_critical


class _SessionContext:
    def __enter__(self):
        return object()

    def __exit__(self, exc_type, exc, tb):
        return None


class _Driver:
    def __init__(self):
        self.factory = lambda: _SessionContext()
        self.preview_calls = []
        self.commit_calls = []
        self.persisted = False

    def position(self, *, run_id: str, branch_id: str):
        return SimpleNamespace(
            current_slot_kind="entry",
            slot_ordinal=7,
            current_week=RankingWeek(season_index=0, week=1),
            position_fingerprint="a" * 64,
        )

    def preview_entry_decision_slot(self, **kwargs):
        self.preview_calls.append(kwargs)
        return {
            "expected_revision_id": "revision-1",
            "entry_batch_fingerprint": "b" * 64,
            "application_decisions_fingerprint": "c" * 64,
            "slot_fingerprint": "d" * 64,
            "decision_count": 42,
            "persisted": self.persisted,
        }

    def commit_entry_decision_slot(self, command):
        self.commit_calls.append(command)
        self.persisted = True
        return {
            "decision_count": 42,
            "slot_fingerprint": "d" * 64,
            "adoption": "committed",
        }


@pytest.mark.parametrize("initial", [False, True])
def test_current_entry_bootstrap_uses_authoritative_position_slot_and_stops_at_validation(
    monkeypatch, initial,
) -> None:
    import beta_engine.application.pre_alpha_fax_current_entry_decisions as module

    monkeypatch.setattr(module, "get_run_package_state", lambda *args, **kwargs: SimpleNamespace(package_versions=()))
    monkeypatch.setattr(
        module.CalendarPackageRunAdapter,
        "project_calendar",
        staticmethod(
            lambda *args, **kwargs: SimpleNamespace(
                calendar=SimpleNamespace(
                    events=[
                        SimpleNamespace(
                            event_id="event-b",
                            season_week=1,
                            tour_level="WORLD_TOUR",
                        ),
                        SimpleNamespace(
                            event_id="event-a",
                            season_week=1,
                            tour_level="WORLD_TOUR",
                        ),
                        SimpleNamespace(
                            event_id="lower",
                            season_week=1,
                            tour_level="ELITE_TOUR",
                        ),
                    ]
                )
            )
        ),
    )
    driver = _Driver()
    ordinal = 7
    if initial:
        ordinal = 1
        driver.position = lambda **kwargs: SimpleNamespace(
            current_slot_kind=None, current_slot_id=None, slot_ordinal=None,
            current_week=RankingWeek(season_index=0, week=1),
            position_fingerprint="a" * 64, unresolved_group_ids=(),
            eligible_match_ids=(), blocked_match_ids=(), current_slot_complete=True,
            supported_tournament_complete=False, week_ready_for_transition=False,
            terminal_sporting_fingerprint=None, transition_blockers=("week_schedule_missing",),
        )
        driver._schedule = lambda *args: None
        driver._entry_slot_ordinals = lambda *args: ()
        driver._wc_slot_ordinals = lambda *args: ()
    service = PreAlphaFaxCurrentEntryDecisionService(driver)

    preview = service.preview(run_id="run", branch_id="branch", seed=9001)
    assert preview.decision_slot_ordinal == ordinal
    assert preview.event_ids == ("event-a", "event-b")
    assert preview.decision_count == 42
    assert driver.preview_calls[0]["decision_slot_ordinal"] == ordinal
    assert driver.preview_calls[0]["event_ids"] == ("event-a", "event-b")

    applied = service.apply(
        run_id="run",
        branch_id="branch",
        seed=9001,
        request=PreAlphaFaxCurrentEntryDecisionApplyRequest(
            command_id="fax-entry-slot-1",
            expected_preview_fingerprint=preview.preview_fingerprint,
        ),
    )
    assert applied.adoption == "committed"
    assert applied.validation_required is True
    assert applied.validation_policy_status == "automatic_policy_unresolved"
    assert driver.commit_calls[0].decision_slot_ordinal == ordinal
    assert driver.commit_calls[0].expected_position_fingerprint == "a" * 64
    assert driver.commit_calls[0].event_ids == ("event-a", "event-b")

    replay_preview = service.preview(run_id="run", branch_id="branch", seed=9001)
    assert replay_preview.persisted is True
    assert replay_preview.preview_fingerprint == preview.preview_fingerprint


def test_current_entry_bootstrap_refuses_non_entry_position() -> None:
    driver = _Driver()
    driver.position = lambda **kwargs: SimpleNamespace(
        current_slot_kind="match",
        slot_ordinal=3,
        current_week=RankingWeek(season_index=0, week=1),
        position_fingerprint="a" * 64,
    )
    service = PreAlphaFaxCurrentEntryDecisionService(driver)

    with pytest.raises(ValueError, match="current authoritative slot to be Entry"):
        service.preview(run_id="run", branch_id="branch")


@pytest.mark.parametrize("event_id", ["FAX-ACCEPT-WT-FINALS", "renamed-finals"])
def test_w61_finals_never_reach_ordinary_entry_preview_or_commit(monkeypatch, event_id):
    import beta_engine.application.pre_alpha_fax_current_entry_decisions as module

    event = SimpleNamespace(
        season_week=61, event_id=event_id, category="FINALS", tour_level="WORLD_TOUR",
    )
    projection = SimpleNamespace(calendar=SimpleNamespace(events=(event,)))
    monkeypatch.setattr(module, "get_run_package_state", lambda *a, **kw: SimpleNamespace(package_versions=()))
    monkeypatch.setattr(
        module.CalendarPackageRunAdapter, "project_calendar",
        staticmethod(lambda *a, **kw: projection),
    )
    driver = _Driver()
    position = driver.position(run_id="run", branch_id="branch")
    position.current_week = RankingWeek(season_index=0, week=61)
    driver.position = lambda **kwargs: position
    service = PreAlphaFaxCurrentEntryDecisionService(driver)
    with pytest.raises(ValueError, match="FAX_FINALS_RACE_REQUIRED"):
        service.preview(run_id="run", branch_id="branch")
    with pytest.raises(ValueError, match="FAX_FINALS_RACE_REQUIRED"):
        service.apply(
            run_id="run", branch_id="branch",
            request=PreAlphaFaxCurrentEntryDecisionApplyRequest(
                command_id="ordinary-entry-denied", expected_preview_fingerprint="e" * 64,
            ),
        )
    assert driver.preview_calls == driver.commit_calls == []
    assert not driver.persisted
