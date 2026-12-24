"""Existing legacy slot and application-trigger policy, with explicit Saved windows."""

import pytest
from test_authoritative_simulation_api import _install_owned_state, _server_state

from beta_engine.application.automatic_entry_validation import freeze_current_context
from beta_engine.domain.tournaments.run_entry_decision_slot import (
    EntryDecisionEvidence,
    RunEntryDecisionSlotAuthority,
)
from beta_engine.infrastructure.db.player_lifecycle_state import get_lifecycle
from beta_engine.infrastructure.db.run_entry_decision_slots import (
    RunEntryDecisionSlotStore,
)
from tests.api.test_prestart_entry import dump
from tests.api.test_run_edition_entry_timing_api import EVENT, setup, stage_plan, timing
from tests.api.test_saved_revision_history_api import _request

pytestmark = pytest.mark.pr_critical


def _commit_timing(server, scope, entry, save):
    from beta_engine.application.run_package_service import RunPackageService
    from beta_engine.domain.calendar.prestart_week import entry_position
    from beta_engine.domain.calendar.run_calendar import RunCalendar

    service = RunPackageService(server.app.state.runtime.repository)
    state = service.get(**scope)
    event = next(e for e in state.entities if e.source_entity_id == EVENT)
    payload = event.payload
    version = state.fingerprint
    payload["event_level_overrides"]["native_announcement_week"] = entry_position(
        RunCalendar.fax_default(), 11
    ).model_dump(mode="json")
    service.edit_entity(
        **scope,
        run_local_id=event.run_local_id,
        payload=payload,
        expected_draft_version=1,
        expected_state_fingerprint=version,
    )
    staged = stage_plan(server, entry, timing())
    code, response = _request(
        "POST", save, {"expected_draft_version": staged["draft_version"]}
    )
    assert code == 201, response
    revision = response["saved_revision"]["revision_id"]
    return revision


def _freeze_slot(server, package, rid, bid):
    package.season_week = 13
    week = _install_owned_state(server, package, rid, bid)
    scope = {"run_id": rid, "branch_id": bid}
    with server.app.state.runtime.repository._session_factory.begin() as session:
        life = get_lifecycle(session, week=week, **scope)
        assert not life.policy.requires_turn_pro
        decisions = tuple(
            EntryDecisionEvidence(
                event_id=EVENT,
                player_id=p.player_id,
                target="MAIN" if i == 0 else "QUALIFICATION",
                source_decision_fingerprint=str(i) * 64,
            )
            for i, p in enumerate(life.players[:2])
        )
        slot = RunEntryDecisionSlotAuthority(
            **scope,
            week=week,
            decision_slot_ordinal=1,
            source_entry_batch_fingerprint="a" * 64,
            source_application_decisions_fingerprint="b" * 64,
            source_active_players_fingerprint="d" * 64,
            decisions=decisions,
        )
        RunEntryDecisionSlotStore(session).append(
            freeze_current_context(session, slot)
        )
    return week


def test_legacy_recorded_policy_and_immutable_windows(tmp_path):
    server, package = _server_state(tmp_path)
    path = tmp_path / "api.sqlite"
    with server:
        rid, bid, root, entry, save = setup(server)
        scope = {"run_id": rid, "branch_id": bid}
        revision = _commit_timing(server, scope, entry, save)
        week = _freeze_slot(server, package, rid, bid)
        url = (
            root.removesuffix("/packages")
            + "/authoritative-simulation/entry-decision-slot/validation/automatic/"
        )
        before = dump(path)
        req = {
            "expected_week": week.model_dump(mode="json"),
            "expected_revision_id": revision,
            "decision_slot_ordinal": 1,
        }
        code, view = _request("POST", url + "preview", req)
        assert code == 200, view
        assert dump(path) == before
        assert [v["outcome"] for v in view["validations"]] == ["valid", "invalid"]
        commit = req | {
            "expected_" + k: view[k]
            for k in (
                "entry_slot_fingerprint",
                "position_fingerprint",
                "validation_fingerprint",
            )
        }
        code, response = _request("POST", url + "commit", commit)
        assert code == 200 and response["valid_submission_count"] == 1, response
        assert len(response["first_tour_entry_trigger_fingerprints"]) == 1
