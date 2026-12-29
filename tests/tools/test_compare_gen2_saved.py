"""Parity of two private copies of a real L5 history, including ordinary and Finals matches."""

import os
import shutil
import sqlite3
import zlib
from contextlib import closing
from unittest.mock import patch

import pytest

from beta_engine.experiment_gen2.portable.runtime_env import (
    configured_l5_verification_env,
)
from tests.experiment_gen2.test_native_finals_reservation import synthetic_document
from tools import bench_fax_v03_full_season as bench
from tools.compare_gen2_saved import compare
from tools.rng_v3.fax_logs import inspect_logs


@pytest.fixture(scope="module")
def saved(tmp_path_factory):
    path = tmp_path_factory.mktemp("paired") / "source.sqlite"
    clock = bench.RunCalendar(52, 1, 2030, 2)
    document = synthetic_document(clock)
    with (
        patch.dict(os.environ, SQUASH_GEN2_CPP_CANONICAL="off"),
        configured_l5_verification_env(),
        patch.object(bench.RunCalendar, "fax_default", return_value=clock),
        patch.object(bench, "load_fax_v03_design", return_value={}),
        patch.object(bench, "build_fax_v03_portfolio_document", return_value=document),
    ):
        result = bench.run_benchmark(players=72, seed=802, db_path=path, verbose=False,
                                     target_ordinal=10, verify_reopen_restore=False)
    assert result["sporting_counts"]["persisted_matches_played"] == 27
    return path, result


def _change(path, sql):
    with closing(sqlite3.connect(path)) as db:
        db.execute(sql)
        db.commit()


def test_pair_includes_actual_logs_and_ignores_sqlite_page_layout(saved, tmp_path):
    source, result = saved
    copy = shutil.copyfile(source, tmp_path / "copy.sqlite")
    _change(copy, "VACUUM")
    proof = compare(source, copy, matches=27)
    assert proof["files_sha256"][0] != proof["files_sha256"][1]
    assert proof["root"] == result["integrity"]["final_head_root"]
    assert proof["history"]["commands"] > 0
    assert proof["history"]["blobs_rehashed"] == proof["tables"]["l5_blobs"]["rows"]
    assert proof["history"]["revisions"] == proof["tables"]["l5_revisions"]["rows"]
    logs = proof["logs"]
    assert 27 == logs["matches"] < logs["rallies"] <= logs["timeline_events"] == logs["stamina_transitions"]
    assert list(tmp_path.iterdir()) == [copy]

    info = source.stat()
    with closing(bench.L5Store.inspection_reader(
        source, proof["run"], (info.st_dev, info.st_ino), immutable=True,
    )) as store:
        report = dict(proof, ordinary=(2, 2, 12), finals=result["finals"])
        assert inspect_logs(store, proof["run"], report) == logs
        report["finals"] = {**result["finals"], "played_match_ids": ["unknown"] * 15}
        with pytest.raises(ValueError, match="portfolio"):
            inspect_logs(store, proof["run"], report)


_DAMAGE = "UPDATE l5_blobs SET body=zeroblob(length(body)) WHERE rowid=(SELECT min(rowid) FROM l5_blobs)"


@pytest.mark.parametrize(("table", "sql"), [
    ("l5_meta", "INSERT INTO l5_meta VALUES('extra', 'row')"),
    ("l5_blobs", _DAMAGE),
    ("l5_revisions", "UPDATE l5_revisions SET header=x'00' WHERE sequence=1"),
    ("l5_branches", "UPDATE l5_branches SET head_root='foreign'"),
    ("l5_index", "DELETE FROM l5_index"),
    ("l5_drafts", "INSERT INTO l5_drafts VALUES('b', 1, 'root', 'parent', 'link', x'00')"),
])
def test_each_table_including_index_and_pending_rows_is_compared(saved, tmp_path, table, sql):
    copy = shutil.copyfile(saved[0], tmp_path / "copy.sqlite")
    _change(copy, sql)
    with pytest.raises(ValueError, match=table):
        compare(saved[0], copy, matches=27)


def test_matching_damage_is_not_proof(saved, tmp_path):
    left = shutil.copyfile(saved[0], tmp_path / "a.sqlite")
    _change(left, _DAMAGE)
    right = shutil.copyfile(left, tmp_path / "b.sqlite")
    with pytest.raises(ValueError, match="does not inflate"):
        compare(left, right, matches=27)


def test_recompression_preserves_the_digest_but_changes_the_stored_bytes(saved, tmp_path):
    copy = shutil.copyfile(saved[0], tmp_path / "copy.sqlite")
    with closing(sqlite3.connect(copy)) as db:
        digest, body = db.execute(
            "SELECT digest, body FROM l5_blobs WHERE substr(body, 1, 1) = x'78' LIMIT 1"
        ).fetchone()
        stored = zlib.compress(zlib.decompress(body), level=0)
        assert stored != body
        db.execute("UPDATE l5_blobs SET body=? WHERE digest=?", (stored, digest))
        db.commit()
    with pytest.raises(ValueError, match="l5_blobs"):
        compare(saved[0], copy, matches=27)


