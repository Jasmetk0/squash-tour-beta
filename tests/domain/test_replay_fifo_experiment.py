"""Replay cache eviction must preserve FIFO, identity, and scope semantics."""
import gc
import weakref

from beta_engine.domain import replay_scope as r


class Item:
    pass


def test_fifo_hit_does_not_promote_and_scope_reset(monkeypatch):
    monkeypatch.setattr(r, "MAX_IDENTITY_VALUES", 2)
    a, b, c, shared = Item(), Item(), Item(), Item()
    with r.replay_value_scope():
        for v in (a, b):
            r.identity_value(v, "x", lambda: 1)
            r.identity_values("pair", (v, shared), lambda: 1)
            r.remember_checked("check", (v, shared))
        assert not any(k.endswith("_fifo") for k in r.active_memo())
        assert r.identity_value(a, "x", lambda: 2) == 1
        assert r.identity_values("pair", (a, shared), lambda: 2) == 1
        r.remember_checked("check", (a, shared))
        r.identity_value(c, "x", lambda: 3)
        r.identity_values("pair", (c, shared), lambda: 3)
        r.remember_checked("check", (c, shared))
        assert not r.already_checked("check", (a, shared))
        assert r.already_checked("check", (b, shared))
        assert r.identity_value(a, "x", lambda: 4) == 4
        assert r.identity_values("pair", (a, shared), lambda: 4) == 4
        outer = r.active_memo()
        with r.replay_value_scope():
            assert r.active_memo() is outer
        for kind in ("identity", "composite", "checked"):
            assert list(outer[kind]) == list(outer[kind + "_fifo"])
            assert len(outer[kind]) == 2
    assert r.active_memo() is None


def test_eviction_releases_owned_reference(monkeypatch):
    monkeypatch.setattr(r, "MAX_IDENTITY_VALUES", 1)
    with r.replay_value_scope():
        a = Item()
        ref = weakref.ref(a)
        r.identity_value(a, "x", lambda: 1)
        del a
        gc.collect()
        assert ref() is not None
        r.identity_value(Item(), "x", lambda: 2)
        gc.collect()
        assert ref() is None
