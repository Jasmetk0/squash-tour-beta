"""Cross-check each W8 match, promotion, award and W9 selection against its inputs."""

import pytest

from beta_engine.domain.tournaments.calendar_tour import ranking_week
from tests.api.test_synthetic_squash_calendar import OFFSET
from tests.support.synthetic_squash_awards import trial_awards, trial_facts
from tests.support.synthetic_squash_entry import draw_proposal
from tests.support.synthetic_squash_projection import review_fields
from tests.support.synthetic_squash_timing import position


def _pair(game):
    return game.result.player_a_id, game.result.player_b_id


def _check_promotion(field, topology, played):
    link, = topology.qualifier_promotions
    assert link.qualifier_index == 1
    qualifying, first, second, final = played.values()
    assert qualifying is played[link.source_match_id]
    assert final is played[topology.terminal_group_id]
    assert set(_pair(qualifying)) == set(field.qualification_player_ids)
    winner = qualifying.result.winner_player_id
    target = played[link.target_match_id]
    assert target is first or target is second
    assert _pair(target)[{"top": 0, "bottom": 1}[link.target_side]] == winner
    assert first.baseline == second.baseline
    assert len({qualifying.baseline, first.baseline, final.baseline}) == 3
    assert {*_pair(first), *_pair(second)} == {*field.direct_main_player_ids, winner}
    assert set(_pair(final)) == {first.result.winner_player_id, second.result.winner_player_id}
    return first.result.match_id, second.result.match_id


def _check_effect(latest, effect):
    if effect.player_id in latest:
        assert latest[effect.player_id] == (
            effect.form_before, effect.sharpness_before, effect.fatigue_before,
        )
    latest[effect.player_id] = (
        effect.form_after, effect.sharpness_after, effect.fatigue_after,
    )


def _check_match(game):
    assert game.result.timeline_log
    assert game.result.stamina_log
    assert game.result.rally_log.events
    assert len(game.effects) == 2
    assert {e.player_id for e in game.effects} == set(_pair(game))
    return len(game.result.rally_log.events)


def _check_effects(played, terminal):
    latest = {}
    count = 0
    for game in played.values():
        count += _check_match(game)
        for effect in game.effects:
            _check_effect(latest, effect)
    states = {p.player_id: (p.current_form, p.match_sharpness, p.long_term_fatigue)
              for p in terminal.players}
    assert len(latest) == 5
    for player, values in latest.items():
        assert states[player] == values
    return count


def _check_match_facts(result, played):
    assert len(result.matches) == len(played) == 4
    for match in result.matches:
        assert match.result_fingerprint == played[match.match_id].fingerprint
    qualifying, = (m for m in result.matches if m.draw_type == "qualification")
    winner, = result.qualification_winner_ids
    assert winner == qualifying.winner_player_id
    return qualifying


def _check_trial_awards(review, played):
    result = review.result
    qualifying = _check_match_facts(result, played)
    winner = qualifying.winner_player_id
    rows = {r.player_id: r for r in review.rows}
    assert len(rows) == len(review.rows) == 5
    assert rows[winner].qualification_points == 17
    assert rows[winner].main_points > 0
    loser = rows[qualifying.loser_player_id]
    assert (loser.qualification_points, loser.main_points) == (11, 0)
    assert sorted(r.main_points for r in rows.values()) == [0, 30, 30, 60, 120]
    assert sorted(r.qualification_points for r in rows.values()) == [0, 0, 0, 11, 17]
    assert rows[result.champion_player_id].main_points == 120
    assert rows[result.finalist_player_id].main_points == 60
    return rows


def _check_next_week(review, rows, reserve):
    assert review.previous.week.week == 8
    projected = review.candidate
    assert projected.week == review.control.week == ranking_week(position(OFFSET, 9))
    assert projected.previous_fingerprint == review.previous.fingerprint
    control = {r.player_id: r.points for r in review.control.rows}
    assert set(control) == set(rows) | {reserve}
    assert reserve not in rows
    assert len(projected.rows) == len(control) == 6
    assert sum(control.values()) == 480
    for item in projected.rows:
        _check_counted(item, rows.get(item.player_id), control[item.player_id], review.result.event_id)
    assert sum(r.points for r in projected.rows) == 748
    print("SAMPLE_W9_TRIAL", "480 + 240 + 28 = 748", projected.fingerprint, flush=True)


def _check_counted(item, award, prior, event_id):
    added = tuple(r for r in item.counted_results if r.edition_id == event_id)
    if award is None:
        assert not added
        assert item.points == prior
        return
    assert added == (award,)
    assert item.points == prior + award.points
    assert award.completed_week == ranking_week(position(OFFSET, 8))
    assert award.first_publication_week == ranking_week(position(OFFSET, 9))
    assert award.validity_weeks == 52


def _compare_fields(review, plan):
    prior, after = review_fields(review, plan)
    assert prior.applications_fingerprint == after.applications_fingerprint
    assert prior.ranking_snapshot_fingerprint != after.ranking_snapshot_fingerprint
    before = {r.player_id: r.rank for r in review.control.rows}
    moved = sum(before[r.player_id] != r.rank for r in review.candidate.rows)
    new_main = set(after.direct_main_player_ids) - set(prior.direct_main_player_ids)
    new_q = set(after.qualification_player_ids) - set(prior.qualification_player_ids)
    print("SAMPLE_W9_CUT", "ranks", moved, "new_main", len(new_main), "new_q", len(new_q),
          after.fingerprint, flush=True)
    return prior.fingerprint, after.fingerprint


def _reject_incomplete_results(plan, review, event, played):
    ticket, draw = draw_proposal(plan.ranking, plan.field)
    winner_only = {**event.ranking_points_table, "qualification_winner": 17}
    with pytest.raises(ValueError, match="no frozen point mapping"):
        trial_awards(review.result, winner_only, ticket.draw_seed)
    few = dict(played)
    a, b = tuple(few)[:2]
    few.pop(a)
    with pytest.raises(ValueError, match="four trial matches"):
        trial_facts(draw, few, plan.parent)
    with pytest.raises(ValueError, match="draw node"):
        trial_facts(draw, {**played, a: played[b]}, plan.parent)


def check_trial(trial, event, stream, reverse):
    plan, topology, played, terminal, review = trial
    assert len(played) == len(topology.plans) == 4
    assert not topology.bye_match_ids
    order = _check_promotion(plan.field, topology, played)
    count = _check_effects(played, terminal)
    print("SAMPLE_REHEARSAL", reverse, stream, order, count, terminal.fingerprint, flush=True)
    rows = _check_trial_awards(review, played)
    reserve, = plan.field.below_qualification_cut_player_ids
    _check_next_week(review, rows, reserve)
    _reject_incomplete_results(plan, review, event, played)
    cuts = _compare_fields(review, plan)
    seeds = {game.seed for game in played.values()}
    return order, seeds, (terminal.fingerprint, review.candidate.fingerprint, cuts)