def test_wrong_total_or_aliased_or_live_source_is_rejected(saved, tmp_path):
    source = saved[0]
    copy = shutil.copyfile(source, tmp_path / "copy.sqlite")
    with pytest.raises(ValueError, match="portfolio"):
        compare(source, copy, matches=26)
    with pytest.raises(ValueError, match="independent"):
        compare(copy, copy, matches=27)
    copy.with_name(copy.name + "-wal").touch()
    with pytest.raises(ValueError, match="closed SQLite"):
        compare(source, copy, matches=27)


def test_checkpoint_and_physical_corpus_on_one_closed_saved_input(saved):
    from tools.gen2_perf_lab.checkpoint import run

    source, result = saved
    original = dict(os.environ)
    audit = run(source, "audit")
    corpus = run(source, "corpus")
    assert dict(os.environ) == original
    assert audit["source_sha256"] == corpus["source_sha256"]
    assert audit["head"] == corpus["head"] == (
        result["integrity"]["final_head_id"], result["integrity"]["final_head_root"]
    )
    assert audit["result"]["revision_id"] == audit["head"][0]
    assert audit["result"]["events"] > 0
    data = corpus["result"]
    with closing(sqlite3.connect(f"{source.as_uri()}?immutable=1", uri=True)) as db:
        expected = db.execute("SELECT COUNT(*), SUM(LENGTH(body)) FROM l5_blobs").fetchone()
    assert (data["blobs"], data["stored_bytes"]) == expected
    assert corpus["counters"]["blobs_read"] == data["blobs"]
    assert corpus["counters"]["bytes_read"] == data["raw_bytes"] > data["max_raw_bytes"]
    assert data["deflated_bytes"] > 0
    for phase in ("read", "inflate_verify", "deflate"):
        timing = data["timings"][phase]
        assert timing["wall_ns"] > 0 and timing["cpu_ns"] > 0 and timing["mib_per_s"] > 0


@pytest.mark.parametrize("damage", ["sidecar", "lineage", "draft", "blob", "copy"])
def test_checkpoint_refuses_incomplete_or_unbound_data(saved, tmp_path, monkeypatch, damage):
    from beta_engine.experiment_gen2.ledger import G2IntegrityError
    from tools.gen2_perf_lab import checkpoint

    copy = shutil.copyfile(saved[0], tmp_path / "input.sqlite")
    if damage == "sidecar":
        (tmp_path / "input.sqlite-wal").touch()
    elif damage == "lineage":
        _change(copy, "UPDATE l5_revisions SET header=x'00' WHERE sequence=1")
    elif damage == "draft":
        _change(copy, "INSERT INTO l5_drafts VALUES('b', 1, 'root', 'parent', 'link', x'00')")
    elif damage == "blob":
        _change(copy, _DAMAGE)
    else:
        monkeypatch.setattr(shutil, "copyfile", lambda src, dst: dst.write_bytes(b"partial"))
    before = copy.read_bytes()
    with pytest.raises((ValueError, RuntimeError, G2IntegrityError)):
        checkpoint.run(copy, "corpus")
    assert copy.read_bytes() == before


def test_encode_active_window_checks_actual_original_bytes(saved):
    from tools.gen2_perf_lab.checkpoint import run

    data = run(saved[0], "encode-python")
    result = data["result"]
    assert result["totals"]["events"] > 0
    assert result["totals"]["raw_bytes"] == sum(g["raw_bytes"] for g in result["groups"].values())
    assert result["totals"]["mib_per_s"] > 0
    assert not result["writer"]


def test_encoder_requires_exact_original_bytes_and_a_nonverifying_native_writer():
    from types import SimpleNamespace

    from tools.gen2_perf_lab.checkpoint import _encode

    entry = SimpleNamespace(model_dump=lambda mode: {"v": 1})
    rt = SimpleNamespace(
        _native_writer=None,
        store=SimpleNamespace(serial_encoding_stats={}, get_utf8_bytes=lambda _: b'{"v":2}'),
        windows={"cp.events": SimpleNamespace(digests=["event"], objs=[entry])},
    )
    with pytest.raises(RuntimeError, match="differs"):
        _encode(rt, "encode-python")
    with pytest.raises(ValueError, match="native model"):
        _encode(rt, "encode-native")
    rt._native_writer = SimpleNamespace(verify=True, models=object())
    with pytest.raises(ValueError, match="verification"):
        _encode(rt, "encode-native")
