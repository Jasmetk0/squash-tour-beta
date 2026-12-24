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
from beta_engine.experiment_gen2.native_finals_reservation import KIND, BLOCKER, CHRONOLOGICAL_ORDER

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


def synthetic_document(clock, *, chronological=False):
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
        **({"portfolio_order_policy": CHRONOLOGICAL_ORDER} if chronological else {}),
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


def later_season_document(clock, *, chronological=False):
    """Same synthetic W52 hybrid plus one real next-season ordinary Edition."""
    raw = synthetic_document(clock, chronological=chronological).model_dump(mode="json")
    template = next(e for e in raw["entities"] if e["source_entity_id"] == "synthetic-portfolio-a")
    def at(week):
        return {"calendar": clock.to_metadata(), "season_index": 1, "week": week}
    later = "synthetic-portfolio-later"
    entity = {**template, "source_entity_id": later, "payload": {
        **template["payload"], "edition_id": later, "name": "Generated later-season Edition",
        "week": at(14), "announcement_week": at(7), "draw_week": at(12),
        "entry_timing": {"main_open": at(8)},
    }}
    raw["entities"] = sorted((*raw["entities"], entity), key=lambda e: e["source_entity_id"])
    return CanonicalPackageDocument.model_validate(raw)


def test_opt_in_schedule_order_preserves_legacy_source_identity():
    clock = RunCalendar(52, 1, 2030, 2)
    old_doc = later_season_document(clock)
    old = read(old_doc, clock)
    ordered = read(later_season_document(clock, chronological=True), clock)
    old_payload = next(e.payload for e in old_doc.entities if e.entity_kind == KIND)
    assert "portfolio_order_policy" not in old_payload
    legacy_dump = old.finals.model_dump(mode="json", exclude={"portfolio_order_policy"})
    assert old.finals.model_dump(mode="json") == legacy_dump
    assert old.finals.fingerprint == canonical_hash(legacy_dump)
    assert old.fingerprint == canonical_hash({"schema_version": "native_entry_portfolio_with_finals.v1",
        "ordinary": [e.fingerprint for e in old.editions], "finals": canonical_hash(legacy_dump)})
    assert old.editions == ordered.editions
    assert old.finals.planned_edition(run_id="r", branch_id="b", command_id="schedule") == (
        ordered.finals.planned_edition(run_id="r", branch_id="b", command_id="schedule"))
    assert not old.chronological_closure and ordered.chronological_closure
    assert old.fingerprint != ordered.fingerprint
    assert tuple(e.edition_id for e in old.schedule_sources()) == (
        "synthetic-portfolio-a", "synthetic-portfolio-b", "synthetic-portfolio-later", "synthetic-finals")
    assert tuple(e.edition_id for e in ordered.schedule_sources()) == (
        "synthetic-portfolio-a", "synthetic-portfolio-b", "synthetic-finals", "synthetic-portfolio-later")


def test_chronological_fax_option_does_not_change_ordinary_sources():
    design = load_fax_v03_design()
    clock = RunCalendar.fax_default(start_year=2030, season_count=2)
    old = read(build_fax_v03_portfolio_document(design, clock), clock)
    ordered = read(build_fax_v03_portfolio_document(design, clock, chronological_closure=True), clock)
    assert old.editions == ordered.editions
    assert old.finals.portfolio_order_policy is None
    assert ordered.finals.portfolio_order_policy == CHRONOLOGICAL_ORDER
    assert tuple(e.edition_id for e in old.schedule_sources()) == tuple(e.edition_id for e in ordered.schedule_sources())
    assert old.fingerprint != ordered.fingerprint


def test_chronological_prefix_rejects_reorder_missing_upcoming_and_false_archive():
    clock = RunCalendar(52, 1, 2030, 2)
    pilot = read(later_season_document(clock, chronological=True), clock)
    sources = pilot.schedule_sources()
    authorities = tuple(SimpleNamespace(edition=SimpleNamespace(edition_id=e.edition_id))
                        for e in sources)
    schedule_id = native_entry_portfolio.key(pilot.schedule_week, "schedule")
    entries = {schedule_id: SimpleNamespace(command_id=schedule_id, result={"entry": {
        "portfolio": pilot.fingerprint, "portfolio_order_policy": CHRONOLOGICAL_ORDER,
        "scheduled_edition_ids": [e.edition_id for e in sources],
    }})}
    rt = SimpleNamespace(
        state=SimpleNamespace(week=RunWeekPosition(calendar=clock, season_index=0, week=1)),
        signed=SimpleNamespace(receipts=()),
        closed={"tour.editions": SimpleNamespace(base=0)},
        history_receipt=entries.get,
        iter_history_receipts=lambda ids: (entries[i] for i in ids if i in entries),
    )
    verify = native_entry_portfolio.archived_authorities
    assert verify(rt, pilot, authorities) == authorities
    with pytest.raises(G2IntegrityError, match="prefix/suffix"):
        verify(rt, pilot, tuple(reversed(authorities)))
    with pytest.raises(G2IntegrityError, match="upcoming Edition"):
        verify(rt, pilot, authorities[:-1])
    rt.closed["tour.editions"].base = 1
    with pytest.raises(G2IntegrityError, match="prefix/suffix"):
        verify(rt, pilot, authorities)


