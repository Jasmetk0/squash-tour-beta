"""EXPERIMENT — DO NOT MERGE. New isolated stores, no prebuilt FAX archive."""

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
    if workers:
        env.update(G2_PARALLEL="4", G2_PARALLEL_TRANSFER="json", G2_PARALLEL_INPUT="compact",
                   G2_SLOT_RANKING="1", G2_PARALLEL_CHECK="1")
    return subprocess.run([sys.executable, ROOT / "scripts" / f"experiment_gen2_{program}.py", *args],
                          cwd=ROOT, env=env, text=True, stdout=subprocess.PIPE, check=True).stdout


@pytest.mark.smoke
@pytest.mark.skipif(sys.platform != "linux", reason="Gen II driver reads /proc/self/status")
def test_w61_results_change_later_entry_and_preserve_the_old_field(tmp_path):
    ref, l2, db = (tmp_path / f"{label}.sqlite" for label in ("seed", "l2", "l5"))
    run("season", "ref-build", ref, "--width", "61", "--weeks", "0", "--population", "80",
        "--log", tmp_path / "build.jsonl")
    run("season", "l2-replay", ref, l2, "--start-seq", "1000", "--compress", "--log", tmp_path / "l2.jsonl")
    run("season", "l5-migrate", l2, db)
    rows = []
    for phase in ("prepare", "play", "audit"):
        line = run("fax_entry", phase, db, workers=phase != "audit").strip().splitlines()[-1]
        print(line, flush=True)
        rows.append(json.loads(line))
    seed, play, audit = rows
    assert seed["population"] == 80
    assert seed["end"] == play["start"]
    assert play["end"] == audit["start"] == audit["end"]
    assert seed["w7"] == play["w7"] != play["w8"]
    assert seed["parallel_checked"] == 62  # two W4 draws of four, eight W6 draws of eight
    assert play["parallel_checked"] == 8  # W7 and W8 finals are single-match slots
    assert play["promoted"]
    for key in ("w7", "w8", "small", "later"):
        assert play[key] == audit[key]
