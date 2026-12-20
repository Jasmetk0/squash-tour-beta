"""Small, real-rule witness for zero-point Entry cuts and ordinal initial WC.

The surrounding native Edition configuration is a synthetic namespace, but the
ranking, field, both WC resolutions and draw inputs use the production rules.
This is a deterministic contract test, not a season or persistence integration.
"""

from types import SimpleNamespace

import pytest

from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.calendar.run_week_position import RunWeekPosition
from beta_engine.domain.rankings.calendar_official import (
    CalendarRankingPlayer,
    CalendarRankingResult,
    CalendarRankingWeek,
    calculate_calendar_official_ranking,
)
from beta_engine.domain.rankings.official import OfficialRankingPolicy
from beta_engine.domain.tournaments.draw_input_authority import TournamentDrawInputAuthorityBuilder
from beta_engine.domain.tournaments.entry_field import (
    TournamentEntryApplication,
    TournamentEntryFieldCapacity,
    TournamentEntryFieldResolver,
)
from beta_engine.domain.tournaments.entry_opportunity_diagnostics import initial_entry_opportunity_report
from beta_engine.domain.tournaments.ranking_snapshot_authority import TournamentRankingSnapshotAuthority
from beta_engine.experiment_gen2.native_initial_wild_cards import (
    ReviewedInitialWildCardFieldPositions,
    initial_qualification_wild_cards,
    initial_wild_cards,
)

pytestmark = pytest.mark.pr_critical

CLOCK = RunCalendar(61, 37, 2000, 2)
PLAYERS = tuple(
    CalendarRankingPlayer(
        player_id=pid,
        tie_break_token=pid,
        tour_entry_week=CalendarRankingWeek(season_index=0, week=1),
    )
    for pid in "ABCDEFGHZ"
)


def _week(week):
    return CalendarRankingWeek(season_index=0, week=week)


def _ranking(week, *, previous=None, results=()):
    return calculate_calendar_official_ranking(
        run_id="run",
        branch_id="branch",
        run_calendar=CLOCK,
        week=_week(week),
        policy=OfficialRankingPolicy(policy_id="best-15", best_n=15),
        players=PLAYERS,
        results=results,
        previous=previous,
    )


def _sources(ranking, *, reverse=False):
    week = ranking.week.week
    event = f"edition-{week}"
    command = f"draw:{event}"
    position = RunWeekPosition(calendar=CLOCK, season_index=0, week=week)
    authority = TournamentRankingSnapshotAuthority(
        schema_version="tournament_ranking_snapshot_authority.v2",
        run_id="run", branch_id="branch", event_id=event,
        ranking_week=position, ranking_snapshot=ranking, adopted_by_command_id=command,
    )
    applications = tuple(
        TournamentEntryApplication(
            application_id=f"app-{event}-{pid}",
            run_id="run", branch_id="branch", event_id=event, player_id=pid,
            entry_window="main", decision_slot_ordinal=1, nr_tie_break_token=pid,
        )
        for pid in "ABCDEFGH"
    )
    if reverse:
        applications = applications[::-1]
    field = TournamentEntryFieldResolver.build_initial(
        authority=authority, applications=applications,
        capacity=TournamentEntryFieldCapacity(
            main_draw_size=4, qualification_draw_size=2, qualifier_spots=1, wild_card_slots=1,
        ),
    )
    # FAX-shaped ordinal review: Main WC immediately after direct Main,
    # Q WC immediately after direct Q in the Main-adjusted pool.
    def review(position):
        return ReviewedInitialWildCardFieldPositions(
            nominees=(position,), reserve_order=(position + 1,),
            operator_label="synthetic test", audit_reason="adjacent ordinal review",
        )

    spec = SimpleNamespace(
        initial_main_wild_cards=review(3),
        initial_qualification_wild_cards=review(2),
        shape=SimpleNamespace(qualification_entrants=2),
        draw_week=position,
    )
    wc = initial_wild_cards(spec, field, command)
    q_wc = initial_qualification_wild_cards(spec, field, command, wc)
    draw = TournamentDrawInputAuthorityBuilder.build(
        authority=authority, field=field, field_sequence=1, command_id=command,
        draw_seed=42, main_seed_count=None, qualification_seed_count=None,
        schema_version="tournament_draw_input_authority.v13",
        wild_card_authority=wc, qualification_wild_card_authority=q_wc,
    )
    return field, draw


def test_repeated_zero_point_ranking_can_keep_confirmed_eligible_applicants_below_cut():
    ranking = None
    zero_result = CalendarRankingResult(
        edition_id="prior-result", player_id="H", source_fingerprint="synthetic-zero",
        completed_week=_week(2), first_publication_week=_week(3), main_points=0,
    )
    for week in range(2, 6):
        ranking = _ranking(week, previous=ranking, results=(zero_result,) if week >= 3 else ())
        assert tuple(row.player_id for row in ranking.rows) == tuple("ABCDEFGHZ")
        assert all(row.points == 0 for row in ranking.rows)
        field, draw = _sources(ranking)
        before = (ranking.fingerprint, field.fingerprint, draw.fingerprint)
        report = initial_entry_opportunity_report(ranking=ranking, field=field, draw_input=draw)
        rows = {row.player_id: row for row in report.rows}

        assert rows["A"].ranking_cut == rows["A"].initial_draw_place == "direct_main"
        assert rows["C"].ranking_cut == "qualification"
        assert rows["C"].initial_draw_place == "main_wc"
        assert rows["D"].initial_draw_place == "qualification"
        assert rows["E"].ranking_cut == "below_qualification_cut"
        assert rows["E"].initial_draw_place == "qualification_wc"
        for pid in "FGH":
            assert rows[pid].points == 0
            assert rows[pid].ranking_cut == "below_qualification_cut"
            assert rows[pid].initial_draw_place == "not_selected"
        # Z is classified but absent from the field: the report must not
        # conflate its absence with confirmed eligibility or the ranking cut.
        assert rows["Z"].ranking_cut == "outside_field"
        assert rows["Z"].initial_draw_place == "not_selected"
        assert before == (ranking.fingerprint, field.fingerprint, draw.fingerprint)

        reordered_field, reordered_draw = _sources(ranking, reverse=True)
        assert initial_entry_opportunity_report(
            ranking=ranking, field=reordered_field, draw_input=reordered_draw,
        ) == report


def test_entry_opportunity_rejects_mismatched_frozen_sources_and_repairs():
    ranking = _ranking(2)
    field, draw = _sources(ranking)
    later_ranking = _ranking(3, previous=ranking)
    with pytest.raises(ValueError, match="same frozen field"):
        initial_entry_opportunity_report(ranking=later_ranking, field=field, draw_input=draw)

    with pytest.raises(ValueError, match="same frozen field"):
        initial_entry_opportunity_report(
            ranking=ranking, field=field,
            draw_input=draw.model_copy(update={"entry_field_fingerprint": "0" * 64}),
        )
    with pytest.raises(ValueError, match="ordinary initial field and draw"):
        initial_entry_opportunity_report(
            ranking=ranking, field=field, draw_input=draw.model_copy(update={"field_sequence": 2}),
        )
