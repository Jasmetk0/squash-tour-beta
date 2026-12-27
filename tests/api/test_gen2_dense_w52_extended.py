"""Opt-in extension of the private W52 campaign. No play in preflight."""
from collections import Counter
from copy import deepcopy

import pytest

from beta_engine.domain.run_packages import canonical_hash
from tests.api.test_gen2_ordinary_template_package import _create, _entry
from tests.api.test_gen2_ordinary_template_seed_execution import _resolve_draw, _seeded
from tests.api.test_gen2_ordinary_template_wild_cards import OPEN28
from tests.support.dense_w52 import campaign, preflight
from tests.support.dense_w52_draws import _check_identity, _check_major, _check_masters
from tests.support.dense_w52_memory import _memory_kib
from tests.support.dense_w52_play import TWO_SEASON_STOPS
from tests.support.dense_w52_stage import SCHEMA, check_parent
from tests.support.ordinary_template_season_runner import _week_metrics

pytestmark = pytest.mark.smoke


def test_two_seasons_share_rules_but_have_distinct_dates_and_owners():
    early, request, population = campaign(two_seasons=True)
    assert early.calendar == request.calendar and request.calendar.season_count == 3
    assert population == 384 and len(request.editions) == 84
    planned = preflight(request)
    assert sum(planned.values()) == 6250
    assert TWO_SEASON_STOPS[-1] == 105 and max(planned) == 104
    groups = Counter(i.profile.joint_entry.group_id for i in request.editions if i.profile.joint_entry)
    assert len(groups) == 18 and set(groups.values()) == {3}
    by_id = {i.source.edition_id: i for i in request.editions}
    assert len(by_id) == 84
    for other in request.editions:
        week = other.source.schedule.qualification[0].week
        if week.season_index == 1 and week.week >= 9:
            original = by_id[other.source.edition_id.replace("wave-2-", "wave-1-")]
            assert other.components == original.components
            assert other.phase_policy == original.phase_policy
            assert other.nominations == original.nominations
            assert week.ordinal == original.source.schedule.qualification[0].week.ordinal + 52
    before = canonical_hash(campaign()[1].model_dump(mode="json"))
    after = canonical_hash(request.model_dump(mode="json"))
    assert before != after
    record = dict(schema=SCHEMA, week=58, source=before, saved_root="root", tour_fingerprint="tour",
                  prior_entry="S1-W52", matches=[str(i) for i in range(3233)])
    with pytest.raises(ValueError, match="Different dense"):
        check_parent(record, after, planned, 63, stops=TWO_SEASON_STOPS)
    check_parent(dict(record, source=after), after, planned, 63, stops=TWO_SEASON_STOPS)


def _draw(capacity, seeds, byes, sections, width):
    def bracket(size, n, empty):
        return dict(slots=[{"seed_number": i+1} if i < n else {} for i in range(size)],
                    bye_slot_indexes=list(range(empty)))

    return dict(main=bracket(capacity, seeds, byes),
                qualification_sections=[bracket(width, 2, 0) for _ in range(sections)])


def test_masters_rejects_lost_bye_or_double_entry():
    raw = dict(direct_main_player_ids=list(range(49)), qualification_player_ids=list(range(49, 77)),
               main_seed_player_ids=list(range(16)), qualification_seed_player_ids=list(range(49, 63)))
    receipt = dict(draw=_draw(64, 16, 8, 7, 4))
    _check_masters(raw, receipt)
    with pytest.raises(AssertionError):
        _check_masters(dict(raw, direct_main_player_ids=list(range(1, 50))), receipt)
    receipt["draw"]["main"]["bye_slot_indexes"].pop()
    with pytest.raises(AssertionError):
        _check_masters(raw, receipt)


