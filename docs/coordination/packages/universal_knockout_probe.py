"""Documentation-only probe: shared knockout template -> existing domain contracts.

Run from repository root in an isolated checkout with the project's installed
Python dependencies:
    python -m docs.coordination.packages.universal_knockout_probe

No database access, application file writes, real package identities, source facts,
runtime commands, match simulation, CI or production approval. An actual W52
calendar ranking calculator receives expressly synthetic inputs. This is not a
production importer.
"""
from __future__ import annotations

from dataclasses import dataclass, fields, replace
import json

from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.calendar.run_week_position import RunWeekPosition
from beta_engine.domain.rankings.calendar_official import (
    CalendarRankingPlayer,
    CalendarRankingResult,
    CalendarRankingWeek,
    calculate_calendar_official_ranking,
)
from beta_engine.domain.rankings.official import OfficialRankingPolicy
from beta_engine.domain.tournaments.canonical_knockout_topology import (
    project_canonical_draw_nodes,
)
from beta_engine.domain.tournaments.draw_authority import TournamentDrawAuthorityBuilder
from beta_engine.domain.tournaments.draw_input_authority import (
    TournamentDrawInputAuthority,
    TournamentDrawInputAuthorityBuilder,
    canonical_classic_seed_count,
    canonical_qualification_seed_count,
    qualification_section_capacity,
    requires_padded_qualification_sections,
)
from beta_engine.domain.tournaments.entry_field import (
    TournamentEntryApplication,
    TournamentEntryFieldCapacity,
    TournamentEntryFieldResolver,
)
from beta_engine.domain.tournaments.fax_reference_bracket_topology import (
    build_knockout_bracket_parts,
)
from beta_engine.domain.tournaments.knockout_run_schedule import (
    KnockoutRoundPosition,
    KnockoutRunSchedule,
    plan_knockout_run_matches,
)
from beta_engine.domain.tournaments.ranking_snapshot_authority import (
    TournamentRankingSnapshotAuthority,
)
from beta_engine.domain.tournaments.wild_card_authority import (
    TournamentWildCardAuthorityBuilder,
)


class TemplateBlocked(ValueError):
    """Incomplete/unsupported or inconsistent template; no guessed fallback."""


@dataclass(frozen=True)
class SyntheticKnockout:
    template_id: str
    revision: int
    main_entrants: int | None
    direct: int | None
    q_entrants: int | None
    q_spots: int | None
    wild_cards: int | None
    other_reserved: int | None
    main_seeds: int | None
    q_seeds: int | None


@dataclass(frozen=True)
class Projection:
    capacity: TournamentEntryFieldCapacity
    schema_version: str
    q_capacity: int
    main_seeds: int
    q_seeds: int


