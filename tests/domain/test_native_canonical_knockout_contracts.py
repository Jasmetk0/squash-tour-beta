"""Versioned native contracts retain exact source and fail closed at boundaries."""

import json
from types import SimpleNamespace

import pytest
from pydantic import ValidationError

from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.calendar.run_week_position import RunWeekPosition
from beta_engine.domain.tournaments.calendar_global_slots import (
    FrozenCanonicalSlotMatch,
    FrozenSlotMatch,
)
from beta_engine.domain.tournaments.calendar_tour import (
    CalendarEditionAuthority,
    CalendarTourEdition,
)
from beta_engine.domain.tournaments.canonical_knockout_feeders import (
    freeze_knockout_feeder_plan,
)
from beta_engine.domain.tournaments.draw_authority import TournamentDrawAuthorityBuilder
from beta_engine.domain.tournaments.draw_input_authority import TournamentDrawInputAuthority
from beta_engine.domain.tournaments.entry_field import TournamentEntryFieldCapacity
from beta_engine.domain.tournaments.fax_reference_player_draw import FaxReferencePlayerDraw
from beta_engine.domain.tournaments.native_canonical_knockout import (
    NativeCanonicalDrawBinding,
    NativeCanonicalRoundSchedule,
    canonical_announcement_week,
    canonical_edition_plan,
    completed_canonical_result,
    saved_ranked_point_table,
)
from tests.infrastructure import test_fax_reference_player_draw as fax

pytestmark = [pytest.mark.smoke, pytest.mark.pr_critical]


@pytest.fixture(scope="module")
def fax_source(tmp_path_factory):
    return fax.fax_source.__wrapped__(tmp_path_factory)


@pytest.fixture
def authority(fax_source):
    return _authority(fax_source)


def _authority(fax_source, *, event_id_suffix=""):
    clock = RunCalendar(61, 37, 2000, 3)
    original = next(e for e in fax_source[0].events if e.main_draw_size == 32)
    event = original.model_copy(
        update={
            "event_id": original.event_id + event_id_suffix,
            "ranking_status": type(fax_source[0].events[0].ranking_status)("unranked"),
            "duration_in_season_weeks": 1,
            "season_week": 4,
            "start_season_week": 4,
            "end_season_week": 4,
            "year_week": 40,
            "event_level_overrides": {
                **next(
                    e for e in fax_source[0].events if e.main_draw_size == 32
                ).event_level_overrides,
                "native_announcement_week": RunWeekPosition(
                    calendar=clock, season_index=0, week=3
                ).model_dump(mode="json"),
            },
        }
    )
    inp = fax.in_memory_input(event, fax.ranking_snapshot(fax.PLAYERS))
    draw = TournamentDrawAuthorityBuilder.build(draw_input=inp, command_id="draw")
    source = fax.package_draw(event, inp, draw)
    plan = freeze_knockout_feeder_plan(
        source=source,
        source_saved_revision_id="saved",
        source_saved_content_hash="a" * 64,
        calendar=clock,
    )
    binding = NativeCanonicalDrawBinding.from_plan(
        plan,
        NativeCanonicalRoundSchedule(qualification=(1, 2, 3), main=(4, 5, 6, 7, 8)),
    )
    edition = CalendarTourEdition(
        schema_version="calendar_tournament_edition.v4",
        edition_id=event.event_id,
        name=event.event_name,
        week=RunWeekPosition(calendar=clock, season_index=0, week=event.season_week),
        announcement_week=canonical_announcement_week(binding),
        start_slot=1,
        main_entrant_count=32,
        ranked=False,
        point_table={},
        validity_weeks=61,
        simulation_seed=inp.draw_seed,
    )
    return CalendarEditionAuthority(
        edition=edition,
        created_command_id="adopt",
        created_saved_head="saved",
        played_saved_head="saved",
        canonical_binding=binding,
        draw=draw,
        draw_seed=inp.draw_seed,
        draw_command_id="draw",
    )


def revalidate(authority):
    return CalendarEditionAuthority.model_validate_json(authority.model_dump_json())


