"""Paired, private, disposable compression experiments. No external service."""
from contextlib import closing
import hashlib
from io import BytesIO
import json
import lzma
import random
import sqlite3
import zlib

import pytest

from tools import phase8_bench as bench


pytestmark = pytest.mark.smoke


def _pair(base):
    paths = [base / f"snapshot{i}" for i in range(2)]
    data = random.Random(72).randbytes(96 * 1024)
    for i, path in enumerate(paths):
        with closing(sqlite3.connect(path)) as db:
            db.execute("CREATE TABLE payload(body BLOB)")
            db.executemany("INSERT INTO payload VALUES (?)", [(data,), (b"abc" * (16384 + i),)])
            db.commit()
    return paths


def test_all_available_codecs_and_measurements(tmp_path):
    paths = _pair(tmp_path)
    assert bench.segments(paths) == [None, None]
    for i, case in enumerate(bench.cases(False)):
        store = tmp_path / str(i)
        store.mkdir()
        result = bench.pair(paths, case, store)
        if result.get("status") == "library_unavailable":
            assert case.codec in ("lz4", "zstd")
            continue
        assert result["byte_equal"]
        assert result["objects"] == len(list(store.iterdir()))
        assert result["stored"] == sum(s["new"] for s in result["steps"])
        assert result["stored"] == sum(p.stat().st_size for p in store.iterdir())
        assert result["peak_scratch"] == result["stored"] + max(p.stat().st_size for p in paths)
        for step in result["steps"]:
            assert step["index"] <= step["new"]
            assert 0 < step["fetch"] <= result["stored"]
            assert (step["compressed_no_dedup"] is None) == bool(case.group)
            for name in ("pack", "restore", "verify"):
                assert len(step[name]) == 5 and min(step[name][:2]) >= 0


def test_shared_frames_survive_absent_older_index_and_detect_corruption(tmp_path):
    source, index, newer = [tmp_path / name for name in ("source", "index", "newer")]
    case = bench.Case("zlib", 1, 4, 1024)
    encode, decode, _ = bench.codec(case)
    writer = bench.Writer(tmp_path, case, encode)
    data = random.Random(84).randbytes(4096) * 2 + b"Y" * 4096
    source.write_bytes(data)
    writer.add(source, index)
    source.write_bytes(data + b"N" * 4096)
    pin, info = writer.add(source, newer)
    assert info["fetch_objects"] == 3
    index.unlink()
    target = tmp_path / "restored"
    bench.rebuild(newer, pin, case, target, decode)
    assert target.read_bytes() == source.read_bytes()
    target.unlink()
    with pytest.raises(ValueError):
        bench.rebuild(newer, bytes(32), case, target, decode)
    (tmp_path / "p0").write_bytes(b"corrupt")
    with pytest.raises(ValueError):
        bench.rebuild(newer, pin, case, target, decode)
    assert not target.exists()


def test_page_cdc_limits_and_sidecar_rejection(tmp_path):
    data = random.Random(39).randbytes(3 * bench.M + 1)
    blocks = list(bench.chunks(BytesIO(data), 0))
    assert b"".join(blocks) == data
    assert all(16 * bench.K <= len(block) <= 256 * bench.K for block in blocks[:-1])
    assert len({len(block) for block in blocks}) > 2
    path = _pair(tmp_path)[0]
    assert bench._frozen(path) == path.resolve()
    path.with_name(path.name + "-wal").write_bytes(b"pending")
    with pytest.raises(ValueError):
        bench._frozen(path)
    with pytest.raises(ValueError):
        bench._zlib_decode(zlib.compress(b"oversized"), 2)


def _closed_fixture(path, cold):
    with closing(sqlite3.connect(path)) as db:
        db.execute("CREATE TABLE l5_branches(head_revision_id, head_root)")
        db.execute("CREATE TABLE l5_revisions(revision_id, root, header)")
        db.execute("CREATE TABLE l5_blobs(digest TEXT PRIMARY KEY, body BLOB)")

        def blob(value, *, xz=False):
            raw = json.dumps(value).encode()
            key = hashlib.sha256(raw).hexdigest()
            body = lzma.compress(raw, preset=0) if xz else zlib.compress(raw)
            db.execute("INSERT INTO l5_blobs VALUES (?,?)", (key, body))
            return key

        element = blob({"match": 2}, xz=cold)
        segment = blob({"elements": [element]})
        page = blob({"segments": [segment]}, xz=True)
        summary = blob({"closed": {"sample": {"tail": [], "pages": [page]}}})
        header = json.dumps({"summary": summary}).encode()
        root = hashlib.sha256(header).hexdigest()
        db.execute("INSERT INTO l5_branches VALUES (1,?)", (root,))
        db.execute("INSERT INTO l5_revisions VALUES (1,?,?)", (root, header))
        db.commit()


def test_segment_payload_is_not_equivalent_to_reencoded_content(tmp_path):
    paths = [tmp_path / "warm", tmp_path / "cold"]
    for i, path in enumerate(paths):
        _closed_fixture(path, bool(i))
    first, second = bench.segments(paths)
    assert first["all"]["exact_reuse"] == 0
    assert second["all"]["count"] == 4
    assert second["segments"]["exact_reuse"] == first["segments"]["payload"] > 0
    assert second["elements"]["reencoded"] == 1
    assert second["elements"]["exact_reuse"] == 0
