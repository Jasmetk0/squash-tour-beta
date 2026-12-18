"""Actual copied-FAX 80-Edition operability gaps, without writing sport data.

This is deliberately an adapter gap audit, not proof of 80 completed Editions.
"""
import json
from collections import Counter
from pathlib import Path

import pytest

from beta_engine.application.pre_alpha_fax_acceptance_calendar_source import (
    PreAlphaFaxAcceptanceCalendarSource,
    fax_reference_point_blocker,
)
from beta_engine.application.season_calendar_service import SeasonCalendarService
from beta_engine.application.season_category_points_service import (
    SeasonCategoryPointsService,
)
from beta_engine.application.tournament_templates_service import (
    TournamentTemplatesConfigService,
)
from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.run_packages import canonical_hash
from tools.audit_fax_native_playability import (
    SCHEMA,
    _canonical_source_prerequisites,
    audit,
    build_current_source_report,
    canonical_source_summary,
    classify_event,
    main,
)

pytestmark = pytest.mark.smoke


def _source(*, registry: Path):
    templates = TournamentTemplatesConfigService(
        config_path=Path("config/tournament_templates/mvp_templates.json")
    )
    return PreAlphaFaxAcceptanceCalendarSource(
        template_service=templates,
        calendar_validation_service=SeasonCalendarService(
            template_service=templates,
            category_points_service=SeasonCategoryPointsService(
                templates, registry_path=registry
            ),
        ),
    )


def _supported_fixture(original):
    # A purposely synthetic comparison that preserves unique source identity
    # but changes field geometry in the test ONLY. Never export as a FAX fix.
    return original.model_copy(update={
        "main_draw_size": 4,
        "qualification_draw_size": 0,
        "qualifier_spots": 0,
        "wild_cards": 0,
        "byes": 0,
        "duration_in_season_weeks": 1,
        "season_week": 10,
        "start_season_week": 10,
        "end_season_week": 10,
        "ranking_points_table": {
            "champion": 100, "finalist": 60, "semifinal": 30,
        },
    })


@pytest.mark.pr_critical
def test_actual_80_fax_calendar_gap_classifies_every_original_edition_with_exact_source_hash(tmp_path):
    registry = tmp_path / "no-authorized-points-registry.json"
    report = build_current_source_report(category_registry_path=registry)
    repeat = build_current_source_report(category_registry_path=registry)
    assert report == repeat
    assert report["schema_version"] == SCHEMA
    assert report["source_edition_count"] == 80
    assert report["structurally_blocked_edition_count"] > 0
    assert report["actually_played_edition_count_proven"] == 0
    assert report["playability_certified"] is False
    assert len(report["source_calendar_fingerprint"]) == 64
    assert not registry.exists(), "The default scan must not create category-point authority"
    rows = report["editions"]
    assert len({item["event_id"] for item in rows}) == 80
    assert rows == sorted(rows, key=lambda item: (
        item["source_season_week"], item["event_id"]
    ))
    assert sorted(item["event_id"] for item in rows) == [
        f"FAX-ACCEPT-WT-{index:03d}" for index in range(1, 81)
    ]
    # Do not casually collapse Platinum-32/Gold-24 with Q into supported 4/8.
    assert any(item["source_main_draw_size"] > 8 for item in rows)
    assert any(item["source_qualification_draw_size"] > 0 for item in rows)
    assert report["blocker_counts"]["main_field_not_supported_by_native_v2_executor"] > 0
    assert report["blocker_counts"]["qualification_structure_not_modelled_by_native_v2"] > 0
    assert report["blocker_counts"]["required_category_point_awards_missing"] > 0
    assert report["blocker_counts"]["announcement_not_future_from_native_bootstrap"] > 0
    assert sum(report["category_counts"].values()) == 80
    assert Counter(code for row in rows for code in row["blocker_codes"]) == Counter(
        report["blocker_counts"]
    )


@pytest.mark.pr_critical
def test_original_canonical_readiness_uses_physical_main_and_each_qualification_section(tmp_path):
    report = build_current_source_report(category_registry_path=tmp_path / "missing.json")
    rows = report["editions"]
    main = ["champion", "finalist", "semifinal", "quarterfinal", "round_of_16", "round_of_32"]
    qualification = ["qualification_winner", "qualification_final", "qualification_semifinal"]
    counts = Counter()
    first_week_ids = []
    for row in rows:
        source = row["canonical_q_main_source_prerequisites"]
        gold = row["source_main_draw_size"] == 24
        q_stages = qualification if gold else [*qualification, "qualification_round"]
        assert source["required_ranked_point_stages"] == [*main, *q_stages]
        assert source["missing_ranked_point_stages"] == q_stages
        assert source["invalid_ranked_point_stages"] == []
        assert source["authored_ranked_point_values_complete"] is False
        counts[source["expected_real_match_count"]] += 1
        assert source["source_has_explicit_native_announcement"] is False
        limit = source["latest_in_run_announcement_week_from_play_only"]
        if limit is None:
            first_week_ids.append(row["event_id"])
        else:
            assert limit == row["source_season_week"] - 1
    assert counts == {35: 40, 51: 40}
    assert first_week_ids == ["FAX-ACCEPT-WT-001", "FAX-ACCEPT-WT-002"]


