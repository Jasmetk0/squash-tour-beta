"""Synthetic counterexamples for the W52 decision record. No imported results or policy defaults."""

import pytest

from beta_engine.domain.finals import (
    WorldTourFinalsRacePlayer,
    calculate_world_tour_finals_race,
    select_world_tour_finals_participants,
)
from beta_engine.domain.rankings.official import OfficialRankingPolicy
from beta_engine.domain.tournaments.award_template_period import AwardTemplatePeriod
from beta_engine.domain.tournaments.calendar_groups import group_point_policy
from beta_engine.domain.tournaments.calendar_tour import CalendarEditionAuthority
from beta_engine.domain.tournaments.configured_qmain import CATEGORY
from beta_engine.domain.tournaments.hybrid_ranking_policy_authority import hybrid_phase_point_components
from beta_engine.experiment_gen2.native_creation import _read_edition_document
from beta_engine.experiment_gen2.native_finals_admission import eligible_sources
from beta_engine.experiment_gen2.ordinary_template_package import compile_native_template_package
from tests.api.test_gen2_ordinary_template_finals import MIXED, _spec
from tests.api.test_gen2_ordinary_template_package import CLOCK, EVENT, SMALL, _request, _second, _selection, _source
from tests.domain.test_calendar_official_ranking import calc, r, w, z
from tests.domain.test_world_tour_finals_participant_selection import configuration
from tests.domain.test_world_tour_finals_race import result, source

pytestmark = pytest.mark.pr_critical


@pytest.mark.parametrize(("wins", "stage", "expected"), [
    (0, None, 0), (1, None, 7), (2, "semifinal", 14),
    (2, "finalist", 25), (2, "champion", 38), (3, "champion", 45),
])
def test_finals_compose_played_group_wins_with_one_cumulative_knockout_value(wins, stage, expected):
    # Synthetic increments. The authored champion stage must already
    # include the win in the semifinal, since KO is a single component.
    reservation = _spec(EVENT, 0, 11).model_copy(update={
        "group_win_points": 7, "knockout_points": {"semifinal": 0, "finalist": 11, "champion": 11 + 13},
    })
    edition = reservation.planned_edition(run_id="r", branch_id="b", command_id="schedule")
    authority = CalendarEditionAuthority(edition=edition, created_command_id="schedule", created_saved_head="creation")
    components = hybrid_phase_point_components(
        policy=group_point_policy(authority), played_group_wins=wins, knockout_reached_stage=stage,
    )
    assert components[0].component_id == "group_played_wins" and components[0].units == wins
    assert len(components) == (1 if stage is None else 2)
    if stage is not None:
        assert components[1].component_id == "knockout_finish" and components[1].units == 1
    assert sum(c.points_awarded for c in components) == expected


def test_v1_free_best_n_and_disciplinary_zero_do_not_select_a_mandatory_result():
    # Three results competing for two places. In a separate hypothetical
    # contract the first result must count regardless of points.
    scores = (("required", 1), ("other", 80), ("winner", 100))
    results = tuple(r("a", event, w(0, i), w(0, i+1), pts=pts)
                    for i, (event, pts) in enumerate(scores, 2))
    policy = OfficialRankingPolicy(policy_id="synthetic-free", best_n=2)
    free, = calc(CLOCK, w(0, 5), results=results, policy=policy).rows
    sanction, = calc(CLOCK, w(0, 5), results=results, policy=policy, zeros=(z("a", w(0, 5)),)).rows
    assert {row.edition_id for row in free.counted_results} == {"winner", "other"}
    assert (free.points, sanction.points) == (180, 100)
    player = WorldTourFinalsRacePlayer(player_id="a", tie_break_token="token")
    race = calculate_world_tour_finals_race(source(
        players=(player,), best_n=2,
        results=tuple(result("a", event, pts, week=i, fingerprint_char=str(i))
                      for i, (event, pts) in enumerate(scores, 2)),
    ))
    assert race.rows[0].race_points == free.points
    required_plus_best_other = scores[0][1] + max(points for _, points in scores[1:])
    assert required_plus_best_other == 101
    assert required_plus_best_other not in (free.points, sanction.points, race.rows[0].race_points)


@pytest.mark.parametrize("champion", [13, 21])
def test_v1_direct_entry_has_no_rank_ceiling(champion):
    # This is deliberately the same field on either side of the proposed
    # ceiling. A matching outcome for rank 13 alone cannot prove a condition.
    players = tuple(WorldTourFinalsRacePlayer(player_id=f"p{i}", tie_break_token=f"t{i}")
                    for i in range(1, 23))
    race = calculate_world_tour_finals_race(source(
        players=players, best_n=1,
        results=tuple(
            result(p.player_id, "feeder", 100-i).model_copy(update={"source_award_fingerprint": f"{i:064x}"})
            for i, p in enumerate(players, 1)
        ),
    ))
    policy = configuration(race, participant_capacity=8, target_season_index=race.target_season_index,
                           direct_entry_event_ids=("synthetic-champion",))
    field = select_world_tour_finals_participants(
        configuration=policy, race_snapshot=race,
        direct_entry_winners=(("synthetic-champion", f"p{champion}"),),
    )
    ranks = [player.race_rank for player in field.participants]
    assert ranks == [1, 2, 3, 4, 5, 6, 7, champion]
    assert field.participants[-1].qualification_source == "direct_entry"
    assert field.participants[-1].seed == 8


def test_v1_category_on_an_award_period_is_not_a_finals_filter():
    ordinary = (_selection(_source(CLOCK, SMALL)), _second(week=17))
    items = tuple(item.model_copy(update={"award_category_id": category}) for item, category in
                  zip(ordinary, ("synthetic-a", "synthetic-b"), strict=True))
    periods = tuple(AwardTemplatePeriod(
        basis="scheduled-main-end.v1", category_id=item.award_category_id,
        first=item.source.schedule.main[-1].week, last=item.source.schedule.main[-1].week,
        format_fingerprint=item.components.format_template.fingerprint,
        award=item.components.award_template, evidence_fingerprint="e" * 64,
    ) for item in items)
    spec = _spec(EVENT, 0, 24)
    request = _request(*ordinary).model_copy(update={
        "schema_version": MIXED, "editions": items, "award_periods": periods, "finals": (spec,),
    })
    doc = compile_native_template_package(request)
    pilot = _read_edition_document(doc.entities, CLOCK, doc.explicit_scope)
    assert {s.edition_id for s in eligible_sources(pilot)} == {item.source.edition_id for item in items}
    assert {s.source_event().category for s in eligible_sources(pilot)} == {CATEGORY}
    filtered = spec.model_copy(update={"eligible_categories": ("synthetic-a",)})
    with pytest.raises(ValueError, match="Finals Race categories need an owned pre-cutoff ordinary Edition"):
        compile_native_template_package(request.model_copy(update={"finals": (filtered,)}))
