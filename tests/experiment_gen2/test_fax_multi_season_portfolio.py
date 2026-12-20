"""The reviewed W61 template can be repeated without reusing sporting identities."""
from copy import deepcopy
from collections import Counter

import pytest

from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.experiment_gen2 import native_creation, native_entry_portfolio
from beta_engine.experiment_gen2.native_fax_v03_season import (
    SEASON_EDITION_IDENTITY_POLICY,
    build_fax_v03_multi_season_portfolio_document,
    build_fax_v03_portfolio_document,
    load_fax_v03_design,
)
from beta_engine.experiment_gen2.native_finals_admission import eligible_sources
from beta_engine.experiment_gen2.native_finals_reservation import CHRONOLOGICAL_ORDER, KIND


def read(document, clock):
    return native_creation._read_edition_document(document.entities, clock, document.explicit_scope)


@pytest.mark.pr_critical
def test_two_fax_seasons_preserve_every_reviewed_rule_date_and_field():
    design = load_fax_v03_design()
    clock = RunCalendar.fax_default(start_year=2030, season_count=3)
    document = build_fax_v03_multi_season_portfolio_document(design, clock)
    pilot = read(document, clock)
    assert len(document.entities) == 152
    assert len({entity.source_entity_id for entity in document.entities}) == 152
    assert len(pilot.editions) == 150 and len(pilot.all_finals) == 2
    assert pilot.chronological_closure and pilot.schedule_week == clock.ordinal(0, 55)
    assert document.provenance["edition_identity_policy"] == SEASON_EDITION_IDENTITY_POLICY
    assert document.provenance["target_season_indices"] == [1, 2]

    by_id = {entity.source_entity_id: entity for entity in document.entities}
    for index in (1, 2):
        legacy = build_fax_v03_portfolio_document(design, clock, target_season_index=index,
                                                  chronological_closure=True)
        qualified = build_fax_v03_portfolio_document(design, clock, target_season_index=index,
                                                     chronological_closure=True, season_qualified_ids=True)
        assert document.provenance["season_source_fingerprints"][index - 1] == {
            "season_index": index, "source_fingerprint": qualified.source_fingerprint}
        prefix = f"FAX-V03-S{index:02d}X"
        for original in legacy.entities:
            eid = prefix + original.source_entity_id.removeprefix("FAX-V03-")
            expected = deepcopy(original.payload)
            expected["edition_id"] = eid
            if original.entity_kind == KIND:
                expected["direct_entry_event_ids"] = sorted(
                    prefix + old.removeprefix("FAX-V03-") for old in expected["direct_entry_event_ids"])
            else:
                for key in ("reviewed_initial_main_wild_cards", "reviewed_initial_qualification_wild_cards"):
                    expected[key]["audit_reason"] = expected[key]["audit_reason"].replace(original.source_entity_id, eid)
            assert by_id[eid].payload == expected
            assert by_id[eid].entity_schema_version == original.entity_schema_version
            assert by_id[eid].scope == original.scope
            assert by_id[eid].references == original.references == ()
        assert len([entity for entity in document.entities if entity.source_entity_id.startswith(prefix)]) == 76

        finals = pilot.all_finals[index - 1]
        assert finals.edition_id == prefix + "WTF"
        assert finals.announcement_week.ordinal == clock.ordinal(index - 1, 56)
        assert finals.cutoff_week.ordinal == clock.ordinal(index, 55)
        assert finals.week == finals.cutoff_week
        assert finals.portfolio_order_policy == CHRONOLOGICAL_ORDER
        assert set(finals.direct_entry_event_ids) == {prefix + code for code in ("WC", "D01", "D02", "D03")}
        eligible = eligible_sources(pilot, spec=finals)
        assert len(eligible) == 75
        assert all(source.week.season_index == index and source.edition_id.startswith(prefix) for source in eligible)
        assert Counter(s.source_event().category for s in eligible) == {
            "BRONZE": 31, "SILVER": 17, "GOLD": 11, "PLATINUM": 7,
            "EMERALD": 5, "DIAMOND": 3, "WORLD_CHAMPIONSHIP": 1,
        }
    order = pilot.schedule_sources()
    assert [s.week.season_index for s in order] == [1] * 76 + [2] * 76
    assert order[75].edition_id == "FAX-V03-S01XWTF"
    assert order[-1].edition_id == "FAX-V03-S02XWTF"


@pytest.mark.pr_critical
def test_qualified_ids_independent_of_requested_range_and_legacy_default():
    design = load_fax_v03_design()
    clock = RunCalendar.fax_default(start_year=2030, season_count=4)
    first = build_fax_v03_multi_season_portfolio_document(design, clock)
    later = build_fax_v03_multi_season_portfolio_document(design, clock, first_season_index=2)
    again = build_fax_v03_multi_season_portfolio_document(design, clock)
    assert first.source_fingerprint == again.source_fingerprint
    overlaps = lambda doc: tuple(e for e in doc.entities if e.source_entity_id.startswith("FAX-V03-S02X"))
    assert len(overlaps(first)) == 76 and overlaps(first) == overlaps(later)
    assert first.provenance["season_source_fingerprints"][1] == later.provenance["season_source_fingerprints"][0]

    legacy = build_fax_v03_portfolio_document(design, clock, target_season_index=2)
    explicit = build_fax_v03_portfolio_document(design, clock, target_season_index=2, season_qualified_ids=False)
    assert legacy == explicit and legacy.source_fingerprint == explicit.source_fingerprint
    assert "edition_identity_policy" not in legacy.provenance
    assert read(legacy, clock).finals.edition_id == "FAX-V03-WTF"
    assert {e.source_entity_id for e in legacy.entities} == {
        "FAX-V03-" + row["id"] for row in (*design["editions"], design["finals"])}


