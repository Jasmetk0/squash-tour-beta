"""Restore still re-reads the exact window after committing its new revision."""

import lzma
import os
import sqlite3
import subprocess
import sys
import zlib
from contextlib import closing
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch, sentinel

import pytest

from beta_engine.experiment_gen2 import archive_facts, verified_heads
from beta_engine.experiment_gen2.l5store import L5Store, packed_digest
from beta_engine.experiment_gen2.ledger import G2IntegrityError


@pytest.fixture
def window(tmp_path, monkeypatch):
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime

    monkeypatch.setenv(verified_heads.FLAG, "process")
    monkeypatch.setenv(archive_facts.FLAG, "1")
    with closing(L5Store(tmp_path / "events.sqlite", create=True)) as store:
        rt = SimpleNamespace(store=store, _replay=False, sink=SimpleNamespace(pending={}))
        archive_facts.archive_facts(rt)
        ids = [store.put_blob(text) for text in ("část 1", "část 2", "část 3", "část 4")]
        decoded = {digest: raw.decode() for digest, raw in store.iter_utf8_bytes(ids)}
        yield L5Runtime._checkpoint_rows, rt, ids, decoded


@pytest.mark.parametrize("reason", [
    "stored", "verify", "off", "no-facts", "verify-facts", "disabled-facts", "verify-memo",
    "replay", "pending", "evicted", "reordered", "duplicate", "changed", "partial", "none", "empty",
])
def test_ineligible_windows_keep_the_existing_ordered_reader(window, reason, monkeypatch):
    rows, rt, ids, decoded = window
    if reason in ("stored", "verify", "off"):
        monkeypatch.setenv(verified_heads.FLAG, reason)
    elif reason == "no-facts":
        rt.store.archive_facts = None
    elif reason in ("verify-facts", "disabled-facts"):
        monkeypatch.setenv(archive_facts.FLAG, "verify" if reason == "verify-facts" else "0")
    elif reason == "verify-memo":
        rt.store.archive_facts.verify = True
    elif reason == "replay":
        rt._replay = True
    elif reason == "pending":
        rt.sink.pending[ids[0]] = "same digest pending"
    elif reason == "evicted":
        rt.store.archive_facts._packed.pop(ids[-1])
    elif reason == "reordered":
        ids.reverse()
    elif reason == "duplicate":
        ids.append(ids[0])
    elif reason == "changed":
        ids[-1] = rt.store.put_blob("other")
    elif reason == "partial":
        decoded.pop(ids[-1])
    elif reason == "none":
        decoded[ids[-1]] = None
    else:
        assert reason == "empty"
        ids.clear()
        decoded.clear()
    with patch.object(rt.store, "iter_utf8_bytes", return_value=sentinel.fallback) as reader:
        assert rows(rt, ids, decoded) is sentinel.fallback
        reader.assert_called_once_with(ids)


def test_rows_are_proven_at_consumption_and_fail_in_order(window):
    rows, rt, ids, decoded = window
    s = rt.store
    s.read_trace = {}
    seen = s.counters.blob_exact_reuses
    with patch.object(s, "_read_blob_body", wraps=s._read_blob_body) as read:
        events = rows(rt, ids, decoded)
        assert not read.called
        assert next(events) == (ids[0], None)
        assert list(s.read_trace) == [ids[0]]
        body = lzma.compress(decoded[ids[1]].encode())
        with closing(sqlite3.connect(s.path, isolation_level=None)) as other:
            other.execute("UPDATE l5_blobs SET body=? WHERE digest=?", (body, ids[1]))
            other.execute("UPDATE l5_blobs SET body=? WHERE digest=?", (zlib.compress(b"other"), ids[2]))
            other.execute("DELETE FROM l5_blobs WHERE digest=?", (ids[3],))
        assert next(events) == (ids[1], None)
        assert s.read_trace[ids[1]] == packed_digest(body)
        with pytest.raises(G2IntegrityError, match=ids[2][:12]):
            next(events)
        assert [x.args[0] for x in read.call_args_list] == ids[:3]
        assert list(s.read_trace) == ids[:2]
        assert s.counters.blob_exact_reuses == seen + 1
        assert not list(events)


@pytest.mark.parametrize("broken", ["not a blob", 17, 0.125])
def test_bad_sqlite_storage_classes_cannot_be_reused(window, broken):
    rows, rt, ids, decoded = window
    s = rt.store
    s.db.execute("UPDATE l5_blobs SET body=? WHERE digest=?", (broken, ids[1]))
    for reader in (s.iter_utf8_bytes(ids), rows(rt, ids, decoded)):
        with closing(reader):
            s.read_trace = {}
            assert next(reader)[0] == ids[0]
            with pytest.raises(TypeError):
                next(reader)
            assert list(s.read_trace) == [ids[0]]
            assert not list(reader)


