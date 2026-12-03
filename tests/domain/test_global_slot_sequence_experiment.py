"""Check slot numbering without invoking the match engine."""
from types import SimpleNamespace

import pytest
from pydantic import BaseModel

from beta_engine.domain.tournaments.calendar_global_slots import (
    GlobalCompetitionCheckpoint, _sequence_slot_matches,
)


class Match(BaseModel):
    match_id: str
    sequence: int = 1


@pytest.mark.parametrize("count", [0, 1, 4, 32])
def test_exact_v13_numbering(monkeypatch, count):
    # Synthetic owner: exercise the real property and helper, not Signed authority.
    cp = GlobalCompetitionCheckpoint.model_construct(
        competition_root=SimpleNamespace(played_continuations=tuple(range(3007))),
        events=(),
    )
    items = [Match(match_id=f"m{i:03}") for i in reversed(range(count))]
    original = GlobalCompetitionCheckpoint.played_continuations.fget
    calls = []
    def counted(self):
        calls.append(self)
        return original(self)
    monkeypatch.setattr(GlobalCompetitionCheckpoint, "played_continuations", property(counted))
    result = _sequence_slot_matches(cp, items)
    assert [m.match_id for m in result] == sorted(m.match_id for m in items)
    assert [m.sequence for m in result] == list(range(3008, 3008+count))
    assert len(calls) == bool(count)
    assert all(m.sequence == 1 for m in items)


def test_other_checkpoint_keeps_per_item_reads():
    class Other:
        calls = 0
        @property
        def played_continuations(self):
            self.calls += 1
            return tuple(range(self.calls))
    owner = Other()
    items = [Match(match_id="b"), Match(match_id="a")]
    assert [m.sequence for m in _sequence_slot_matches(owner, items)] == [2, 4]
    assert owner.calls == 2