def test_major_requires_actual_reserves_in_both_lists():
    def cards(ids):
        return dict(slots=[dict(active_player_id=i, source="reserve_wc" if n == 0 else "wc")
                           for n, i in enumerate(ids)])

    main, qual = list(range(8)), list(range(8, 16))
    raw = dict(wild_card_player_ids=main, qualification_wild_card_player_ids=qual)
    receipt = dict(draw=_draw(128, 32, 0, 16, 8), initial_wild_card_authority=cards(main),
                   initial_qualification_wild_card_authority=cards(qual))
    _check_major(raw, receipt)
    with pytest.raises(AssertionError):
        _check_major(dict(raw, qualification_wild_card_player_ids=main), receipt)
    for key in ("initial_wild_card_authority", "initial_qualification_wild_card_authority"):
        altered = cards(main if key == "initial_wild_card_authority" else qual)
        altered["slots"][0]["source"] = "wc"
        with pytest.raises(AssertionError):
            _check_major(raw, {**receipt, key: altered})


def test_receipt_requires_saved_players_even_when_bracket_counts_match(tmp_path):
    request = _seeded(OPEN28, with_wc=True, count=8, q_slots=2)
    career = _create(tmp_path, request, players=96)
    with career.serve() as tour:
        _entry(tour)
        _, draw, saved = _resolve_draw(tour, OPEN28, 2)
    row, = saved["state"]["editions"]
    raw = row["canonical_binding"]["draw_input"]
    _check_identity(raw, draw)

    # Keep every position, seed number, status and field size intact.
    for phase in ("main", "qualification"):
        changed = deepcopy(draw)
        brackets = [changed["main"]] if phase == "main" else changed["qualification_sections"]
        seeds = [s for group in brackets for s in group["slots"] if s.get("seed_number")]
        a, b = seeds[0], seeds[-1]
        a["player_id"], b["player_id"] = b["player_id"], a["player_id"]
        with pytest.raises(AssertionError, match="seed identity"):
            _check_identity(raw, changed)

    changed = deepcopy(draw)
    players = [s for group in changed["qualification_sections"] for s in group["slots"]]
    wild = next(s for s in players if s.get("entry_status") == "wild_card")
    other = next(s for s in players if not s.get("entry_status"))
    other["entry_status"] = wild.pop("entry_status")
    with pytest.raises(AssertionError, match="wild card identity"):
        _check_identity(raw, changed)

    changed = deepcopy(draw)
    player = next(s for s in changed["main"]["slots"] if s.get("player_id") and not s.get("seed_number"))
    player["player_id"] = raw["qualification_player_ids"][0]
    with pytest.raises(AssertionError, match="field membership"):
        _check_identity(raw, changed)

    fingerprint = draw["draw_input_fingerprint"]
    changed = ("1" if fingerprint[0] == "0" else "0") + fingerprint[1:]
    with pytest.raises(AssertionError, match="draw commitment"):
        _check_identity(raw, dict(draw, draw_input_fingerprint=changed))
    _check_identity(raw, draw)


def test_week_metrics_keep_overlapping_action_and_phase_totals_separate():
    counters = {
        "preview_s": 1.0, "execute_s": 2.0, "save_s": 3.0,
        "action:next-slot_n": 2, "action:next-slot_s": 5.25,
        "action:season-transition_n": 1, "action:season-transition_s": 1.0,
    }
    metrics = _week_metrics(52, 4, 7.0, counters)
    counters.clear()
    assert metrics == {
        "week": 52, "matches": 4, "elapsed_s": 7.0,
        "phases_s": {"preview": 1.0, "execute": 2.0, "save": 3.0},
        "actions": {"next-slot": {"count": 2, "seconds": 5.25},
                    "season-transition": {"count": 1, "seconds": 1.0}},
    }


def test_memory_readings_distinguish_peak_resident_and_swap():
    status = "VmSize: 999 kB\nVmRSS:\t200 kB\nVmHWM: 325 kB\nVmSwap: 0 kB\n"
    assert _memory_kib(status) == {"rss_kib": 200, "peak_kib": 325, "swap_kib": 0}
    assert _memory_kib("VmHWM: unknown kB\nVmRSS: 72 MB\n") == {}
