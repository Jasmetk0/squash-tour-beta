"""Tiny reference graphs exercise the observer without opening a career."""

import gc

import pytest

from beta_engine.experiment_gen2 import l5store, runtime_l5
from tools import bench_gen2_recovery as probe


class Node:
    def __init__(self, **values):
        self.__dict__.update(values)


class Store:
    def __init__(self, db, run_id):
        self.closed = False

    def close(self):
        self.closed = True


class Owner:
    pending = recovery = borrows_heap = False
    head_id, head_root = "rev", "root"
    cp_fp, tour_fingerprint = "cp", "tour"

    def __init__(self, store):
        self.store = store
        self._native_writer = Node(models=None, verify=False)
        self.world = Node(players=[1])
        self.state = Node(week=Node(ordinal=10))
        result = Node(rally_log=Node(), timeline_log=Node(), stamina_log=Node())
        self.cp = Node(events=[Node(accepted=[Node(result=result)])])
        self.windows = {"cp.events": Node(objs=self.cp.events)}
        self.closed = {"cp.events": Node(base=22)}
        self._digests = {}
        self.cp_hash = Node(text_of=self.text)
        self.receipt_ids = Node(rt=self)

    def text(self):
        pass

    def close(self):
        assert not self.store.closed
        assert self.receipt_ids.rt is self


@pytest.fixture
def held(monkeypatch):
    objects = []
    monkeypatch.setattr(l5store, "L5Store", Store)
    monkeypatch.setattr(runtime_l5, "L5Runtime", Node(open=lambda store, *_: Owner(store)))
    monkeypatch.setattr(probe, "_rss", lambda: 100)
    return objects


def run(release=False):
    return probe._retention(None, "run", "branch", ("rev", "root"), trace=False, release=release)


@pytest.mark.parametrize("release", [False, True])
def test_cycle_and_immediate_release(held, release):
    report = run(release)
    assert len(report["cycles"]) == 3
    for row in report["cycles"]:
        assert "traced_open_bytes" not in row
        assert all(status == [not release, False, False] for status in row["lifetime"].values())
    assert gc.isenabled()


def test_reference_held_outside_owner_survives(held, monkeypatch):
    def close(reader):
        held.append(reader.cp)

    monkeypatch.setattr(Owner, "close", close)
    for row in run(True)["cycles"]:
        assert row["lifetime"]["checkpoint"] == [True, True, True]
        assert row["lifetime"]["match_result"] == [True, True, True]
        assert row["lifetime"]["runtime"] == [False, False, False]


def test_close_failure_restores_gc(held, monkeypatch):
    def fail(reader):
        raise RuntimeError("close failed")

    monkeypatch.setattr(Owner, "close", fail)
    with pytest.raises(RuntimeError, match="close failed"):
        run(True)
    assert gc.isenabled()


def test_restore_drift_and_foreign_freeze_rejected(held, monkeypatch):
    monkeypatch.setattr(Owner, "recovery", True)
    with pytest.raises(ValueError, match="draft"):
        run()
    monkeypatch.setattr(gc, "get_freeze_count", lambda: 5)
    with pytest.raises(ValueError, match="fresh worker"):
        run()