def test_native_schedule_uses_real_nodes_and_never_simulates_byes(authority):
    assert revalidate(authority) == authority
    plan = canonical_edition_plan(authority, {})
    source = authority.canonical_binding.plan(authority.draw)
    assert len(plan) == 51
    assert not set(source.topology.bye_match_ids).intersection(p[0] for p in plan)
    assert len([p for p in plan if p[1] == 1 and p[2]]) == 8
    assert all(
        not p[2] for p in plan if p[1] >= 4
    )  # Main waits for all real Q winners.
    assert completed_canonical_result(authority, ()) is None
    assert FrozenSlotMatch.model_fields["index"].metadata[-1].le == 6
    assert FrozenCanonicalSlotMatch.model_fields["index"].metadata[-1].le > 6


@pytest.mark.parametrize(
    "q,m",
    [
        ((1, 1, 2), (4, 5, 6, 7, 8)),
        ((1, 3, 2), (4, 5, 6, 7, 8)),
        ((1, 2, 3), (3, 4, 5, 6, 7)),
        ((), (1, 2)),
        ((0, 2, 3), (4, 5, 6, 7, 8)),
    ],
)
def test_schedule_rejects_implicit_or_nonchronological_rounds(q, m):
    with pytest.raises(ValueError):
        NativeCanonicalRoundSchedule(qualification=q, main=m)

def test_main_only_schedule_requires_explicit_version_and_keeps_old_bytes(authority):
    legacy = authority.canonical_binding.schedule
    assert legacy.first_slot == 1
    assert legacy.model_dump(mode="json") == {
        "schema_version": "native_canonical_round_schedule.v1",
        "qualification": [1, 2, 3],
        "main": [4, 5, 6, 7, 8],
    }

    main_only = NativeCanonicalRoundSchedule(
        schema_version="native_canonical_round_schedule.v2",
        qualification=(),
        main=(2, 3, 5),
    )
    assert main_only.first_slot == 2
    assert NativeCanonicalRoundSchedule.model_validate_json(main_only.model_dump_json()) == main_only
    with pytest.raises(ValidationError, match="requires a Finals Draw Input"):
        NativeCanonicalDrawBinding.model_validate_json(json.dumps(
            authority.canonical_binding.model_dump(mode="json")
            | {"schedule": main_only.model_dump(mode="json")}
        ))


@pytest.mark.parametrize("qualification,main", [
    ((1,), (2, 3)),
    ((), ()),
    ((), (3, 2)),
    ((), (2, 2)),
    ((), (0, 1)),
])
def test_main_only_schedule_rejects_qualification_and_invalid_main_rounds(qualification, main):
    with pytest.raises(ValidationError):
        NativeCanonicalRoundSchedule(
            schema_version="native_canonical_round_schedule.v2",
            qualification=qualification,
            main=main,
        )



@pytest.mark.parametrize(
    "damage",
    [
        "draw_seed",
        "saved_id",
        "saved_hash",
        "announcement",
        "ranked",
        "old_version",
        "duration",
        "schedule",
        "input",
        "draw",
        "name",
        "seed",
        "start_slot",
        "validity",
    ],
)
def test_exact_saved_binding_cannot_be_reinterpreted(authority, damage):
    raw = authority.model_dump(mode="json")
    if damage == "draw_seed":
        raw["draw_seed"] += 1
    elif damage == "saved_id":
        raw["played_saved_head"] = "another"
    elif damage == "saved_hash":
        raw["canonical_binding"]["saved_content_hash"] = "b" * 64
    elif damage == "announcement":
        raw["edition"]["announcement_week"]["week"] = 2
    elif damage == "ranked":
        raw["edition"]["ranked"] = True
    elif damage == "old_version":
        raw["edition"]["schema_version"] = "calendar_tournament_edition.v2"
    elif damage == "duration":
        raw["canonical_binding"]["source_event"]["duration_in_season_weeks"] = 2
    elif damage == "schedule":
        raw["canonical_binding"]["schedule"]["qualification"] = [1, 2]
    elif damage == "input":
        raw["canonical_binding"]["draw_input"]["draw_seed"] += 1
    elif damage == "name":
        raw["edition"]["name"] = "different"
    elif damage == "seed":
        raw["edition"]["simulation_seed"] += 1
    elif damage == "start_slot":
        raw["edition"]["start_slot"] += 1
    elif damage == "validity":
        raw["edition"]["validity_weeks"] += 1
    else:
        raw["draw"]["generated_by_command_id"] = "different"
    with pytest.raises(ValueError):
        CalendarEditionAuthority.model_validate_json(json.dumps(raw))


