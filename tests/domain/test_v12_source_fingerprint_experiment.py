"""Verify the exact v12 shortcut and the original fallback on a real domain fixture."""
from beta_engine.domain.players.calendar_native_competition import (
    CalendarNativeCompetitionCheckpoint, competition_checkpoint, play_native_tournament,
)
from tests.domain.test_calendar_native_competition import fixture


def test_native_tournament_reuses_only_exact_v12_fingerprint(monkeypatch):
    root, inputs = fixture()
    cp = competition_checkpoint(root)

    class OtherCheckpoint(CalendarNativeCompetitionCheckpoint):
        pass

    fallback = OtherCheckpoint.model_validate_json(cp.model_dump_json())
    original_get = CalendarNativeCompetitionCheckpoint.fingerprint.fget
    calls = {id(cp): 0, id(fallback): 0}

    def counted(self):
        if id(self) in calls:
            calls[id(self)] += 1
        return original_get(self)

    monkeypatch.setattr(CalendarNativeCompetitionCheckpoint, "fingerprint", property(counted))
    before = cp.model_dump_json()
    cmd = inputs["command"].model_copy(update={"expected_checkpoint_fingerprint": original_get(cp)})
    a, sa = play_native_tournament(**(inputs | {"checkpoint": fallback, "command": cmd}))
    b, sb = play_native_tournament(**(inputs | {"checkpoint": cp, "command": cmd}))
    assert calls[id(cp)] == 1
    assert calls[id(fallback)] == 4
    assert a.model_dump_json() == b.model_dump_json()
    assert sa.model_dump_json() == sb.model_dump_json()
    assert cp.model_dump_json() == fallback.model_dump_json() == before
