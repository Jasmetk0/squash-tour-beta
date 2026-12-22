"""Actual two-week MatchEngine component proof, not native Tour acceptance."""

import pytest

from beta_engine.application.atp_sporting_package_adapter import build_atp_sporting_package
from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.tournaments.scheduled_knockout_feeders import ScheduledKnockoutFeederPlan, scheduled_knockout_progress
from tests.support.scheduled_knockout import play_scheduled as play_scheduled, scheduled_plan

pytestmark = pytest.mark.pr_critical
PLAYERS = tuple(f"P{i:03d}" for i in range(44))


def plan(*, clock=None, season=0, q_week=5, main_week=6):
    return scheduled_plan(
        build_atp_sporting_package().entities[2], clock=clock or RunCalendar(52, 1, 2025, 2),
        season=season, q_week=q_week, main_week=main_week,
    )


@pytest.fixture(scope='module')
def played():
    return play_scheduled(plan())


def test_real_qualification_winners_feed_main_in_following_week(played):
    p,matches,positions,batches=played
    progress,due=scheduled_knockout_progress(plan=p,matches=matches,positions=positions,current=p.schedule.main[-1])
    assert not due and not progress.ready_matches and progress.champion_player_id
    assert len(matches)==43 and len(progress.qualification_winners)==4
    assert len([m for m in matches if m.week.week==5])==12
    assert len([m for m in matches if m.week.week==6])==31
    assert all(m.result.rally_log.events for m in matches)
    assert scheduled_knockout_progress(plan=p,matches=tuple(reversed(matches)),positions=positions,current=p.schedule.main[-1])==(progress,due)
    assert ScheduledKnockoutFeederPlan.model_validate_json(p.model_dump_json())==p
    q_winners={pid for _,pid in progress.qualification_winners}
    main_first=[m for m in batches[2][1]]
    assert q_winners <= {pid for m in main_first for pid in (m.result.player_a_id,m.result.player_b_id)}


@pytest.mark.parametrize('damage',['wrong_week','wrong_slot','future','missing_position','duplicate','stale_head','stale_seed'])
def test_rejects_wrong_schedule_or_result_source(played,damage):
    p,accepted,positions,_=played
    matches=list(accepted);positions=dict(positions);current=p.schedule.main[-1]
    first=matches[0]
    if damage=='wrong_week': positions[first.match_id]=p.schedule.main[0]
    if damage=='wrong_slot': positions[first.match_id]=p.schedule.qualification[1]
    if damage=='future': current=p.schedule.qualification[0]
    if damage=='missing_position': positions.pop(first.match_id)
    if damage=='duplicate': matches.append(first)
    if damage=='stale_head': matches[0]=first.model_copy(update={'source_saved_head':'foreign'})
    if damage=='stale_seed': matches[0]=first.model_copy(update={'seed':first.seed+1})
    with pytest.raises(ValueError): scheduled_knockout_progress(plan=p,matches=tuple(matches),positions=positions,current=current)


def test_cannot_skip_an_unplayed_qualification_round():
    p=plan()
    with pytest.raises(ValueError,match='earlier knockout round'):
        scheduled_knockout_progress(plan=p,matches=(),positions={},current=p.schedule.main[0])


def test_edited_nested_source_profile_is_rejected():
    p=plan()
    p.profile.main_points['champion']+=1
    with pytest.raises(ValueError,match='Frozen scheduled sporting profile changed'):
        scheduled_knockout_progress(plan=p,matches=(),positions={},current=p.schedule.qualification[0])


def test_partial_field_cannot_silently_add_byes():
    p=plan()
    altered=p.draw_input.model_copy(update={'qualification_player_ids':p.draw_input.qualification_player_ids[:-1]})
    changed=p.model_copy(update={'draw_input':altered})
    with pytest.raises(ValueError):
        scheduled_knockout_progress(plan=changed,matches=(),positions={},current=p.schedule.qualification[0])


def test_scoped_scheduled_seed_resolver_rebuilds_topology_once(played, monkeypatch):
    from beta_engine.domain.tournaments import scheduled_knockout_feeders as feeders

    p, matches, positions, _ = played
    current = p.schedule.main[-1]
    expected_progress = scheduled_knockout_progress(plan=p, matches=matches,
                                                    positions=positions, current=current)
    playable = tuple(node.match_id for node in p.topology.plans)
    seeds = {mid: p.match_seed(mid) for mid in playable}
    original = feeders.project_canonical_draw_nodes
    calls = []

    def counted(*args, **kwargs):
        calls.append(1)
        return original(*args, **kwargs)

    monkeypatch.setattr(feeders, "project_canonical_draw_nodes", counted)
    lookup = p._match_seed_lookup()
    assert {mid: lookup(mid) for mid in playable} == seeds
    assert len(calls) == 1
    with pytest.raises(ValueError, match="executable"):
        lookup("foreign-match")
    assert len(calls) == 1

    def unexpected_public_call(*args, **kwargs):
        pytest.fail("Scheduled progress rebuilt a topology for an individual seed")

    monkeypatch.setattr(ScheduledKnockoutFeederPlan, "match_seed", unexpected_public_call)
    assert scheduled_knockout_progress(plan=p, matches=matches, positions=positions,
                                      current=current) == expected_progress
    bad = (matches[0].model_copy(update={"seed":matches[0].seed + 1}), *matches[1:])
    with pytest.raises(ValueError, match="seed differs"):
        scheduled_knockout_progress(plan=p, matches=bad, positions=positions, current=current)
