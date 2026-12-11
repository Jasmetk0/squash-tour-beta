from __future__ import annotations

import json

import pytest
from pydantic import ValidationError

from beta_engine.application.match_return_footwork_experiment import (
    ReturnFootworkReplayInput,
)
from beta_engine.core import DeterministicRng
from beta_engine.domain.matches.formats import EffectiveMatchFormatSnapshot, MatchFormat
from beta_engine.domain.matches.inputs import MatchInputSnapshot
from beta_engine.domain.matches.match_engine import MatchEngine
from beta_engine.domain.matches.models import MatchContext, MatchParticipantContext
from beta_engine.domain.matches.rallies import RallyControlState
from beta_engine.domain.players.attribute_catalog import CANONICAL_PLAYER_ATTRIBUTES
from beta_engine.domain.players.sporting import PlayerSportingRecord
from beta_engine.domain.rankings.official import RankingWeek
from beta_engine.domain.simulation_slots import (
    AuthoritativeMatchInput,
    CanonicalMatchInputProjectionPolicy,
    CanonicalPlayerMatchProjection,
    project_player,
    projected_engine_player,
)


pytestmark = pytest.mark.pr_critical


def _projection(player_id: str, *, footwork: int) -> CanonicalPlayerMatchProjection:
    # Preserve the Move average (and thus all seven aggregate engine skills).
    changed = {"Footwork": footwork, "Court Dominance": 200 - footwork}
    return project_player(
        PlayerSportingRecord(
            player_id=player_id,
            attributes=tuple(
                (name, changed.get(name, 100)) for name in CANONICAL_PLAYER_ATTRIBUTES
            ),
            potential_ovr=130,
            potential_identity="test-potential",
            potential_provenance="test-fixture",
            development_timing="Standard",
            current_form=100,
            long_term_form_norm=100,
            match_sharpness=50,
            long_term_fatigue=0,
        ),
        source_sporting_fingerprint="slot-start",
        policy=CanonicalMatchInputProjectionPolicy(),
        profile_source_fingerprint="profile",
        profile_provenance="test-fixture",
        age=25,
        name=player_id,
        nationality="TST",
        play_style="tempo-controller",
        archetype="all-court tactician",
        hidden_career_traits=None,
    )


def _source(
    *, seed: int = 401, footwork_a: int = 100, footwork_b: int = 100
) -> AuthoritativeMatchInput:
    player_a = _projection("A", footwork=footwork_a)
    player_b = _projection("B", footwork=footwork_b)
    context = MatchContext(
        match_id="return-footwork",
        player_a=MatchParticipantContext(player=projected_engine_player(player_a)),
        player_b=MatchParticipantContext(player=projected_engine_player(player_b)),
        best_of=1,
        games_to=3,
        win_by=1,
    )
    return AuthoritativeMatchInput(
        run_id="run",
        branch_id="branch",
        week=RankingWeek(season_index=0, week=1),
        slot_id="slot",
        slot_start_fingerprint="slot-start",
        group_id="group",
        event_id="event",
        match_id=context.match_id,
        player_projections=(player_a, player_b),
        engine_input=MatchInputSnapshot.create(
            context=context,
            effective_match_format=EffectiveMatchFormatSnapshot.create(
                format=MatchFormat(best_of=1, games_to=3, win_by=1),
                source_scope="round_override",
                source_key="test-format",
            ),
            simulation_seed=seed,
            match_engine_version="match_engine_v11",
        ),
    )


def test_control_reproduces_native_result_and_active_replay_round_trips() -> None:
    source = _source(footwork_a=200, footwork_b=0)
    native = source.engine_input
    native_result = MatchEngine(rng=DeterministicRng(native.simulation_seed)).simulate(
        native.context,
        log_anchor_hash=native.snapshot_hash,
        effective_match_timing=native.effective_match_timing,
        effective_match_stamina=native.effective_match_stamina,
        rally_calibration_profile=native.rally_calibration_profile,
        effective_match_gameplans=native.effective_match_gameplans,
        effective_rally_rules=native.effective_rally_rules,
        effective_match_health=native.effective_match_health,
    )
    control = ReturnFootworkReplayInput.create(source, blend_basis_points=0)
    assert control.replay().model_dump_json() == native_result.model_dump_json()

    active = ReturnFootworkReplayInput.create(source, blend_basis_points=10_000)
    loaded = ReturnFootworkReplayInput.model_validate_json(active.model_dump_json())
    assert loaded.replay_hash != control.replay_hash
    active_result = loaded.replay()
    assert active_result.rally_log.events[0].previous_event_hash == loaded.replay_hash
    assert active_result.model_dump_json() == active.replay().model_dump_json()


