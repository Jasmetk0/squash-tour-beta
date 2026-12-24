"""Pure v12/v6 reducer tests; genuine World/Saved authority is tested over HTTP."""

from types import SimpleNamespace

import pytest

from beta_engine.application.calendar_tour_service import CalendarTourCommand
from beta_engine.domain.players.calendar_native_competition import (
    competition_checkpoint,
    count_played_continuations,
    native_projection_builder,
    native_projections,
    play_native_tournament,
    terminal_players,
)
from beta_engine.infrastructure.db.calendar_sporting_checkpoint import (
    parse_checkpoint_json,
)
from tests.domain.test_calendar_canonical_match import source
from tests.domain.test_calendar_native_sporting_checkpoint import prepared

pytestmark = pytest.mark.pr_critical


def fixture():
    cp, ctx = prepared(52, 1)
    world = SimpleNamespace(players=tuple(p.player for p in source().players))
    ids = ("newborn", "a", "b", "c")
    authority = SimpleNamespace(
        draw=SimpleNamespace(
            main=SimpleNamespace(
                slots=tuple(SimpleNamespace(player_id=pid) for pid in ids)
            )
        ),
        edition=SimpleNamespace(
            edition_id="native-event",
            start_slot=1,
            main_entrant_count=4,
            validity_weeks=52,
            point_table={"champion": 100, "finalist": 60, "semifinal": 30},
        ),
        execution_fingerprint="e" * 64,
    )
    command = CalendarTourCommand(
        command_id="play-native",
        action="play",
        edition_id="native-event",
        expected_saved_head="actual-saved-origin",
        expected_checkpoint_fingerprint=cp.fingerprint,
        seed=12,
        operator_label="Admin",
        audit_reason="Pure deterministic reducer fixture",
    )
    return cp, {
        "checkpoint": cp,
        "world": world,
        "lifecycle": ctx["lifecycle"][-1],
        "health": ctx["health"][-1],
        "source": ctx["source"],
        "clock": cp.week.calendar,
        "authority": authority,
        "command": command,
    }


def test_actual_matches_share_round_inputs_and_feed_winners_and_terminal_state():
    cp, inputs = fixture()
    old_bytes = cp.model_dump_json()
    old_hash = cp.fingerprint
    event, successor = play_native_tournament(**inputs)
    assert event.schema_version == "calendar_followup_knockout.v6"
    assert successor.schema_version == "calendar_sporting_checkpoint.v12"
    assert successor.competition_root.model_dump_json() == old_bytes
    assert successor.competition_root.fingerprint == old_hash
    one, two, final = event.matches
    assert one.source_checkpoint_fingerprint == two.source_checkpoint_fingerprint
    assert one.source_checkpoint_fingerprint != final.source_checkpoint_fingerprint
    records = {p.player_id: p for p in cp.players}
    for m in (one, two):
        for projection in m.canonical_projections:
            assert (
                projection.canonical_attributes
                == records[projection.player_id].attributes
            )
            assert projection.current_form == records[projection.player_id].current_form
    new = next(p for p in one.canonical_projections if p.player_id == "newborn")
    assert new.age == 15 and new.hidden_career_traits is None
    assert new.play_style == new.archetype == "unspecified"
    assert {p.player_id for p in final.canonical_projections} == {
        one.result.winner_player_id,
        two.result.winner_player_id,
    }
    effects = {e.player_id: e for m in (one, two) for e in m.effects}
    for p in final.canonical_projections:
        assert (p.current_form, p.match_sharpness, p.long_term_fatigue) == (
            effects[p.player_id].form_after,
            effects[p.player_id].sharpness_after,
            effects[p.player_id].fatigue_after,
        )
    assert next(p for p in successor.players if p.player_id == "d") == records["d"]
    assert parse_checkpoint_json(successor.model_dump_json()) == successor
    replay, replayed = play_native_tournament(**inputs)
    assert replay == event and replayed == successor


