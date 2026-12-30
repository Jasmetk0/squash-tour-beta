"""Small domain fixtures with actual SQLite reopening, independent of full careers."""

import pytest

from experiments.phase2_x_storage.abnormal import run


def test_standalone_match_results_walkover_and_ranking_survive_regeneration(tmp_path):
    report = run(tmp_path / "first")
    assert report == run(tmp_path / "second")
    assert report["rejected_match_labels"] == ["DQ", "ABN"]
    assert report["widths"] == [0, 1]
    assert set(report["sha256"]) == {"regular", "RET", "withdrawal", "W/O", "abandoned_edition_ranking"}
    assert report["sha256"]["regular"] != report["sha256"]["RET"]
    assert all(min(report["logs"][name]) > 0 for name in ("regular", "RET"))
    assert report["inherited"] == "not supplied"
    with pytest.raises(FileExistsError):
        run(tmp_path / "first")
