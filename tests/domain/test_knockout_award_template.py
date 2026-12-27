"""Synthetic fixed-stage award contracts using actual existing points owners."""
from __future__ import annotations

from dataclasses import dataclass

import pytest

from beta_engine.application.canonical_tournament_points import build_knockout_player_point_awards
from beta_engine.application.scheduled_knockout_results import (
    ScheduledKnockoutResult, scheduled_point_distribution,
)
from beta_engine.application.season_point_awards_service import FrozenPointAwardAuthority
from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.calendar.run_week_position import RunWeekPosition
from beta_engine.domain.rankings.calendar_official import (
    CalendarRankingPlayer, CalendarRankingResult, CalendarRankingWeek,
    calculate_calendar_official_ranking,
)
from beta_engine.domain.rankings.official import OfficialRankingPolicy
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.domain.tournaments.knockout_award_template import (
    KnockoutAwardTemplate, KnockoutAwardEditionRef, KnockoutAwardFormatShape, StageAward,
    project_knockout_award_template,
)
from beta_engine.domain.tournaments.result_authority import (
    TournamentMatchResultAuthority, TournamentPlayerResultAuthority,
)

pytestmark = pytest.mark.pr_critical

MAIN_STAGES = (
    "champion", "finalist", "semifinal", "quarterfinal",
    "round_of_16", "round_of_32", "round_of_64", "round_of_128",
)
MAIN_VALUES = (137, 87, 66, 45, 24, 3, 0, 0)


def make_template(main=32, q=4, *, ranked=True, **updates):
    m_stages = MAIN_STAGES[:main.bit_length()]
    q_rounds = q.bit_length() - 1 if q else 0
    q_stages = ("qualifier",) + tuple(
        f"round_{n}_loss" for n in range(q_rounds, 0, -1)
    ) if q else ()
    q_values = (19, 9, 6, 0, 0, 0, 0, 0)[:len(q_stages)]
    values = dict(
        template_id="synthetic:award", revision=1, award_rule="fixed-stage.v1",
        ranking_status="ranked" if ranked else "unranked",
        main_physical_capacity=main, qualification_section_physical_capacity=q,
        main_awards=tuple(StageAward(stage=k, points=v) for k,v in zip(m_stages,MAIN_VALUES)) if ranked else (),
        qualification_awards=tuple(StageAward(stage=k, points=v) for k,v in zip(q_stages,q_values)) if ranked else (),
    )
    values.update(updates)
    return KnockoutAwardTemplate(**values)


def bind(t, *, edition_id="synthetic:edition-2090", fmt=None):
    return KnockoutAwardEditionRef(
        edition_id=edition_id,
        format_fingerprint=fmt or canonical_hash({"synthetic": "format"}),
        award_template_id=t.template_id, award_template_revision=t.revision,
        award_template_fingerprint=t.fingerprint,
    )


def project(t, *, edition=None, **changes):
    edition = edition or bind(t)
    q = t.qualification_section_physical_capacity
    values = dict(
        format_fingerprint=edition.format_fingerprint,
        main_physical_capacity=t.main_physical_capacity,
        qualification_physical_capacities=(q,) * 4 if q else (),
    )
    values.update(changes)
    return project_knockout_award_template(
        template=t, edition=edition, format_shape=KnockoutAwardFormatShape(**values),
    )


def as_table(rows):
    assert rows is not None
    return {row.stage: row.points for row in rows}


@dataclass(frozen=True)
class SyntheticProfileGeometry:
    main_points: dict[str, int]
    qualification_points: dict[str, int]
    q_capacity: int

    def geometry(self):
        return {"qualification_sections": [{"bracket_capacity": self.q_capacity}]}


@pytest.mark.parametrize(
    ("main", "q", "expected_q_stages"), [
        (2, 0, 0), (4, 2, 2), (32, 4, 3), (64, 8, 4),
        (128, 16, 4), (32, 128, 4), (32, 0, 0),
    ],
)
def test_fixed_award_template_matches_shared_physical_stage_mapper(main, q, expected_q_stages):
    t = make_template(main, q)
    result = project(t)
    assert result.blockers == ()
    actual = as_table(result.canonical_point_distribution)
    main_table = as_table(t.main_awards)
    assert {k:actual[k] for k in main_table} == main_table
    assert len(actual) == len(main_table) + expected_q_stages
    if q:
        assert actual == scheduled_point_distribution(SyntheticProfileGeometry(
            main_table, as_table(t.qualification_awards), q,
        ))
    else:
        assert actual == main_table
    assert result.sporting_execution_ready is False