@pytest.mark.pr_critical
@pytest.mark.parametrize("first,count,horizon", [(0, 2, 3), (1, 1, 3), (2, 2, 3), (48, 3, 60), (True, 2, 3)])
def test_multi_fax_rejects_missing_preseason_or_unsupported_horizon(first, count, horizon):
    design = load_fax_v03_design()
    clock = RunCalendar.fax_default(start_year=2030, season_count=horizon)
    with pytest.raises(ValueError, match="at least two consecutive in-horizon"):
        build_fax_v03_multi_season_portfolio_document(
            design, clock, first_season_index=first, season_count=count)


@pytest.mark.smoke
def test_real_qualified_fax_saved_schedule_first_publication_and_entry(tmp_path, monkeypatch):
    """Actual 152-Edition L5 source, generated players, signed commands and reopen."""
    from contextlib import closing
    import os
    from beta_engine.experiment_gen2.internal import configure_internal_runtime
    from beta_engine.application.run_calendar_initial_pool_preview_service import RunCalendarInitialPoolPreviewRequest
    from beta_engine.experiment_gen2.l5store import L5Store
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime
    from tools.bench_fax_v03_full_season import _exec_and_save

    # Collection may have imported the driver before pytest reset the G2
    # environment. Select the same supported profile as run_benchmark,
    # and restore test environment flags when this test ends.
    for name in tuple(os.environ):
        if name.startswith("G2_"):
            monkeypatch.delenv(name)
    for name in ("G2_L5", "G2_INCR", "G2_SHARE", "G2_K27",
                 "G2_SERIAL_RESULT_BYTES", "G2_CPP_CANONICAL"):
        monkeypatch.setenv(name, "")
    configure_internal_runtime()

    clock = RunCalendar.fax_default(start_year=2030, season_count=3)
    document = build_fax_v03_multi_season_portfolio_document(load_fax_v03_design(), clock)
    pilot = read(document, clock)
    population = 320
    assert pilot.population <= population
    generation = RunCalendarInitialPoolPreviewRequest(
        world_package_id="official_fax_world", target_pool_size=population, seed=2030001)
    db = tmp_path / "generated-fax.sqlite"
    args = dict(name="Generated FAX multi-season source", clock=clock, generation=generation, edition_package=document)
    review = native_creation.create(db, **args)
    assert review["preview_only"] and not db.exists()
    assert review["edition_package"]["schema_version"] == "native_entry_portfolio_source.v3"
    assert len(review["edition_package"]["editions"]) == 150
    assert len(review["edition_package"]["finals_reservations"]) == 2
    opening = native_creation.create(db, **args, confirmation=review["preview_fingerprint"])
    run, branch = opening["run_id"], opening["branch_id"]
    timers = {}
    first_ids = {e.edition_id for e in pilot.editions if e.week.season_index == 1}
    with (closing(L5Store(db, run_id=run)) as store, closing(L5Runtime.open(store, run, branch)) as rt):
        assert rt.native_qmain.fingerprint == pilot.fingerprint
        while rt.signed.week.ordinal < pilot.schedule_week:
            ordinal = rt.signed.week.ordinal
            assert not native_entry_portfolio.pending(rt)
            _exec_and_save(rt, "transition", f"preseason-{ordinal}", save_id=f"save-{ordinal}", timers=timers)
        assert rt.signed.week.week == 55 and not rt.signed.editions
        due = native_entry_portfolio.pending(rt)
        assert due["stage"] == "schedule"
        row = _exec_and_save(rt, "resolve-live-entry", due["command_id"], data=due["data"],
                             save_id="save-schedule", timers=timers)
        assert row["entry"]["scheduled_edition_ids"] == [e.edition_id for e in pilot.schedule_sources()]
        assert len(rt.signed.editions) == 152
        assert not native_entry_portfolio.public_inspection(rt)["edition_lists"]
        _exec_and_save(rt, "transition", "announce-season-1", save_id="save-announcement", timers=timers)
        assert rt.signed.week.week == 56
        assert set(rt.signed.transitions[-1].public_event["announced_edition_ids"]) == first_ids | {"FAX-V03-S01XWTF"}
        assert {e["edition_id"] for e in native_entry_portfolio.public_inspection(rt)["edition_lists"]} == first_ids
        _exec_and_save(rt, "transition", "first-entry-week", save_id="save-first-entry-week", timers=timers)
        assert rt.signed.week.week == 57
        due = native_entry_portfolio.pending(rt)
        assert due["stage"] == "decide"
        row = _exec_and_save(rt, "resolve-live-entry", due["command_id"], data=due["data"],
                             save_id="save-first-entry", timers=timers)
        applications = row["entry"]["portfolio_result"]["applications"]
        assert applications and {a["edition_id"] for a in applications} <= first_ids
        assert not native_entry_portfolio.pending(rt)
        head, root = rt.head_id, rt.head_root
    with (closing(L5Store(db, run_id=run)) as store, closing(L5Runtime.open(store, run, branch)) as rt):
        assert (rt.head_id, rt.head_root) == (head, root)
        assert rt.native_qmain.fingerprint == pilot.fingerprint
        view = native_entry_portfolio.public_inspection(rt)
        assert {e["edition_id"] for e in view["edition_lists"]} == first_ids
        assert not view["finals_reservations"]
        assert any(e["applications"] for e in view["edition_lists"])