def test_gold_values_distinguish_explicit_zero_from_missing_r32_or_invalid_qualification(tmp_path):
    event = next(e for e in _source(registry=tmp_path / "missing.json").build_calendar().events
                 if e.main_draw_size == 24)
    # Fully explicit test table; these values are not a Category proposal.
    table = {stage: 0 for stage in event.required_ranking_point_stages}
    table["round_of_32"] = 0
    del table["qualification_round"]
    fixture = event.model_copy(update={"ranking_points_table": table})
    complete = _canonical_source_prerequisites(fixture)
    assert complete["authored_ranked_point_values_complete"] is True

    invalid = fixture.model_copy(update={"ranking_points_table": {
        k: False if k == "qualification_final" else v for k, v in table.items()
        if k != "round_of_32"
    }})
    failed = _canonical_source_prerequisites(invalid)
    assert failed["authored_ranked_point_values_complete"] is False
    assert failed["missing_ranked_point_stages"] == ["round_of_32"]
    assert failed["invalid_ranked_point_stages"] == ["qualification_final"]


@pytest.mark.pr_critical
def test_native_structural_probe_uses_real_domain_model_without_silent_qualification(tmp_path):
    original = _source(registry=tmp_path / "no-points.json").build_calendar().events[10]
    clock = RunCalendar(61, 37, 2000, 50)
    compatible = _supported_fixture(original)
    inspected = classify_event(compatible, initial_native_week=2, clock=clock)
    assert inspected["structurally_compatible_only"]
    assert inspected["blocker_codes"] == []
    assert inspected["native_v2_domain_error"] is None

    with_qualification = compatible.model_copy(update={
        "qualification_draw_size": 8, "qualifier_spots": 2,
    })
    q = classify_event(with_qualification, initial_native_week=2, clock=clock)
    assert not q["structurally_compatible_only"]
    assert "qualification_structure_not_modelled_by_native_v2" in q["blocker_codes"]
    assert q["source_qualification_draw_size"] == 8

    award_defect = compatible.model_copy(update={
        "ranking_points_table": {"champion": 100, "finalist": 60},
    })
    missing = classify_event(award_defect, initial_native_week=2, clock=clock)
    assert "required_category_point_awards_missing" in missing["blocker_codes"]
    assert missing["missing_required_category_stages"] == ["semifinal"]

    invalid_order = compatible.model_copy(update={
        "ranking_points_table": {"champion": 100, "finalist": 60, "semifinal": 95},
    })
    invalid = classify_event(invalid_order, initial_native_week=2, clock=clock)
    assert "native_v2_domain_rejected_event" in invalid["blocker_codes"]
    assert invalid["native_v2_domain_error"]


def test_source_first_weeks_cannot_be_retroactively_announced_or_rescheduled(tmp_path):
    event = _supported_fixture(
        _source(registry=tmp_path / "no-points.json").build_calendar().events[0]
    )
    clock = RunCalendar(61, 37, 2000, 50)
    for week in (1, 2, 3):
        early = event.model_copy(update={"season_week": week})
        result = classify_event(early, initial_native_week=2, clock=clock)
        assert "announcement_not_future_from_native_bootstrap" in result["blocker_codes"]
    possible = classify_event(event.model_copy(update={"season_week": 4}),
                              initial_native_week=2, clock=clock)
    assert "announcement_not_future_from_native_bootstrap" not in possible["blocker_codes"]
    # A different explicit bootstrap week changes only timing classification.
    w4 = classify_event(event.model_copy(update={"season_week": 4}),
                        initial_native_week=3, clock=clock)
    assert "announcement_not_future_from_native_bootstrap" in w4["blocker_codes"]
    with pytest.raises(ValueError, match="Initial native Tour week"):
        classify_event(event, initial_native_week=61, clock=clock)