def test_future_or_retired_identity_cannot_enter_native_match_projection():
    cp, inputs = fixture()
    with pytest.raises(ValueError, match="not admitted"):
        native_projections(
            cp,
            inputs["world"],
            inputs["lifecycle"],
            inputs["source"],
            ("newborn", "future"),
        )
    life = inputs["lifecycle"].model_copy(
        update={
            "players": tuple(
                p.model_copy(update={"status": "retired"})
                if p.player_id == "newborn"
                else p
                for p in inputs["lifecycle"].players
            )
        }
    )
    with pytest.raises(ValueError, match="Retired"):
        native_projections(
            cp, inputs["world"], life, inputs["source"], ("newborn", "a")
        )
    assert competition_checkpoint(cp).competition_root is cp


def _sequential_terminal_players(players, matches):
    """Independent pre-optimization reference fold."""
    for match in matches:
        effects = {effect.player_id: effect for effect in match.effects}
        players = tuple(
            player.model_copy(
                update={
                    "current_form": effects[player.player_id].form_after,
                    "match_sharpness": effects[player.player_id].sharpness_after,
                    "long_term_fatigue": effects[player.player_id].fatigue_after,
                }
            )
            if player.player_id in effects
            else player
            for player in players
        )
    return players


def test_terminal_fold_matches_sequential_reference_with_repeated_effects():
    cp, inputs = fixture()
    event, _ = play_native_tournament(**inputs)
    players = cp.players
    original = cp.model_dump_json()
    assert terminal_players(players, iter(())) is players
    for matches in (event.matches, event.matches * 2, tuple(reversed(event.matches)),
                    (SimpleNamespace(effects=()),)):
        actual = terminal_players(players, iter(matches))
        expected = _sequential_terminal_players(players, matches)
        assert tuple(p.model_dump_json() for p in actual) == tuple(
            p.model_dump_json() for p in expected
        )
    assert cp.model_dump_json() == original


def test_projection_builder_indexes_each_roster_once_and_keeps_guards():
    cp, inputs = fixture()

    class Counted:
        def __init__(self, values):
            self.values = values
            self.iterations = 0

        def __iter__(self):
            self.iterations += 1
            return iter(self.values)

    records = Counted(cp.players)
    identities = Counted(inputs["lifecycle"].players)
    originals = Counted(inputs["world"].players)
    prospects = Counted(inputs["source"].records)
    project = native_projection_builder(
        SimpleNamespace(players=records, fingerprint=cp.fingerprint),
        SimpleNamespace(players=originals),
        SimpleNamespace(players=identities),
        SimpleNamespace(records=prospects),
    )
    for ids in (("newborn", "a"), ("b", "c"), ("a", "newborn")):
        assert project(ids) == native_projections(
            cp, inputs["world"], inputs["lifecycle"], inputs["source"], ids
        )
    with pytest.raises(ValueError, match="not admitted"):
        project(("newborn", "future"))
    with pytest.raises(ValueError, match="not admitted"):
        project(("newborn", "newborn"))
    assert [r.iterations for r in (records, identities, originals, prospects)] == [1, 1, 1, 1]


def test_global_terminal_projection_resets_on_full_weekly_roster():
    from beta_engine.domain.tournaments.calendar_global_slots import (
        CalendarNativeSportingWeek,
        GlobalCompetitionCheckpoint,
        GlobalSlot,
    )

    cp, inputs = fixture()
    event, successor = play_native_tournament(**inputs)
    # Construct only the fields read by this pure projection, not a persisted
    # checkpoint. Full chronology, validation and replay have separate tests.
    before = GlobalSlot.model_construct(accepted=event.matches[:2])
    reset = CalendarNativeSportingWeek.model_construct(
        advance=SimpleNamespace(target_players=successor.players)
    )
    after = GlobalSlot.model_construct(accepted=event.matches[2:])
    for events in ((before, after), (before, reset), (before, reset, after),
                   (before, reset, after, reset, before)):
        expected = cp.players
        for item in events:
            expected = (item.advance.target_players
                        if isinstance(item, CalendarNativeSportingWeek)
                        else _sequential_terminal_players(expected, item.accepted))
        checkpoint = GlobalCompetitionCheckpoint.model_construct(
            competition_root=cp, events=events
        )
        assert tuple(p.model_dump_json() for p in checkpoint._terminal_players()) == tuple(
            p.model_dump_json() for p in expected
        )


