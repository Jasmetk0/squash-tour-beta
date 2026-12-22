"""Full-season attribution must use exact identities and direct deltas."""
from copy import deepcopy
import pytest
from tools.measure_gen2_full_composed import (
    BASE_SHA, COMPOSED_SHA, EXPECTED_COMMANDS, EXPECTED_MATCHES,
    MAX_RSS_MB, metric_delta, verify_and_compare,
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
