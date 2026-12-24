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


def _other_main(*, eid="other", branch="b", start=0, candidates=None):
    from beta_engine.application.native_entry_validation import ConcurrentMain
    from beta_engine.domain.run_packages import canonical_hash
    from beta_engine.domain.tournaments.opening_main import AnnouncedOpeningMain, OpeningMainTiming
    from beta_engine.domain.tournaments.prestart_entry import ANNOUNCEMENT, PublicAnnouncement

    def at(offset):
        return entry_position(RunCalendar.fax_default(), offset)

    timing = OpeningMainTiming(announcement=at(-1), main_open=at(start), draw=at(6))
    notice = PublicAnnouncement(
        schema_version=ANNOUNCEMENT, event_id=eid, run_id="r", branch_id=branch,
        record_id="n", effective=at(-1), provenance="test", source_fingerprint="7" * 64,
        edition_version="8" * 64, timing_fingerprint=canonical_hash(timing.model_dump(mode="json")),
    )
    return ConcurrentMain(
        binding=AnnouncedOpeningMain(timing=timing, announcement=notice),
        play=at(7), candidates={"Q": "7" * 64, "A": "8" * 64} if candidates is None else candidates,
        source_fingerprint="f" * 64,
    )


def test_one_player_can_apply_to_two_distinct_play_weeks_in_one_slot(case):
    resolved, batch, field = close_native_qualification(**case, concurrent_main=_other_main())
    assert len({v.source_slot_fingerprint for v in resolved.validations}) == 1
    assert {v.source_slot_fingerprint for v in resolved.validations} == {resolved.slot.fingerprint}
    assert sorted((s.event_id, s.player_id, s.entry_window) for s in batch.submissions) == [
        ("event", "Q", "qualification"), ("event", "Y", "qualification"),
        ("other", "A", "main"), ("other", "Q", "main"),
    ]
    assert field.direct_main_player_ids == ("A", "B")
    assert field.qualification_player_ids == ("Q", "C")
    assert field.below_qualification_cut_player_ids == ("X", "Y")
    reversed_main = _other_main(candidates={"A": "8" * 64, "Q": "7" * 64})
    assert close_native_qualification(**case, concurrent_main=reversed_main) == (resolved, batch, field)


@pytest.mark.parametrize("changes", [
    {"eid": "event"}, {"branch": "other"}, {"start": 1},
    {"candidates": {"A": "6" * 64}}, {"candidates": {"absent": "7" * 64}},
])
def test_bad_concurrent_decision_rejects_complete_slot(case, changes):
    with pytest.raises(ValueError):
        close_native_qualification(**case, concurrent_main=_other_main(**changes))


def test_opening_notice_is_public_only_from_the_signed_opening_command():
    from beta_engine.domain.tournaments.opening_main import opening_publication
    from beta_engine.domain.tournaments.calendar_tour import turn_pro_home_opportunities

    calendar = RunCalendar.fax_default()
    week = entry_position(calendar, 0).model_dump(mode="json")
    event = {
        "kind": "opening_edition_announced", "week": week,
        "announced_edition_ids": ["FAX-ACCEPT-WT-012"], "name": "Test",
        "category": "PLATINUM", "host_country": "CZE",
        "main_open": entry_position(calendar, 1).model_dump(mode="json"),
        "play_week": entry_position(calendar, 8).model_dump(mode="json"),
    }
    receipt = Record(
        command_id="entry",
        request={"explicit_confirmation": True, "command": {
            "action": "resolve-live-entry", "command_id": "entry", "data": {"scope": "fax-opening-week.v1"},
        }},
        result={"action": "resolve-live-entry", "command_id": "entry", "entry": {
            "schema_version": "fax_opening_week.v1", "opening_public_event": dict(event, private=True),
            "week": week, "validation": {"secret": "not public"},
            "preannounced_hosts": [{"host_country": "SWE", "play_week": entry_position(calendar, 1).model_dump(mode="json")}],
        }},
    )
    state = Record(receipts=(receipt,), editions=())
    assert opening_publication(state) == event
    for ordinal in (0, 1, 8, 9):
        opportunity = turn_pro_home_opportunities(
            state, entry_position(calendar, ordinal), {"home": "CZE", "earlier": "SWE", "away": "GER"}
        )
        expected = {"home": True} if 1 <= ordinal <= 8 else {}
        if ordinal == 1:
            expected["earlier"] = True
        assert opportunity == expected
    receipt.request["command"]["data"] = {}
    with pytest.raises(ValueError, match="public event"):
        opening_publication(state)


def test_opening_cut_rejects_reordered_wild_cards_with_valid_authority(case):
    from beta_engine.application.fax_first_live_qualification import nominate_next_below_cut
    from beta_engine.application.fax_live_entry_draw import _check_cut
    from beta_engine.domain.tournaments.wild_card_authority import TournamentWildCardAuthorityBuilder

    case["capacity"] = TournamentEntryFieldCapacity(
        main_draw_size=4, qualification_draw_size=2, qualifier_spots=1, wild_card_slots=2,
    )
    _, batch, field = close_native_qualification(**case)
    assert field.below_qualification_cut_player_ids == ("C", "X", "Y")
    entry = dict(qualification_count=2, submission_batch_fingerprint=batch.fingerprint,
                 wc_policy="fax-next-below-cut.v1")

    def build(ids):
        return TournamentWildCardAuthorityBuilder.build(
            field=field, command_id="fax-wc-event", field_sequence=1,
            original_wild_card_player_ids=ids,
        )

    expected = build(("C", "X"))
    assert nominate_next_below_cut(case["life"], field) == expected
    _check_cut(entry, 2, batch, expected, field, case["authority"])
    reversed_wc = build(("X", "C"))
    with pytest.raises(ValueError, match="Live field differs"):
        _check_cut(entry, 2, batch, reversed_wc, field, case["authority"])