def test_missing_source_announcement_is_not_invented(authority):
    binding = authority.canonical_binding.model_copy(
        update={
            "source_event": authority.canonical_binding.source_event.model_copy(
                update={"event_level_overrides": {}}
            )
        }
    )
    with pytest.raises(ValueError, match="no date is inferred"):
        canonical_announcement_week(binding)
    # DTO strictness rejects unchecked Python list/bool inputs too.
    with pytest.raises(ValidationError):
        NativeCanonicalRoundSchedule(qualification=(True, 2, 3), main=(4, 5, 6, 7, 8))


@pytest.mark.parametrize(
    "damage",
    [
        None,
        "foreign_head",
        "late_announcement",
        "missing_player",
        "opening_knockout_id",
        "standalone_exhibition_id",
        "ranked",
        "multiweek",
        "fork",
    ],
)
def test_adoption_is_explicit_prospective_and_operation_scoped(authority, damage):
    from types import SimpleNamespace

    from beta_engine.application.native_canonical_draw_adoption import adopt_saved_draw

    binding = authority.canonical_binding
    source = binding.plan(authority.draw).source
    if damage in {"ranked", "multiweek"}:
        event = source.source_event.model_copy(
            update={
                **(
                    {
                        "ranking_status": type(source.source_event.ranking_status)(
                            "ranked"
                        )
                    }
                    if damage == "ranked"
                    else {"duration_in_season_weeks": 2, "end_season_week": 5}
                ),
            }
        )
        source = source.model_copy(update={"source_event": event})
    plan = freeze_knockout_feeder_plan(
        source=source,
        source_saved_revision_id="saved",
        source_saved_content_hash="a" * 64,
        calendar=binding.calendar,
    )
    week = RunWeekPosition(
        calendar=binding.calendar,
        season_index=0,
        week=3 if damage == "late_announcement" else 2,
    )
    ids = {
        *binding.draw_input.direct_main_player_ids,
        *binding.draw_input.wild_card_player_ids,
        *binding.draw_input.qualification_player_ids,
    }
    cp = SimpleNamespace(
        week=week,
        players=tuple(
            SimpleNamespace(player_id=p)
            for p in sorted(ids)[1 if damage == "missing_player" else 0 :]
        ),
        tournaments=(),
    )
    state = SimpleNamespace(
        run_id="run",
        branch_id="branch",
        schema_version="native_fork_tour.v1"
        if damage == "fork"
        else "calendar_tour_authority.v5",
        editions=(),
        slot_cursor=0,
    )
    cmd = SimpleNamespace(
        command_id="adopt",
        edition_id=None,
        expected_saved_head="foreign" if damage == "foreign_head" else "saved",
        data={
            "season": "2000/2001",
            "event_id": source.draw.event_id,
            "source_plan_fingerprint": plan.fingerprint,
            "schedule": binding.schedule.model_dump(mode="json"),
        },
    )
    exhibition_collision = damage in {"opening_knockout_id", "standalone_exhibition_id"}
    exhibition = SimpleNamespace(
        match_id=source.draw.event_id
        if exhibition_collision
        else "historical-exhibition",
    )
    evidence = (
        exhibition
        if damage == "standalone_exhibition_id"
        else SimpleNamespace(knockout=exhibition)
    )
    context = (binding.calendar, None, None, None, cp, None, evidence)
    if damage:
        message = (
            "Existing exhibition cannot be promoted" if exhibition_collision else None
        )
        with pytest.raises(ValueError, match=message):
            adopt_saved_draw(None, context, state, cmd, replay_plan=plan)
    else:
        assert (
            adopt_saved_draw(None, context, state, cmd, replay_plan=plan) == authority
        )


