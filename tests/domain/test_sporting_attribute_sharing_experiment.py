"""Only exact immutable attribute pairs are shared between sporting stages."""
from types import SimpleNamespace
from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.calendar.run_week_position import RunWeekPosition
from beta_engine.domain.players.attribute_catalog import CANONICAL_PLAYER_ATTRIBUTES
from beta_engine.domain.players.sporting import PlayerSportingRecord
from beta_engine.domain.players.calendar_sporting_week import (
    CalendarAnnualDevelopmentPolicy, develop_and_recover,
)


def test_unchanged_attribute_sharing_and_mutable_pair_fallback():
    week = RunWeekPosition(calendar=RunCalendar.earth_default(), season_index=0, week=1)
    player = PlayerSportingRecord(
        player_id="a", attributes=tuple((a, 100) for a in CANONICAL_PLAYER_ATTRIBUTES),
        potential_ovr=150, potential_identity="a", potential_provenance="fixture",
        development_timing="Standard", current_form=100, long_term_form_norm=100,
        match_sharpness=100, long_term_fatigue=10,
    )
    world = SimpleNamespace(players=(SimpleNamespace(player_id="a", birth_year=1980, birth_year_week=1),))
    policy = CalendarAnnualDevelopmentPolicy(
        annual_change_basis_points=0, annual_form_influence_basis_points=0,
    )
    def run(row):
        return develop_and_recover(
            SimpleNamespace(players=(row,), week=week, fingerprint="0"*64),
            world, completed_week=week, seed=1986, policy=policy, counts=(("a", 0),),
        )
    d, r = run(player)
    assert d[0] is not player and r[0] is not d[0]
    assert d[0].attributes is player.attributes is r[0].attributes
    assert r[0].long_term_fatigue == 2 and player.long_term_fatigue == 10
    assert PlayerSportingRecord.model_validate_json(r[0].model_dump_json()) == r[0]
    mutable = [list(pair) for pair in player.attributes]
    bad = player.model_copy(update={"attributes": mutable})
    md, mr = run(bad)
    assert md == d and mr == r
    assert type(md[0].attributes) is tuple
    assert all(type(pair) is tuple for pair in md[0].attributes)
    mutable[0][1] = 999
    assert md[0].attributes[0][1] == 100