def require_template(template: SyntheticKnockout) -> Projection:
    """Only initial ordinary knockout; call real domain validators, not copies."""
    if not isinstance(template.template_id, str) or not template.template_id.startswith("synthetic:"):
        raise TemplateBlocked("TEST_ONLY_ID")
    if type(template.revision) is not int or template.revision < 1:
        raise TemplateBlocked("INVALID_REVISION")
    data = {
        f.name: getattr(template, f.name)
        for f in fields(template)
        if f.name not in {"template_id", "revision"}
    }
    missing = tuple(k for k, v in data.items() if v is None)
    if missing:
        raise TemplateBlocked("DRAFT:" + ",".join(missing))
    if any(type(v) is not int or v < 0 for v in data.values()):
        raise TemplateBlocked("INVALID_COUNT")
    n, direct, q, spots, wc, reserved, ms, qs = (
        template.main_entrants, template.direct, template.q_entrants,
        template.q_spots, template.wild_cards, template.other_reserved,
        template.main_seeds, template.q_seeds,
    )
    if direct + spots + wc + reserved != n:
        raise TemplateBlocked("SEAT_CONSERVATION")
    if reserved:
        raise TemplateBlocked("RESERVED_ADMISSION_POLICY_REQUIRED")
    if bool(q) != bool(spots):
        raise TemplateBlocked("Q_ADMISSION_INCONSISTENT")
    if spots and (q % spots or q // spots < 2):
        raise TemplateBlocked("Q_SECTIONS_NOT_EQUAL_OR_TOO_SMALL")
    capacity = TournamentEntryFieldCapacity.for_main_entrant_count(
        main_entrant_count=n, qualification_draw_size=q, qualifier_spots=spots,
        wild_card_slots=wc,
    )
    if capacity.direct_main_slots != direct:
        raise TemplateBlocked("DIRECT_COUNT_MISMATCH")
    padded = requires_padded_qualification_sections(capacity)
    qc = qualification_section_capacity(capacity, pad_sections=padded) if spots else 0
    canonical_main = canonical_classic_seed_count(
        bracket_capacity=capacity.main_draw_size, actual_player_count=direct + wc,
    )
    canonical_q = canonical_qualification_seed_count(
        capacity=capacity, actual_player_count=q, pad_sections=padded,
    )
    # Source counts may disagree with the squash Master. Report conflict, never
    # silently alter a factual profile or select an older algorithm to bypass it.
    if ms != canonical_main or qs != canonical_q:
        raise TemplateBlocked(
            f"SEED_POLICY_REVIEW:source={ms}/{qs};canonical={canonical_main}/{canonical_q}"
        )
    # Same selection as the actual initial Draw Input store at pinned buuk.
    schema = (
        "tournament_draw_input_authority.v12" if padded else
        "tournament_draw_input_authority.v3" if wc else
        "tournament_draw_input_authority.v2"
    )
    return Projection(capacity, schema, qc, canonical_main, canonical_q)


# Explicit synthetic expectations. None of these rows are asserted historical.
# id suffix, Main entrants, direct Main, Q entrants, Q spots, WC, Main seeds,
# Q seeds, expected physical Main, physical Q section, executable, BYE nodes.
VECTORS = (
    ("28-q16",        28, 21,  16,  4, 3,  8,  4,  32, 4,  39,  4),
    ("32-q16",        32, 25,  16,  4, 3,  8,  4,  32, 4,  43,  0),
    ("32-q24-six",    32, 24,  24,  6, 2,  8,  6,  32, 4,  49,  0),
    ("32-q24-padded", 32, 25,  24,  4, 3,  8,  8,  32, 8,  51,  8),
    ("32-q12-padded", 32, 25,  12,  4, 3,  8,  4,  32, 4,  39,  4),
    ("48-q16",        48, 40,  16,  4, 4, 16,  4,  64, 4,  59, 16),
    ("56-q28",        56, 44,  28,  7, 5, 16,  7,  64, 4,  76,  8),
    ("96-q32",        96, 72,  32, 16, 8, 32, 16, 128, 2, 111, 32),
    ("96-q48",        96, 76,  48, 12, 8, 32, 12, 128, 4, 131, 32),
    ("128-q128",     128,104, 128, 16, 8, 32, 32, 128, 8, 239,  0),
    ("32-no-q",       32, 32,   0,  0, 0,  8,  0,  32, 0,  31,  0),
)


def template_from_vector(row) -> SyntheticKnockout:
    name, n, direct, q, spots, wc, ms, qs, *_ = row
    return SyntheticKnockout(
        "synthetic:" + name, 1, n, direct, q, spots, wc, 0, ms, qs,
    )


def fixture_clock():
    return RunCalendar.earth_default(start_year=2090, season_count=1)


def build_test_input(template, projection, *, resolve_wc=True):
    """Exercise existing ranking/field/WC/commit builders, with fixture players."""
    cap = projection.capacity
    # Include two eligible waiting-list players; WC nominations excluded from
    # ordinary applications so the Q cut stays exact without inventing backfill.
    ordinary = tuple(
        f"synthetic-P{i:04d}"
        for i in range(cap.direct_main_slots + cap.qualification_draw_size + 2)
    )
    wc = tuple(f"synthetic-W{i:04d}" for i in range(cap.wild_card_slots))
    # Synthetic prior award inputs, not simulated or published results.
    # Use the calendar-scoped v2 ranking authority rather than legacy RankingWeek.
    clock = fixture_clock()
    ids = ordinary + wc
    completed = CalendarRankingWeek(season_index=0, week=1)
    published = CalendarRankingWeek(season_index=0, week=2)
    target = CalendarRankingWeek(season_index=0, week=3)
    snapshot = calculate_calendar_official_ranking(
        run_id="run", branch_id="branch", run_calendar=clock, week=target,
        policy=OfficialRankingPolicy(policy_id="synthetic-ranking-policy", best_n=1),
        players=tuple(
            CalendarRankingPlayer(
                player_id=pid, tie_break_token=f"synthetic-rank-{pid}",
                tour_entry_week=completed,
            ) for pid in ids
        ),
        results=tuple(
            CalendarRankingResult(
                edition_id=f"synthetic-prior-{pid}", player_id=pid,
                source_fingerprint=f"synthetic-result-{pid}",
                completed_week=completed, first_publication_week=published,
                main_points=(len(ids) - i) * 10,
            ) for i, pid in enumerate(ids)
        ),
    )
    assert tuple(row.player_id for row in snapshot.rows) == ids
    authority = TournamentRankingSnapshotAuthority(
        schema_version="tournament_ranking_snapshot_authority.v2",
        run_id="run", branch_id="branch", event_id=template.template_id,
        ranking_week=RunWeekPosition(calendar=clock, season_index=0, week=3),
        ranking_snapshot=snapshot, adopted_by_command_id="synthetic-ranking",
    )
    applications = tuple(
        TournamentEntryApplication(
            application_id=f"synthetic-app-{player}", run_id="run", branch_id="branch",
            event_id=template.template_id, player_id=player, entry_window="main",
            decision_slot_ordinal=10, nr_tie_break_token=f"synthetic-entry-{player}",
            eligible=True,
        )
        for player in ordinary
    )
    field = TournamentEntryFieldResolver.build_initial(
        authority=authority, applications=applications, capacity=cap,
    )
    assert len(field.direct_main_player_ids) == cap.direct_main_slots
    assert len(field.qualification_player_ids) == cap.qualification_draw_size
    assert len(field.below_qualification_cut_player_ids) == 2
    field_before = field.model_dump_json()
    wc_authority = (
        TournamentWildCardAuthorityBuilder.build(
            field=field, field_sequence=1, command_id="synthetic-wc",
            original_wild_card_player_ids=wc,
        ) if wc and resolve_wc else None
    )
    committed = TournamentDrawInputAuthorityBuilder.build(
        authority=authority, field=field, field_sequence=1,
        command_id="synthetic-input", draw_seed=1729,
        main_seed_count=projection.main_seeds,
        qualification_seed_count=projection.q_seeds,
        schema_version=projection.schema_version,
        wild_card_authority=wc_authority,
    )
    assert field.model_dump_json() == field_before
    assert set(committed.wild_card_player_ids) == set(wc)
    assert len(committed.qualification_player_ids) == cap.qualification_draw_size
    return committed


def exercise(row):
    template = template_from_vector(row)
    projection = require_template(template)
    expected_main, expected_q, expected_plans, expected_byes = row[-4:]
    cap = projection.capacity
    assert cap.main_draw_size == expected_main and projection.q_capacity == expected_q
    if template.q_spots:
        # Bind the original source-sized geometry helper as well as native capacity.
        main_shape, q_shapes = build_knockout_bracket_parts(
            event_id=template.template_id, main_entrants=template.main_entrants,
            qualification_entrants=template.q_entrants,
            qualifier_spots=template.q_spots, wild_cards=template.wild_cards,
            byes=cap.bye_slots,
        )
        assert main_shape.bracket_capacity == expected_main
        assert main_shape.direct_main_slots == cap.direct_main_slots
        assert len(q_shapes) == template.q_spots
        assert all(q.bracket_capacity == expected_q for q in q_shapes)
        assert main_shape.actual_match_count_if_fully_played + sum(
            q.actual_match_count_if_fully_played for q in q_shapes
        ) == expected_plans
    committed = build_test_input(template, projection)
    before = committed.model_dump_json()
    draw = TournamentDrawAuthorityBuilder.build(
        draw_input=committed, command_id="synthetic-draw",
    )
    assert draw == TournamentDrawAuthorityBuilder.build(
        draw_input=committed, command_id="synthetic-draw",
    )
    assert committed.model_dump_json() == before
    assert draw.algorithm_version == (
        "padded_qualification_sections.v3"
        if projection.schema_version.endswith(".v12") else "idealized_seed_tiers.v2"
    )
    assert draw.main.bracket_size == expected_main
    assert len(draw.main.bye_slot_indexes) == cap.bye_slots
    assert len(draw.qualification_brackets) == template.q_spots
    assert all(b.bracket_size == expected_q for b in draw.qualification_brackets)
    assert sum(s.is_seed_protected for s in draw.main.slots) == projection.main_seeds
    assert sum(s.is_seed_protected for b in draw.qualification_brackets for s in b.slots) == projection.q_seeds
    if template.q_spots:
        assert all(
            sum(s.entrant_kind == "player" for s in b.slots) ==
            template.q_entrants // template.q_spots
            for b in draw.qualification_brackets
        )
    q_players = [
        slot.player_id for b in draw.qualification_brackets for slot in b.slots
        if slot.entrant_kind == "player"
    ]
    assert len(q_players) == len(set(q_players)) == template.q_entrants
    assert set(q_players) == set(committed.qualification_player_ids)
    assert {
        s.player_id for s in draw.main.slots if s.entrant_kind == "player"
    } == set(committed.direct_main_player_ids) | set(committed.wild_card_player_ids)
    assert {
        s.player_id for s in draw.main.slots if s.entry_status == "wild_card"
    } == set(committed.wild_card_player_ids)
    topology = project_canonical_draw_nodes(draw=draw)
    assert len(topology.plans) == expected_plans
    assert len(topology.bye_match_ids) == expected_byes
    assert len(topology.qualifier_promotions) == template.q_spots
    assert len({p.source_match_id for p in topology.qualifier_promotions}) == template.q_spots
    assert {p.qualifier_index for p in topology.qualifier_promotions} == set(
        range(1, template.q_spots + 1)
    )
    assert not ({p.match_id for p in topology.plans} & set(topology.bye_match_ids))

    # Explicit fixture slots only (not real source dates or global scheduling).
    # Same W52 calendar values as the synthetic ranking candidate. Still no
    # publication, saved ranked adoption, actual results or lifecycle execution.
    calendar = fixture_clock()
    q_week = RunWeekPosition(calendar=calendar, season_index=0, week=4)
    main_week = RunWeekPosition(calendar=calendar, season_index=0, week=5)
    schedule = KnockoutRunSchedule(
        calendar=calendar,
        qualification=tuple(
            KnockoutRoundPosition(week=q_week, slot=r)
            for r in range(1, expected_q.bit_length())
        ),
        main=tuple(
            KnockoutRoundPosition(week=main_week, slot=r)
            for r in range(1, expected_main.bit_length())
        ),
    )
    # bit_length()-1 is physical round count; for Q=0 the range is empty.
    planned = plan_knockout_run_matches(draw=draw, schedule=schedule)
    assert planned == plan_knockout_run_matches(draw=draw, schedule=schedule)
    assert planned["sporting_execution_ready"] is False
    assert len(planned["matches"]) == expected_plans
    assert {m["match_id"] for m in planned["matches"]} == {
        p.match_id for p in topology.plans
    }
    assert set(planned["bye_match_ids"]) == set(topology.bye_match_ids)
    assert all(
        m["position"]["week"]["week"] == (4 if m["draw_type"] == "qualification" else 5)
        for m in planned["matches"]
    )
    return {
        "template_id": template.template_id, "revision": template.revision,
        "schema": projection.schema_version, "main_capacity": expected_main,
        "q_capacity": expected_q, "planned": len(planned["matches"]),
        "bye_nodes": len(topology.bye_match_ids),
        "q_links": len(topology.qualifier_promotions),
        "sporting_execution_ready": False,
    }


def expect_rejection(name, operation, marker, exception=ValueError):
    try:
        operation()
    except exception as exc:
        assert marker in str(exc), (name, str(exc))
    else:
        raise AssertionError(f"{name}: accepted unexpected input")
    return name


def negative_checks():
    t = template_from_vector(VECTORS[0])
    padded = template_from_vector(VECTORS[3])
    cases = [
        ("missing-q", lambda: require_template(replace(t, q_entrants=None)), "DRAFT:q_entrants"),
        ("missing-seeds", lambda: require_template(replace(t, main_seeds=None)), "DRAFT:main_seeds"),
        ("seat-overbook", lambda: require_template(replace(t, direct=22)), "SEAT_CONSERVATION"),
        ("reserved-not-direct", lambda: require_template(replace(t, direct=20, other_reserved=1)), "RESERVED_ADMISSION_POLICY_REQUIRED"),
        ("seed-policy-conflict", lambda: require_template(replace(t, main_seeds=12)), "SEED_POLICY_REVIEW"),
        ("q-seed-policy-conflict", lambda: require_template(replace(padded, q_seeds=4)), "SEED_POLICY_REVIEW"),
        ("q-section-split", lambda: require_template(replace(t, q_entrants=17)), "Q_SECTIONS_NOT_EQUAL_OR_TOO_SMALL"),
        ("q-inconsistent", lambda: require_template(replace(t, q_entrants=0)), "Q_ADMISSION_INCONSISTENT"),
        ("production-id", lambda: require_template(replace(t, template_id="atp-real")), "TEST_ONLY_ID"),
        ("missing-wc-authority", lambda: build_test_input(t, require_template(t), resolve_wc=False), "resolved Wild Card authority"),
    ]
    result = [expect_rejection(*case) for case in cases]
    inputs = build_test_input(padded, require_template(padded))
    # Re-validate, not model_copy (which would bypass Pydantic validators).
    corrupted = inputs.model_dump(mode="json")
    corrupted["schema_version"] = "tournament_draw_input_authority.v3"
    result.append(expect_rejection(
        "padded-downgrade", lambda: TournamentDrawInputAuthority.model_validate_json(
            json.dumps(corrupted)
        ), "power-of-two",
    ))
    return result


def main():
    if not __debug__:
        raise RuntimeError("Run without -O: assertions are the probe")
    rows = [exercise(row) for row in VECTORS]
    negative = negative_checks()
    print(json.dumps({
        "synthetic_only": True, "sporting_execution_ready": False,
        "positive": len(rows), "negative": len(negative),
        "vectors": rows, "rejections": negative,
    }, indent=2))


if __name__ == "__main__":
    main()