def test_canonical_slot_cannot_downgrade_to_an_untagged_legacy_match(authority):
    from beta_engine.domain.tournaments.calendar_global_slots import GlobalSlot

    # Deliberately isolate the slot tag guard; this is not sporting evidence.
    plan = authority.canonical_binding.plan(authority.draw)
    item = FrozenSlotMatch.model_construct(
        edition_id=authority.edition.edition_id,
        index=0,
        match_id=plan.topology.plans[0].match_id,
        seed=plan.match_seed(plan.topology.plans[0].match_id),
        source_saved_head="saved",
        sequence=1,
    )
    slot = GlobalSlot.model_construct(
        schema_version="calendar_global_slot.v4",
        run_id="run",
        branch_id="branch",
        week=authority.edition.week,
        number=1,
        players=(),
        authorities=(authority,),
        scheduled=(item,),
    )
    with pytest.raises(ValueError, match="explicitly versioned frozen match"):
        slot.canonical_evidence()


def test_derived_terminal_does_not_silently_collapse_duplicate_ledger_records(
    authority,
):
    plan = authority.canonical_binding.plan(authority.draw)
    record = SimpleNamespace(
        match_id=plan.topology.plans[0].match_id,
        week=SimpleNamespace(calendar=plan.calendar),
    )
    with pytest.raises(ValueError, match="Duplicate"):
        completed_canonical_result(
            authority, (_slot_match_receipts(authority, record, record),)
        )


def _slot_match_receipts(authority, *accepted):
    return SimpleNamespace(
        accepted=accepted,
        scheduled=(
            SimpleNamespace(
                edition_id=authority.edition.edition_id,
                match_id=accepted[0].match_id,
            ),
        ),
    )


@pytest.mark.parametrize("projection", ("schedule", "terminal"))
def test_shared_slots_keep_prefix_neighbour_matches_with_their_exact_edition(
    authority,
    fax_source,
    projection,
):
    # Both source identities are valid. The second match belongs to a different
    # Edition even though the first Edition's ID is a prefix of its match ID.
    other = _authority(fax_source, event_id_suffix=":parallel")
    other_plan = other.canonical_binding.plan(other.draw)
    record = SimpleNamespace(
        match_id=other_plan.topology.plans[0].match_id,
        week=other.edition.week,
    )
    assert record.match_id.startswith(authority.edition.edition_id + ":")
    if projection == "schedule":
        assert canonical_edition_plan(authority, {record.match_id: record}) == (
            canonical_edition_plan(authority, {})
        )
    else:
        assert (
            completed_canonical_result(
                authority, (_slot_match_receipts(other, record),)
            )
            is None
        )
        # A foreign node attributed to this Edition remains invalid.
        with pytest.raises(ValueError, match="foreign"):
            completed_canonical_result(
                authority, (_slot_match_receipts(authority, record),)
            )


def test_future_adoption_retains_source_announcement_across_strict_horizon_extension(
    authority,
):
    binding = authority.canonical_binding
    original = binding.source_event.model_dump_json()
    clock = binding.calendar.extend_to(4)
    plan = freeze_knockout_feeder_plan(
        source=binding.plan(authority.draw).source,
        source_saved_revision_id="saved",
        source_saved_content_hash="a" * 64,
        calendar=clock,
    )
    extended = NativeCanonicalDrawBinding.from_plan(plan, binding.schedule)
    projected = canonical_announcement_week(extended)
    assert projected.calendar == clock
    assert projected.ordinal == authority.edition.announcement_week.ordinal
    assert extended.source_event.model_dump_json() == original
    assert (
        extended.source_event.event_level_overrides["native_announcement_week"][
            "calendar"
        ]["season_count"]
        == 3
    )
    assert extended.plan(authority.draw) == plan


@pytest.mark.parametrize(
    "clock",
    [
        RunCalendar(52, 37, 2000, 4),
        RunCalendar(61, 38, 2000, 4),
        RunCalendar(61, 37, 2001, 4),
        RunCalendar(61, 37, 2000, 2),
    ],
)
def test_source_announcement_never_reinterprets_a_foreign_or_shorter_clock(
    authority, clock
):
    with pytest.raises(ValueError, match="different or later Run calendar"):
        canonical_announcement_week(
            authority.canonical_binding.model_copy(update={"calendar": clock})
        )


