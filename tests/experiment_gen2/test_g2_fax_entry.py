"""EXPERIMENT — DO NOT MERGE. New isolated stores, no prebuilt FAX archive."""

from collections import Counter
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]


def run(program, *args, workers=False):
    env = {k: v for k, v in os.environ.items() if not k.startswith("G2_")}
    env.update(PYTHONPATH=os.pathsep.join(map(str, (ROOT / "src", ROOT / "scripts", ROOT))),
               PYTHONHASHSEED="0", G2_L5="1", G2_SHARE="1", G2_INCR="1", G2_K27="1")
    env.update(BETA_ENGINE_NEW_RUN_SAVED_STORAGE="saved_v2", BETA_ENGINE_MATCH_WORKERS="0")
    if workers:
        env.update(G2_PARALLEL="4", G2_PARALLEL_TRANSFER="json", G2_PARALLEL_INPUT="compact",
                   G2_SLOT_RANKING="1", G2_PARALLEL_CHECK="1")
    return subprocess.run([sys.executable, ROOT / "scripts" / f"experiment_gen2_{program}.py", *args],
                          cwd=ROOT, env=env, text=True, stdout=subprocess.PIPE, check=True).stdout


@pytest.mark.pr_critical
def test_original_80_event_geometry_and_copy_only_q_points():
    from beta_engine.domain.tournaments.native_canonical_knockout import saved_ranked_point_table
    from scripts.experiment_gen2_fax_draw import calendar_copy, events

    copy = calendar_copy()
    calendar = copy.calendar
    assert Counter(e.category for e in calendar.events) == {"GOLD": 40, "PLATINUM": 40}
    assert [e.category for e in events(copy)] == ["GOLD", "PLATINUM"]
    assert sum(e.qualification_draw_size - e.qualifier_spots for e in calendar.events) == 1280
    assert sum(e.main_draw_size - 1 for e in calendar.events) == 2160
    assert calendar.events[-1].event_id == "FAX-ACCEPT-WT-080"
    assert calendar.events[-1].category == "PLATINUM"
    assert all("native_announcement_week" not in e.event_level_overrides for e in calendar.events)
    assert sum(e.qualification_draw_size - e.qualifier_spots + e.main_draw_size for e in calendar.events) == 3520
    for event in calendar.events:
        table = saved_ranked_point_table(event)
        assert table["qualification_winner"] == (40 if event.category == "GOLD" else 70)
        assert ("qualification_round" in table) == (event.category == "PLATINUM")


@pytest.mark.smoke
@pytest.mark.skipif(sys.platform != "linux", reason="Gen II driver reads /proc/self/status")
def test_w61_results_change_later_entry_and_preserve_the_old_field(tmp_path):
    ref, l2, db = (tmp_path / f"{label}.sqlite" for label in ("seed", "l2", "l5"))
    population = os.getenv("FAX_ENTRY_POPULATION", "144")
    run("fax_entry", "bootstrap", ref, "--population", population)
    run("season", "l2-replay", ref, l2, "--start-seq", "1000", "--compress", "--log", tmp_path / "l2.jsonl")
    run("season", "l5-migrate", l2, db)
    rows = []
    for phase in ("prepare", "play", "audit", "reverse"):
        line = run("fax_entry", phase, db, workers=phase in ("prepare", "play")).strip().splitlines()[-1]
        print(line, flush=True)
        rows.append(json.loads(line))
    seed, play, audit, reverse = rows
    assert seed["population"] == int(population)
    assert seed["end"] == play["start"]
    assert play["end"] == audit["start"] == audit["end"] == reverse["start"] == reverse["end"]
    assert seed["w7"] == play["w7"] != play["w8"]
    assert seed["main"] == play["main"] == audit["main"]
    assert seed["parallel_checked"] == 118  # two W4 draws of four, sixteen W6 draws of eight
    assert play["parallel_checked"] == 20  # two W7 draws of four, two W8 draws of eight
    assert len(play["promoted"]) == 2 and all(play["promoted"])
    for key in ("w7", "w8", "small", "later"):
        assert play[key] == audit[key]
    # Re-validate the four actual v2 fields against the cold Saved revision.
    assert audit["saved_fields"] == {f"s0w{week}-{i}": play[f"w{week}"] for week in (7, 8) for i in range(2)}
    assert audit["projected"] == reverse["projected"]
    assert audit["w14"] == reverse["w14"]
    assert audit["replay"]["steps"] == 129 and audit["replay"]["revisions"] == 85
    assert audit["w14"]["points_added"] == sum(r["points"] for r in audit["projected"])
    for frozen, actual in zip(play["draws"], audit["projected"], strict=True):
        assert actual["by_physical_round"] == {"GOLD": 6760, "PLATINUM": 13266}[actual["category"]]
        assert frozen.items() <= actual.items()
        assert actual["changed_if_reranked"] > 0 and actual["wc"] == 2
        expected = (18, 16, 8, 0, 12, 35, 36) if actual["category"] == "GOLD" else (26, 24, 0, 8, 20, 51, 52)
        assert tuple(actual[k] for k in ("direct", "q", "main_byes", "q_byes",
                                         "q_matches", "matches", "award_rows")) == expected
