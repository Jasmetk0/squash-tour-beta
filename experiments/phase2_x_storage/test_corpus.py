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
    path = _assert_w61_shadow(first, tmp_path)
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

def _assert_w61_shadow(first, tmp_path):
    from experiments.phase2_x_storage import projection, snapshot
    from experiments.phase2_x_storage.store import EMPTY, Store, file_hash

    source_hash = file_hash(first.path)
    blobs, meta, inventory = snapshot.extract(first)
    # Two real edition-state bodies lie outside the current per-revision
    # walker. This is a preservation probe, never a licence to prune them.
    extras = {
        "81f0165916368eaac9668c9233501663775bdc70bbd327d60b1436e418be6961": 11548,
        "dacd4f0cb97ced8e47aee633727c88f969769fa4c444b4e9ee784113f8201929": 7549,
    }
    assert inventory["extra_preserved"] == len(extras)
    assert inventory["reachable_unique"] + sum(extras.values()) == inventory["raw_unique"]
    with snapshot.oracle(first) as source:
        referenced, _, _ = snapshot._reach(source, first.run)
        assert blobs.keys() - referenced.keys() - {meta} == extras.keys()
    assert inventory["frozen_wal"] == inventory["frozen_shm"] == 0
    assert inventory["pages"]["page_count"] * inventory["pages"]["page_size"] == inventory["frozen_bytes"]
    with Store(tmp_path / "shadow", segment_mib=16) as writer:
        receipt = writer.put("originals", EMPTY, blobs)
    target = tmp_path / "recreated.sqlite"
    with Store(tmp_path / "shadow") as reader:
        assert reader.verify(receipt) == len(blobs)
        assert snapshot.compare(first, reader, meta) == len(first.report["roots"])
        assert {k: len(reader.get(k)) for k in extras} == extras
        assert projection.exercise(first, reader, tmp_path)["scopes"] == len(first.views)
        snapshot.materialize(reader, meta, target)
        with pytest.raises(FileExistsError):
            snapshot.materialize(reader, meta, first.path)
    assert file_hash(first.path) == source_hash
    with sqlite3.connect(target.as_uri() + "?mode=ro", uri=True) as db:
        assert dict(db.execute("SELECT revision_id,root FROM l5_revisions")) == first.report["roots"]
    db.close()
    return target
