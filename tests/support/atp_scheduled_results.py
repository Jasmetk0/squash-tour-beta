"""Reconcile one explicit ATP plan in memory, with no writes to the source career."""
from collections import Counter

import pytest

from beta_engine.application.scheduled_knockout_results import scheduled_knockout_ranking_results
from beta_engine.domain.rankings.calendar_official import (
    CalendarRankingPlayer, CalendarRankingWeek, calculate_calendar_official_ranking,
)
from beta_engine.domain.rankings.official import OfficialRankingPolicy
from beta_engine.domain.tournaments.knockout_run_schedule import plan_knockout_run_matches
from tests.support.atp_template_saved import check_feeders
from tests.support.scheduled_knockout import play_scheduled

MAIN_LOSSES = ("round_of_32", "round_of_16", "quarterfinal", "semifinal", "finalist")


def _entrants(plan):
    draw, inputs = plan.draw, plan.draw_input
    p = plan.profile
    assert (p.qualification_entrants, p.qualifier_spots, p.seeds_count) == (16, 4, 8)
    assert p.main_entrants + p.byes == 32
    direct, wc, q = map(set, (inputs.direct_main_player_ids, inputs.wild_card_player_ids,
                              inputs.qualification_player_ids))
    assert len(wc) == p.wild_cards and len(direct) == p.main_entrants - 4 - len(wc)
    assert len(q) == 16 and len(q | direct | wc) == p.main_entrants + 12
    main = draw.main.slots
    assert set(s.player_id for s in main if s.player_id) == direct | wc
    assert sum(s.entrant_kind == "qualifier_placeholder" for s in main) == 4
    seeds = {s.seed_number: s.player_id for s in main if s.seed_number}
    assert sorted(seeds) == list(range(1, 9))
    assert [seeds[i] for i in range(1, 9)] == list(inputs.main_seed_player_ids)
    assert {s.player_id for section in draw.qualification_brackets for s in section.slots} == q
    return q, direct | wc, {seeds[n] for n in range(1, p.byes + 1)}


def _reconcile(plan, batches, result, rows):
    profile = plan.profile
    q, initial, byes = _entrants(plan)
    assert [len(matches) for _, matches in batches] == [8, 4, 16-len(byes), 8, 4, 2, 1]
    expected_main = dict.fromkeys(q | initial, 0)
    expected_q = dict.fromkeys(q | initial, 0)
    active = q
    advances = set()
    for i, (_, matches) in enumerate(batches):
        current = [pid for m in matches for pid in (m.result.player_a_id, m.result.player_b_id)]
        assert set(current) == active and len(current) == len(active)
        for match in matches:
            loser = match.result.loser_player_id
            if i < 2:
                expected_q[loser] = profile.qualification_points[f"round_{i+1}_loss"]
            else:
                stage = MAIN_LOSSES[0 if i == 3 and loser in byes else i-2]
                expected_main[loser] = profile.main_points[stage]
        active = {m.result.winner_player_id for m in matches}
        if i == 1:
            assert len(active) == 4 and active <= q
            for pid in active:
                expected_q[pid] = profile.qualification_points["qualifier"]
            active |= initial - byes
        if i == 2:
            active |= byes
        if i == 3:
            advances = byes & active
    champion, = active
    assert champion == result.champion_player_id
    expected_main[champion] = profile.main_points["champion"]
    assert len(rows) == len(expected_main)
    assert {r.player_id: r.main_points for r in rows} == expected_main
    assert {r.player_id: r.qualification_points for r in rows} == expected_q
    return len(byes - advances), len(advances)


def _publication(plan, rows):
    clock = plan.calendar
    end = plan.schedule.main[-1].week
    finish = end.ordinal
    assert all(r.edition_id == plan.profile.occurrence_id and r.validity_weeks == 52 for r in rows)
    assert all(clock.ordinal(r.completed_week.season_index, r.completed_week.week) == finish and
               clock.ordinal(r.first_publication_week.season_index, r.first_publication_week.week) == finish+1
               for r in rows)

    def publish(ordinal):
        season, w = divmod(ordinal, 52)
        return calculate_calendar_official_ranking(
            run_id=plan.draw.run_id, branch_id=plan.draw.branch_id, run_calendar=clock,
            policy=OfficialRankingPolicy(policy_id="synthetic-free-best15", best_n=15),
            week=CalendarRankingWeek(season_index=season, week=w+1),
            players=tuple(CalendarRankingPlayer(player_id=r.player_id, tie_break_token=r.player_id,
                tour_entry_week=CalendarRankingWeek(season_index=0, week=1)) for r in rows), results=rows,
        )

    with pytest.raises(ValueError, match="future leakage"):
        publish(finish)
    awarded = {r.player_id: r.main_points + r.qualification_points for r in rows}
    for target in (finish+1, finish+52):
        assert {r.player_id: r.points for r in publish(target).rows} == awarded
    assert all(not r.points and not r.counted_results for r in publish(finish+53).rows)


def _check_routes(p, projection, played, positions):
    assert {m["match_id"]: m["position"] for m in projection["matches"]} == {
        mid: pos.model_dump(mode="json") for mid, pos in positions.items()
    }
    matches = {}
    for m in played:
        assert m.week == positions[m.match_id].week and m.input_context.best_of == 5
        row = dict(match_id=m.match_id, slot=positions[m.match_id].slot, player_a_id=m.result.player_a_id,
                   player_b_id=m.result.player_b_id, winner_player_id=m.result.winner_player_id)
        matches[m.match_id] = (row, m.input_context.best_of, m.week.season_index, m.week.week, None)
    check_feeders(p.topology.plans, positions, matches)


def verify_schedule_play(plan, *, bases=None):
    projection = plan_knockout_run_matches(draw=plan.draw, schedule=plan.schedule)
    p, played, positions, batches = play_scheduled(plan, base_by_player=bases)
    assert p == plan
    _check_routes(p, projection, played, positions)
    result, rows = scheduled_knockout_ranking_results(plan=p, matches=played, positions=positions)
    actual = {m.match_id for m in played}
    expected = {m["match_id"] for m in projection["matches"]}
    byes = {m.match_id for m in result.matches if m.scoreline == "BYE"}
    assert actual == expected and len(played) == len(actual) == p.profile.main_entrants + 11
    assert byes == set(projection["bye_match_ids"]) and not (byes & actual)
    assert len(byes) == p.profile.byes and len(result.matches) == len(actual) + len(byes)
    assert all(m.result.rally_log.events for m in played)
    defaulted, unlocked = _reconcile(p, batches, result, rows)
    _publication(p, rows)
    return Counter(played=len(played), rows=len(rows), byes=len(byes), first_losses=defaulted,
                   unlocked=unlocked, rallies=sum(len(m.result.rally_log.events) for m in played))
