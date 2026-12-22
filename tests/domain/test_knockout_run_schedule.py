import json
from types import SimpleNamespace

import pytest
from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.calendar.run_week_position import RunWeekPosition
from beta_engine.domain.tournaments.knockout_run_schedule import KnockoutRoundPosition, KnockoutRunSchedule, knockout_run_match_positions, plan_knockout_run_matches
from tests.domain.test_native_canonical_knockout_contracts import fax_source, _authority

pytestmark = pytest.mark.pr_critical


def position(clock, week, slot, season=0):
    return KnockoutRoundPosition(week=RunWeekPosition(calendar=clock, season_index=season, week=week),slot=slot)


@pytest.mark.parametrize('w',[52,61,80])
def test_real_canonical_nodes_keep_qualification_before_main_across_weeks(fax_source,w):
    draw=_authority(fax_source).draw
    clock=RunCalendar(w,1,2025,2)
    s=KnockoutRunSchedule(calendar=clock,
        qualification=tuple(position(clock,5,n) for n in (1,2,3)),
        main=tuple(position(clock,6,n) for n in range(1,6)))
    plan=plan_knockout_run_matches(draw=draw,schedule=s)
    assert len(plan['matches']) == 51
    assert len(plan['bye_match_ids']) == 8
    assert not set(plan['bye_match_ids']) & {m['match_id'] for m in plan['matches']}
    assert {m['position']['week']['week'] for m in plan['matches'] if m['draw_type']=='qualification'} == {5}
    assert {m['position']['week']['week'] for m in plan['matches'] if m['draw_type']=='main'} == {6}
    assert plan_knockout_run_matches(draw=draw,schedule=s) == plan
    assert KnockoutRunSchedule.model_validate_json(s.model_dump_json()) == s


@pytest.mark.parametrize('damage',['reversed','duplicate','foreign_clock','season_boundary','empty_main'])
def test_invalid_chronology_is_rejected(damage):
    clock=RunCalendar.earth_default(start_year=2025,season_count=2)
    q=[position(clock,5,1),position(clock,5,2)]
    main=[position(clock,6,n) for n in range(1,6)]
    if damage=='reversed': q.reverse()
    if damage=='duplicate': q[1]=q[0]
    if damage=='foreign_clock': main[0]=position(RunCalendar.fax_default(start_year=2025,season_count=2),6,1)
    if damage=='season_boundary': main=[position(clock,1,n,season=1) for n in range(1,6)]
    if damage=='empty_main': main=[]
    with pytest.raises(ValueError): KnockoutRunSchedule(calendar=clock,qualification=tuple(q),main=tuple(main))


def test_slots_do_not_reset_chronology_inside_one_week():
    clock=RunCalendar.earth_default(start_year=2025,season_count=2)
    s=KnockoutRunSchedule(calendar=clock,qualification=(position(clock,6,10),),main=(position(clock,6,11),))
    s.validate_capacities(main_capacity=2,qualification_capacities=(2,2))
    with pytest.raises(ValueError): s.validate_capacities(main_capacity=32,qualification_capacities=(4,4))
    with pytest.raises(ValueError): s.validate_capacities(main_capacity=2,qualification_capacities=())


def test_calendar_year_rollover_is_allowed_inside_one_offset_season(fax_source):
    clock=RunCalendar(52,37,2025,2)
    s=KnockoutRunSchedule(calendar=clock,
        qualification=tuple(position(clock,16,n) for n in (1,2,3)),
        main=tuple(position(clock,17,n) for n in range(1,6)))
    assert s.qualification[-1].week.calendar_position.calendar_year==2025
    assert s.main[0].week.calendar_position.calendar_year==2026
    assert s.main[0].week.calendar_position.year_week==1
    assert len(plan_knockout_run_matches(draw=_authority(fax_source).draw,schedule=s)['matches'])==51


def test_horizon_and_week_bounds_cannot_be_wrapped_or_clipped():
    clock=RunCalendar(52,1,2025,1)
    for week,season in ((53,0),(1,1),(0,0)):
        with pytest.raises(ValueError): position(clock,week,1,season)
    with pytest.raises(ValueError): position(clock,5,True)


