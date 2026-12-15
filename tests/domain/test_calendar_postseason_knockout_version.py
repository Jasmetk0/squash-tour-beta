"""Fast contract gate: a post-season real Tour match must not downgrade v10.

The full HTTP/SQLite test validates actual player/rally effects and independent
signed replay; this small test isolates the event reducer's *version choice*
to keep CI useful instead of waiting through the long tournament twice.
"""
import json
from types import SimpleNamespace

import pytest

from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.calendar.run_week_position import RunWeekPosition
from beta_engine.domain.players import calendar_followup_knockout as followup
from beta_engine.domain.players import calendar_sporting_checkpoint as sporting

pytestmark=pytest.mark.pr_critical


@pytest.mark.parametrize(
    "checkpoint_version,event_version,expected",
    [
        ("calendar_sporting_checkpoint.v10","calendar_followup_knockout.v5","calendar_sporting_checkpoint.v10"),
        ("calendar_sporting_checkpoint.v9","calendar_followup_knockout.v5","calendar_sporting_checkpoint.v9"),
        ("calendar_sporting_checkpoint.v8","calendar_followup_knockout.v4","calendar_sporting_checkpoint.v8"),
    ],
)
def test_after_season_knockout_retains_exact_original_checkpoint_version(
    monkeypatch,checkpoint_version,event_version,expected
):
    clock=RunCalendar(4,2,2030,3)
    week=RunWeekPosition(calendar=clock,season_index=1,week=1)
    previous=SimpleNamespace(
        schema_version=checkpoint_version,run_id="r",branch_id="b",
        fingerprint="a"*64,week=week,
        week_events=("season-event",), weekly_advances=(),played_continuations=(),
        tournaments=(),closures=(),players=(SimpleNamespace(player_id="p"),),
    )
    previous.model_copy=lambda *,update: SimpleNamespace(
        model_dump_json=lambda:json.dumps({
            'schema_version':update['schema_version'],
            'event_count':len(update['week_events']),
        })
    )
    event=SimpleNamespace(
        schema_version=event_version,run_id="r",branch_id="b",
        command_id="tour-match",tournament_id="s2-cup",
        source_checkpoint_fingerprint="a"*64,week=week,
        entrant_ids=("p",),matches=(),
    )
    monkeypatch.setattr(followup,"append_continuation",lambda prior,*a,**kw:prior)
    monkeypatch.setattr(
        sporting.CalendarSportingCheckpoint,"model_validate_json",
        classmethod(lambda cls,body:json.loads(body))
    )
    result=followup.append_followup_knockout(previous,object(),event)
    assert result["schema_version"]==expected
    assert result["event_count"]==2


def test_season_reducer_rejects_foreign_sources_before_replay(monkeypatch):
    clock=RunCalendar(4,2,2030,3)
    week=RunWeekPosition(calendar=clock,season_index=1,week=1)
    state=SimpleNamespace(
        schema_version="calendar_sporting_checkpoint.v10",
        run_id="r",branch_id="b",week=week,fingerprint="a"*64,
        week_events=(object(),),weekly_advances=(),played_continuations=(),
        tournaments=(),closures=(),players=(SimpleNamespace(player_id="p"),),
    )
    # A supported (non-v6) event version, so the identity fence itself rejects.
    foreign=SimpleNamespace(
        schema_version="calendar_followup_knockout.v5",
        run_id="r",branch_id="foreign",source_checkpoint_fingerprint="a"*64,
        week=week,command_id="c",tournament_id="t",entrant_ids=("p",),matches=(),
    )
    monkeypatch.setattr(
        followup,"append_continuation",
        lambda *_args,**_kw: (_ for _ in ()).throw(AssertionError("unexpected replay"))
    )
    with pytest.raises(ValueError,match="source/roster or identity"):
        followup.append_followup_knockout(state,object(),foreign)


@pytest.mark.parametrize(
    ("field", "foreign_value"),
    [
        ("run_id", "other-run"),
        ("branch_id", "other-branch"),
        ("source_checkpoint_fingerprint", "b" * 64),
    ],
    ids=["run", "branch", "predecessor"],
)
def test_postseason_rejects_foreign_identity_before_the_first_continuation(
    monkeypatch, field: str, foreign_value: str,
) -> None:
    clock = RunCalendar(4, 2, 2030, 3)
    week = RunWeekPosition(calendar=clock, season_index=1, week=1)
    entrants = ("p1", "p2", "p3", "p4")
    state = SimpleNamespace(
        schema_version="calendar_sporting_checkpoint.v10",
        run_id="r", branch_id="b", week=week, fingerprint="a" * 64,
        week_events=(object(),), weekly_advances=(), played_continuations=(),
        tournaments=(), closures=(),
        players=tuple(SimpleNamespace(player_id=pid) for pid in entrants),
    )
    # A sequence starting at two must fail inside the real continuation reducer.
    # The outer identity check must reject a foreign event before reaching it.
    local = SimpleNamespace(
        schema_version="calendar_followup_knockout.v5",
        run_id="r", branch_id="b", source_checkpoint_fingerprint=state.fingerprint,
        week=week, command_id="c", tournament_id="t", entrant_ids=entrants,
        matches=tuple(
            SimpleNamespace(
                schema_version="calendar_continuation_match.v2",
                week=week, run_id="r", branch_id="b", sequence=i,
                source_checkpoint_fingerprint=state.fingerprint,
                command_id=f"c:{stage}", match_id=f"t:{stage}",
            )
            for i, stage in enumerate(("sf1", "sf2", "final"), start=2)
        ),
    )
    foreign = SimpleNamespace(**{**vars(local), field: foreign_value})
    replayed = []
    replay = followup.append_continuation

    def observe(checkpoint, world, entry, **kwargs):
        replayed.append(entry)
        return replay(checkpoint, world, entry, **kwargs)

    monkeypatch.setattr(followup, "append_continuation", observe)
    # Probe the reducer directly with a malformed outer event.
    with pytest.raises(ValueError, match="Knockout source/roster or identity"):
        followup.append_followup_knockout(state, object(), foreign)
    assert replayed == []

    # Keep the event and its nested matches aligned. Only the checkpoint differs.
    checkpoint_field = "fingerprint" if field == "source_checkpoint_fingerprint" else field
    foreign_state = SimpleNamespace(**{**vars(state), checkpoint_field: foreign_value})
    with pytest.raises(ValueError, match="Knockout source/roster or identity"):
        followup.append_followup_knockout(foreign_state, object(), local)
    assert replayed == []

    with pytest.raises(ValueError, match="Continuation predecessor, identity, order or calendar"):
        followup.append_followup_knockout(state, object(), local)
    assert replayed == [local.matches[0]]
