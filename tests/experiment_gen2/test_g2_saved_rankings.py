"""EXPERIMENT — DO NOT MERGE. Saved ranking paths including the 61-week rollover."""

from dataclasses import replace
import json
import os
from pathlib import Path
import sqlite3
import sys

import pytest

from beta_engine.experiment_gen2 import l5store
from beta_engine.experiment_gen2.l2 import TOUR_KEY
from beta_engine.experiment_gen2.l5store import ClosedSeq, L5Store
from beta_engine.experiment_gen2.ledger import GENESIS, G2ConflictError, G2IntegrityError
from beta_engine.experiment_gen2.runtime_l5 import acc_fold
from beta_engine.experiment_gen2.saved_rankings import SavedRankingSource, _Sequence
from tests.experiment_gen2.test_g2_fax_entry import run


def sequence(store, closed, values, window):
    acc = acc_fold(GENESIS, values)
    part = {"base": closed.base, "closed_root": closed.root, "closed_acc": acc, "window": window,
            "count": closed.base + len(window), "acc": acc_fold(acc, window)}
    return _Sequence(store, closed.name, {"closed": {closed.name: closed.to_json()}},
                     {"seqs": {closed.name: part}})


@pytest.mark.pr_critical
def test_variable_segment_lengths_and_page_sizes(tmp_path, monkeypatch):
    # Synthetic layout test only. These are positions, not played seasons.
    store = L5Store(tmp_path / "layout.sqlite", create=True)
    try:
        closed = ClosedSeq("tour.rankings")
        entries = []
        for i in range(650):
            monkeypatch.setattr(l5store, "PAGE", (11, 64, 8)[i // 240])
            chunk = [f"{n:064x}" for n in range(len(entries), len(entries) + 1 + i % 4)]
            closed.append(store, chunk, [], start=len(entries))
            entries.extend(chunk)
        window = ["a" * 64, "b" * 64]
        lookup = sequence(store, closed, entries, window)
        reads = store.counters.blobs_read
        assert lookup.digest(1524) == entries[1524]
        assert store.counters.blobs_read - reads < 32
        assert [lookup.digest(i) for i in range(len(entries) + 2)] == entries + window
        assert closed.element_digests(store) == entries
        for n in (-1, True, 1.0, len(entries) + 2):
            with pytest.raises(G2IntegrityError):
                lookup.digest(n)
    finally:
        store.close()


@pytest.mark.pr_critical
def test_foreign_page_and_segment_are_rejected(tmp_path, monkeypatch):
    store = L5Store(tmp_path / "scope.sqlite", create=True)
    try:
        monkeypatch.setattr(l5store, "PAGE", 1)
        foreign = ClosedSeq("tour.receipts")
        foreign.append(store, ["1" * 64], [], start=0)
        page = foreign.pages[0]
        segment = store.get_json(page)["segments"][0]
        for pages, tail in (([page], []), ([], [segment])):
            seq = ClosedSeq("tour.rankings", 1, pages, tail)
            with pytest.raises(G2IntegrityError):
                sequence(store, seq, ["1" * 64], []).digest(0)
    finally:
        store.close()


def reject_corrupt_paths(path: Path):
    # This database is private to the test. Restore exact bytes between probes.
    store = L5Store(path)
    try:
        key = store.branch_head("run", "branch")
        source = SavedRankingSource("run", "branch", "branch", *key)
        header = store.read_header("run", *key)
        tour = store.get_json(header["components"][TOUR_KEY])
        summary = store.get_json(header["summary"])
        ordinal = 60
        index = ordinal - summary["facts"]["initial_ranking_ordinal"]
        ranks = _Sequence(store, "tour.rankings", summary, tour)
        links = _Sequence(store, "tour.transitions", summary, tour)
        expected = source.read(store, ordinal)
        targets = [header["components"][TOUR_KEY], header["summary"], ranks.digest(index),
                   links.digest(index - 1), links.digest(index - 2), tour["seqs"]["tour.rankings"]["window"][-1]]
        for i, digest in enumerate(targets):
            body, = store.db.execute("SELECT body FROM l5_blobs WHERE digest=?", (digest,)).fetchone()
            try:
                store.db.execute("UPDATE l5_blobs SET body=? WHERE digest=?", (body[:-1], digest))
                with pytest.raises(G2IntegrityError):
                    source.read(store, ordinal if i < len(targets) - 1 else 67)
            finally:
                store.db.execute("UPDATE l5_blobs SET body=? WHERE digest=?", (body, digest))
            assert source.read(store, ordinal) == expected
        assert store.branch_head("run", "branch") == key
        assert store.db.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
    finally:
        store.close()


@pytest.mark.smoke
@pytest.mark.skipif(sys.platform != "linux", reason="Gen II driver reads /proc/self/status")
def test_actual_w61_saved_replay_and_expiry(tmp_path):
    ref, l2, db = (tmp_path / f"{label}.sqlite" for label in ("seed", "l2", "l5"))
    population = os.getenv("FAX_HISTORY_POPULATION", "144")
    run("fax_entry", "bootstrap", ref, "--population", population)
    run("season", "l2-replay", ref, l2, "--start-seq", "1000", "--compress", "--log", tmp_path / "l2.jsonl")
    run("season", "l5-migrate", l2, db)
    rows = []
    for phase in ("through_w61", "rollover", "expire", "audit"):
        line = run("fax_history", phase, db, workers=phase == "through_w61").strip().splitlines()[-1]
        print(line, flush=True)
        rows.append(json.loads(line))
    season, rollover, expiry, audit = rows
    assert all(a["end"] == b["start"] for a, b in zip(rows, rows[1:]))
    assert audit["end"] == audit["start"]
    assert season["parallel_checked"] == 144 and season["population"] == int(population)
    assert audit["played"] == 145 and audit["schedule"]["events"] == 68
    assert season["w7"] == expiry["w7"] == audit["w7"]
    assert season["w61"] == rollover["w61"] == audit["w61"]
    assert rollover["next_w1"] == expiry["next_w1"] == audit["next_w1"]
    assert expiry["next_w7"] == audit["next_w7"]
    assert audit["closed"] > 60 and audit["last"] == 67
    reads = audit["single_w61"]
    assert reads["saved"]["samples"][0]["decoded_bytes"] < reads["linear"]["samples"][0]["decoded_bytes"]
    copy = tmp_path / "fork.sqlite"
    parent, child = sqlite3.connect(db), sqlite3.connect(copy)
    try:
        parent.backup(child)
    finally:
        child.close()
        parent.close()
    out = run("fax_history", "fork_restore", copy, "--target", season["revision"]).strip().splitlines()[-1]
    print(out, flush=True)
    branches = json.loads(out)
    assert branches["start"] == branches["end"] == audit["end"]
    assert branches["parent"] == expiry["next_w7"]
    assert branches["fork"] == season["w61"]
    reject_corrupt_paths(copy)


@pytest.mark.pr_critical
def test_empty_invalid_or_stale_requests(tmp_path):
    store = L5Store(tmp_path / "pin.sqlite", create=True)
    try:
        store.move_branch("run", "branch", "new", "2" * 64)
        old = SavedRankingSource("run", "branch", "branch", "old", "1" * 64)
        for args in ((), (-1,), (2, False), (1.0,), ("1",)):
            with pytest.raises(ValueError, match="nonnegative"):
                old.read(store, *args)
        with pytest.raises(G2ConflictError):
            old.read(store, 0)
        with pytest.raises(G2IntegrityError):
            replace(old, run_id="different").read(store, 0)
    finally:
        store.close()