@pytest.mark.parametrize("effective", [False, True])
def test_reviewed_finals_source_retains_exact_main_only_feeders(authority, effective):
    old = authority.canonical_binding
    points = {"champion": 1800, "finalist": 1100, "semifinal": 650, "quarterfinal": 350}
    marker = {
        "schema_version": "fax_reference_finals.v1",
        "format": "knockout",
        "finals_event_id": "FAX-ACCEPT-WT-FINALS",
        "season": old.source_event.season,
        "capacity": 8,
        "play_week": old.source_event.season_week,
        "ranking_points_table": points,
    }
    event = old.source_event.model_copy(update={
        "event_id": marker["finals_event_id"],
        "template_id": "fax_reference_finals_v1",
        "category": "FINALS",
        "main_draw_size": 8,
        "qualification_draw_size": 0,
        "qualifier_spots": 0,
        "seeds_count": 2,
        "wild_cards": 0,
        "byes": 0,
        "ranking_status": "ranked",
        "ranking_configuration_legacy": False,
        "ranking_points_table": points,
        "event_level_overrides": {
            **old.source_event.event_level_overrides,
            "fax_reference_finals": marker,
        },
    })
    entrants = tuple(f"P{i}" for i in range(8))
    draw_input = TournamentDrawInputAuthority(
        schema_version=(
            "tournament_draw_input_authority.v11" if effective else "tournament_draw_input_authority.v10"
        ),
        source_kind=(
            "finals_effective_participant_state" if effective else "finals_participant_selection"
        ),
        run_id=old.draw_input.run_id, branch_id=old.draw_input.branch_id, event_id=event.event_id,
        committed_by_command_id="approved-finals", draw_seed=19, main_seed_count=2,
        qualification_seed_count=0, field_sequence=2 if effective else 1,
        capacity=TournamentEntryFieldCapacity.for_main_entrant_count(main_entrant_count=8),
        finals_participant_selection_fingerprint="a" * 64,
        finals_effective_participant_state_fingerprint="b" * 64 if effective else None,
        finals_race_snapshot_fingerprint="c" * 64,
        tournament_format_authority_fingerprint="d" * 64, finals_target_season_index=0,
        entry_field_fingerprint="e" * 64, direct_main_player_ids=entrants,
        qualification_player_ids=(), qualifier_placeholder_ids=(),
        withdrawn_player_ids=("unavailable",) if effective else (),
        main_seed_player_ids=entrants[:2], qualification_seed_player_ids=(),
    )
    draw = TournamentDrawAuthorityBuilder.build(draw_input=draw_input, command_id="finals")
    source = FaxReferencePlayerDraw(
        schema_version="fax_reference_player_draw.v2",
        run_package_state_fingerprint=old.run_package_state_fingerprint,
        calendar_projection_fingerprint=old.calendar_projection_fingerprint,
        source_event=event, draw_input=draw_input, draw=draw,
    )
    feeder = freeze_knockout_feeder_plan(
        source=source, source_saved_revision_id="saved",
        source_saved_content_hash="a" * 64, calendar=old.calendar,
    )
    schedule = NativeCanonicalRoundSchedule(
        schema_version="native_canonical_round_schedule.v2", qualification=(), main=(2, 4, 6),
    )
    binding = NativeCanonicalDrawBinding.from_plan(feeder, schedule)
    assert binding.plan(draw) == feeder
    assert saved_ranked_point_table(event) == points
    assert len(feeder.topology.plans) == 7
    assert not feeder.topology.bye_match_ids and not draw.qualification_brackets
    with pytest.raises(ValueError, match="exact reviewed FAX Finals"):
        saved_ranked_point_table(event.model_copy(update={"qualifier_spots": 1}))
    with pytest.raises(ValueError, match="actual Q spots"):
        FaxReferencePlayerDraw.model_validate_json(
            source.model_copy(update={"schema_version": "fax_reference_player_draw.v1"}).model_dump_json()
        )