def test_chronological_prefix_accepts_explicitly_cancelled_ordinary_edition():
    clock = RunCalendar(52, 1, 2030, 2)
    pilot = read(later_season_document(clock, chronological=True), clock)
    sources = pilot.schedule_sources()
    aid = sources[0].edition_id
    schedule_id = native_entry_portfolio.key(pilot.schedule_week, "schedule")
    draw_id = native_entry_portfolio.key(sources[0].draw_week.ordinal, "draw", edition_id=aid)
    entries = {
        schedule_id: SimpleNamespace(command_id=schedule_id, result={"entry": {
            "portfolio": pilot.fingerprint, "portfolio_order_policy": CHRONOLOGICAL_ORDER,
            "scheduled_edition_ids": [e.edition_id for e in sources],
        }}),
        draw_id: SimpleNamespace(command_id=draw_id, result={"entry": {
            "portfolio": pilot.fingerprint, "outcome": "insufficient_applications",
        }}),
    }
    active = tuple(SimpleNamespace(edition=SimpleNamespace(edition_id=e.edition_id)) for e in sources[1:])
    rt = SimpleNamespace(
        state=SimpleNamespace(week=sources[0].draw_week),
        signed=SimpleNamespace(receipts=()),
        closed={"tour.editions": SimpleNamespace(base=0)},
        history_receipt=entries.get,
        iter_history_receipts=lambda ids: (entries[i] for i in ids if i in entries),
    )
    assert native_entry_portfolio.archived_authorities(rt, pilot, active) == active
    entries[draw_id].result["entry"]["outcome"] = "drawn"
    with pytest.raises(G2IntegrityError, match="active drawn Edition"):
        native_entry_portfolio.archived_authorities(rt, pilot, active)