def test_full_80_audit_rejects_tampered_duplicate_foreign_or_wrong_clock_sources(tmp_path):
    source = _source(registry=tmp_path / "no-points.json").build_calendar()
    fingerprint = source.metadata.build_fingerprint
    assert fingerprint is not None
    events = list(source.events)
    with pytest.raises(ValueError, match="80-Edition"):
        audit(events[:-1], source_fingerprint=fingerprint)
    with pytest.raises(ValueError, match="Duplicate"):
        audit([*events[:-1], events[0]], source_fingerprint=fingerprint)
    with pytest.raises(ValueError, match="World Tour"):
        audit([events[0].model_copy(update={"tour_level": "ELITE_TOUR"}), *events[1:]],
              source_fingerprint=fingerprint)
    with pytest.raises(ValueError, match="64-character"):
        audit(events, source_fingerprint="abcdef")
    with pytest.raises(ValueError, match="W61"):
        audit(events, source_fingerprint=fingerprint, calendar=RunCalendar(52, 37, 2000, 50))
    with pytest.raises(ValueError, match="original 2000/2001"):
        audit([events[0].model_copy(update={"season": "2001/2002"}), *events[1:]],
              source_fingerprint=fingerprint)


def test_actual_source_report_does_not_touch_authoritative_template_or_points_bytes(tmp_path):
    registry = tmp_path / "points.json"
    registry.write_text('{"seasons": {}}', encoding="utf-8")
    templates = Path("config/tournament_templates/mvp_templates.json")
    before_template = templates.read_bytes()
    before_registry = registry.read_bytes()
    report = build_current_source_report(category_registry_path=registry)
    assert report["source_edition_count"] == 80
    assert templates.read_bytes() == before_template
    assert registry.read_bytes() == before_registry
    assert list(tmp_path.iterdir()) == [registry]


def test_json_cli_returns_nonzero_for_incomplete_release_readiness_without_modifying_inputs(tmp_path):
    registry = tmp_path / "missing.json"
    output = tmp_path / "fax-audit.json"
    assert main(["--category-points", str(registry), "--output", str(output)]) == 2
    report = json.loads(output.read_text(encoding="utf-8"))
    assert report == build_current_source_report(category_registry_path=registry)
    assert report["source_edition_count"] == 80
    assert not report["playability_certified"]
    assert list(tmp_path.iterdir()) == [output]
    assert main(["--category-points", str(registry), "--output", str(output)]) == 2
    assert json.loads(output.read_text(encoding="utf-8")) == report


@pytest.mark.pr_critical
def test_canonical_source_summary_separates_legacy_geometry_physical_points_and_shared_entry(tmp_path):
    registry = tmp_path / "missing.json"
    before = build_current_source_report(category_registry_path=registry)
    summary = canonical_source_summary(before)
    assert summary["schema_version"] == "fax_canonical_source_readiness_summary.v1"
    assert summary["source_calendar_fingerprint"] == before["source_calendar_fingerprint"]
    assert summary["source_edition_count"] == 80
    assert summary["legacy_v2_probe"]["structurally_blocked_edition_count"] == 80
    source = summary["canonical_q_main_source"]
    assert source["match_count_distribution"] == {"35": 40, "51": 40}
    assert source["expected_real_matches_if_fully_played"] == 3440
    assert source["incomplete_physical_point_edition_count"] == 80
    assert source["missing_physical_point_stage_counts"] == {
        "qualification_winner": 80, "qualification_final": 80,
        "qualification_semifinal": 80, "qualification_round": 40,
    }
    assert source["invalid_physical_point_stage_counts"] == {}
    assert source["additional_calendar_gap_edition_count"] == 40
    assert source["additional_calendar_gap_stage_counts"] == {"qualification_round": 40}
    assert source["explicit_announcement_field_edition_count"] == 0
    assert source["without_preceding_in_run_week_edition_ids"] == [
        "FAX-ACCEPT-WT-001", "FAX-ACCEPT-WT-002",
    ]
    assert source["by_source_template"]["wt_gold_24"] == {
        "editions": 40, "expected_real_matches_if_fully_played": 1400,
        "incomplete_physical_point_editions": 40, "additional_calendar_gap_editions": 40,
    }
    assert source["by_source_template"]["wt_platinum_32"] == {
        "editions": 40, "expected_real_matches_if_fully_played": 2040,
        "incomplete_physical_point_editions": 40, "additional_calendar_gap_editions": 0,
    }
    assert summary["actually_played_edition_count_proven"] == 0
    assert not summary["playability_certified"]
    assert before == build_current_source_report(category_registry_path=registry)
    assert not registry.exists()