def test_eviction_midway_rechecks_the_remaining_envelopes(window):
    rows, rt, ids, decoded = window
    s = rt.store
    events = rows(rt, ids, decoded)
    assert next(events) == (ids[0], None)
    s.archive_facts._packed.clear()
    s.read_trace = {}
    with patch.object(archive_facts, "_authenticated_bytes", wraps=archive_facts._authenticated_bytes) as auth:
        assert list(events) == [(d, None) for d in ids[1:]]
        assert [x.args[0] for x in auth.call_args_list] == list(s.read_trace) == ids[1:]


def test_after_commit_on_real_saved_histories(tmp_path):
    """Use a fresh interpreter to configure the actual L5 runtime before its first open."""
    from tests.experiment_gen2.test_gen2_hybrid_handoff import _migrate

    base = _migrate(tmp_path)
    env = {**os.environ, "SQUASH_GEN2_CPP_CANONICAL": "off",
           archive_facts.FLAG: "1", verified_heads.FLAG: "process"}
    subprocess.run([sys.executable, str(Path(__file__).resolve()), str(base)], check=True, env=env, timeout=180)


def _exercise(runtime, path, mode, fingerprint):
    with closing(L5Store(path, run_id="run")) as store, closing(runtime.open(store, "run", "branch")) as rt:
        facts = archive_facts.archive_facts(rt)
        assert facts is not None
        original, prove = rt._load_head, facts.prove_row
        calls, before, trace = [], [], {}
        target = {}

        def check(s, digest):
            if digest in before:
                calls.append(digest)
            return prove(s, digest)

        def after_commit(*, semantic):
            assert not store.db.in_transaction and store.branch_head("run", "branch")[0] == "back"
            before.extend(rt._decoded_before[0])
            assert before and facts.knows_encodings(before)
            last = before[-1]
            raw = store.get_utf8_bytes(last)
            body = lzma.compress(raw)
            target.update(digest=last, body=body)
            if mode == "concurrent":
                with closing(L5Store(path, run_id="run")) as other, closing(runtime.open(other, "run", "branch")) as newer:
                    newer.restore("next", "concurrent")
                    assert newer.windows["cp.events"].digests != before
                    target.update(cp=newer.cp_fp)
            elif mode != "same":
                with closing(sqlite3.connect(path, isolation_level=None)) as other:
                    if mode == "missing":
                        other.execute("DELETE FROM l5_blobs WHERE digest=?", (last,))
                    else:
                        changed = {"xz": body, "trailing": body + b"x", "wrong": zlib.compress(b"other"),
                                   "broken": body[:-1]}[mode]
                        other.execute("UPDATE l5_blobs SET body=? WHERE digest=?", (changed, last))
            with patch.object(facts, "prove_row", check), patch.object(store, "read_trace", trace):
                original(semantic=semantic)

        with patch.object(rt, "_load_head", after_commit):
            if mode in {"same", "xz", "concurrent"}:
                rt.restore("first", "back")
                assert not rt._half_adopted
                if mode == "concurrent":
                    assert not calls and rt.head_id == "concurrent" and rt.cp_fp == target["cp"]
                else:
                    assert rt.cp_fp == fingerprint and calls == before and rt.head_id == "back"
                    assert set(before) <= trace.keys()
                    if mode == "xz":
                        assert trace[target["digest"]] == packed_digest(target["body"])
            else:
                with pytest.raises(G2IntegrityError) as error:
                    rt.restore("first", "back")
                assert before[-1][:12] in str(error.value)
                assert calls == before and before[-1] not in trace
                assert rt._half_adopted and store.branch_head("run", "branch")[0] == "back"
        assert rt._decoded_before is None


def _main(path):
    from beta_engine.experiment_gen2.internal import configure_internal_runtime

    configure_internal_runtime()
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime
    from tests.experiment_gen2.test_gen2_hybrid_handoff import _copy, _execute

    with closing(L5Store(path, run_id="run")) as store, closing(L5Runtime.open(store, "run", "branch")) as rt:
        _execute(rt, "step-a")
        rt.save("first")
        fingerprint = rt.cp_fp
        _execute(rt, "step-b")
        rt.save("next")
        assert rt.cp_fp != fingerprint
    for mode in ("same", "xz", "wrong", "missing", "trailing", "broken", "concurrent"):
        copy = path.with_name(mode + ".sqlite")
        _copy(path, copy)
        _exercise(L5Runtime, copy, mode, fingerprint)


if __name__ == "__main__":
    _main(Path(sys.argv[1]))