@pytest.mark.parametrize("changes,match", [
    ({"direct_entry_event_ids": ["not-owned"]}, "direct entry source"),
    ({"portfolio_order_policy": "unordered"}, "terminal_week_then_edition_id"),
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


def open_runtime():
    """What the memo of archive_facts.py needs from a runtime that is not a Replay."""
    return {"_replay": False, "_past_finals": set(), "sink": SimpleNamespace(pending={}),
            "store": SimpleNamespace(archive_facts=None)}


def test_reservation_cannot_disappear_or_advance_without_admission():
    clock = RunCalendar(52, 1, 2030, 2)
    pilot = read(synthetic_document(clock), clock)
    rt = SimpleNamespace(
        native_qmain=pilot,
        state=SimpleNamespace(week=pilot.finals.cutoff_week, editions=()),
        signed=SimpleNamespace(receipts=()),
        history_receipt=lambda _: None, **open_runtime(),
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


def two_finals_document(clock):
    """Two independent seasons sharing only the owned portfolio, never IDs."""
    raw = later_season_document(clock, chronological=True).model_dump(mode="json")
    template = next(e for e in raw["entities"] if e["entity_kind"] == KIND)

    def at(week):
        return RunWeekPosition(calendar=clock, season_index=1, week=week).model_dump(mode="json")

    entity = {**template, "source_entity_id": "synthetic-finals-second", "payload": {
        **template["payload"], "edition_id": "synthetic-finals-second", "name": "Generated second Finals",
        "announcement_week": at(7), "cutoff_week": at(15), "week": at(15),
        "direct_entry_event_ids": ["synthetic-portfolio-later"], "simulation_seed": 234, "topology_seed": 567,
    }}
    raw["entities"] = sorted((*raw["entities"], entity), key=lambda e: e["source_entity_id"])
    return CanonicalPackageDocument.model_validate(raw)


def test_multiple_finals_are_independently_owned_and_ordered():
    from beta_engine.experiment_gen2.native_finals_admission import eligible_sources

    clock = RunCalendar(52, 1, 2030, 2)
    pilot = read(two_finals_document(clock), clock)
    first, second = pilot.all_finals
    assert pilot.finals is None and pilot.chronological_closure
    assert pilot.finals_for(first.edition_id) == pilot.finals_at_cutoff(first.cutoff_week) == first
    assert pilot.finals_for(second.edition_id) == pilot.finals_at_cutoff(second.cutoff_week) == second
    assert pilot.finals_for("unknown") is None
    assert [s.edition_id for s in eligible_sources(pilot, spec=first)] == [
        "synthetic-portfolio-a", "synthetic-portfolio-b"]
    assert [s.edition_id for s in eligible_sources(pilot, spec=second)] == ["synthetic-portfolio-later"]
    assert tuple(s.edition_id for s in pilot.schedule_sources()) == (
        "synthetic-portfolio-a", "synthetic-portfolio-b", first.edition_id,
        "synthetic-portfolio-later", second.edition_id)
    assert pilot.fingerprint == canonical_hash({
        "schema_version": "native_entry_portfolio_with_finals.v2",
        "ordinary": [e.fingerprint for e in pilot.editions],
        "finals_reservations": [first.fingerprint, second.fingerprint],
    })
    assert pilot.fingerprint != read(later_season_document(clock, chronological=True), clock).fingerprint


@pytest.mark.parametrize("change", ["duplicate-season", "legacy-order", "foreign-direct-entry"])
def test_multi_final_reservations_reject_ambiguous_or_foreign_sources(change):
    clock = RunCalendar(52, 1, 2030, 2)
    raw = two_finals_document(clock).model_dump(mode="json")
    first = next(e for e in raw["entities"] if e["source_entity_id"] == "synthetic-finals")
    second = next(e for e in raw["entities"] if e["source_entity_id"] == "synthetic-finals-second")
    if change == "duplicate-season":
        for key in ("announcement_week", "cutoff_week", "week", "direct_entry_event_ids"):
            second["payload"][key] = first["payload"][key]
    elif change == "legacy-order":
        second["payload"].pop("portfolio_order_policy")
    else:
        second["payload"]["direct_entry_event_ids"] = ["synthetic-portfolio-a"]
    with pytest.raises(ValueError, match="Multiple Finals require|direct entry source"):
        read(CanonicalPackageDocument.model_validate(raw), clock)


def test_multiple_cutoff_blockers_and_admission_binding_are_separate():
    from beta_engine.experiment_gen2.native_finals_admission import DRAW_BLOCKER

    clock = RunCalendar(52, 1, 2030, 2)
    pilot = read(two_finals_document(clock), clock)
    first, second = pilot.all_finals
    rows = {}
    rt = SimpleNamespace(native_qmain=pilot, state=SimpleNamespace(week=first.cutoff_week),
                         signed=SimpleNamespace(receipts=()), history_receipt=rows.get, **open_runtime())
    blocker = native_entry_portfolio.finals_admission_blocker
    key = native_entry_portfolio.key
    assert blocker(rt) == BLOCKER
    rows[key(first.cutoff_week.ordinal, "finals-admission")] = object()
    assert blocker(rt) == DRAW_BLOCKER
    rows[key(first.cutoff_week.ordinal, "finals-draw")] = object()
    assert blocker(rt) is None
    rt.state.week = second.cutoff_week
    assert blocker(rt) == BLOCKER
    rows[key(second.cutoff_week.ordinal, "finals-admission")] = object()
    assert blocker(rt) == DRAW_BLOCKER
    rows[key(second.cutoff_week.ordinal, "finals-draw")] = object()
    assert blocker(rt) is None


@pytest.mark.parametrize("mode", ("0", "1", "verify"))
def test_past_finals_are_looked_up_once_per_load_only_with_the_memo(monkeypatch, mode):
    from beta_engine.experiment_gen2.native_finals_admission import DRAW_BLOCKER

    monkeypatch.setenv("SQUASH_GEN2_ARCHIVE_FACTS", mode)
    clock = RunCalendar(52, 1, 2030, 2)
    pilot = read(two_finals_document(clock), clock)
    first, second = pilot.all_finals
    key, blocker = native_entry_portfolio.key, native_entry_portfolio.finals_admission_blocker
    names = [key(spec.cutoff_week.ordinal, stage) for spec in (first, second)
             for stage in ("finals-admission", "finals-draw")]
    rows, reads = dict.fromkeys(names, object()), []

    def history_receipt(name):
        reads.append(name)
        return rows.get(name)

    rt = SimpleNamespace(native_qmain=pilot, state=SimpleNamespace(week=first.week),
                         signed=SimpleNamespace(receipts=()), history_receipt=history_receipt, **open_runtime())
    # The week of the Finals itself is still open, so nothing is remembered yet.
    assert blocker(rt) is blocker(rt) is None and reads == names[:2] * 2
    rt.state.week = second.cutoff_week
    assert blocker(rt) is None
    reads.clear()
    # The missing receipt of a current Finals always blocks, remembered or not.
    del rows[names[3]]
    assert blocker(rt) == DRAW_BLOCKER
    assert reads == (names[2:] if mode == "1" else names)
    del rows[names[0]]
    if mode == "verify":
        with pytest.raises(G2IntegrityError, match="no longer found"):
            blocker(rt)
    else:
        assert blocker(rt) == (DRAW_BLOCKER if mode == "1" else BLOCKER)
    rt._past_finals = set()  # loading a HEAD again starts from nothing
    assert blocker(rt) == BLOCKER
    # A Replay never uses the memo.
    rt._past_finals, rt._replay = {first.edition_id}, True
    assert blocker(rt) == BLOCKER
