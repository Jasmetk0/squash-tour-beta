"""Read-only reproduction for 0cd7334f. Characterize the adapter, not a game rule."""

from beta_engine.core import DeterministicRng
from beta_engine.domain.matches import MatchContext, MatchEngine, MatchParticipantContext
from beta_engine.domain.players import HiddenCareerTraits
from beta_engine.domain.players.attribute_catalog import CANONICAL_PLAYER_ATTRIBUTES
from beta_engine.domain.players.sporting import PlayerSportingRecord
from beta_engine.domain.simulation_slots import (
    CanonicalMatchInputProjectionPolicy,
    project_player,
    projected_engine_player,
)


def participant(player_id, changes):
    record = PlayerSportingRecord(
        player_id=player_id,
        attributes=tuple((name, changes.get(name, 100)) for name in CANONICAL_PLAYER_ATTRIBUTES),
        potential_ovr=150, potential_identity="potential", potential_provenance="test",
        development_timing="Standard", current_form=100, long_term_form_norm=100,
        match_sharpness=50, long_term_fatigue=0,
    )
    projection = project_player(
        record, policy=CanonicalMatchInputProjectionPolicy(),
        source_sporting_fingerprint="fixture", profile_source_fingerprint="profile",
        profile_provenance="owned", age=25, name=player_id, nationality="CZE",
        play_style="attacking", archetype="power",
        hidden_career_traits=HiddenCareerTraits(
            potential_ceiling=99, growth_curve="Standard", professionalism=0.5,
            ambition=0.5, travel_tolerance=0.5, schedule_aggression=0.5,
            injury_proneness=0.1, resilience=0.5,
        ),
    )
    return projection, MatchParticipantContext(
        player=projected_engine_player(projection),
        form_modifier=projection.form_modifier,
        sharpness_modifier=projection.sharpness_modifier,
        fatigue_modifier=projection.fatigue_modifier,
    )


def play(a, b):
    match = MatchContext(match_id="projection-check", player_a=a, player_b=b, best_of=3)
    result = MatchEngine(rng=DeterministicRng(777)).simulate(match, log_anchor_hash="c" * 64)
    assert result.rally_log is not None and result.rally_log.events
    return result.model_dump(mode="json")


def main():
    first, a = participant("A", {"Forehand": 200, "Drop Shot": 0})
    second, swapped = participant("A", {"Forehand": 0, "Drop Shot": 200})
    _, different = participant("A", {"Forehand": 200, "Footwork": 0})
    _, b = participant("B", {})
    assert first.canonical_attributes != second.canonical_attributes
    assert first.fingerprint != second.fingerprint
    assert a != different, "cross-group control should alter the projected input"
    one, two = play(a, b), play(swapped, b)
    print("equal participant contexts", a == swapped)
    print("equal complete standalone results", one == two)
    print("rally counts", len(one["rally_log"]["events"]), len(two["rally_log"]["events"]))


if __name__ == "__main__":
    main()
