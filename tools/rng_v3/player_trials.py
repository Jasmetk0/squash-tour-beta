"""Small independent opening and weekly prospect exercises. No forced draws."""

from beta_engine.domain.players import turn_pro_model as pro
from beta_engine.domain.players.calendar_lifecycle import (
    CalendarPlayerLifecycleIdentity,
    CalendarPlayerLifecycleState,
    advance_calendar_lifecycle,
)
from beta_engine.domain.players.lifecycle import PlayerLifecyclePolicy
from tools.rng_v3.decision_edges import MODEL, ATTRS, _week

SEED = 55


def _prospect(index):
    player_id = f"p{index:02d}"
    observation = pro.perceive_self(
        policy=MODEL.perception,
        run_id="rng",
        player_id=player_id,
        attributes=tuple((a, v + index * 4) for a, v in ATTRS),
        seed=SEED,
        week_ordinal=0,
        ambition=0.7,
        professionalism=0.8,
    )
    return pro.TurnProCandidate(
        player_id=player_id,
        age=16 + index % 9,
        readiness=observation.readiness,
        observation=observation,
        home_opportunity=True,
    )


def _predecessor(width, candidates):
    people = tuple(
        CalendarPlayerLifecycleIdentity(
            player_id=c.player_id,
            birth_year=2030 - c.age,
            birth_year_week=1,
            age=c.age,
            source_generation_fingerprint="1" * 64,
        )
        for c in candidates
    )
    return CalendarPlayerLifecycleState(
        run_id="rng",
        branch_id="branch",
        week=_week(width, 1),
        players=people,
        source_initial_world_fingerprint="0" * 64,
        policy=PlayerLifecyclePolicy(
            policy_id="trial",
            automatic_retirement_age=40,
            provenance="synthetic",
            tour_entry_rule="turn_pro.v87",
        ),
    )


def exercise(width):
    candidates = tuple(_prospect(i) for i in range(16))
    opening = tuple(
        pro.InitialTurnProPlayer(
            player_id=c.player_id, age_weeks=c.age * width, strength=100 + 4 * i, observation=c.observation
        )
        for i, c in enumerate(candidates)
    )
    initial = pro.initial_professional_ids(
        run_id="rng", players=opening, policy=MODEL, seed=SEED, weeks_per_year=width
    )
    # Separate hypothetical cohort where all 16 are still amateurs in week 1.
    predecessor = _predecessor(width, candidates)
    target = _week(width, 2)
    decisions = pro.decide_turn_pro(
        predecessor=predecessor, target=target, candidates=candidates, policy=MODEL, seed=SEED
    )
    advanced = advance_calendar_lifecycle(predecessor, target, turn_pro=decisions)
    return {
        "opening": initial,
        "weekly": tuple(d.player_id for d in decisions),
        "chances": [pro.weekly_turn_pro_chance(MODEL, c, weeks_per_year=width).hex() for c in candidates],
        "observations": [c.observation.model_dump(mode="json") for c in candidates],
        "decisions": [d.model_dump(mode="json") for d in decisions],
        "lifecycle": advanced.fingerprint,
    }
