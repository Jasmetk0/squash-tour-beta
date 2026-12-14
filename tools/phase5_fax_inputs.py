"""Private v5 replay input. Only this process supplies IDs to the normal service factory."""

from collections import Counter
from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import platform
import runpy
import sqlite3
import sys
from unittest.mock import patch
from uuid import NAMESPACE_URL, uuid5

LABEL = "squash-tour-beta/fax-finals/v5/phase5-20261214/a"
BUILD = ("create", "restart", "history", "check")
PLAY = ("validate", "draw", "native", "joint", "play", "verify")
PUBLIC = Path("fax-proof")
PRIVATE = Path(os.environ["RUNNER_TEMP"]) / "fax-phase5"


def key(kind, stage, index):
    return kind + "-" + uuid5(NAMESPACE_URL, f"{LABEL}/{stage}/{kind}/{index}").hex


def revisions(ordinal):
    for index in range(16):
        yield key("gen2-saved", f"after-migration-week-{ordinal}", index)


def digest(path):
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def write(name, data):
    PUBLIC.mkdir(exist_ok=True)
    target = PUBLIC / (name + ".json")
    temporary = target.with_suffix(".writing")
    temporary.write_text(json.dumps(data, ensure_ascii=True, indent=2, sort_keys=True, allow_nan=False))
    temporary.replace(target)
    print("FAX5_EVIDENCE", name, digest(target), flush=True)


def read(name):
    return json.loads((PUBLIC / (name + ".json")).read_text())


def manifest():
    from tests.support.fax_reference import FAX_REFERENCE_V1_SOURCE_TREE_HASH

    files = [
        ".github/requirements/fast-ci-linux.lock.txt", "tools/phase4_fax_bootstrap.py",
        "tools/phase4_fax_play.py", "tools/phase5_fax_inputs.py", "tools/phase5_fax_chain.py",
        "tools/gen2_fax_regular.py", "tests/support/fax_reference_finals_v1.json",
        "tests/support/fax_reference_opening_v1.json", "tests/support/fax_reference_finals_editions_v1.json",
        "tests/api/fax_reference_points.py", "tests/api/test_fax_native_eleven_notice.py",
        "tests/api/test_fax_native_following.py", "tests/api/test_fax_opening_competition.py",
        "tests/api/test_calendar_tour_flow.py", "tests/api/test_fax_native_opening.py", "tests/support/fax_reference.py",
        "tests/api/test_pre_alpha_fax_reference_preparation_api.py", "tools/phase5_fax_annual.py",
        "tools/gen2_fax_w2.py", "src/beta_engine/experiment_gen2/fax_finals_notice.py",
        "src/beta_engine/experiment_gen2/fax_finals_race.py", "src/beta_engine/experiment_gen2/fax_finals_draw.py",
        "src/beta_engine/experiment_gen2/fax_finals_entry.py", "src/beta_engine/experiment_gen2/runtime_l5.py",
        "src/beta_engine/experiment_gen2/saved_draw.py", "src/beta_engine/experiment_gen2/fax_regular_entry.py",
        "src/beta_engine/application/native_canonical_draw_adoption.py", ".github/workflows/phase5-fax-full.yml",
    ]
    return {
        "spec": "phase5-fax-full.v1", "repository": "Jasmetk0/squash-tour-beta",
        "sha": os.environ["GITHUB_SHA"], "source_files": {f: digest(Path(f)) for f in files},
        "python": platform.python_version(), "hashseed": os.environ["PYTHONHASHSEED"],
        "workers": os.environ["BETA_ENGINE_MATCH_WORKERS"], "gen2_seed": 231, "population_seed": 200001,
        "world_tree": FAX_REFERENCE_V1_SOURCE_TREE_HASH, "draw_rule": "int(canonical_hash([world.bootstrap_seed,eid,'draw'])[:12],16)",
        "schedule": {"main": [2, 4, 6], "qualification": [], "policy": "native_canonical_round_schedule.v2"},
        "seeds": "Race top two in the selected field", "controls": "no administrative withdrawal supplied",
        "package": "official_fax_world", "size": 1000, "mode": "native_v87.v1",
        "recipe": "kind + '-' + uuid5(NAMESPACE_URL, label/stage/kind/zero_based_index).hex",
        "label": LABEL, "stages": [*BUILD, *PLAY], "run": key("run", "create", 0),
        "branch": key("branch", "create", 0), "generator_scope": "per-stage and kind",
        "gen2_identity": "gen2-saved / after-migration-week-{ordinal + 1}",
        "finals_ordinals": {"selection": 0, "adoption": 1, "play": 2, "confirmation": 3, "season_transition": 4},
        "phase4_parent": "a2abfb0bbedbfb3535e5d5b3dffc7c92534d8d6a",
        "phase4_opening": "587c523e0b81d835c7e26cffbfeee4526cd1101b",
        "phase4_bridge": "2c5b7a51e045fd12ca268ec3065bee4fff447d2a",
        "plan_fixture": "93cf1df39367698039c2abce27f6866e83771097",
    }