def test_legacy_clock_cannot_become_modern_by_extending_the_consumer():
    legacy=RunCalendar.legacy_fax()
    schedule=KnockoutRunSchedule.on_one_week(week=position(legacy,5,1).week,
        qualification=(1,),main=(2,))
    schedule.validate_runtime_calendar(legacy)
    with pytest.raises(ValueError,match='only extend'):
        schedule.validate_runtime_calendar(RunCalendar(61,37,2000,51))


@pytest.mark.parametrize("w", [52, 61, 80])
def test_native_positions_equal_the_public_wire_projection(fax_source, w):
    from beta_engine.domain.tournaments.native_cross_week import expected_positions

    draw = _authority(fax_source).draw
    clock = RunCalendar(w, 37, 2025, 2)
    schedule = KnockoutRunSchedule(calendar=clock,
        qualification=tuple(position(clock, 5, n) for n in (1, 2, 3)),
        main=tuple(position(clock, 6, n) for n in range(1, 6)))
    public = plan_knockout_run_matches(draw=draw, schedule=schedule)
    from beta_engine.domain.tournaments.canonical_knockout_topology import project_canonical_draw_nodes
    from beta_engine.domain.run_packages import canonical_hash

    # Independently reproduce the pre-refactor public wire payload.
    topology = project_canonical_draw_nodes(draw=draw)
    runnable = {p.group_id for p in topology.plans}
    rows = []
    for bracket in (*draw.qualification_brackets, draw.main):
        rounds = schedule.qualification if bracket.draw_type == "qualification" else schedule.main
        for node in bracket.nodes:
            if node.node_id in runnable:
                rows.append(dict(match_id=node.node_id, draw_type=bracket.draw_type,
                                 round_number=node.round_number,
                                 position=rounds[node.round_number-1].model_dump(mode="json")))
    rows.sort(key=lambda r: (r["position"]["week"]["season_index"], r["position"]["week"]["week"],
                            r["position"]["slot"], r["match_id"]))
    payload = dict(schema_version="knockout_run_match_schedule.v1", draw_fingerprint=draw.fingerprint,
                   schedule_fingerprint=schedule.fingerprint, matches=rows,
                   bye_match_ids=list(topology.bye_match_ids), sporting_execution_ready=False)
    assert public == {**payload, "fingerprint": canonical_hash(payload)}
    old = {row["match_id"]: KnockoutRoundPosition.model_validate_json(json.dumps(row["position"]))
           for row in public["matches"]}
    new = expected_positions(SimpleNamespace(schedule=schedule), draw)
    assert new == old and list(new) == list(old)
    assert not set(new) & set(public["bye_match_ids"])
    assert len({id(p) for p in new.values()}) == len({p.chronological_key for p in old.values()})
    assert len({id(p) for p in new.values()}) < len(new)
    for p in new.values():
        assert all(p is not original for original in (*schedule.qualification, *schedule.main))
    second = knockout_run_match_positions(draw=draw, schedule=schedule)
    assert second == new and all(second[k] is not new[k] for k in new)
    # A new caller may modify its own dictionary but not another projection.
    new.clear()
    assert second == old


def test_native_positions_reject_bad_capacity_corrupt_nodes_and_invalid_round(fax_source):
    draw = _authority(fax_source).draw
    clock = RunCalendar.fax_default(start_year=2025, season_count=2)
    schedule = KnockoutRunSchedule(calendar=clock,
        qualification=tuple(position(clock, 5, n) for n in (1, 2, 3)),
        main=tuple(position(clock, 6, n) for n in range(1, 6)))
    with pytest.raises(ValueError, match="every physical Main round"):
        knockout_run_match_positions(draw=draw, schedule=schedule.model_copy(update={"main": schedule.main[:-1]}))
    bad_draw = draw.model_copy(update={"main": draw.main.model_copy(update={"nodes": draw.main.nodes[:-1]})})
    with pytest.raises(ValueError, match="topology is corrupt"):
        knockout_run_match_positions(draw=bad_draw, schedule=schedule)
    bad_round = schedule.main[-1].model_copy(update={"slot": 0})
    bad = schedule.model_copy(update={"main": (*schedule.main[:-1], bad_round)})
    with pytest.raises(ValueError):
        knockout_run_match_positions(draw=draw, schedule=bad)