@pytest.mark.parametrize(("server", "receiver"), (("A", "B"), ("B", "A")))
def test_footwork_improves_only_the_receiver_opening(
    server: str, receiver: str
) -> None:
    low = _source(footwork_a=0, footwork_b=0)
    higher = {
        "A": _source(footwork_a=200, footwork_b=0),
        "B": _source(footwork_a=0, footwork_b=200),
    }
    context = low.engine_input.context
    assert all(candidate.engine_input.context == context for candidate in higher.values())

    control_strength = {
        RallyControlState.STRONG_CONTROL_A: 2,
        RallyControlState.SLIGHT_CONTROL_A: 1,
        RallyControlState.NEUTRAL: 0,
        RallyControlState.SLIGHT_CONTROL_B: -1,
        RallyControlState.STRONG_CONTROL_B: -2,
    }

    def openings(source: AuthoritativeMatchInput) -> list[int]:
        experiment = ReturnFootworkReplayInput.create(source, blend_basis_points=10_000)
        settings = experiment.effective_experiment()
        states = (
            MatchEngine._opening_control_state(
                context=context,
                server_player_id=server,
                base_probability_player_a=0.5,
                rng=DeterministicRng(seed),
                return_footwork_experiment=settings,
            )
            for seed in range(32)
        )
        return [control_strength[state] for state in states]

    baseline = openings(low)
    assert openings(higher[server]) == baseline
    higher_receiver = openings(higher[receiver])
    direction = 1 if receiver == "A" else -1
    changes = [
        direction * (better - original)
        for better, original in zip(higher_receiver, baseline, strict=True)
    ]
    assert min(changes) >= 0
    assert max(changes) > 0


def test_full_match_applies_footwork_to_opening_trace_with_equal_legacy_inputs() -> None:
    observed_change = False
    for seed in range(16):
        low = ReturnFootworkReplayInput.create(
            _source(seed=seed, footwork_a=0, footwork_b=0),
            blend_basis_points=10_000,
        )
        high = ReturnFootworkReplayInput.create(
            _source(seed=seed, footwork_a=200, footwork_b=200),
            blend_basis_points=10_000,
        )
        assert low.source.engine_input.snapshot_hash == high.source.engine_input.snapshot_hash
        low_opening = low.replay().rally_log.events[0]
        high_opening = high.replay().rally_log.events[0]
        assert low_opening.serving_player_id == high_opening.serving_player_id
        assert low_opening.rally_seed == high_opening.rally_seed
        assert low_opening.control_trace is not None
        assert high_opening.control_trace is not None
        if low_opening.control_trace.opening_state != high_opening.control_trace.opening_state:
            observed_change = True
            break
    assert observed_change


def test_replay_rejects_tampering_and_inconsistent_capture() -> None:
    source = _source()
    replay = ReturnFootworkReplayInput.create(source, blend_basis_points=1_000)
    stale = replay.model_dump(mode="json")
    stale["blend_basis_points"] = 2_000
    with pytest.raises(ValidationError, match="replay hash mismatch"):
        ReturnFootworkReplayInput.model_validate_json(json.dumps(stale))

    first, second = source.player_projections
    wrong_scores = first.model_copy(
        update={"canonical_attributes": first.canonical_attributes[:-1]}
    )
    wrong_participant = first.model_copy(update={"form_modifier": 0.1})
    for invalid in (wrong_scores, wrong_participant):
        new_source = source.model_copy(update={"player_projections": (invalid, second)})
        with pytest.raises(ValidationError, match="return Footwork (requires|source differs)"):
            ReturnFootworkReplayInput.create(new_source, blend_basis_points=1_000)

    source.engine_input.context.player_a.player.movement = 85
    with pytest.raises(ValidationError, match="match input snapshot hash mismatch"):
        replay.replay()
