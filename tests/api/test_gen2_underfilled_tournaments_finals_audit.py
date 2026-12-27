"""Real HTTP/SQLite reproductions of underfilled-tournament and Finals/Season deadlocks.

These tests reproduce exact current failure states without self-approving or enabling
new sporting rules by default. Every scenario operates over the real Gen II L5 HTTP
server and SQLite ledger, confirming both the exact blocking behavior and that Saved
history remains intact and auditable after refusal.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pytest

from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.run_packages import CanonicalPackageDocument
from beta_engine.domain.tournaments.configured_qmain import (
    GeneralConfiguredQMainGeometry,
)
from beta_engine.domain.tournaments.entry_field import (
    TournamentEntryFieldCapacity,
    TournamentEntryFieldResolver,
)
from beta_engine.domain.tournaments.wild_card_authority import (
    TournamentWildCardAuthorityBuilder,
)
from beta_engine.experiment_gen2.native_creation import _read_edition_document
from beta_engine.experiment_gen2.native_entry_portfolio import _complete
from beta_engine.experiment_gen2.native_finals_reservation import (
    BLOCKER as FINALS_BLOCKER,
)
from tests.api.test_gen2_native_entry_portfolio import finish_due
from tests.api.test_gen2_native_portfolio_general_geometry import general_document
from tests.api.test_gen2_native_portfolio_reviewed_main_wc import reviewed_document
from tests.experiment_gen2.test_native_finals_reservation import later_season_document
from tests.support.gen2_http import run_cli
from tests.support.gen2_native import NativeCareer
from tests.support.v13_draw_repair_support import build_ranking_and_apps


@dataclass(frozen=True)
class _CliffGeometry:
    name: str
    direct_main: int
    main_wc: int
    qual_entrants: int
    qualifier_spots: int
    reserve_depth: int


@dataclass(frozen=True)
class _CareerSpec:
    label: str
    players: int
    weeks: int = 52
    offset: int = 1
    run_name: str | None = None


def _create_career(
    tmp_path: Path,
    document: CanonicalPackageDocument,
    spec: _CareerSpec,
) -> NativeCareer:
    source = tmp_path / f"{spec.label}.json"
    db = tmp_path / f"{spec.label}.sqlite"
    source.write_text(document.model_dump_json(), encoding="utf-8")
    args = (
        "create",
        db,
        "--edition-package",
        source,
        "--name",
        spec.run_name or f"Audit {spec.label}",
        "--world",
        "official_fax_world",
        "--players",
        str(spec.players),
        "--seed",
        "802",
        "--year",
        "2030",
        "--weeks",
        str(spec.weeks),
        "--offset",
        str(spec.offset),
        "--seasons",
        "2",
    )
    preview = run_cli(*args)
    career = NativeCareer(db, run_cli(*args, "--confirm", preview["preview_fingerprint"]))
    source.unlink()
    return career


def _force_bias(
    doc: CanonicalPackageDocument,
    *,
    edition_biases: dict[str, float],
) -> CanonicalPackageDocument:
    raw = doc.model_dump(mode="json")
    for entity in raw["entities"]:
        eid = entity["payload"].get("edition_id")
        if eid in edition_biases:
            entity["payload"]["tuning"].update(
                baseline_bias=edition_biases[eid],
                main_quality_target=0.0,
                qualification_quality_target=0.0,
            )
    return CanonicalPackageDocument.model_validate(raw)


def _advance_to_draw_week(tour, *, draw_week: int) -> dict[str, Any]:
    for week in range(1, draw_week):
        finish_due(tour, week)
        tour.step("transition", f"open-w{week + 1}")
        tour.save()
    due = tour.view()["pending_auto_entry"]
    assert due["stage"] == "draw"
    return due


def _resolve_cliff_field(geo: _CliffGeometry, total: int):
    ranking, apps, _ = build_ranking_and_apps(
        run_id="r", branch_id="b", event_id=geo.name, player_count=total
    )
    cap = TournamentEntryFieldCapacity.for_main_entrant_count(
        main_entrant_count=geo.direct_main + geo.main_wc + geo.qualifier_spots,
        qualification_draw_size=geo.qual_entrants,
        qualifier_spots=geo.qualifier_spots,
        wild_card_slots=geo.main_wc,
    )
    field = TournamentEntryFieldResolver.build_initial(
        authority=ranking,
        applications=apps,
        capacity=cap,
    )
    return ranking, field


@pytest.mark.parametrize(
    "geo",
    [
        pytest.param(_CliffGeometry("fax_wc", 96, 8, 192, 24, 0), id="fax-wc-288-295"),
        pytest.param(_CliffGeometry("fax_bronze_q16", 18, 2, 16, 4, 0), id="fax-bronze-34-35"),
    ],
)
def test_complete_vs_main_wc_promotion_cliff_domain_boundaries(geo: _CliffGeometry):
    """For dm+Q <= T < dm+mw+Q, _complete returns True yet Main WC promotion fails closed."""
    dm, mw, q_size = geo.direct_main, geo.main_wc, geo.qual_entrants
    spec = type("Spec", (), {"shape": type("Shape", (), {"qualification_entrants": q_size})()})()

    _, field_below = _resolve_cliff_field(geo, dm + q_size - 1)
    assert _complete(spec, field_below) is False

    for total in (dm + q_size, dm + mw + q_size - 1):
        _, field_cliff = _resolve_cliff_field(geo, total)
        assert _complete(spec, field_cliff) is True
        nominees = field_cliff.qualification_player_ids[:mw]
        authority_cliff = TournamentWildCardAuthorityBuilder.build(
            field=field_cliff,
            field_sequence=1,
            command_id=f"cmd-wc-{total}",
            original_wild_card_player_ids=nominees,
            reserve_wild_card_player_ids=(),
        )
        assert len(authority_cliff.adjusted_qualification_player_ids) == total - dm - mw < q_size

    _, field_ok = _resolve_cliff_field(geo, dm + mw + q_size)
    assert _complete(spec, field_ok) is True
    nominees_ok = field_ok.qualification_player_ids[:mw]
    authority = TournamentWildCardAuthorityBuilder.build(
        field=field_ok,
        field_sequence=1,
        command_id="cmd-wc-ok",
        original_wild_card_player_ids=nominees_ok,
        reserve_wild_card_player_ids=(),
    )
    assert len(authority.adjusted_qualification_player_ids) == q_size


def test_http_sqlite_q16_main_wc_promotion_cliff_stalls_draw_with_http_409(tmp_path: Path):
    """Real Gen II HTTP/SQLite reproduction of the dm+Q <= T < dm+mw+Q cliff on 24/16/4."""
    shape = GeneralConfiguredQMainGeometry(main_entrants=24, qualification_entrants=16, qualifier_spots=4)
    clock = RunCalendar.fax_default(start_year=2030, season_count=2)

    # Probe exact 44-player roster so >= 36 apply; then drop N - 35 lowest applicants via explicitly_unavailable.
    probe_doc = _force_bias(
        general_document(clock, shape, multi_week=True),
        edition_biases={"synthetic-portfolio-b": 100.0},
    )
    probe_career = _create_career(
        tmp_path,
        probe_doc,
        _CareerSpec(label="q16-probe", players=44, weeks=61, offset=37, run_name="Audit Q16 cliff"),
    )
    with probe_career.serve() as tour:
        due = _advance_to_draw_week(tour, draw_week=8)
        receipt = tour.step("resolve-live-entry", due["command_id"], data=due["data"])
        field = receipt["approved_field"]
        all_ordered = (
            *field["direct_main_player_ids"],
            *field["qualification_player_ids"],
            *field["below_qualification_cut_player_ids"],
        )
        assert len(all_ordered) >= 36
        nominees = (all_ordered[18], all_ordered[19])
        unavailable = all_ordered[35:]

    # With mw=2 (dm=18, Q=16) and len(all_ordered)-35 unavailable players -> exactly 35 eligible applicants
    # (dm+Q = 34 <= 35 < 36 = dm+mw+Q): _complete is True yet WC promotion from Q fails HTTP 409!
    raw = reviewed_document(clock, shape, multi_week=True).model_dump(mode="json")
    payload = raw["entities"][0]["payload"]
    payload["tuning"].update(baseline_bias=100.0, main_quality_target=0.0, qualification_quality_target=0.0)
    payload["reviewed_initial_main_wild_cards"].update(
        nominees=list(nominees),
        reserve_order=list(unavailable),
        explicitly_available=list(nominees),
        explicitly_unavailable=list(unavailable),
    )
    cliff_doc = CanonicalPackageDocument.model_validate(raw)
    career = _create_career(
        tmp_path,
        cliff_doc,
        _CareerSpec(label="q16-cliff", players=44, weeks=61, offset=37, run_name="Audit Q16 cliff"),
    )
    with career.serve() as tour:
        due = _advance_to_draw_week(tour, draw_week=8)
        result = tour.step("resolve-live-entry", due["command_id"], data=due["data"])
        assert result["entry"]["outcome"] == "insufficient_applications"
        tour.save()
        tour.step("transition", "advance-past-cancelled-draw")
        advanced = tour.save()
        assert advanced["state"]["editions"] == []
        final_head = advanced["saved_head_revision_id"]

    with career.serve() as reopened:
        assert reopened.view()["saved_head_revision_id"] == final_head
    assert career.audit()["head"] == final_head


@pytest.mark.parametrize(
    ("cancelled_edition", "played_edition", "cancelled_is_direct_entry"),
    [
        pytest.param("synthetic-portfolio-b", "synthetic-portfolio-a", False, id="ordinary-non-direct-source"),
        pytest.param("synthetic-portfolio-a", "synthetic-portfolio-b", True, id="direct-entry-championship-source"),
    ],
)
def test_http_sqlite_insufficient_applications_allows_finals_and_race_reallocation(
    tmp_path: Path,
    cancelled_edition: str,
    played_edition: str,
    cancelled_is_direct_entry: bool,
):
    """Real Gen II HTTP/SQLite E2E: cancelled ordinary/direct-entry editions allow Finals and next season."""
    clock = RunCalendar(52, 1, 2030, 2)
    doc = _force_bias(
        later_season_document(clock, chronological=True),
        edition_biases={cancelled_edition: -100.0, played_edition: 20.0},
    )
    spec = _read_edition_document(doc.entities, clock, doc.explicit_scope)
    assert spec.chronological_closure
    career = _create_career(
        tmp_path, doc, _CareerSpec(label=f"resilient-{cancelled_edition}", players=72)
    )

    cancelled_receipt = None
    with career.serve() as tour:
        for week in range(1, 9):
            entries = finish_due(tour, week)
            for item in entries:
                if item.get("edition_id") == cancelled_edition and item.get("stage") == "draw":
                    cancelled_receipt = item
            tour.step("transition", f"open-w{week + 1}")
            tour.save()

        assert cancelled_receipt is not None
        assert cancelled_receipt["outcome"] == "insufficient_applications"

        # Play every slot of the surviving edition and confirm its official result.
        while tour.view()["next_slot"] is not None:
            slot_num = tour.view()["next_slot"]["number"]
            tour.step("next-slot", f"slot-{slot_num}")
            tour.save()
        tour.step("confirm-result", f"confirm-{played_edition}", edition_id=played_edition)
        tour.save()

        # Advance to Finals cutoff week W10 and execute Finals admission + Finals Draw.
        tour.step("transition", "open-w10-cutoff")
        cutoff = tour.save()
        assert FINALS_BLOCKER in cutoff["transition_blockers"]

        due_adm = tour.view()["pending_auto_entry"]
        assert due_adm["stage"] == "finals-admission"
        adm_res = tour.step("resolve-live-entry", due_adm["command_id"], data=due_adm["data"])
        admission = adm_res["entry"]["admission"]
        assert admission["cancelled_source_event_ids"] == [cancelled_edition]
        if cancelled_is_direct_entry:
            assert admission["cancelled_direct_entry_event_ids"] == [cancelled_edition]
            assert admission["direct_winners"] == []
            assert all(
                p["qualification_source"] == "race" for p in admission["selection"]["participants"]
            )
        else:
            assert "cancelled_direct_entry_event_ids" not in admission
            assert len(admission["direct_winners"]) == 1
            assert any(
                p["qualification_source"] == "direct_entry"
                for p in admission["selection"]["participants"]
            )
        tour.save()

        due_draw = tour.view()["pending_auto_entry"]
        assert due_draw["stage"] == "finals-draw"
        tour.step("resolve-live-entry", due_draw["command_id"], data=due_draw["data"])
        tour.save()
        while tour.view()["next_slot"] is not None:
            slot_num = tour.view()["next_slot"]["number"]
            tour.step("next-slot", f"finals-slot-{slot_num}")
            tour.save()
        finals_id = tour.view()["state"]["editions"][0]["edition"]["edition_id"]
        tour.step("confirm-result", "confirm-finals", edition_id=finals_id)
        tour.save()
        tour.step("transition", "open-w11-after-finals")
        finals_saved = tour.save()
        finals_head = finals_saved["saved_head_revision_id"]

    # Cold reopen & independent L5 audit confirm full cryptographic continuity.
    with career.serve() as reopened:
        assert reopened.view()["saved_head_revision_id"] == finals_head
        assert FINALS_BLOCKER not in reopened.view()["transition_blockers"]
    assert career.audit()["head"] == finals_head
