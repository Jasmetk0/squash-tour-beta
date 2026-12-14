"""Recheck signed reserve offers using the real SQLite Finals service."""

import json

import pytest

from beta_engine.application.finals_race_replacement import (
    FinalsReplacementDecisionCommand,
    FinalsReplacementPreviewCommand,
    WorldTourFinalsReplacementService,
)
from beta_engine.application.saved_fax_finals_replacements import verify_replacements
from beta_engine.domain.finals import WorldTourFinalsEffectiveParticipantState, WorldTourFinalsRaceSnapshot
from beta_engine.infrastructure.db.simulation_slot_state import COMPONENT_KEY, capture_saved_simulation_slots
from beta_engine.infrastructure.db.tournament_entry_field import TournamentEntryFieldStore
from tests.infrastructure.test_finals_entry_field_authority_bridge import database, install_selection


pytestmark = pytest.mark.pr_critical
OWNER = {"run_id": "run", "branch_id": "branch"}
KEY = dict(OWNER, target_season_index=0)


def _fill(service, withdrawn, expected, *, decline_first=False):
    prior = service.inspect(**KEY)
    common = dict(KEY, vacancy_id="vacancy-" + withdrawn)
    offer = service.preview(FinalsReplacementPreviewCommand(
        **common, withdrawn_player_id=withdrawn, withdrawal_reason="injury",
        expected_effective_state_fingerprint=prior.fingerprint if prior else None,
        command_id="preview-" + withdrawn,
    ))
    current = service.inspect(**KEY)
    request = dict(common, expected_effective_state_fingerprint=current.fingerprint)
    if decline_first:
        assert offer.offered_candidate_player_id == "p7"
        offer = service.decide(FinalsReplacementDecisionCommand(
            **request, expected_preview_fingerprint=offer.fingerprint,
            decision="decline", command_id="decline-" + withdrawn,
        ))
    assert offer.offered_candidate_player_id == expected
    accepted = service.decide(FinalsReplacementDecisionCommand(
        **request, expected_preview_fingerprint=offer.fingerprint,
        decision="accept", command_id="accept-" + withdrawn,
    ))
    assert accepted.status == "accepted"


@pytest.fixture
def saved_cascade(database):
    selection = install_selection(database, capacity=6, race_population=9)
    with database.begin() as session:
        TournamentEntryFieldStore(session).stage_initial_from_finals_participant_selection(
            **KEY, event_id="FINALS", command_id="entry",
        )
    service = WorldTourFinalsReplacementService(database)
    _fill(service, "p3", "p8", decline_first=True)
    # A previous decline is scoped to its vacancy. p7 may accept the next one.
    _fill(service, "p8", "p7")
    payload = {"content": {}}
    with database.begin() as session:
        capture_saved_simulation_slots(session, payload, **OWNER)
    component = payload["content"][COMPONENT_KEY]
    snapshot, = component["finals_race_snapshots"]
    race = WorldTourFinalsRaceSnapshot.model_validate_json(snapshot["payload_json"])
    states = tuple(
        WorldTourFinalsEffectiveParticipantState.model_validate_json(row["payload_json"])
        for row in sorted(component["finals_effective_states"], key=lambda row: row["sequence"])
    )
    assert states[-1].withdrawn_player_ids == ("p3", "p8")
    return race, selection, states, component["finals_replacement_authorities"]


def test_replay_cascade_and_decline_after_capture(saved_cascade):
    race, selection, states, offers = saved_cascade
    verify_replacements(race, selection, states, list(reversed(offers)))
    verify_replacements(race, selection, (), [])


@pytest.mark.parametrize("damage", ["early", "gap", "duplicate", "wrong-offer", "wrong-decline", "foreign"])
def test_accepted_last_offer_does_not_replace_complete_evidence(saved_cascade, damage):
    race, selection, states, offers = saved_cascade
    first = sorted((o for o in offers if o["vacancy_id"] == "vacancy-p3"), key=lambda o: o["sequence"])
    if damage == "early":
        offers.remove(first[-1])
    elif damage == "gap":
        offers.remove(first[1])
    elif damage == "duplicate":
        offers.append(first[0])
    elif damage == "foreign":
        race = race.model_copy(update={"branch_id": "other"})
    else:
        row = first[0 if damage == "wrong-offer" else 1]
        data = json.loads(row["payload_json"])
        if damage == "wrong-offer":
            data["offered_candidate_player_id"] = "p9"
        else:
            data["decisions"][0]["player_id"] = "p9"
        row["payload_json"] = json.dumps(data)
    with pytest.raises(ValueError):
        verify_replacements(race, selection, states, offers)
