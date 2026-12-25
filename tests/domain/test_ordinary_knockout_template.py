"""Synthetic versioned template integration with shared knockout domain."""
from __future__ import annotations

import pytest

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
    TournamentDrawInputAuthorityBuilder,
)
from beta_engine.domain.tournaments.entry_field import (
    TournamentEntryApplication,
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
from beta_engine.domain.tournaments.ordinary_knockout_template import (
    KnockoutTemplateEditionRef,
    OrdinaryKnockoutTemplate,
    project_ordinary_knockout_template,
    project_full_field_qualification_seed_plan,
)
from beta_engine.domain.tournaments.ranking_snapshot_authority import (
    TournamentRankingSnapshotAuthority,
)
from beta_engine.domain.tournaments.wild_card_authority import (
    TournamentWildCardAuthorityBuilder,
)

pytestmark = pytest.mark.pr_critical

# Synthetic vectors migrated from the #2258 documented domain probe, plus two
# geometry-only witnesses identified in the 27-season profile sample.
# id, main, direct, q, spots, wc, main seeds, q seeds, main physical,
# q physical per section, nominal played nodes, total BYE nodes.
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
    ("128-q192",     128, 96, 192, 24, 8, 32, 48, 128, 8, 295, 0),
    ("32-q32-early",  32, 25,  32,  4, 3,  8,  8,  32, 8,  59,  0),
    ("28-q32-early",  28, 21,  32,  4, 3,  8,  8,  32, 8,  55,  4),
    ("32-no-q",       32, 32,   0,  0, 0,  8,  0,  32, 0,  31,  0),
)


