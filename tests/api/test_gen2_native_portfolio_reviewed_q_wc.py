"""Native Gen II Qualification WC: exact source, real play and Saved replay."""
import json

import pytest

from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.run_packages import CanonicalPackageDocument
from beta_engine.domain.tournaments.configured_qmain import (
    GeneralConfiguredQMainGeometry, REVIEWED_QUALIFICATION_WC_OVERRIDE,
    reviewed_qualification_wild_card_slots,
)
from beta_engine.domain.tournaments.fax_reference_bracket_topology import build_configured_qmain_topology
from beta_engine.domain.tournaments.fax_reference_player_draw import FaxReferencePlayerDraw
from beta_engine.experiment_gen2.native_creation import _read_edition_document
from beta_engine.experiment_gen2.native_entry_portfolio import REVIEWED_Q_WC_KIND
from tests.api.test_gen2_native_entry_portfolio import finish_due
from tests.api.test_gen2_native_portfolio_general_geometry import DESIGN, general_document
from tests.api.test_gen2_native_portfolio_reviewed_main_wc import reviewed_document
from tests.support.gen2_http import run_cli
from tests.support.gen2_native import NativeCareer


def q_document(base, nominees, *, reserves=(), unavailable=()):
    raw = base.model_dump(mode="json")
    row, = raw["entities"]
    row.update(entity_kind=REVIEWED_Q_WC_KIND, entity_schema_version=7)
    row["payload"].update(
        schema_version=REVIEWED_Q_WC_KIND,
        reviewed_initial_qualification_wild_cards={
            "schema_version": "reviewed_initial_qualification_wild_cards.v1",
            "nominees": list(nominees),
            "reserve_order": list(reserves),
            "explicitly_available": [pid for pid in (*nominees, *reserves) if pid not in unavailable],
            "explicitly_unavailable": list(unavailable),
            "operator_label": "Generated test reviewer",
            "audit_reason": "Explicit initial Q WC review on frozen professional applications",
        },
    )
    return CanonicalPackageDocument.model_validate(raw)


def read(document, clock):
    spec, = _read_edition_document(document.entities, clock, document.explicit_scope).editions
    return spec


def test_all_75_fax_main_and_qualification_wc_capacities_compile():
    clock = RunCalendar.fax_default(start_year=2030, season_count=2)
    design = json.loads(DESIGN.read_text(encoding="utf-8"))
    seen = 0
    for edition in design["editions"]:
        shape = GeneralConfiguredQMainGeometry(
            main_entrants=edition["main_draw_size"],
            qualification_entrants=edition["qualification_draw_size"],
            qualifier_spots=edition["qualifier_spots"],
        )
        base = reviewed_document(clock, shape, multi_week=True).model_dump(mode="json")
        n = edition["main_wild_cards"]
        candidates = [f"reviewed-main-{i}" for i in range(n)]
        base["entities"][0]["payload"]["reviewed_initial_main_wild_cards"].update(
            nominees=candidates, explicitly_available=candidates, reserve_order=[], explicitly_unavailable=[])
        q_count = edition["qualification_wild_cards"]
        doc = q_document(CanonicalPackageDocument.model_validate(base),
                         [f"reviewed-q-{i}" for i in range(q_count)])
        spec = read(doc, clock)
        event = spec.source_event()
        topology = build_configured_qmain_topology(event)
        assert topology.main.direct_main_slots == edition["main_direct_slots"]
        assert topology.main.wild_card_slots == n
        assert reviewed_qualification_wild_card_slots(event) == q_count == 4
        assert event.qualification_draw_size - q_count == edition["qualification_direct_slots"]
        assert topology.actual_match_count_if_fully_played == shape.population - 1
        assert event.seeds_count == edition["main_seeds"]
        seen += 1
    assert seen == 75


def test_q_wc_without_main_wc_is_explicit_and_padded_or_invalid_capacity_fails_closed():
    clock = RunCalendar.fax_default(start_year=2030, season_count=2)
    shape = GeneralConfiguredQMainGeometry(main_entrants=24, qualification_entrants=16, qualifier_spots=4)
    base = general_document(clock, shape, multi_week=True)
    spec = read(q_document(base, ["q-a", "q-b"]), clock)
    event = spec.source_event()
    assert event.wild_cards == 0
    assert reviewed_qualification_wild_card_slots(event) == 2
    for capacity in (0, -1, 17, True, "2"):
        malformed = event.model_copy(update={"event_level_overrides": {
            **event.event_level_overrides, REVIEWED_QUALIFICATION_WC_OVERRIDE: capacity}})
        with pytest.raises(ValueError):
            build_configured_qmain_topology(malformed)
    with pytest.raises(ValueError):
        read(q_document(base, [f"q-{i}" for i in range(17)]), clock)
    padded = GeneralConfiguredQMainGeometry(main_entrants=28, qualification_entrants=18, qualifier_spots=6)
    with pytest.raises(ValueError, match="binary Q sections"):
        read(q_document(general_document(clock, padded, multi_week=True), ["q-a"]), clock)