def test_continuation_count_matches_materialized_native_and_fork_history():
    from beta_engine.domain.native_fork_runtime import ForkCompetitionView
    from beta_engine.domain.tournaments.calendar_global_slots import (
        CalendarNativeSportingWeek,
        GlobalCompetitionCheckpoint,
        GlobalSlot,
    )

    cp, inputs = fixture()
    event, successor = play_native_tournament(**inputs)
    reset = CalendarNativeSportingWeek.model_construct(
        advance=SimpleNamespace(target_players=successor.players)
    )
    empty = GlobalSlot.model_construct(accepted=())
    partial = GlobalSlot.model_construct(accepted=event.matches[:1])
    complete = GlobalSlot.model_construct(accepted=event.matches)
    # Construct only the fields required by the read-only count. Include both
    # inherited evidence and new accepted records, not scheduled matches.
    for events in ((), (empty,), (event, reset, partial), (event, complete)):
        global_cp = GlobalCompetitionCheckpoint.model_construct(
            competition_root=successor, events=events
        )
        for checkpoint in (cp, successor, global_cp, ForkCompetitionView(
            SimpleNamespace(tournaments=(event,), global_slots=(empty, partial)),
            global_cp, events=(event,),
        )):
            assert count_played_continuations(checkpoint) == len(
                checkpoint.played_continuations
            )
    assert count_played_continuations(SimpleNamespace(played_continuations=())) == 0


def test_continuation_count_does_not_read_full_inherited_matches():
    from beta_engine.domain.native_fork_runtime import ForkCompetitionView
    from beta_engine.domain.tournaments.calendar_global_slots import (
        GlobalCompetitionCheckpoint,
        GlobalSlot,
    )

    class CountOnlyRoot:
        played_continuation_count = 5000

        @property
        def played_continuations(self):
            raise AssertionError("count must not reconstruct accepted records")

    partial = GlobalSlot.model_construct(accepted=(object(), object()))
    global_cp = GlobalCompetitionCheckpoint.model_construct(
        competition_root=CountOnlyRoot(), events=(partial,)
    )
    fork = ForkCompetitionView(
        SimpleNamespace(tournaments=(), global_slots=(partial,)), global_cp
    )
    assert count_played_continuations(global_cp) == 5002
    assert count_played_continuations(fork) == 5004


def test_l5_count_includes_closed_match_summary_and_restores_scope():
    from beta_engine.domain.tournaments.calendar_global_slots import (
        GlobalCompetitionCheckpoint,
        GlobalSlot,
    )
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime
    from beta_engine.domain.native_fork_runtime import ForkCompetitionView

    checkpoint = GlobalCompetitionCheckpoint.model_construct(
        competition_root=SimpleNamespace(played_continuations=()),
        events=(GlobalSlot.model_construct(accepted=(object(), object())),),
    )
    runtime = L5Runtime.__new__(L5Runtime)
    runtime.summary = {"closed_played": 5000}
    fork = ForkCompetitionView(
        SimpleNamespace(tournaments=(), global_slots=()), checkpoint
    )
    assert count_played_continuations(checkpoint) == 2
    with runtime._l5_patches():
        assert count_played_continuations(checkpoint) == len(
            checkpoint.played_continuations
        ) == 5002
        # The existing fork tuple concatenation observes only the physical
        # window of this artificial L5 source, not the overridden tuple len.
        assert count_played_continuations(fork) == len(
            fork.played_continuations
        ) == 2
        with runtime._l5_patches():
            assert count_played_continuations(checkpoint) == 5002
            assert count_played_continuations(fork) == 2
    assert count_played_continuations(checkpoint) == 2
