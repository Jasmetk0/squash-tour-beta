"""Ordered K-27 history reads, using the integrated L5 SQLite store."""

from contextlib import closing
from hashlib import sha256
import json
from statistics import median
from time import perf_counter
from types import SimpleNamespace

import pytest

from beta_engine.experiment_gen2 import k27
from beta_engine.experiment_gen2.l5store import ClosedSeq, L5Store
from beta_engine.experiment_gen2.ledger import GENESIS, G2IntegrityError, u_text
from beta_engine.experiment_gen2.runtime_l5 import _Sink, acc_fold


@pytest.fixture
def history(tmp_path):
    with closing(L5Store(tmp_path / "history.sqlite", create=True)) as store:
        yield SimpleNamespace(store=store, sink=_Sink(store), windows={}, closed={})


def populate(rt, name, length):
    ids = [sha256(f"{name}/{week}".encode()).hexdigest() for week in range(length)]
    seq = rt.closed[name] = ClosedSeq(name)
    for i, digest in enumerate(ids):
        seq.append(rt.sink, [digest], [], start=i)
    rt.windows[name] = SimpleNamespace(acc=acc_fold(GENESIS, ids))
    return ids


def flush(rt):
    with rt.store.db:
        rt.store.db.execute("BEGIN")
        rt.sink.flush()


@pytest.mark.pr_critical
@pytest.mark.parametrize("name", [k27.LIFE, k27.HEALTH])
def test_pending_and_verified_history_across_page_and_batch_boundaries(history, name):
    ids = populate(history, name, 515)
    assert k27._ids(history, name) == ids
    with pytest.raises(G2IntegrityError, match="missing"):
        k27._ids(history, name, persisted=True)
    flush(history)
    seq = history.closed[name]
    seq.append(history.sink, ["a" * 64], [], start=len(ids))
    ids.append("a" * 64)
    history.windows[name].acc = acc_fold(GENESIS, ids)
    assert k27._ids(history, name) == ids
    with pytest.raises(G2IntegrityError, match="missing"):
        k27._ids(history, name, persisted=True)
    flush(history)
    assert k27._ids(history, name, persisted=True) == ids

    db = history.store.db
    for key in (seq.pages[0], seq.segments(history.store)[500], seq.tail[-1]):
        db.execute("SAVEPOINT damage")
        try:
            db.execute("UPDATE l5_blobs SET body=zeroblob(4) WHERE digest=?", (key,))
            with pytest.raises(G2IntegrityError):
                k27._ids(history, name, persisted=True)
        finally:
            db.execute("ROLLBACK TO damage")
            db.execute("RELEASE damage")
    history.windows[name].acc = GENESIS
    with pytest.raises(G2IntegrityError, match="accumulator"):
        k27._ids(history, name)


@pytest.mark.pr_critical
@pytest.mark.parametrize("target, field, value", [
    ("page", "seq", k27.HEALTH), ("page", "segments", []),
    ("segment", "seq", k27.HEALTH), ("segment", "start", 0),
    ("segment", "elements", []), ("segment", "start", True),
])
def test_correctly_hashed_invalid_directory_is_rejected(history, target, field, value):
    populate(history, k27.LIFE, 65)
    seq = history.closed[k27.LIFE]
    keys = seq.pages if target == "page" else seq.tail
    record = history.sink.get_json(keys[0])
    record[field] = value
    keys[0] = history.sink.put_blob(u_text(record))
    with pytest.raises(G2IntegrityError):
        k27._ids(history, k27.LIFE)


def original_ids(rt, name):
    """Reference algorithm in buuk 86ff6924, with the same accumulator."""
    seq = rt.closed[name]
    for digest in seq.pages:
        page = rt.store.get_json(digest)
        if page.get("kind") != "g2.l5.page.v1" or page.get("seq") != name:
            raise G2IntegrityError("Foreign page")
    ids = seq.element_digests(rt.store)
    if acc_fold(GENESIS, ids) != rt.windows[name].acc:
        raise G2IntegrityError("History accumulator differs")
    return ids


def sql_count(db, read):
    statements = []
    db.set_trace_callback(statements.append)
    try:
        read()
    finally:
        db.set_trace_callback(None)
    assert statements and all(sql.startswith("SELECT ") for sql in statements)
    return len(statements)


@pytest.mark.parametrize("weeks", [61, 305, 1525])
def test_paired_directory_reads(history, weeks):
    names = (k27.LIFE, k27.HEALTH)
    expected = [populate(history, name, weeks) for name in names]
    flush(history)
    db = history.store.db
    changes = db.total_changes
    reads = {
        "original": lambda: [original_ids(history, name) for name in names],
        "batch": lambda: [k27._ids(history, name, persisted=True) for name in names],
    }
    queries = {key: sql_count(db, read) for key, read in reads.items()}
    assert queries["batch"] < queries["original"]
    samples = {key: [] for key in reads}
    for key in ("original", "batch", "batch", "original") * 3:
        start = perf_counter()
        actual = reads[key]()
        samples[key].append((perf_counter() - start) * 1000)
        assert actual == expected
    assert db.total_changes == changes
    print("K27_DIRECTORY " + json.dumps({
        "weeks": weeks, "queries": queries, "samples_ms": samples,
        "median_ms": {key: median(times) for key, times in samples.items()},
        "ordered_digest": sha256(u_text(expected).encode()).hexdigest(),
    }))
