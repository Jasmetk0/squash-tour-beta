"""Full-season attribution must use exact identities and direct deltas."""
from copy import deepcopy
import pytest
from tools.measure_gen2_full_composed import (
    BASE_SHA, COMPOSED_SHA, EXPECTED_COMMANDS, EXPECTED_MATCHES,
    MAX_RSS_MB, WEEK_COUNT_FIELDS, WEEK_TIME_FIELDS, metric_delta, verify_and_compare, compare_weeks,
)


def records():
    rows = []
    for label, sha, enabled, value in (("A", BASE_SHA, False, 100.0),
                                       ("B", COMPOSED_SHA, False, 80.0),
                                       ("C", COMPOSED_SHA, True, 60.0)):
        metrics = {k:value for k in ("season0_preseason_wall_s", "season1_wall_s", "total_wall_s",
                   "total_cpu_s", "s0_transition_s", "s1_entry_s", "s1_draw_s",
                   "s1_slot_s", "s1_confirm_s", "s1_transition_s", "cold_reopen_s",
                   "audit_checkpoint_s", "restore_s", "peak_rss_mb", "process_peak_rss_mb")}
        metrics.update(label=label, tested_sha=sha, candidate_enabled=enabled,
                       all_saved_commands=EXPECTED_COMMANDS, sporting_counts={"total_matches_played":EXPECTED_MATCHES},
                       peak_retained=6 if enabled else 0, sqlite={"db_bytes_after_checkpoint":100})
        metrics["transition_diagnostics"] = {season:{k:value for k in ("canonical_builds", "publication_builds",
                    "week_encodes", "week_encode_cpu_s", "week_encode_wall_s", "canonical_s", "publication_s")}
                    for season in ("S0", "S1")}
        rows.append(dict(identity={"commands":["verified"], "restore":"verified"}, metrics=metrics))
    return rows


def test_direct_comparisons_not_additive():
    result = verify_and_compare(records())
    assert result["A_to_B_previous_code_changes"]["season1_wall_s"]["change_pct"] == pytest.approx(-20)
    assert result["B_to_C_new_flags_incremental"]["season1_wall_s"]["change_pct"] == pytest.approx(-25)
    assert result["A_to_C_cumulative_measured"]["season1_wall_s"]["change_pct"] == pytest.approx(-40)
    assert metric_delta(0, 0)["change_pct"] is None


@pytest.mark.parametrize("change", ["wrong_source", "wrong_flags", "wrong_order", "wrong_identity",
                                   "wrong_matches", "wrong_commands", "missing_cache", "too_many_cache", "memory"])
def test_comparison_rejects_unproven_evidence(change):
    rows = deepcopy(records())
    if change == "wrong_source":
        rows[2]["metrics"]["tested_sha"] = BASE_SHA
    elif change == "wrong_flags":
        rows[2]["metrics"]["candidate_enabled"] = False
    elif change == "wrong_order":
        rows[0], rows[1] = rows[1], rows[0]
    elif change == "wrong_identity":
        rows[2]["identity"]["restore"] = "different"
    elif change == "wrong_matches":
        rows[2]["metrics"]["sporting_counts"]["total_matches_played"] -= 1
    elif change == "wrong_commands":
        rows[2]["metrics"]["all_saved_commands"] -= 1
    elif change == "missing_cache":
        rows[2]["metrics"]["peak_retained"] = 0
    elif change == "too_many_cache":
        rows[2]["metrics"]["peak_retained"] = 65
    elif change == "memory":
        rows[2]["metrics"]["process_peak_rss_mb"] = MAX_RSS_MB + 1
    with pytest.raises(RuntimeError):
        verify_and_compare(rows)


def weekly_records():
    legs = records()
    for leg, value in zip(legs, (100.0, 80.0, 60.0)):
        weeks = []
        for ordinal in range(122):
            row = dict(ordinal=ordinal, season=ordinal // 61, week=ordinal % 61 + 1)
            row.update({k: 0 for k in WEEK_COUNT_FIELDS})
            row.update({k: value / 10 for k in WEEK_TIME_FIELDS})
            row["wall_s"] = value
            weeks.append(row)
        # Synthetic aggregate fixture, not a FAX execution.
        weeks[61].update(matches=EXPECTED_MATCHES - 15, confirmed=75)
        weeks[115].update(finals_matches=15, finals_confirmed=1)
        leg["weeks"] = weeks
        leg["metrics"].update(season0_preseason_wall_s=61 * value, season1_wall_s=61 * value,
                              s0_transition_s=61 * value / 10)
        leg["metrics"].update({"s1_" + k: 61 * value / 10 for k in WEEK_TIME_FIELDS[1:]})
    return legs


def test_weekly_windows_are_complete_direct_and_allowlisted():
    result = compare_weeks(weekly_records())
    assert len(result["weeks"]) == 122
    assert result["weeks"][61]["season"] == 1
    assert result["weeks"][61]["week"] == 1
    assert result["weeks"][74]["week"] == 14
    assert result["weeks"][75]["week"] == 15
    early = result["windows"]["S1_W01_W14"]["A_to_C"]["wall_s"]
    assert early == dict(baseline=1400.0, candidate=840.0, change_pct=pytest.approx(-40))
    assert result["windows"]["S1_W15_W39"]["A_to_B"]["wall_s"]["baseline"] == 2500
    assert result["windows"]["S1_W40_W61"]["B_to_C"]["wall_s"]["baseline"] == 1760
    assert result["windows"]["S0"]["A_to_C"]["wall_s"]["baseline"] == 6100
    assert set(result["weeks"][61]) == {"ordinal", "season", "week", "counts", "times"}


@pytest.mark.parametrize("change", ["missing_week", "reordered", "shifted_matches", "wrong_matches",
                                   "wrong_confirmations", "negative_duration", "nan_duration",
                                   "overlapping_phases", "aggregate_mismatch", "invalid_count"])
def test_weekly_attribution_rejects_bad_evidence(change):
    legs = weekly_records()
    rows = legs[2]["weeks"]
    if change == "missing_week":
        rows.pop()
    elif change == "reordered":
        rows[61], rows[62] = rows[62], rows[61]
    elif change == "shifted_matches":
        rows[61]["matches"] -= 1
        rows[62]["matches"] += 1
    elif change == "wrong_matches":
        rows[61]["matches"] -= 1
    elif change == "wrong_confirmations":
        rows[61]["confirmed"] -= 1
    elif change == "negative_duration":
        rows[61]["slot_s"] = -1
    elif change == "nan_duration":
        rows[61]["slot_s"] = float("nan")
    elif change == "overlapping_phases":
        rows[61]["slot_s"] = rows[61]["wall_s"]
    elif change == "aggregate_mismatch":
        legs[2]["metrics"]["s1_slot_s"] += 1
    elif change == "invalid_count":
        rows[61]["slots"] = True
    with pytest.raises(RuntimeError):
        compare_weeks(legs)
