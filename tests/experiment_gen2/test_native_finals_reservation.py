"""Package reservation is actual native Saved authority, not a played Finals."""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from beta_engine.application.fax_reference_v03_round_plan import build_fax_v03_round_plan
from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.calendar.run_week_position import RunWeekPosition
from beta_engine.domain.run_packages import CanonicalPackageDocument, PackageEntity, canonical_hash
from beta_engine.domain.tournaments.configured_qmain import CATEGORY
from beta_engine.experiment_gen2 import native_entry_portfolio
from beta_engine.experiment_gen2.ledger import G2IntegrityError
from beta_engine.experiment_gen2.native_creation import _read_edition_document
from beta_engine.experiment_gen2.native_fax_v03_season import (
    build_fax_v03_ordinary_portfolio_document,
    build_fax_v03_portfolio_document,
    load_fax_v03_design,
)
from beta_engine.experiment_gen2.native_finals_reservation import KIND, BLOCKER

pytestmark = pytest.mark.pr_critical


def read(document, clock):
    return _read_edition_document(document.entities, clock, document.explicit_scope)


def test_reference_package_preserves_ordinary_sources_and_owns_finals():
    design = load_fax_v03_design()
    clock = RunCalendar.fax_default(start_year=2030, season_count=3)
    ordinary = build_fax_v03_ordinary_portfolio_document(design, clock, target_season_index=2)
    full = build_fax_v03_portfolio_document(design, clock, target_season_index=2)
    assert len(full.entities) == 76
    assert tuple(e for e in full.entities if e.entity_kind != KIND) == ordinary.entities
    old, owned = read(ordinary, clock), read(full, clock)
    assert old.fingerprint == canonical_hash([e.fingerprint for e in old.editions])
    assert owned.editions == old.editions and owned.fingerprint != old.fingerprint
    spec = owned.finals
    plan = build_fax_v03_round_plan(design=design, calendar=clock, target_season_index=2)
    assert spec.edition_id == plan.finals.event_id
    assert spec.announcement_week == old.editions[0].announcement_week
    assert spec.cutoff_week.season_index == 2 and spec.cutoff_week.week == 55
    assert spec.slot_schedule.group_slots == tuple(row.position.slot for row in plan.finals.group_rounds)
    assert spec.slot_schedule.knockout_slots == (plan.finals.semifinals.position.slot, plan.finals.final.position.slot)
    assert spec.participant_capacity == 8 and spec.best_n == 15
    assert spec.group_win_points == 350 and spec.knockout_points == {"champion": 2450, "finalist": 1650, "semifinal": 900}
    assert spec.planned_edition(run_id="r", branch_id="b", command_id="schedule").group_configuration.rules.run_id == "r"
    assert spec.planned_edition(run_id="r", branch_id="other", command_id="schedule").fingerprint != spec.planned_edition(
        run_id="r", branch_id="b", command_id="schedule").fingerprint


def synthetic_document(clock):
    ordinary = native_entry_portfolio.reviewed_package(clock)
    def at(week):
        return RunWeekPosition(calendar=clock, season_index=0, week=week).model_dump(mode="json")
    payload = {
        "schema_version": KIND, "edition_id": "synthetic-finals", "name": "Generated Finals",
        "announcement_week": at(2), "week": at(10), "cutoff_week": at(10),
        "best_n": 2, "eligible_categories": [CATEGORY],
        "direct_entry_event_ids": ["synthetic-portfolio-a"],
        "group_count": 2, "group_size": 4, "seed_slots_per_group": 0, "seed_placements": [],
        "advancing_per_group": 2, "crossings": [
            {"match_index": 1, "top": {"group_index": 1, "finishing_position": 1},
             "bottom": {"group_index": 2, "finishing_position": 2}},
            {"match_index": 2, "top": {"group_index": 2, "finishing_position": 1},
             "bottom": {"group_index": 1, "finishing_position": 2}},
        ],
        "group_best_of": 3, "group_rules_default_best_of": 5, "knockout_best_of": 5,
        "group_win_points": 7, "knockout_points": {"champion": 100, "finalist": 60, "semifinal": 30},
        "validity_weeks": 52, "slot_schedule": {"group_slots": [1, 3, 5], "knockout_slots": [7, 9]},
        "simulation_seed": 123, "topology_seed": 456,
    }
    entity = PackageEntity(
        source_entity_id="synthetic-finals", entity_kind=KIND, entity_schema_version=1,
        scope=native_entry_portfolio.SCOPE, payload=payload,
    )
    return CanonicalPackageDocument(
        package_type=ordinary.package_type, package_id="synthetic-portfolio-with-finals",
        source_version=1, explicit_scope=ordinary.explicit_scope, provenance=ordinary.provenance,
        entities=tuple(sorted((*ordinary.entities, entity), key=lambda row: row.source_entity_id)),
    )


@pytest.mark.parametrize("changes,match", [
    ({"direct_entry_event_ids": ["not-owned"]}, "direct entry source"),
    ({"eligible_categories": ["unknown"]}, "Race categories"),
    ({"slot_schedule": {"group_slots": [1, 2], "knockout_slots": [3, 4]}}, "cover every"),
    ({"knockout_points": {"champion": 100, "finalist": 60}}, "complete descending"),
])
def test_bad_reservations_fail_closed(changes, match):
    clock = RunCalendar(52, 1, 2030, 2)
    doc = synthetic_document(clock)
    bad = doc.model_dump(mode="json")
    for entity in bad["entities"]:
        if entity["entity_kind"] == KIND:
            entity["payload"].update(changes)
    with pytest.raises(ValueError, match=match):
        read(CanonicalPackageDocument.model_validate(bad), clock)


def test_reservation_cannot_disappear_or_advance_without_admission():
    clock = RunCalendar(52, 1, 2030, 2)
    pilot = read(synthetic_document(clock), clock)
    rt = SimpleNamespace(
        native_qmain=pilot,
        state=SimpleNamespace(week=pilot.finals.cutoff_week, editions=()),
        signed=SimpleNamespace(receipts=()),
        history_receipt=lambda _: None,
    )
    assert native_entry_portfolio.finals_admission_blocker(rt) == BLOCKER
    with pytest.raises(G2IntegrityError, match="lacks its exact Saved Schedule"):
        native_entry_portfolio.verify_finals_reservation_presence(rt, pilot, ())
    rt.state.week = RunWeekPosition(calendar=clock, season_index=0, week=11)
    with pytest.raises(G2IntegrityError, match="beyond its unadmitted Race cutoff"):
        native_entry_portfolio.verify_finals_reservation_presence(rt, pilot, ())


def test_cutoff_cannot_precede_owned_ranking_publications():
    clock = RunCalendar(52, 1, 2030, 2)
    raw = synthetic_document(clock).model_dump(mode="json")
    for entity in raw["entities"]:
        if entity["entity_kind"] == KIND:
            entity["payload"]["cutoff_week"]["week"] = 8
    with pytest.raises(ValueError, match="Race categories"):
        read(CanonicalPackageDocument.model_validate(raw), clock)


def test_publication_cannot_be_inferred_from_a_planned_reservation():
    clock = RunCalendar(52, 1, 2030, 2)
    pilot = read(synthetic_document(clock), clock)
    state = SimpleNamespace(week=RunWeekPosition(calendar=clock, season_index=0, week=1),
                            transitions=(), rankings=())
    native_entry_portfolio.verify_finals_publication(state, pilot)
    state.week = pilot.finals.announcement_week
    with pytest.raises(G2IntegrityError, match="exact common Saved announcement"):
        native_entry_portfolio.verify_finals_publication(state, pilot)