def make_template(row=VECTORS[0], **changes):
    name, n, direct, q, spots, wc, ms, qs, main_physical, *_ = row
    values = dict(
        template_id="synthetic:" + name,
        revision=1,
        main_entrants=n,
        direct_main_entrants=direct,
        main_wild_cards=wc,
        other_main_reserved=0,
        main_byes=main_physical - n,
        qualification_sections=(q // spots,) * spots if spots else (),
        qualification_wild_cards=0,
        main_seeds=ms,
        qualification_seed_policy="master-classic.v1",
        qualification_seeds=qs,
    )
    values.update(changes)
    return OrdinaryKnockoutTemplate(**values)


def edition_ref(template, edition_id="synthetic:edition-2090"):
    return KnockoutTemplateEditionRef(
        edition_id=edition_id,
        template_id=template.template_id,
        template_revision=template.revision,
        template_fingerprint=template.fingerprint,
    )


def project(template, edition=None):
    return project_ordinary_knockout_template(
        template=template, edition=edition or edition_ref(template)
    )


@pytest.mark.parametrize("row", VECTORS, ids=[row[0] for row in VECTORS])
def test_versioned_geometry_uses_existing_domain_capacity(row):
    template = make_template(row)
    result = project(template)
    _, n, direct, q, spots, wc, ms, qs, main, q_physical, played, byes = row
    assert result.blockers == ()
    assert result.initial_entry_capacity is not None
    assert result.initial_entry_capacity.direct_main_slots == direct
    assert result.main_physical_capacity == main
    assert result.qualification_physical_capacities == (q_physical,) * spots
    assert result.nominal_played_match_count == played
    assert template.main_byes + sum(result.qualification_byes) == byes
    assert (result.main_master_seed_count, result.qualification_master_seed_count) == (ms, qs)
    expected_schema = "v12" if sum(result.qualification_byes) else "v3" if wc else "v2"
    assert result.initial_draw_input_schema == "tournament_draw_input_authority." + expected_schema
    assert result.sporting_execution_ready is False
    if spots:
        main_graph, q_graphs = build_knockout_bracket_parts(
            event_id=result.edition.edition_id,
            main_entrants=n,
            qualification_entrants=q,
            qualifier_spots=spots,
            wild_cards=wc,
            byes=template.main_byes,
        )
        assert main_graph.bracket_capacity == main
        assert main_graph.direct_main_slots == direct
        assert tuple(s.bracket_capacity for s in q_graphs) == result.qualification_physical_capacities
        assert main_graph.actual_match_count_if_fully_played + sum(
            s.actual_match_count_if_fully_played for s in q_graphs
        ) == played


def test_same_template_two_editions_and_changed_version():
    t = make_template()
    a = project(t, edition_ref(t, "synthetic:edition-2090"))
    b = project(t, edition_ref(t, "synthetic:edition-2091"))
    assert a.template.fingerprint == b.template.fingerprint
    assert a.fingerprint != b.fingerprint
    assert a.initial_entry_capacity == b.initial_entry_capacity
    assert a == project(t, a.edition)
    restored = OrdinaryKnockoutTemplate.model_validate_json(t.model_dump_json())
    assert restored.fingerprint == t.fingerprint
    next_version = make_template(revision=2)
    with pytest.raises(ValueError, match="TEMPLATE_REVISION_MISMATCH"):
        project(next_version, a.edition)
    with pytest.raises(ValueError, match="TEMPLATE_REVISION_MISMATCH"):
        project(make_template(main_seeds=7), a.edition)


@pytest.mark.parametrize(
    ("updates", "expected"),
    [
        ({"qualification_sections": (3, 5, 4, 4)}, "UNEQUAL_Q_SECTIONS"),
        ({"direct_main_entrants": 20, "other_main_reserved": 1}, "OTHER_MAIN_RESERVATION_AUTHORITY_REQUIRED"),
        ({"qualification_wild_cards": 2}, "Q_WILD_CARD_AUTHORITY_REQUIRED"),
        ({"main_seeds": 7}, "MAIN_SEED_POLICY_RUNTIME_REQUIRED"),
        ({"qualification_seeds": 8, "qualification_seed_policy": "template-count.v1"}, "Q_SEED_POLICY_RUNTIME_REQUIRED"),
        ({"qualification_seed_policy": "template-count.v1"}, "Q_SEED_POLICY_RUNTIME_REQUIRED"),
        ({"qualification_seeds": 8}, "Q_MASTER_COUNT_CONFLICT"),
    ],
)
def test_unsupported_policy_is_preserved_and_never_grants_native_input(updates, expected):
    t = make_template(**updates)
    result = project(t)
    assert expected in result.blockers
    assert result.template == t
    assert result.initial_draw_input_schema is None
    assert result.initial_entry_capacity is None
    assert result.sporting_execution_ready is False


@pytest.mark.parametrize(
    ("updates", "expected"),
    [
        ({"main_byes": 0}, "MAIN_BYE_GEOMETRY"),
        ({"direct_main_entrants": 22}, "MAIN_SEAT_CONSERVATION"),
        ({"qualification_sections": (1, 5, 5, 5)}, "Q_SECTION_CAPACITY"),
        ({"qualification_wild_cards": 17}, "Q_WILD_CARD_CAPACITY"),
        ({"qualification_seeds": 17}, "SEED_CAPACITY"),
        ({"main_seeds": 29}, "SEED_CAPACITY"),
        ({"revision": True}, "int_type"),
    ],
)
def test_invalid_or_unresolved_configuration_is_rejected(updates, expected):
    with pytest.raises(ValueError, match=expected):
        make_template(**updates)


def test_model_copy_cannot_bypass_validation():
    t = make_template()
    corrupt = t.model_copy(update={"main_byes": 0})
    with pytest.raises(ValueError, match="MAIN_BYE_GEOMETRY"):
        project(corrupt, edition_ref(corrupt))


def fixture_clock():
    return RunCalendar.earth_default(start_year=2090, season_count=1)


def build_fixture_ranking(event_id, ids):
    # Synthetic prior award inputs, not simulated or published results.
    # Use the calendar-scoped v2 ranking authority rather than legacy RankingWeek.
    clock = fixture_clock()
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
        run_id="run", branch_id="branch", event_id=event_id,
        ranking_week=RunWeekPosition(calendar=clock, season_index=0, week=3),
        ranking_snapshot=snapshot, adopted_by_command_id="synthetic-ranking",
    )
    return authority


def build_test_input(event_id, projection):
    """Exercise existing ranking/field/WC/commit builders, with fixture players."""
    cap = projection.initial_entry_capacity
    assert cap is not None
    # Include two eligible waiting-list players; WC nominations excluded from
    # ordinary applications so the Q cut stays exact without inventing backfill.
    ordinary = tuple(
        f"synthetic-P{i:04d}"
        for i in range(cap.direct_main_slots + cap.qualification_draw_size + 2)
    )
    wc = tuple(f"synthetic-W{i:04d}" for i in range(cap.wild_card_slots))
    authority = build_fixture_ranking(event_id, ordinary + wc)
    applications = tuple(
        TournamentEntryApplication(
            application_id=f"synthetic-app-{player}", run_id="run", branch_id="branch",
            event_id=event_id, player_id=player, entry_window="main",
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
        ) if wc else None
    )
    committed = TournamentDrawInputAuthorityBuilder.build(
        authority=authority, field=field, field_sequence=1,
        command_id="synthetic-input", draw_seed=1729,
        main_seed_count=projection.template.main_seeds,
        qualification_seed_count=projection.template.qualification_seeds,
        schema_version=projection.initial_draw_input_schema,
        wild_card_authority=wc_authority,
    )
    assert field.model_dump_json() == field_before
    assert set(committed.wild_card_player_ids) == set(wc)
    assert len(committed.qualification_player_ids) == cap.qualification_draw_size
    return committed



