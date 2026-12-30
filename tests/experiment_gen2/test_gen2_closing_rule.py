"""The tighter closing rule is chosen once per career and read everywhere."""
from types import SimpleNamespace

import pytest

from beta_engine.domain.players.calendar_native_sporting_checkpoint import CalendarNativeSportingWeek
from beta_engine.domain.tournaments.calendar_global_slots import GlobalSlot, split_editions
from beta_engine.domain.tournaments.native_cross_week import CROSS_BINDING_SCHEMA
from beta_engine.experiment_gen2 import closing_rule, k27
from beta_engine.experiment_gen2.ledger import G2IntegrityError


def _made(cls, **fields):
    event = object.__new__(cls)
    object.__setattr__(event, "__dict__", fields)
    return event


def _week(ordinal):
    return SimpleNamespace(ordinal=ordinal)


def _start(ordinal):
    return _made(CalendarNativeSportingWeek, advance=SimpleNamespace(target_week=_week(ordinal)))


def _slot(ordinal, **editions):
    """``editions``: name -> first week of a cross-week schedule, or None for an ordinary Edition."""
    return _made(GlobalSlot, week=_week(ordinal), accepted=(), authorities=tuple(SimpleNamespace(
        edition=SimpleNamespace(edition_id=name),
        canonical_binding=None if first is None else SimpleNamespace(
            schema_version=CROSS_BINDING_SCHEMA,
            schedule=SimpleNamespace(qualification=(SimpleNamespace(week=_week(first)),))),
    ) for name, first in editions.items()))


def test_the_rule_is_chosen_at_creation_and_stays(monkeypatch):
    monkeypatch.delenv(closing_rule.FLAG, raising=False)
    assert closing_rule.chosen() == {} and closing_rule.policy_of({}) == "g2.l5.closing.v1"
    monkeypatch.setenv(closing_rule.FLAG, "v2")
    summary = closing_rule.chosen()
    # An existing career does not look at the setting.
    assert closing_rule.policy_of({}) == "g2.l5.closing.v1" and closing_rule.policy_of({"k27": {}}) == k27.POLICY
    monkeypatch.delenv(closing_rule.FLAG)
    assert closing_rule.policy_of(summary) == "g2.l5.closing.v2"
    later = {**summary, "k27": {}}
    later["closing_policy"] = closing_rule.policy_of(later)
    assert later["closing_policy"] == "g2.l5.closing.k27.v2" == closing_rule.policy_of(later)
    # A summary with a foreign identity never equals the one it must carry.
    for foreign in ({"closing_policy": "g2.l5.closing.v3"}, {"closing_policy": k27.POLICY},
                    {"closing_policy": "g2.l5.closing.v2", "k27": {}}, {"closing_policy": "g2.l5.closing.k27.v2"}):
        assert closing_rule.policy_of(foreign) != foreign["closing_policy"]
    monkeypatch.setenv(closing_rule.FLAG, "v3")
    with pytest.raises(ValueError):
        closing_rule.chosen()


def test_an_edition_is_split_when_its_schedule_begins_before_the_window():
    events = (_start(9), _slot(9, P01=8, G03=9, B01=None), _start(10), _slot(10, G03=9))
    assert split_editions(events) == {"P01"}
    assert split_editions(events[1:]) == split_editions(()) == frozenset()  # no week to compare with

    def window(closed, policy):
        return SimpleNamespace(summary={"closing_policy": policy}, sink=None, state=SimpleNamespace(editions=()), closed={
            "tour.editions": SimpleNamespace(contains=lambda _, key: key in closed)})

    closing_rule.check_window(window({"ed:P01"}, "g2.l5.closing.v2"), events)
    closing_rule.check_window(window((), "g2.l5.closing.v1"), events[2:3])
    with pytest.raises(G2IntegrityError, match="inside an Edition$"):
        closing_rule.check_window(window({"ed:P01"}, "g2.l5.closing.v1"), events)
    with pytest.raises(G2IntegrityError, match="not closed"):
        closing_rule.check_window(window({"ed:G03"}, "g2.l5.closing.v2"), events)


def _part(start, *editions):
    return start, (f"d{start}",), tuple(f"match:{eid}:main:R1-1" for eid in editions) + (f"cmd:{start}",)


def test_only_parts_which_share_an_edition_are_joined():
    alone = [_part(0, "A"), _part(1), _part(2, "B", "C"), _part(3, "D")]
    assert closing_rule.chains(alone) == alone
    parts = [_part(0, "A"), _part(1, "B"), _part(2, "C"), _part(3, "B", "D"), _part(4, "D"), _part(5, "E")]
    joined = closing_rule.chains(parts)
    assert [(start, digests) for start, digests, _ in joined] == [
        (0, ("d0",)), (1, ("d1", "d2", "d3", "d4")), (5, ("d5",))]
    assert joined[1][2] == tuple(key for part in parts[1:5] for key in part[2])
    assert closing_rule.chains([]) == []