def test_feeder_source_reuse_is_exact_bounded_to_scope_and_rechecks_plan(authority, monkeypatch):
    from beta_engine.domain.tournaments import canonical_knockout_feeders as feeders
    from beta_engine.domain.tournaments.inspection_inputs import inspection_inputs

    plan = authority.canonical_binding.plan(authority.draw)
    expected = feeders.project_knockout_progress(plan=plan, matches=())
    actual = feeders._feeder_source_facts
    calls = []

    def counted(*args):
        calls.append(1)
        return actual(*args)

    monkeypatch.setattr(feeders, "_feeder_source_facts", counted)
    with inspection_inputs():
        assert feeders.project_knockout_progress(plan=plan, matches=()) == expected
        # A distinct but byte-identical source is also safe. No identity-only cache.
        clone = plan.model_copy(deep=True)
        assert feeders.project_knockout_progress(plan=clone, matches=()) == expected
        assert len(calls) == 1

        bad_topology = plan.model_copy(update={
            "topology": plan.topology.model_copy(update={"terminal_group_id": "foreign"})
        })
        with pytest.raises(ValueError, match="topology differs"):
            bad_topology.validate_frozen_draw()
        wrong_clock = plan.model_copy(update={"calendar": RunCalendar(61, 37, 2001, 3)})
        with pytest.raises(ValueError):
            wrong_clock.validate_frozen_draw()
        assert len(calls) == 1  # cached source is not a proof of either enclosing value

        wrong_digest = plan.model_copy(update={"source_fingerprint": "f" * 64})
        for _ in range(2):
            with pytest.raises(ValueError, match="source fingerprint changed"):
                wrong_digest.validate_frozen_draw()
        assert len(calls) == 3  # failures are not remembered

        # The nested event overrides are mutable even on a frozen outer plan.
        clone.source.source_event.event_level_overrides["native_announcement_week"]["week"] = 2
        with pytest.raises(ValueError):
            clone.validate_frozen_draw()
        assert len(calls) == 4
        assert feeders.project_knockout_progress(plan=plan, matches=()) == expected
        assert len(calls) == 4

    with inspection_inputs():
        assert feeders.project_knockout_progress(plan=plan, matches=()) == expected
    assert len(calls) == 5
    assert feeders.project_knockout_progress(plan=plan, matches=()) == expected
    assert len(calls) == 6


def test_feeder_source_cache_bounds_do_not_skip_validation(monkeypatch):
    from beta_engine.domain.tournaments.inspection_inputs import (
        inspection_inputs, verified_feeder_source,
    )

    calls = []

    def build():
        calls.append(1)
        return ("private facts",)

    with inspection_inputs():
        for i in range(9):
            assert verified_feeder_source(str(i), "a" * 64, build) == ("private facts",)
        assert len(calls) == 9
        verified_feeder_source("0", "a" * 64, build)
        assert len(calls) == 9
        verified_feeder_source("8", "a" * 64, build)
        assert len(calls) == 10
    with inspection_inputs():
        oversized = "x" * (1024 * 1024 + 1)
        for _ in range(2):
            verified_feeder_source(oversized, "a" * 64, build)
        assert len(calls) == 12



def _forgeries(text):
    """The Saved text of an Edition with one value changed, for every value of its binding and Draw."""
    value = json.loads(text)

    def walk(node, path):
        items = node.items() if isinstance(node, dict) else enumerate(node) if isinstance(node, list) else ()
        for key, item in items:
            if isinstance(item, (dict, list)):
                yield from walk(item, (*path, key))
            else:
                yield (*path, key), item

    for name in ("canonical_binding", "draw"):
        for path, item in walk(value[name], (name,)):
            forged = json.loads(text)
            place = forged
            for key in path[:-1]:
                place = place[key]
            place[path[-1]] = (not item if isinstance(item, bool) else item + 1 if isinstance(item, (int, float))
                               else "forged" if item is None else item + "x")
            yield path, json.dumps(forged)


def test_a_load_that_knows_an_edition_refuses_every_forgery_as_before(authority):
    from beta_engine.domain.tournaments.inspection_inputs import CheckedPlans, saved_load_inputs

    def verdict(text, checked):
        with saved_load_inputs(checked_plans=checked):
            try:
                return CalendarEditionAuthority.model_validate_json(text)
            except ValueError as refusal:
                return str(refusal)

    text, checked = authority.model_dump_json(), CheckedPlans()
    assert verdict(text, checked) == verdict(text, checked) == authority
    assert (checked.hits, len(checked)) == (1, 1)
    forgeries = list(_forgeries(text))
    chosen = forgeries[::max(1, len(forgeries) // 150)]
    refused = 0
    for path, forged in chosen:
        known = verdict(forged, checked)
        assert known == verdict(forged, None), path
        refused += isinstance(known, str)
    assert len(chosen) >= 100 and refused > 0.9 * len(chosen)