def assert_q_field(draw, committed, q):
    q_players = [
        slot.player_id for b in draw.qualification_brackets for slot in b.slots
        if slot.entrant_kind == "player"
    ]
    assert len(q_players) == len(set(q_players)) == q
    assert set(q_players) == set(committed.qualification_player_ids)


def assert_seed_slot_parity(draw, committed, template, projection):
    seed_plan = project_full_field_qualification_seed_plan(
        template=template, edition=projection.edition,
        ranked_qualification_player_ids=committed.qualification_player_ids,
        draw_seed=committed.draw_seed,
    )
    actual_seed_slots = {
        (i, slot.slot_index, slot.seed_number, slot.player_id)
        for i, bracket in enumerate(draw.qualification_brackets, start=1)
        for slot in bracket.slots if slot.seed_number is not None
    }
    assert actual_seed_slots == {
        (p.section_ordinal, p.slot_index, p.seed_number, p.player_id)
        for p in seed_plan.placements
    }
    assert seed_plan.sporting_execution_ready is False


def assert_schedule_plan(draw, row):
    _, _, _, _, spots, _, _, _, main, q_physical, expected_plans, expected_byes = row
    topology = project_canonical_draw_nodes(draw=draw)
    assert len(topology.plans) == expected_plans
    assert len(topology.bye_match_ids) == expected_byes
    assert len(topology.qualifier_promotions) == spots
    assert not ({p.match_id for p in topology.plans} & set(topology.bye_match_ids))
    calendar = fixture_clock()
    schedule = KnockoutRunSchedule(
        calendar=calendar,
        qualification=tuple(
            KnockoutRoundPosition(
                week=RunWeekPosition(calendar=calendar, season_index=0, week=4), slot=r
            )
            for r in range(1, q_physical.bit_length())
        ),
        main=tuple(
            KnockoutRoundPosition(
                week=RunWeekPosition(calendar=calendar, season_index=0, week=5), slot=r
            )
            for r in range(1, main.bit_length())
        ),
    )
    planned = plan_knockout_run_matches(draw=draw, schedule=schedule)
    assert planned["sporting_execution_ready"] is False
    assert len(planned["matches"]) == expected_plans
    assert {m["match_id"] for m in planned["matches"]} == {p.match_id for p in topology.plans}
    assert set(planned["bye_match_ids"]) == set(topology.bye_match_ids)
    return schedule


@pytest.mark.parametrize(
    "row", (VECTORS[0], VECTORS[3], VECTORS[-4], VECTORS[-3], VECTORS[-1]),
    ids=["ordinary", "padded", "large-multi-section", "early-three-round", "no-q"],
)
def test_projected_capacity_enters_real_draw_and_w52_plan(row):
    template = make_template(row)
    projection = project(template)
    event = projection.edition.edition_id
    _, _, _, q, spots, _, _, _, main, q_physical, _, _ = row
    committed = build_test_input(event, projection)
    before = committed.model_dump_json()
    draw = TournamentDrawAuthorityBuilder.build(
        draw_input=committed, command_id="synthetic-draw",
    )
    assert draw == TournamentDrawAuthorityBuilder.build(
        draw_input=committed, command_id="synthetic-draw",
    )
    assert committed.model_dump_json() == before
    assert draw.main.bracket_size == main
    assert len(draw.qualification_brackets) == spots
    assert all(b.bracket_size == q_physical for b in draw.qualification_brackets)
    assert_q_field(draw, committed, q)
    assert_seed_slot_parity(draw, committed, template, projection)
    assert_schedule_plan(draw, row)



def make_seed_plan(template, *, players=None, seed=1729, edition=None):
    if players is None:
        players = tuple(f"synthetic-Q{i:04d}" for i in range(sum(template.qualification_sections)))
    return project_full_field_qualification_seed_plan(
        template=template, edition=edition or edition_ref(template),
        ranked_qualification_player_ids=players, draw_seed=seed,
    )


def assert_complete_seed_layers(plan, template, count):
    spots = len(template.qualification_sections)
    for i in range(1, spots + 1):
        section = [p for p in plan.placements if p.section_ordinal == i]
        assert len(section) == count // spots
        assert section[0].seed_number == i
        assert section[0].slot_index == 1
        assert section[1].slot_index == template.qualification_sections[0]
        for j, p in enumerate(section):
            assert j * spots < p.seed_number <= (j + 1) * spots