def test_canonical_summary_cli_preserves_original_report_and_gate_exit(tmp_path):
    registry = tmp_path / "missing.json"
    full, summary = tmp_path / "full.json", tmp_path / "summary.json"
    base = ["--category-points", str(registry)]
    assert main([*base, "--output", str(full)]) == 2
    original = full.read_bytes()
    assert main([*base, "--canonical-summary", "--output", str(summary)]) == 2
    assert json.loads(summary.read_text()) == canonical_source_summary(json.loads(original))
    assert full.read_bytes() == original
    assert not registry.exists()


def test_canonical_summary_never_treats_complete_physical_values_as_entry_or_play(tmp_path):
    original = _source(registry=tmp_path / "missing.json").build_calendar()
    events = list(original.events)
    index = next(i for i, event in enumerate(events)
                 if event.main_draw_size == 24 and event.season_week > 1)
    event = events[index]
    # Explicit synthetic values only for reachable physical outcomes. The
    # shared Calendar requirement remains, even if it is not a real Q stage.
    stages = _canonical_source_prerequisites(event)["required_ranked_point_stages"]
    events[index] = event.model_copy(update={
        "ranking_points_table": {stage: 0 for stage in stages},
        "event_level_overrides": {
            **event.event_level_overrides,
            "native_announcement_week": event.season_week - 1,
        },
    })
    synthetic_fingerprint = canonical_hash([event.model_dump(mode="json") for event in events])
    report = audit(events, source_fingerprint=synthetic_fingerprint)
    summary = canonical_source_summary(report)
    canonical = summary["canonical_q_main_source"]
    assert canonical["incomplete_physical_point_edition_count"] == 79
    assert canonical["additional_calendar_gap_edition_count"] == 40
    assert canonical["explicit_announcement_field_edition_count"] == 1
    assert summary["legacy_v2_probe"]["structurally_blocked_edition_count"] == 80
    assert summary["actually_played_edition_count_proven"] == 0
    assert not summary["playability_certified"]


@pytest.mark.pr_critical
def test_provisional_reference_profile_clears_only_point_prerequisites_without_default_or_geometry_changes(tmp_path):
    profile = Path("config/points/fax_reference_2000_2001_v1.json")
    before = profile.read_bytes()
    empty_registry = tmp_path / "missing.json"
    baseline_source = _source(registry=empty_registry).build_calendar()
    configured_source = _source(registry=profile).build_calendar()
    baseline_by_id = {e.event_id: e for e in baseline_source.events}
    assert len(configured_source.events) == len(baseline_by_id) == 80
    expected_q = {
        "GOLD": {"qualification_winner": 40, "qualification_final": 20,
                 "qualification_semifinal": 10, "qualification_round": 5},
        "PLATINUM": {"qualification_winner": 70, "qualification_final": 35,
                     "qualification_semifinal": 18, "qualification_round": 9},
    }
    for event in configured_source.events:
        old = baseline_by_id[event.event_id]
        assert (event.template_id, event.season_week, event.main_draw_size,
                event.qualification_draw_size, event.qualifier_spots, event.byes,
                event.wild_cards, event.event_level_overrides) == (
                    old.template_id, old.season_week, old.main_draw_size,
                    old.qualification_draw_size, old.qualifier_spots, old.byes,
                    old.wild_cards, old.event_level_overrides)
        assert not old.ranking_points_table.keys() & expected_q[event.category].keys()
        assert event.ranking_points_table == {
            **old.ranking_points_table, **expected_q[event.category],
        }
        assert fax_reference_point_blocker(event) is None
        assert fax_reference_point_blocker(old) is not None
        physical = _canonical_source_prerequisites(event)
        assert physical["authored_ranked_point_values_complete"] is True
        assert ("qualification_round" in physical["required_ranked_point_stages"]) == (
            event.category == "PLATINUM"
        )

    report = build_current_source_report(category_registry_path=profile)
    old_report = build_current_source_report(category_registry_path=empty_registry)
    assert report["source_calendar_fingerprint"] != old_report["source_calendar_fingerprint"]
    summary = canonical_source_summary(report)
    canonical = summary["canonical_q_main_source"]
    assert canonical["incomplete_physical_point_edition_count"] == 0
    assert canonical["additional_calendar_gap_edition_count"] == 0
    assert canonical["explicit_announcement_field_edition_count"] == 0
    assert canonical["expected_real_matches_if_fully_played"] == 3440
    assert summary["legacy_v2_probe"]["structurally_blocked_edition_count"] == 80
    assert summary["actually_played_edition_count_proven"] == 0
    assert not summary["playability_certified"]
    assert profile.read_bytes() == before and not empty_registry.exists()
