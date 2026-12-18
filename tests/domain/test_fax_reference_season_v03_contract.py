"""Provisional FAX 76-edition design: real geometry, never simulated results."""
from collections import Counter
from itertools import combinations, product
import json
from pathlib import Path

import pytest

from beta_engine.domain.rankings.points import (
    knockout_loss_point_stage,
    normalize_ranking_points_table,
)
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.domain.tournaments.draw_input_authority import canonical_classic_seed_count
from beta_engine.domain.tournaments.fax_reference_bracket_topology import (
    build_fax_reference_bracket_topology,
)
from beta_engine.domain.tournaments.models import SeasonCalendarEvent

pytestmark = [pytest.mark.smoke, pytest.mark.pr_critical]
SOURCE = Path(__file__).resolve().parents[1] / "support" / "fax_reference_season_v03.json"


@pytest.fixture(scope="module")
def design():
    return json.loads(SOURCE.read_text(encoding="utf-8"))


def week(day):
    return (day - 1) // 7 + 1


def awards(design, row):
    return normalize_ranking_points_table({
        **design["main_ranking_points"][row["main_points_profile"]],
        **design["qualification_ranking_points"][row["qualification_points_profile"]],
    })


def structural_event(design, row, fingerprint):
    """Test-only projection, not a Calendar Package or a signed Run input."""
    first = week(row["qualification_round_days"][0])
    last = week(row["main_round_days"][-1])
    return SeasonCalendarEvent(
        event_id=row["id"], season="2000/2001", season_week=first,
        start_season_week=first, end_season_week=last,
        duration_in_season_weeks=last - first + 1,
        template_id="test_fax_v03_geometry",
        category=row["category_code"], tour_level="WORLD_TOUR",
        host_country="TST", region="synthetic_geometry_only",
        main_draw_size=row["main_draw_size"],
        qualification_draw_size=row["qualification_draw_size"],
        qualifier_spots=row["qualifier_spots"],
        wild_cards=row["main_wild_cards"], byes=row["main_byes"],
        seeds_count=row["main_seeds"], ranking_status="ranked",
        ranking_configuration_legacy=False, ranking_points_table=awards(design, row),
        calendar_fingerprint=fingerprint,
        event_level_overrides={"pre_alpha_release_fixture": True},
    )


def test_reference_inventory_and_real_canonical_knockout_graphs(design):
    rows, finals = design["editions"], design["finals"]
    assert design["status"] == "test_candidate_not_executable"
    assert len(rows) == 75
    assert len({r["id"] for r in rows} | {finals["id"]}) == 76
    assert Counter(r["category_code"] for r in [*rows, finals]) == {
        "B": 31, "S": 17, "G": 11, "P": 7, "E": 5, "D": 3, "WC": 1, "Finals": 1,
    }
    fingerprint = canonical_hash(design)
    match_count = 0
    node_ids = set()
    for row in rows:
        event = structural_event(design, row, fingerprint)
        graph = build_fax_reference_bracket_topology(event)
        assert not graph.sporting_results_known, row["id"]
        assert graph.main.direct_main_slots == row["main_direct_slots"], row["id"]
        assert row["qualification_direct_slots"] + row["qualification_wild_cards"] == row["qualification_draw_size"]
        assert graph.main.unplaced_byes == row["main_byes"], row["id"]
        assert len(graph.qualification_sections) == row["qualifier_spots"], row["id"]
        assert graph.main.nodes[-1].round_number == len(row["main_round_days"]), row["id"]
        assert all(
            section.nodes[-1].round_number == len(row["qualification_round_days"])
            for section in graph.qualification_sections
        ), row["id"]
        assert sum(s.source_entrant_count for s in graph.qualification_sections) == row["qualification_draw_size"]
        assert row["main_seeds"] == canonical_classic_seed_count(
            bracket_capacity=graph.main.bracket_capacity,
            actual_player_count=graph.main.source_main_entrants,
        )
        expected = row["main_match_count"] + row["qualification_match_count"]
        assert graph.actual_match_count_if_fully_played == expected, row["id"]
        assert graph.main.actual_match_count_if_fully_played == row["main_match_count"]
        assert sum(
            s.actual_match_count_if_fully_played for s in graph.qualification_sections
        ) == row["qualification_match_count"]
        nodes = (*graph.main.nodes, *(n for s in graph.qualification_sections for n in s.nodes))
        ids = {n.node_id for n in nodes}
        assert len(ids) == len(nodes) and not ids & node_ids, row["id"]
        node_ids.update(ids)
        match_count += expected
    assert match_count + finals["group_match_count"] + finals["knockout_match_count"] == 5258
    for field, expected in (("qualification_draw_size", 2344), ("qualifier_spots", 502), ("main_byes", 492)):
        assert sum(r[field] for r in rows) == expected
    assert sum(r["main_draw_size"] for r in rows) + finals["main_draw_size"] == 3484