def test_deep_distinct_early_qualification_points_remain_authored_but_block_projection():
    t = make_template(q=16)
    changed = tuple(
        StageAward(stage=row.stage, points=3 if row.stage == "round_2_loss" else row.points)
        for row in t.qualification_awards
    )
    t = make_template(q=16, qualification_awards=changed)
    p = project(t)
    assert p.template.qualification_awards == changed
    assert p.blockers == ("Q_STAGE_COLLISION",)
    assert p.canonical_point_distribution is None
    with pytest.raises(ValueError, match="cannot collapse"):
        scheduled_point_distribution(SyntheticProfileGeometry(
            as_table(t.main_awards), as_table(t.qualification_awards), 16,
        ))


def test_ranked_zero_is_not_missing_or_unranked():
    t = make_template(2, 0, main_awards=(
        StageAward(stage="champion", points=0), StageAward(stage="finalist", points=0),
    ))
    assert as_table(project(t).canonical_point_distribution) == {"champion":0,"finalist":0}
    assert project(make_template(2, 0, ranked=False)).canonical_point_distribution == ()
    assert t.fingerprint != make_template(2, 0, ranked=False).fingerprint


def test_same_award_template_separate_editions_and_formats():
    t = make_template()
    a = project(t)
    b = project(t, edition=bind(t, edition_id="synthetic:edition-2091"))
    c = project(t, edition=bind(t, fmt=canonical_hash({"synthetic":"another format"})))
    assert a.template.fingerprint == b.template.fingerprint == c.template.fingerprint
    assert len({a.fingerprint,b.fingerprint,c.fingerprint}) == 3
    assert a.canonical_point_distribution == b.canonical_point_distribution == c.canonical_point_distribution
    assert a == project(t)
    assert KnockoutAwardTemplate.model_validate_json(t.model_dump_json()).fingerprint == t.fingerprint
    with pytest.raises(ValueError, match="AWARD_BINDING_MISMATCH"):
        project(make_template(revision=2), edition=a.edition)
    with pytest.raises(ValueError, match="AWARD_BINDING_MISMATCH"):
        project(make_template(main_awards=(
            StageAward(stage="champion", points=138), *t.main_awards[1:],
        )), edition=a.edition)


@pytest.mark.parametrize(
    ("changes","expected"), [
        ({"main_physical_capacity": 28}, "MAIN_PHYSICAL_CAPACITY"),
        ({"qualification_section_physical_capacity": 3}, "Q_PHYSICAL_CAPACITY"),
        ({"main_awards": make_template().main_awards[:-1]}, "MAIN_STAGES_EXACT_ORDER_REQUIRED"),
        ({"qualification_awards": make_template().qualification_awards[:-1]}, "Q_STAGES_EXACT_ORDER_REQUIRED"),
        ({"main_awards": tuple(reversed(make_template().main_awards))}, "MAIN_STAGES_EXACT_ORDER_REQUIRED"),
        ({"main_awards": (StageAward(stage="winner",points=137), *make_template().main_awards[1:])}, "MAIN_STAGES_EXACT_ORDER_REQUIRED"),
        ({"main_awards": (StageAward(stage="champion",points=1), *make_template().main_awards[1:])}, "MAIN_POINTS_NOT_DESCENDING"),
        ({"qualification_awards": (StageAward(stage="qualifier",points=1), *make_template().qualification_awards[1:])}, "Q_POINTS_NOT_DESCENDING"),
        ({"ranking_status":"unranked"}, "UNRANKED_AWARDS_FORBIDDEN"),
        ({"award_rule":"bonus-ranked-opponent"}, "literal_error"),
        ({"revision":True}, "int_type"),
    ],
)
def test_invalid_or_unimplemented_award_templates_fail_closed(changes,expected):
    with pytest.raises(ValueError,match=expected):
        make_template(**changes)


@pytest.mark.parametrize("value", [-1, True, 0.5, None])
def test_points_are_strict_nonnegative_integers(value):
    with pytest.raises(ValueError):
        StageAward(stage="champion",points=value)


@pytest.mark.parametrize(
    "changes", [
        {"main_physical_capacity": 16},
        {"main_physical_capacity": True},
        {"qualification_physical_capacities": ()},
        {"qualification_physical_capacities": (4,8)},
        {"qualification_physical_capacities": (4,True)},
    ],
)
def test_awards_cannot_silently_adopt_a_different_format(changes):
    with pytest.raises(ValueError,match="AWARD_FORMAT_MISMATCH"):
        project(make_template(),**changes)