@pytest.mark.parametrize(
    ("row", "count"), [(VECTORS[0], 8), (VECTORS[2], 12), (VECTORS[-3], 16), (VECTORS[-4], 96)],
    ids=["Q16-four", "Q24-six", "Q32-four", "Q192-twenty-four"],
)
def test_explicit_seed_count_preview_uses_shared_layer_and_slot_rules(row, count):
    template = make_template(
        row, qualification_seed_policy="template-count.v1", qualification_seeds=count,
    )
    plan = make_seed_plan(template)
    assert plan == make_seed_plan(template)
    assert plan.fingerprint == make_seed_plan(template).fingerprint
    assert plan.seed_count == len(plan.placements) == count
    assert {p.seed_number for p in plan.placements} == set(range(1, count + 1))
    assert {p.player_id for p in plan.placements} == {
        f"synthetic-Q{i:04d}" for i in range(count)
    }
    assert len({(p.section_ordinal, p.slot_index) for p in plan.placements}) == count
    assert_complete_seed_layers(plan, template, count)
    assert len({make_seed_plan(template, seed=s).fingerprint for s in range(5)}) == 5
    assert plan.sporting_execution_ready is False
    # A read-only count/placement plan must never bypass the Draw Input gate.
    projection = project(template)
    assert "Q_SEED_POLICY_RUNTIME_REQUIRED" in projection.blockers
    assert projection.initial_draw_input_schema is None


@pytest.mark.parametrize(
    ("row", "updates", "expected"), [
        (VECTORS[0], {"qualification_sections": (3, 5, 4, 4)}, "Q_SEED_EQUAL_SECTIONS_REQUIRED"),
        (VECTORS[0], {"qualification_seeds": 8}, "Q_MASTER_COUNT_CONFLICT"),
        (VECTORS[3], {"qualification_seed_policy": "template-count.v1"}, "Q_SEED_EXPLICIT_PADDED_POLICY_REQUIRED"),
        (VECTORS[0], {"qualification_seed_policy": "template-count.v1", "qualification_seeds": 7}, "Q_SEED_COMPLETE_LAYERS_REQUIRED"),
    ],
)
def test_template_q_seed_plan_rejects_unimplemented_rules(row, updates, expected):
    with pytest.raises(ValueError, match=expected):
        make_seed_plan(make_template(row, **updates))


@pytest.mark.parametrize(
    ("players", "seed", "expected"), [
        (tuple(f"P{i}" for i in range(15)), 1, "Q_SEED_FULL_FIELD_REQUIRED"),
        (("P",) * 16, 1, "Q_SEED_FIELD_IDENTITY"),
        (tuple(f"P{i}" for i in range(15)) + (" ",), 1, "Q_SEED_FIELD_IDENTITY"),
        (tuple(f"P{i}" for i in range(16)), True, "Q_SEED_DRAW_SEED_TYPE"),
    ],
)
def test_explicit_seed_plan_rejects_short_or_corrupt_field(players, seed, expected):
    template = make_template(
        qualification_seed_policy="template-count.v1", qualification_seeds=8,
    )
    with pytest.raises(ValueError, match=expected):
        make_seed_plan(template, players=players, seed=seed)


def test_seed_plan_binds_edition_and_exact_rank_order():
    template = make_template()
    a = make_seed_plan(template)
    b = make_seed_plan(template, edition=edition_ref(template, "synthetic:edition-2091"))
    c = make_seed_plan(template, players=tuple(f"synthetic-Q{i:04d}" for i in reversed(range(16))))
    assert a.fingerprint != b.fingerprint
    assert a.ranked_qualification_field_fingerprint == b.ranked_qualification_field_fingerprint
    assert a.ranked_qualification_field_fingerprint != c.ranked_qualification_field_fingerprint
    assert {p.player_id for p in a.placements}.isdisjoint({p.player_id for p in c.placements})
    with pytest.raises(ValueError, match="TEMPLATE_REVISION_MISMATCH"):
        make_seed_plan(template, edition=edition_ref(make_template(revision=2)))


@pytest.mark.parametrize("container", [list, set, dict.fromkeys], ids=["list", "set", "dict"])
def test_seed_plan_requires_a_frozen_rank_order(container):
    players = container(f"P{i}" for i in range(16))
    with pytest.raises(ValueError, match="Q_SEED_ORDERED_TUPLE_REQUIRED"):
        make_seed_plan(make_template(), players=players)