def test_physical_awards_and_current_calendar_validator_gap(design):
    """Document the known aggregate-Q validation gap without padding awards."""
    fingerprint = canonical_hash(design)
    gaps = Counter()
    for row in design["editions"]:
        event = structural_event(design, row, fingerprint)
        graph = build_fax_reference_bracket_topology(event)
        table = awards(design, row)
        assert set(table) == set(graph.ranked_point_stages), row["id"]
        winner = table["champion"]
        q = len(row["qualification_round_days"])
        m = len(row["main_round_days"])
        main_first = table[knockout_loss_point_stage(draw_type="main", round_number=1, final_round=m)]
        q_losses = [
            table[knockout_loss_point_stage(draw_type="qualification", round_number=n, final_round=q)]
            for n in range(1, q + 1)
        ]
        assert q_losses == [0] + [winner * factor // 1000 for factor in ({1: [], 2: [4], 3: [2, 4]}[q])]
        assert main_first == winner // 100
        assert table["qualification_winner"] == winner * 8 // 1000 < main_first
        assert all(a < b for a, b in zip(q_losses, q_losses[1:] + [table["qualification_winner"]], strict=True))
        # Diagnostic on unchanged legacy aggregate-Q rule. A versioned repair
        # may change these observations, never fabricate unreachable awards.
        missing = tuple(sorted(event.missing_required_point_stages))
        assert not set(missing) & set(graph.ranked_point_stages), row["id"]
        if missing:
            gaps[missing] += 1
    assert gaps == {
        ("qualification_round",): 65,
        ("qualification_round", "qualification_semifinal"): 2,
    }


def test_calendar_announcement_entries_and_protected_sport_weeks(design):
    calendar, rows = design["calendar"], design["editions"]
    assert calendar["weeks_per_season"] == 61
    announcement = calendar["announcement_relative_week"]
    assert announcement == -5  # Previous SW56, not a signed negative Run ordinal.
    pause = set(calendar["sporting_pause_weeks"])
    by_week = {}
    starts = []
    for row in rows:
        q, md = row["qualification_round_days"], row["main_round_days"]
        assert q == sorted(set(q)) and md == sorted(set(md))
        assert max(q) < min(md), row["id"]
        assert all(1 <= d <= 427 and week(d) not in pause for d in [*q, *md])
        first = week(q[0])
        entry = row["entry_weeks"]
        assert entry == {
            "main_open": first - 7, "main_close": first - 6,
            "qualification_open": first - 5, "qualification_close": first - 5,
            "stabilization_start": first - 4, "stabilization_end": first - 2,
            "draw": first - 1,
        }
        assert entry["main_open"] - announcement >= 1
        starts.append(entry["main_open"])
        for w in range(week(q[0]), week(md[-1]) + 1):
            by_week.setdefault(w, set()).add(row["id"])
    assert min(starts) == -4
    assert sum(start <= 0 for start in starts) == 9
    for w, expected in {6: "D01", 7: "D01", 29: "D02", 30: "D02",
                        44: "D03", 45: "D03", 49: "WC", 50: "WC"}.items():
        assert by_week[w] == {expected}
    assert not by_week.get(55)
    assert max(map(len, by_week.values())) == 4


def test_finals_group_geometry_race_cutoff_and_award_order(design):
    finals = design["finals"]
    assert (finals["group_count"], finals["players_per_group"], finals["advance_per_group"]) == (2, 4, 2)
    assert finals["main_draw_size"] == 8 and finals["qualification_draw_size"] == 0
    assert finals["group_match_count"] == 2 * len(list(combinations(range(4), 2))) == 12
    assert finals["knockout_match_count"] == 3
    assert finals["group_round_days"] == [379, 380, 381]
    assert (finals["semifinal_day"], finals["final_day"]) == (383, 385)
    assert finals["semifinal_crossing"] == ["A1-B2", "B1-A2"]
    cutoff = finals["race"]["cutoff_season_week"]
    assert cutoff == 55
    assert all(week(r["main_round_days"][-1]) < cutoff for r in design["editions"])
    assert set(finals["race"]["direct_winner_editions"]) == {"WC", "D01", "D02", "D03"}
    # Every completed four-player group with no abnormal outcome: all 64
    # win/loss combinations. Tie resolution does not change equal win counts.
    games = list(combinations(range(4), 2))
    advanced, eliminated = set(), set()
    for choices in product((0, 1), repeat=len(games)):
        wins = Counter(pair[choice] for pair, choice in zip(games, choices, strict=True))
        order = sorted((wins[p] for p in range(4)), reverse=True)
        advanced.update(order[:2])
        eliminated.update(order[2:])
    assert advanced == {1, 2, 3} and eliminated == {0, 1, 2}
    group_bonus = finals["group_win_ranking_points"]
    ko = finals["terminal_ranking_points"]
    ranges = []
    for stage, counts in [("group_exit", eliminated), *[(s, advanced) for s in ("semifinal", "finalist", "champion")]]:
        values = [ko[stage] + group_bonus * w for w in counts]
        ranges.append((min(values), max(values)))
    assert ranges == [(0, 700), (1250, 1950), (2000, 2700), (2800, 3500)]
    assert all(left[1] < right[0] for left, right in zip(ranges, ranges[1:]))
