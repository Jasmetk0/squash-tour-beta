"""Exercise reviewed FAX days through the real canonical draw/schedule contracts."""
from collections import defaultdict
from copy import deepcopy
import json
from pathlib import Path

import pytest

from beta_engine.application.fax_reference_v03_entry_plan import build_fax_v03_preseason_plan
from beta_engine.application.fax_reference_v03_round_plan import (
    SLOT_POLICY,
    build_fax_v03_round_plan,
)
from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.tournaments.draw_authority import TournamentDrawAuthorityBuilder
from beta_engine.domain.tournaments.draw_input_authority import TournamentDrawInputAuthorityBuilder
from beta_engine.domain.tournaments.entry_field import (
    TournamentEntryApplication,
    TournamentEntryFieldCapacity,
    TournamentEntryFieldResolver,
)
from beta_engine.domain.tournaments.knockout_run_schedule import KnockoutRunSchedule
from beta_engine.domain.tournaments.ranking_snapshot_authority import TournamentRankingSnapshotAuthority
from beta_engine.domain.tournaments.wild_card_authority import TournamentWildCardAuthorityBuilder
from tests.infrastructure.test_tournament_draw_authority import ranking_snapshot

pytestmark = [pytest.mark.smoke, pytest.mark.pr_critical]
DESIGN = json.loads(
    (Path(__file__).resolve().parents[1] / "support" / "fax_reference_season_v03.json").read_text(
        encoding="utf-8"
    )
)
CLOCK = RunCalendar.fax_default(start_year=1999, season_count=3)
PLAYERS = tuple(f"P{i:03d}" for i in range(350))


@pytest.fixture(scope="module")
def plan():
    return build_fax_v03_round_plan(design=DESIGN, calendar=CLOCK, target_season_index=1)


@pytest.fixture(scope="module")
def snapshot():
    return ranking_snapshot(PLAYERS)


def test_all_reviewed_days_share_one_round_slot_mapping(plan):
    assert plan.slot_policy == SLOT_POLICY
    assert len(plan.ordinary) == 75
    assert len(plan.days) == 304
    assert plan.potential_matches == 5258
    assert sum(item.potential_matches for item in plan.ordinary) == 5243
    days_by_position = {d.position.chronological_key: d.season_day for d in plan.days}
    assert len(days_by_position) == len(plan.days)
    by_week = defaultdict(list)
    for d in plan.days:
        assert d.position.week.season_index == 1
        assert d.position.week.week == (d.season_day - 1) // 7 + 1
        assert d.position.week.calendar == CLOCK
        by_week[d.position.week.week].append(d)
    assert len(by_week) == 49
    assert not set(by_week).intersection(DESIGN["calendar"]["sporting_pause_weeks"])
    for entries in by_week.values():
        assert [d.position.slot for d in entries] == list(range(1, len(entries) + 1))
        assert [d.day_of_week for d in entries] == sorted({d.day_of_week for d in entries})
    assert [(d.day_of_week, d.position.slot) for d in by_week[6]] == [(1, 1), (3, 2), (5, 3)]

    preseason = build_fax_v03_preseason_plan(
        design=DESIGN, calendar=CLOCK, target_season_index=1
    )
    mixed_weeks = 0
    for row, item, entry in zip(DESIGN["editions"], plan.ordinary, preseason.ordinary, strict=True):
        assert item.event_id == entry.event_id == f"FAX-V03-{row['id']}"
        assert item.schedule.qualification[0].week == entry.first_play
        assert [days_by_position[p.chronological_key] for p in item.schedule.qualification] == row["qualification_round_days"]
        assert [days_by_position[p.chronological_key] for p in item.schedule.main] == row["main_round_days"]
        assert KnockoutRunSchedule.model_validate_json(item.schedule.model_dump_json()) == item.schedule
        mixed_weeks += item.schedule.qualification[0].week != item.schedule.main[-1].week
    assert mixed_weeks == 29

    finals = plan.finals
    assert finals.event_id == preseason.finals_event_id
    assert [d.season_day for d in finals.group_rounds] == DESIGN["finals"]["group_round_days"]
    assert finals.semifinals.season_day == DESIGN["finals"]["semifinal_day"]
    assert finals.final.season_day == DESIGN["finals"]["final_day"]
    assert (finals.group_match_count, finals.knockout_match_count) == (12, 3)
    assert finals.final.position.week == preseason.finals_race_cutoff


