"""Inventory comparison is descriptive; unavailable evidence is never equality."""

import pytest

from tests.support.run_archive_native_coverage import compare_evidence

pytestmark = pytest.mark.pr_critical


def _evidence(table="rows", ownership="run_id", columns=("run_id", "row_id"), count=1, digest="a"):
    return {
        "table": table, "ownership": ownership, "columns": list(columns),
        "row_count": count, "rows_fingerprint": digest,
    }


def test_nonempty_equal_and_changed_physical_evidence():
    left = _evidence()
    assert compare_evidence([left], [left])[0]["status"] == "identical_physical_evidence"
    for right in (
        _evidence(digest="b"), _evidence(count=2), _evidence(columns=("run_id",)),
    ):
        result = compare_evidence([left], [right])[0]
        assert result["status"] == "different"
        assert result["backup"] == left and result["archive_install"] == right


def test_missing_scope_is_not_empty_and_known_empty_tables_are_omitted():
    empty = _evidence(count=0)
    assert compare_evidence([empty], [empty]) == []
    result = compare_evidence([empty], [])[0]
    assert result["status"] == "scope_unavailable"
    assert result["backup"] == empty and result["archive_install"] is None
    assert compare_evidence([], [empty])[0]["status"] == "scope_unavailable"


def test_distinct_reference_projections_in_same_table_are_preserved():
    a = _evidence(ownership="unresolved_reference", columns=("run_id", "branch_id"))
    b = _evidence(ownership="unresolved_reference", columns=("run_id", "saved_revision_id"))
    result = compare_evidence([a, b], [a], separate_projections=True)
    by_columns = {tuple(row["projection_columns"]): row for row in result}
    assert by_columns[("run_id", "branch_id")]["status"] == "identical_physical_evidence"
    assert by_columns[("run_id", "saved_revision_id")]["status"] == "scope_unavailable"


def test_ambiguous_duplicate_evidence_is_not_silently_overwritten():
    row = _evidence()
    with pytest.raises(AssertionError, match="Duplicate inventory evidence"):
        compare_evidence([row, row], [row])