def test_wrong_format_fingerprint_and_copied_corruption_reject():
    t = make_template()
    with pytest.raises(ValueError,match="AWARD_BINDING_MISMATCH"):
        project(t,format_fingerprint=canonical_hash({"wrong":True}))
    corrupt = t.model_copy(update={"main_awards":t.main_awards[:-1]})
    with pytest.raises(ValueError,match="MAIN_STAGES_EXACT_ORDER_REQUIRED"):
        project(corrupt)


def fixture_result(clock):
    def player(pid, stage, draw, **kw):
        return TournamentPlayerResultAuthority(player_id=pid,reached_stage=stage,draw_type=draw,**kw)
    def match(mid, draw, round_no, pos, winner, loser):
        return TournamentMatchResultAuthority(
            match_id=mid,draw_type=draw,round_number=round_no,bracket_position=pos,
            winner_player_id=winner,loser_player_id=loser,scoreline="3-0",
        )
    return ScheduledKnockoutResult(
        run_id="synthetic",branch_id="synthetic",event_id="synthetic:edition-2090",
        completed_week=RunWeekPosition(calendar=clock,season_index=0,week=6),
        source_plan_fingerprint=canonical_hash({"fixture":"synthetic-only"}),
        champion_player_id="A",finalist_player_id="QW",qualification_winner_ids=("QW",),
        players=(player("A","champion","main",wins=2),
                 player("QW","finalist","both",qualifier=True,wins=2,losses=1),
                 player("LL","semifinal","both",qualifier=True,losses=2),
                 player("B","semifinal","main",losses=1)),
        matches=(match("q","qualification",1,1,"QW","LL"),
                 match("s1","main",1,1,"A","LL"),
                 match("s2","main",1,2,"QW","B"),
                 match("f","main",2,1,"A","QW")),
    )


def award_ranking_fixture(clock, result, awards):
    def week(s,w):
        return CalendarRankingWeek(season_index=s,week=w)
    # Caller-resolved policy validity belongs to ranking, not the award template.
    rows=tuple(CalendarRankingResult(
        edition_id=result.event_id,player_id=pid,source_fingerprint=a.award_fingerprint,
        completed_week=week(0,6),first_publication_week=week(0,7),
        qualification_points=a.qualification_points_awarded or 0,
        main_points=a.ranking_points_awarded-(a.qualification_points_awarded or 0),
        validity_weeks=clock.weeks_per_year,
    ) for pid,a in awards.items())
    players=tuple(CalendarRankingPlayer(player_id=pid,tie_break_token=pid,tour_entry_week=week(0,1))
                  for pid in awards)
    return rows, players, week


def assert_award_ranking_timeline(clock, result, awards):
    rows, players, week = award_ranking_fixture(clock, result, awards)
    def ranking(s,w):
        return calculate_calendar_official_ranking(
            run_id=result.run_id,branch_id=result.branch_id,run_calendar=clock,
            week=week(s,w),policy=OfficialRankingPolicy(policy_id="synthetic",best_n=1),
            players=players,results=rows,
        )

    assert sum(r.points for r in ranking(0,7).rows) == 382
    assert sum(r.points for r in ranking(1,6).rows) == 382
    assert sum(r.points for r in ranking(1,7).rows) == 0
    with pytest.raises(ValueError,match="future leakage"):
        ranking(0,6)


@pytest.mark.parametrize("clock", [
    RunCalendar.earth_default(start_year=2090,season_count=2),
    RunCalendar.fax_default(start_year=2090,season_count=2),
], ids=["W52","W61"])
def test_award_projection_enters_existing_result_composer_and_calendar_ranking(clock):
    t = make_template(4,2,qualification_awards=(
        StageAward(stage="qualifier",points=19),StageAward(stage="round_1_loss",points=7),
    ))
    p = project(t, qualification_physical_capacities=(2,))
    result = fixture_result(clock)
    authority=FrozenPointAwardAuthority(
        ranking_status="ranked",point_distribution=as_table(p.canonical_point_distribution),
        point_distribution_source="synthetic.template.projection",
    )
    awards={a.player_id:a for a in build_knockout_player_point_awards(result=result,point_authority=authority,seed=19)}
    assert {k:a.ranking_points_awarded for k,a in awards.items()} == {"A":137,"QW":106,"LL":73,"B":66}
    assert awards["QW"].qualification_points_awarded == 19
    assert awards["LL"].qualification_points_awarded == 7

    assert_award_ranking_timeline(clock, result, awards)
    assert p.sporting_execution_ready is False


def test_invalid_format_shape_object_rejected():
    t = make_template()
    with pytest.raises(ValueError,match="AWARD_FORMAT_MISMATCH"):
        project_knockout_award_template(template=t, edition=bind(t), format_shape=object())
