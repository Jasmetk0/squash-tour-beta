"""Shared validation contracts for native qualification across Run start."""

from types import SimpleNamespace as Record

import pytest

from beta_engine.application.native_entry_validation import (
    NativeEntryResolution,
    close_native_qualification,
)
from beta_engine.domain.calendar.prestart_week import entry_position
from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.tournaments.application_submission_authority import (
    TournamentApplicationSubmissionAuthority,
)
from beta_engine.domain.tournaments.edition_entry_timing import PrestartEntryTiming
from beta_engine.domain.tournaments.entry_field import TournamentEntryFieldCapacity
from beta_engine.domain.tournaments.run_entry_decision_slot import RunEntryDecisionSlotAuthority

pytestmark = pytest.mark.pr_critical


class Policy:
    requires_turn_pro = True

    def model_dump(self, **kwargs):
        return {"policy": "v87"}


@pytest.fixture
def case():
    clock = RunCalendar.fax_default()

    def at(offset):
        return entry_position(clock, offset)

    # Q enters last but ranks first. X and Y enter at slot 1 of different
    # weeks, and their NR tokens would reverse chronological order.
    ranking = Record(
        effective=at(-1),
        fingerprint="1" * 64,
        rows=[Record(player_id=pid, rank=i) for i, pid in enumerate("QABC", 1)],
    )
    timing = PrestartEntryTiming(
        schema_version="prestart_entry_timing.v1",
        announcement=at(-3), main_open=at(-2), draw=at(4),
    )
    binding = Record(
        announcement=Record(event_id="event"),
        timing=timing, publication=ranking, fingerprint="2" * 64,
    )
    scope = dict(run_id="r", branch_id="b", event_id="event")
    authority = Record(
        **scope, ranking_snapshot=ranking,
        ranking_snapshot_fingerprint=ranking.fingerprint, fingerprint=binding.fingerprint,
    )
    main = tuple(
        TournamentApplicationSubmissionAuthority(
            schema_version="tournament_application_submission_authority.v3",
            **scope, player_id=pid, application_id="main-" + pid,
            entry_window="main", submission_week=at(-2), decision_slot_ordinal=1,
            nr_tie_break_token="z-" + pid, validation_authority_id="v-" + pid,
            validation_authority_fingerprint="3" * 64, provenance="original",
        )
        for pid in "ABCX"
    )
    players = [Record(player_id=p, status="active", tie_break_token=p,
                      tour_entry_week=at(0)) for p in "QY"]
    players.extend(
        Record(player_id=p, status="active", tie_break_token="z-" + p, tour_entry_week=at(0))
        for p in "ABCX"
    )
    life = Record(run_id="r", branch_id="b", players=players,
                  policy=Policy(), week=at(0), fingerprint="4" * 64)
    return dict(
        life=life, play=at(5), authority=authority, binding=binding,
        capacity=TournamentEntryFieldCapacity(
            main_draw_size=4, qualification_draw_size=2, qualifier_spots=1, wild_card_slots=1,
        ),
        main=main, candidates={"Y": "5" * 64, "Q": "6" * 64}, slot_ordinal=1,
    )


def test_order_independent_cut_and_exact_calendar(case):
    resolved, batch, field = close_native_qualification(**case)
    assert batch.schema_version.endswith(".v2")
    assert {s.player_id for s in batch.submissions} == {"Q", "Y"}
    assert field.direct_main_player_ids == ("A", "B")
    assert field.qualification_player_ids == ("Q", "C")
    assert field.below_qualification_cut_player_ids == ("X", "Y")
    assert NativeEntryResolution.model_validate_json(resolved.model_dump_json()) == resolved
    with pytest.raises(ValueError):
        RunEntryDecisionSlotAuthority.model_validate_json(resolved.slot.model_dump_json())
    case["main"] = case["main"][::-1]
    case["candidates"] = dict(reversed(list(case["candidates"].items())))
    assert close_native_qualification(**case) == (resolved, batch, field)


def test_no_extra_q_keeps_original_main(case):
    resolved, batch, field = close_native_qualification(**dict(case, candidates={}))
    assert batch is None and not resolved.validations
    assert field.qualification_player_ids == ("C", "X")


@pytest.mark.parametrize("error", [
    "duplicate", "duplicated_source", "foreign", "retired", "nonpro", "late", "stale_cut",
    "wrong_week", "missing_main", "retired_main", "changed_token", "legacy", "publication",
])
def test_reject_incomplete_or_foreign_slot(case, error):
    if error == "duplicate":
        case["candidates"]["X"] = "7" * 64
    elif error == "duplicated_source":
        case["candidates"]["Y"] = case["candidates"]["Q"]
    elif error == "foreign":
        case["authority"].branch_id = "other"
    elif error == "missing_main":
        case["life"].players.pop()
    elif error == "retired_main":
        case["life"].players[-1].status = "retired"
    elif error == "changed_token":
        case["life"].players[-1].tie_break_token = "changed"
    elif error == "publication":
        case["binding"].publication.effective = case["main"][0].submission_week
    elif error == "legacy":
        from beta_engine.domain.rankings.official import RankingWeek

        case["main"] = (case["main"][0].model_copy(update={
            "submission_week": RankingWeek(season_index=0, week=1),
            "schema_version": "tournament_application_submission_authority.v1",
        }),)
    elif error == "retired":
        case["life"].players[0].status = "retired"
    elif error == "nonpro":
        case["life"].players[0].tour_entry_week = None
    elif error == "late":
        case["life"].players[0].tour_entry_week = case["play"]
    elif error == "stale_cut":
        case["authority"].ranking_snapshot_fingerprint = "8" * 64
    else:
        case["life"].week = case["play"]
    with pytest.raises(ValueError):
        close_native_qualification(**case)


@pytest.mark.parametrize("pid", ["A", "Q", "Y"])
def test_w5_player_still_has_turn_pro_date_after_retiring(case, pid):
    from beta_engine.application.prestart_draw import _require_available_draw_players

    life = case["life"]
    life.week = case["binding"].timing.draw
    draw = Record(direct_main_player_ids=("A",), qualification_player_ids=("Q",),
                  wild_card_player_ids=("Y",))
    _require_available_draw_players(life, draw)
    player = next(p for p in life.players if p.player_id == pid)
    player.status = "retired"
    assert player.tour_entry_week.ordinal == 0
    with pytest.raises(ValueError, match="active professional"):
        _require_available_draw_players(life, draw)
