"""Actual group standings builder, synthetic accepted-match envelope."""
from types import SimpleNamespace as N

from beta_engine.domain.tournaments import calendar_groups as groups
from tests.domain.test_tournament_group_standings_authority import played, schedule_three


def test_plan_exposes_same_derived_standings_without_rebuilding(monkeypatch):
    schedule = schedule_three()
    authority = N(draw=N(schedule=schedule),
                  edition=N(start_slot=1, group_configuration=N(format_kind="groups", knockout_best_of=5)))
    matches = {
        m.match_id: N(result=played(m.match_id, m.top_player_id, m.bottom_player_id,
                                   m.top_player_id, (2, 0)), fingerprint=str(i+1)*64)
        for i, m in enumerate(schedule.matches)
    }
    expected = groups.group_standings(authority, matches)
    original = groups.group_standings
    calls = []

    def counted(*args, **kwargs):
        calls.append(1)
        return original(*args, **kwargs)

    monkeypatch.setattr(groups, "group_standings", counted)
    plan, evidence, bracket = groups._group_plan_with_evidence(authority, matches)
    assert len(calls) == 1
    assert evidence.model_dump_json() == expected.model_dump_json()
    assert bracket is None
    assert groups.group_plan(authority, matches) == plan
    assert len(calls) == 2
    partial = dict(matches)
    partial.pop(schedule.matches[-1].match_id)
    assert groups._group_plan_with_evidence(authority, partial) == (plan, None, None)
    assert len(calls) == 2