def snapshot():
    path = PRIVATE / ("pair.db" if (PRIVATE / "pair.db").exists() else "fresh.db")
    if not path.exists():
        return []
    with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        return [
            {"run": r, "branch": b, "id": rid, "payload_sha256": hashlib.sha256(raw.encode() if isinstance(raw, str) else raw).hexdigest()}
            for r, b, rid, raw in db.execute(
                "SELECT run_id, branch_id, revision_id, payload_json FROM branch_saved_revisions ORDER BY rowid"
            )
        ]


def record(stage, issued, ok):
    data = {"stage": stage, "issued": issued, "success": ok}
    write(stage, data)
    if not ok:
        return
    rows = snapshot()
    data["revisions"] = rows
    data["receipts"] = {name: json.loads((PRIVATE / (name + ".json")).read_text())
                        for name in ("population", "points", "reopened", "history", "reopened_history",
                                     "validated", "draw_and_health", "w1", "entry", "w2", "new_checked")
                        if (PRIVATE / (name + ".json")).is_file()}
    write(stage, data)
    assert rows and all((r["run"], r["branch"]) == (key("run", "create", 0), key("branch", "create", 0))
                        for r in rows)
    stages = (*BUILD, *PLAY)
    i = stages.index(stage)
    if i:
        prior = read(stages[i - 1])["revisions"]
        assert rows[:len(prior)] == prior
    ids = {x["id"] for name in stages[:i+1] for x in read(name)["issued"]}
    missing = [r["id"] for r in rows if r["id"] not in ids]
    if missing:
        print("FAX5_UNPINNED_IDS", missing, flush=True)
    assert not missing
    print("FAX5_NATIVE", stage, len(rows), rows[-1]["id"], rows[-1]["payload_sha256"], flush=True)


def run(stage):
    from beta_engine.api import deps

    if stage == "create":
        write("inputs", manifest())
    else:
        assert manifest() == read("inputs")
    assert stage in (*BUILD, *PLAY)
    issued, counters = [], Counter()

    def identity(kind):
        index = counters[kind]
        counters[kind] += 1
        value = key(kind, stage, index)
        issued.append({"kind": kind, "index": index, "id": value})
        return value

    module = "tools.phase4_fax_bootstrap" if stage in BUILD else "tools.phase4_fax_play"
    ok = False
    try:
        # The existing HTTP commands, RNG and confirmation checks run unchanged.
        with patch.object(deps, "_new_product_entity_id", identity), patch.object(
            sys, "argv", [module, stage, str(PRIVATE)],
        ):
            runpy.run_module(module, run_name="__main__")
        ok = True
    finally:
        record(stage, issued, ok)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("The driver requires enabled assertions")
    run(sys.argv[1])
