"""The long career measurement stops for a decision of the Admin and notices different careers."""
import json

import pytest

from tests.api.test_gen2_finals_group_tie import FINALS, drawn_finals
from tests.support.gen2_group_tie import forced_group_tie
from tools import bench_fax_v03_full_season as bench
from tools import measure_gen2_long_career as tool

OPTIONS = {"snapshots": "", "play_minutes": 0, "copies": 0, "entry_format": ""}


def test_a_complete_finals_tie_stops_the_career_on_its_saved_head(tmp_path, monkeypatch):
    from beta_engine.experiment_gen2 import runtime_l2
    from beta_engine.experiment_gen2.l5store import L5Store
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime

    career = drawn_finals(tmp_path)
    with forced_group_tie(monkeypatch, tmp_path / "seeds"):
        with career.serve() as tour:
            for slot in (1, 3, 5):
                tour.step("next-slot", f"finals-slot-{slot}")
                tied = tour.save()
    output = tmp_path / "out"
    output.mkdir()

    def play_on(**_kwargs):
        store = L5Store(career.database, run_id=career.run)
        rt = L5Runtime.open(store, career.run, career.source)
        try:
            bench._exec_and_save(rt, "next-slot", "play-on", save_id="rev-play-on", timers={})
        finally:
            rt.close()
            store.close()

    monkeypatch.setattr(runtime_l2, "INCR", True)
    monkeypatch.setattr(runtime_l2, "SHARE", True)
    monkeypatch.setattr(tool, "save_draft", lambda db: None)
    monkeypatch.setattr(bench, "run_benchmark", play_on)
    monkeypatch.setattr(bench, "_exec_and_save", bench._exec_and_save)
    tool.play_child(career.database, output, 122, 2, OPTIONS)
    stopped = json.loads((output / "stopped.json").read_text())
    assert stopped["reason"] == "admin_decision_required"
    assert stopped["head"][0] == tied["saved_head_revision_id"]
    assert stopped["group_ties"] == [{"edition_id": FINALS, "group": 1, "tied_players": 3,
                                      "reason": "automatic_tie_breaks_exhausted"}]
    with career.serve() as tour:  # nothing was decided and nothing was played
        assert tour.view()["saved_head_revision_id"] == tied["saved_head_revision_id"]


def season(index, head="a", ranking="r"):
    return {"season": index, "wall_s": 1, "cpu_s": 1, "helpers_cpu_s": 0, "main_rss_mib": 1, "tree_peak_mib": 1,
            "wal_peak_bytes": 0, "db_bytes": 0, "saved_counts": {"matches": 1}, "not_drawn_for_few_entries": 0,
            "head": ["rev-1", head * 64], "rankings": {"1": ranking},
            "population": {"active": 1, "professionals": 1, "mean_age": 20, "mean_age_top_100": 25}}


@pytest.mark.parametrize(("other", "baseline", "equal"), [
    ([season(1), season(2)], "a", True),
    ([season(1)], "a", True),
    ([season(1, head="b")], "a", False),
    ([season(1, ranking="other")], "a", False),
    ([season(1)], "b", False),
    ([season(3)], "a", False),
    ([], "a", False),
])
def test_compare_reports_every_difference(tmp_path, monkeypatch, capsys, other, baseline, equal):
    for name, rows in (("A", [season(1), season(2)]), ("B", other)):
        (tmp_path / name).mkdir()
        for row in rows:
            (tmp_path / name / f"season-{row['season']:02d}.json").write_text(json.dumps(row))
    (tmp_path / "heads.json").write_text(json.dumps({"heads": {"1": baseline * 64}}))
    monkeypatch.setattr("sys.argv", ["tool", "compare", str(tmp_path / "A"), str(tmp_path / "B"),
                                     "--baseline", str(tmp_path / "heads.json")])
    with pytest.raises(SystemExit) as done:
        tool.main()
    assert (done.value.code == 0) == equal
    assert ("DIFFERENT" in capsys.readouterr().out) != equal
