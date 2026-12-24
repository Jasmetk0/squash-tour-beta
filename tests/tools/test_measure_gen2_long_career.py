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

    def play(action):
        def benchmark(**_kwargs):
            store = L5Store(career.database, run_id=career.run)
            rt = L5Runtime.open(store, career.run, career.source)
            try:
                bench._exec_and_save(rt, action, f"play-on-{action}", save_id="rev-play-on", timers={})
            finally:
                rt.close()
                store.close()

        with monkeypatch.context() as patch:
            patch.setattr(runtime_l2, "INCR", True)
            patch.setattr(runtime_l2, "SHARE", True)
            patch.setattr(tool, "save_draft", lambda db: None)
            patch.setattr(bench, "run_benchmark", benchmark)
            patch.setattr(bench, "_exec_and_save", bench._exec_and_save)
            tool.play_child(career.database, output, 122, 2, OPTIONS)

    # The same career, refused for another reason: that is a failure, not a wait for the Admin.
    with pytest.raises(Exception, match="edition_not_terminal") as refused:
        play("transition")
    assert not isinstance(refused.value, tool.Stopped) and not (output / "stopped.json").exists()

    with pytest.raises(SystemExit) as ended:
        play("next-slot")
    assert ended.value.code == tool.INCOMPLETE
    stopped = json.loads((output / "stopped.json").read_text())
    assert stopped["reason"] == "admin_decision_required"
    assert stopped["head"][0] == tied["saved_head_revision_id"]
    assert stopped["group_ties"] == [{"edition_id": FINALS, "group": 1, "tied_players": 3,
                                      "reason": "automatic_tie_breaks_exhausted"}]
    with career.serve() as tour:  # nothing was decided and nothing was played
        assert tour.view()["saved_head_revision_id"] == tied["saved_head_revision_id"]


def season(index, head="a", ranking="r"):
    return {"season": index, "wall_s": 1, "cpu_s": 1, "helpers_cpu_s": 0, "main_rss_mib": 1, "tree_peak_mib": 1,
            "wal_peak_bytes": 0, "db_bytes": 0, "commands": 2, "head": ["rev-1", head * 64], "rankings": {"1": ranking},
            "population": {"active": 1, "professionals": 1, "mean_age": 20, "mean_age_top_100": 25},
            "activity": {**tool.new_activity(), "matches": 3 * index, "players": 5}}


def checked(**changes):
    steps = {step: {"wall_s": 1} for step in tool.CHECK_STEPS}
    return {"recover": {**steps, "restored": {}},
            "continue": {"rankings": 1, "rankings_differing_from_original": [], "population_equal": True, **changes}}


def upload(root, name, seasons, **files):
    folder = root / "results" / f"gen2-long-{name}"
    folder.mkdir(parents=True)
    for row in seasons:
        (folder / f"season-{row['season']:02d}.json").write_text(json.dumps(row))
    for key, value in files.items():
        (folder / f"{key.replace('_', '-')}.json").write_text(json.dumps(value))


A = [season(0), season(1), season(2), season(3)]
B = A[:3]


@pytest.mark.parametrize(("a", "b", "b_files", "baseline", "result", "text"), [
    (A, B, {"check_season_02": checked()}, "a", "COMPLETE", "seasons 1 to 2 of 2"),
    (A, B, {}, "a", "INCOMPLETE", "no check after season 2"),
    (A, B, {"check_season_02": {"recover": checked()["recover"]}}, "a", "INCOMPLETE", "unfinished check"),
    (A, B, {"check_season_02": checked(rankings_differing_from_original=["9"])}, "a", "DIFFERENT", "restored career"),
    (A, B, {"check_season_02": checked(population_equal=False)}, "a", "DIFFERENT", "restored career"),
    # Only the opening season is there: equal, but no proof of the planned length.
    (A[:1], B[:1], {"check_season_02": checked()}, "a", "INCOMPLETE", "seasons 1 to 0 of 2"),
    (A[:3], B, {"check_season_02": checked()}, "a", "INCOMPLETE", "A: 3 seasons planned, not recorded: [3]"),
    (A, B[:2], {"check_season_01": checked(), "stopped": {"reason": "time_budget_reached"}}, "a", "INCOMPLETE",
     "B stopped before its end: time_budget_reached"),
    (A, [*B[:2], season(2, head="b")], {"check_season_02": checked()}, "a", "DIFFERENT", "season 2: B differs from A"),
    (A, [*B[:2], season(2, ranking="x")], {"check_season_02": checked()}, "a", "DIFFERENT", "season 2: B differs from A"),
    (A, B, {"check_season_02": checked()}, "b", "DIFFERENT", "season 1: A differs from the earlier measurement"),
])
def test_only_the_planned_length_is_complete(tmp_path, monkeypatch, capsys, a, b, b_files, baseline, result, text):
    upload(tmp_path, "A-final", a)
    upload(tmp_path, "B-final", b, **b_files)
    assert compared(tmp_path, monkeypatch, baseline) == {"COMPLETE": 0, "DIFFERENT": 1, "INCOMPLETE": 3}[result]
    output = capsys.readouterr().out
    assert f"## Result: {result}" in output and text in output


def test_uploads_during_a_career_replace_a_missing_last_one(tmp_path, monkeypatch, capsys):
    upload(tmp_path, "A-until-01", A[:2])
    upload(tmp_path, "A-until-05", A)
    upload(tmp_path, "B-final", B, check_season_02=checked())
    assert compared(tmp_path, monkeypatch, "a") == tool.INCOMPLETE
    output = capsys.readouterr().out
    assert "seasons 1 to 2 of 2" in output and "A: the last upload is missing" in output


def compared(root, monkeypatch, baseline):
    (root / "plan.json").write_text(json.dumps({"sha": "0" * 40, "A": {"seasons": 3}, "B": {"seasons": 2, "check": True}}))
    (root / "heads.json").write_text(json.dumps({"heads": {"1": baseline * 64}}))
    monkeypatch.setattr("sys.argv", ["tool", "compare", str(root / "results"), "--plan", str(root / "plan.json"),
                                     "--baseline", str(root / "heads.json")])
    with pytest.raises(SystemExit) as done:
        tool.main()
    return done.value.code