def actual_initial_geometry_draw(row, snapshot):
    """Real seeded synthetic Draw. Not a real Signed FAX Entry or Q-WC policy."""
    event_id = f"FAX-V03-{row['id']}"
    ranking = TournamentRankingSnapshotAuthority(
        run_id="run", branch_id="branch", event_id=event_id,
        ranking_week=snapshot.week, ranking_snapshot=snapshot,
        adopted_by_command_id="ranking",
    )
    wc_count = row["main_wild_cards"]
    applications = tuple(
        TournamentEntryApplication(
            application_id=f"app-{p}", run_id="run", branch_id="branch", event_id=event_id,
            player_id=p, entry_window="main", decision_slot_ordinal=10,
            nr_tie_break_token=p, eligible=True,
        ) for p in PLAYERS[:-wc_count]
    )
    capacity = TournamentEntryFieldCapacity.for_main_entrant_count(
        main_entrant_count=row["main_draw_size"],
        qualification_draw_size=row["qualification_draw_size"],
        qualifier_spots=row["qualifier_spots"],
        wild_card_slots=wc_count,
    )
    field = TournamentEntryFieldResolver.build_initial(
        authority=ranking, applications=applications, capacity=capacity
    )
    wc = TournamentWildCardAuthorityBuilder.build(
        field=field, field_sequence=1, command_id="wc",
        original_wild_card_player_ids=PLAYERS[-wc_count:],
    )
    inputs = TournamentDrawInputAuthorityBuilder.build(
        authority=ranking, field=field, field_sequence=1, command_id="input",
        draw_seed=555, main_seed_count=None, qualification_seed_count=None,
        schema_version="tournament_draw_input_authority.v3", wild_card_authority=wc,
    )
    return TournamentDrawAuthorityBuilder.build(draw_input=inputs, command_id="draw")


@pytest.mark.parametrize("index", range(len(DESIGN["editions"])), ids=[r["id"] for r in DESIGN["editions"]])
def test_actual_canonical_draws_bind_to_exact_reviewed_rounds(plan, snapshot, index):
    row = DESIGN["editions"][index]
    item = plan.ordinary[index]
    draw = actual_initial_geometry_draw(row, snapshot)
    result = item.project_reviewed_draw_geometry(draw)
    assert result["sporting_execution_ready"] is False
    assert result["draw_fingerprint"] == draw.fingerprint
    assert result["schedule_fingerprint"] == item.schedule.fingerprint
    assert len(result["matches"]) == row["main_match_count"] + row["qualification_match_count"]
    assert len(result["bye_match_ids"]) == row["main_byes"]
    nodes = {
        n.node_id: (kind, n.round_number)
        for kind, bracket in (
            ("main", item.main), *(("qualification", q) for q in item.qualification)
        ) for n in bracket.nodes
    }
    assert {m["match_id"] for m in result["matches"]} | set(result["bye_match_ids"]) == set(nodes)
    assert not {m["match_id"] for m in result["matches"]} & set(result["bye_match_ids"])
    for match in result["matches"]:
        kind, round_number = nodes[match["match_id"]]
        expected = (item.schedule.main if kind == "main" else item.schedule.qualification)[round_number - 1]
        assert match["position"] == expected.model_dump(mode="json")


def test_different_edition_draw_is_rejected(plan, snapshot):
    row = next(r for r in DESIGN["editions"] if r["id"] == "B02")
    draw = actual_initial_geometry_draw(row, snapshot)
    item = next(i for i in plan.ordinary if i.event_id == "FAX-V03-B04")
    with pytest.raises(ValueError, match="reference geometry"):
        item.project_reviewed_draw_geometry(draw)


@pytest.mark.parametrize("damage", ["day", "points", "earth_clock", "legacy_clock", "outside_horizon"])
def test_unreviewed_coordinates_or_clock_fail_closed(damage):
    design = deepcopy(DESIGN)
    clock = CLOCK
    season_index = 1
    if damage == "day":
        design["editions"][0]["main_round_days"][0] += 1
    elif damage == "points":
        design["finals"]["group_win_ranking_points"] += 1
    elif damage == "earth_clock":
        clock = RunCalendar.earth_default()
    elif damage == "legacy_clock":
        clock = RunCalendar.legacy_fax()
    else:
        season_index = CLOCK.season_count
    with pytest.raises(ValueError):
        build_fax_v03_round_plan(design=design, calendar=clock, target_season_index=season_index)
