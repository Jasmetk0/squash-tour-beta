"""Run just the isolated X fixtures. No production fixture or external database."""

import json
from pathlib import Path
import shutil
import sqlite3

import pytest

from experiments.phase2_x_storage.corpus import generate, prove_copy


def test_native_w52_pair_with_same_week_restore_and_nested_fork(tmp_path):
    corpus = generate(tmp_path)
    assert corpus.report["weekly_rng"] == "logical-week.v2"
    assert corpus.report["replay"]["anchor"] == "not-used"
    assert len(corpus.report["roots"]) == 21
    assert corpus.head[0] == "x-published"
    assert [len(v["matches"]) for v in corpus.views] == [0, 16, 40, 40, 40, 40, 40, 16, 26, 26, 0, 8]
    by_id = {v["revision"]: v for v in corpus.views}
    q, main, published = (by_id[key] for key in ("x-qualification", "x-main", "x-published"))
    assert q["week"] == main["week"] == [0, 4]
    assert q["matches"] == by_id["x-restored"]["matches"]
    assert {m["origin"] for m in main["matches"]} == {"live"}
    assert {m["origin"] for m in published["matches"]} == {"closed"}
    assert published["matches"] == by_id["x-inherited"]["matches"]
    assert published["ranking"] != main["ranking"]
    fork = by_id["x-fork-play"]
    nested = by_id["x-nested-inherited"]
    assert nested["branch"] != fork["branch"] != corpus.branch
    assert nested["owner"] == fork["owner"] == corpus.branch
    assert fork["matches"] == nested["matches"]
    assert fork["matches"][:16] == q["matches"]
    # The command seed on the child did not replace any frozen match seed.
    assert fork["matches"] == main["matches"][:26]
    assert by_id["x-nested-restore"]["matches"] == []
    alternate = by_id["x-nested-alternate"]
    assert alternate["branch"] == nested["branch"]
    assert alternate["week"] == q["week"]
    assert alternate["root"] != q["root"]
    for eid in {m["edition"] for m in q["matches"]}:
        def players(view):
            return {p for m in view["matches"] if m["edition"] == eid for p in m["players"]}

        assert players(alternate)
        assert players(alternate).isdisjoint(players(q))
    assert {m["digest"] for m in alternate["matches"]}.isdisjoint(m["digest"] for m in q["matches"])
    assert corpus.report["status"] == ["COMPLETED"]
    json.dumps(corpus.report, allow_nan=False)


def test_native_w61_main_deterministic_regeneration_and_continuation(tmp_path):
    first = generate(tmp_path / "first", 61)
    second = generate(tmp_path / "second", 61)
    assert first.head == second.head and first.views == second.views and first.report == second.report
    assert [len(v["matches"]) for v in first.views] == [0, 4, 6, 7, 7, 7]
    assert first.report["calendar"]["season_start_year_week"] == 37
    with pytest.raises(FileExistsError):
        generate(tmp_path / "first", 61)
    with pytest.raises(ValueError, match="refusing to continue source"):
        prove_copy(first, first.path)
    # This is a control using ordinary copying. Shadow reconstruction is tested separately.
    path = Path(shutil.copy(first.path, tmp_path / "control.sqlite"))
    wal = Path(str(path) + "-wal")
    wal.touch(exist_ok=False)
    with pytest.raises(ValueError, match="sidecar"):
        prove_copy(first, path)
    wal.unlink()
    audit = prove_copy(first, path)
    assert audit["pre_audit"] == first.report["replay"]
    assert audit["post_audit"]["steps"] == audit["pre_audit"]["steps"] + 1
    damaged = shutil.copy(first.path, tmp_path / "bad.sqlite")
    with sqlite3.connect(damaged) as db:
        db.execute("UPDATE l5_branches SET head_root=?", ("0" * 64,))
    db.close()
    with pytest.raises(ValueError, match="changed HEAD"):
        prove_copy(first, damaged)