@pytest.mark.parametrize("with_main_wc", [False, True])
@pytest.mark.pr_critical
def test_actual_native_q_wc_reserve_release_points_restart_replay(tmp_path, with_main_wc):
    shape = GeneralConfiguredQMainGeometry(main_entrants=24, qualification_entrants=16, qualifier_spots=4)
    clock = RunCalendar.fax_default(start_year=2030, season_count=2)

    def create(document, label):
        source, db = tmp_path / (label + ".json"), tmp_path / (label + ".sqlite")
        source.write_text(document.model_dump_json(), encoding="utf-8")
        args = ("create", db, "--edition-package", source, "--name", "W61 qualification review",
                "--world", "official_fax_world", "--players", "96", "--seed", "802",
                "--year", "2030", "--weeks", "61", "--offset", "37", "--seasons", "2")
        preview = run_cli(*args)
        career = NativeCareer(db, run_cli(*args, "--confirm", preview["preview_fingerprint"]))
        source.unlink()
        return career

    def draw(tour):
        for week in range(1, 8):
            finish_due(tour, week)
            tour.step("transition", f"open-w{week+1}")
            tour.save()
        due = tour.view()["pending_auto_entry"]
        assert due["stage"] == "draw"
        return tour.step("resolve-live-entry", due["command_id"], data=due["data"])

    def full_interest(document):
        raw = document.model_dump(mode="json")
        raw["entities"][0]["payload"]["tuning"]["baseline_bias"] = 20
        return CanonicalPackageDocument.model_validate(raw)

    base = full_interest(general_document(clock, shape, multi_week=True))
    with create(base, "ordinary-reference").serve() as tour:
        field = draw(tour)["approved_field"]
    if with_main_wc:
        # Use the exact same-seed W61 eligible roster. Obtain the actual
        # post-Main-WC frozen pool before choosing explicit Q nominations.
        base = full_interest(reviewed_document(clock, shape, multi_week=True,
                                              candidates=tuple(field["qualification_player_ids"][-4:])))
        with create(base, "main-wc-reference").serve() as tour:
            reference = draw(tour)
        main = reference["initial_wild_card_authority"]
        field = reference["approved_field"]
        pool = main["adjusted_qualification_player_ids"]
    else:
        pool = field["qualification_player_ids"]
    ordinary = pool[0]  # unavailable only to nomination; keep ordinary application
    nominees = [ordinary, *pool[12:15]]
    # Run ownership contributes to NR tie-break evidence. A reviewed reserve
    # list from the whole eligible application pool can fill the four seats
    # without assuming the independent Run's ranking/cut is identical.
    candidates = (*field["direct_main_player_ids"], *field["qualification_player_ids"],
                  *field["below_qualification_cut_player_ids"])
    reserves = [pid for pid in candidates if pid not in nominees]
    doc = q_document(base, nominees, reserves=reserves, unavailable=[ordinary])
    spec = read(doc, clock)
    career = create(doc, "q-wc")
    with career.serve() as tour:
        result = draw(tour)
        authority = result["initial_qualification_wild_card_authority"]
        assert authority["slot_count"] == 4
        assert len(authority["direct_qualification_player_ids"]) == 12
        assert authority["slots"][0]["source"] == "reserve_wc"
        assert authority["slots"][0]["active_player_id"] in reserves
        assert ordinary in authority["unavailable_nominee_ids"]
        q_wc = {slot["active_player_id"] for slot in authority["slots"]}
        assert len(q_wc) == 4 and None not in q_wc and ordinary not in q_wc
        actual_field = result["approved_field"]
        assert ordinary in (*actual_field["direct_main_player_ids"], *actual_field["qualification_player_ids"],
                            *actual_field["below_qualification_cut_player_ids"])
        assert not q_wc & set(authority["direct_qualification_player_ids"])
        assert len(authority["qualification_player_ids"]) == 16
        actual_main = {slot["active_player_id"] for slot in result.get("initial_wild_card_authority", {}).get("slots", [])}
        assert len(actual_main) == (2 if with_main_wc else 0)
        assert not actual_main & q_wc
        occupied = set(actual_field["direct_main_player_ids"]) | actual_main | set(authority["direct_qualification_player_ids"])
        protected = set(nominees) - occupied - {ordinary}
        assert authority["slots"][0]["active_player_id"] == next(pid for pid in reserves if pid not in occupied | protected)
        assert {slot["player_id"] for section in result["draw"]["qualification_sections"]
                for slot in section["slots"] if slot.get("entry_status") == "wild_card"} == q_wc
        # A reviewed configuration that exhausts reserves must fail closed;
        # do not silently convert Q WC to ordinary admissions.
        from beta_engine.domain.tournaments.entry_field import TournamentEntryField
        from beta_engine.domain.tournaments.wild_card_authority import TournamentWildCardAuthority
        from beta_engine.experiment_gen2.native_initial_wild_cards import initial_qualification_wild_cards
        from beta_engine.experiment_gen2.ledger import u_text
        remaining = tuple(authority["direct_qualification_player_ids"][:4])
        bad = spec.initial_qualification_wild_cards.model_copy(update={
            "nominees": remaining, "reserve_order": (),
            "explicitly_available": remaining, "explicitly_unavailable": (),
        })
        invalid = spec.model_copy(update={"reviewed_initial_qualification_wild_cards": bad})
        main = (TournamentWildCardAuthority.model_validate_json(u_text(result["initial_wild_card_authority"]))
                if with_main_wc else None)
        exact_field = TournamentEntryField.model_validate_json(u_text(result["approved_field"]))
        with pytest.raises(ValueError, match="cannot fill"):
            initial_qualification_wild_cards(
                invalid, exact_field, authority["resolved_by_command_id"], main,
            )
        # Direct Q acceptance survives explicit nomination unavailability.
        # Audit this edge on the actual field, not the independent NR order.
        direct = authority["direct_qualification_player_ids"][0]
        active = tuple(slot["active_player_id"] for slot in authority["slots"])
        config = spec.initial_qualification_wild_cards.model_copy(update={
            "nominees": (direct, *active[1:]), "reserve_order": active[:1],
            "explicitly_available": active, "explicitly_unavailable": (direct,),
        })
        same_field = spec.model_copy(update={"reviewed_initial_qualification_wild_cards": config})
        reviewed = initial_qualification_wild_cards(
            same_field, exact_field, authority["resolved_by_command_id"], main,
        )
        assert reviewed.slots[0].released_because_direct_acceptance
        assert reviewed.slots[0].active_player_id == active[0]
        assert direct in reviewed.direct_qualification_player_ids
        assert direct in reviewed.qualification_player_ids
        tour.save()
        row, = tour.view()["state"]["editions"]
        inputs = row["canonical_binding"]["draw_input"]
        assert inputs["schema_version"] == "tournament_draw_input_authority.v13"
        assert set(inputs["qualification_wild_card_player_ids"]) == q_wc
        assert inputs["qualification_wild_card_slot_count"] == 4
        frozen = dict(
            schema_version=spec.source_schema, run_package_state_fingerprint="0" * 64,
            calendar_projection_fingerprint=spec.fingerprint,
            source_event=spec.source_event().model_dump(mode="json"), draw_input=inputs, draw=result["draw"],
        )
        # Validate exact source agreement, not just the presence of a WC label.
        FaxReferencePlayerDraw.model_validate_json(u_text(frozen))
        for overrides in (
            {k: v for k, v in spec.source_event().event_level_overrides.items()
             if k != REVIEWED_QUALIFICATION_WC_OVERRIDE},
            {**spec.source_event().event_level_overrides, REVIEWED_QUALIFICATION_WC_OVERRIDE: 3},
        ):
            changed = spec.source_event().model_copy(update={"event_level_overrides": overrides})
            with pytest.raises(ValueError):
                FaxReferencePlayerDraw.model_validate_json(u_text({**frozen, "source_event": changed.model_dump(mode="json")}))
        tour.step("transition", "open-play")
        opened = tour.save()
    schedule = spec.schedule()
    for week in range(9, spec.week.week + 1):
        with career.serve() as tour:
            assert tour.view()["saved_head_revision_id"] == opened["saved_head_revision_id"]
            for pos in (*schedule.qualification, *schedule.main):
                if pos.week.week == week:
                    tour.step("next-slot", f"play-w{week}-s{pos.slot}")
                    tour.save()
            if week == spec.week.week:
                tour.step("confirm-result", "confirm-reviewed-q", edition_id=spec.edition_id)
                tour.save()
            tour.step("transition", f"open-w{week+1}")
            opened = tour.save()
    evidence = opened["edition_evidence"][spec.edition_id]
    assert len(evidence["matches"]) == 35
    assert len(evidence["results"]) == 36
    results = {row["player_id"]: row for row in evidence["results"]}
    for pid in q_wc:
        assert results[pid]["qualification_points"] > 0
    if ordinary in authority["direct_qualification_player_ids"]:
        assert results[ordinary]["qualification_points"] > 0
    for pid in actual_main:
        assert results[pid]["qualification_points"] == 0
        assert results[pid]["main_points"] > 0
    with career.serve() as tour:
        assert tour.view()["edition_evidence"][spec.edition_id] == evidence
    assert career.audit()["head"] == opened["saved_head_revision_id"]
