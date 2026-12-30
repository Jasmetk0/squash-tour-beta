"""An event decoded once by this process may only spare the next load that work."""

import sqlite3
from contextlib import closing

import pytest

from beta_engine.application.calendar_global_slot_service import slot_inspection
from beta_engine.experiment_gen2 import history_lookup, runtime_l5, strict_events, verified_heads, window_readers
from beta_engine.experiment_gen2.compact_history import _content
from beta_engine.experiment_gen2.l5store import L5Store
from beta_engine.experiment_gen2.ledger import G2IntegrityError
from tests.experiment_gen2.test_gen2_window_readers import _names, career, source  # noqa: F401


@pytest.fixture
def decodes(career, monkeypatch):  # noqa: F811
    """The texts that were strictly decoded, in this process alone."""
    monkeypatch.setenv(window_readers.FLAG, "0")
    monkeypatch.setenv(verified_heads.FLAG, "process")
    texts, original = [], history_lookup.decode_checkpoint_event

    def decode(text, model):
        texts.append(bytes(text))
        return original(text, model)

    monkeypatch.setattr(history_lookup, "decode_checkpoint_event", decode)
    return texts


def _opened(career, store, **kwargs):  # noqa: F811
    return closing(runtime_l5.L5Runtime.open(store, career.run, career.branch, **kwargs))


def _ancestor(rt, back):
    return rt.ancestors()[back]


def _window(rt):
    window = rt.windows["cp.events"]
    contents = [_content([m.result for m in getattr(event, "accepted", ())]) for event in window.objs]
    return (rt.head_root, rt.cp_fp, rt.tour_fingerprint, list(window.digests), contents,
            [rt._canonical_text(event) for event in window.objs], [_names(event) for event in window.objs])


def test_restore_decodes_nothing_again_and_gives_the_same_career(career, decodes, monkeypatch, tmp_path):  # noqa: F811
    results = []
    for mode in ("off", "process"):
        monkeypatch.setenv(verified_heads.FLAG, mode)
        path = tmp_path / f"restored-{mode}.sqlite"
        with closing(sqlite3.connect(career.path)) as db, closing(sqlite3.connect(path)) as copy:
            db.backup(copy)
        with closing(L5Store(path, run_id=career.run)) as store, _opened(career, store) as rt:
            target, _ = _ancestor(rt, 2)
            decodes.clear()
            receipt = rt.restore(target, "rev-restored")
            assert bool(decodes) is (mode == "off")
            results.append((receipt, _window(rt)))
    assert results[0] == results[1]


def test_a_fork_from_an_older_revision_decodes_nothing_again(career, decodes):  # noqa: F811
    with closing(L5Store(career.path, run_id=career.run)) as store, _opened(career, store) as rt:
        decodes.clear()
        version = store.db.execute("PRAGMA data_version").fetchone()[0]
        rt.fork("other", "rev-other", target_saved=_ancestor(rt, 2), reviewed_version=version)
        assert decodes == []


def test_an_event_of_a_command_is_decoded_before_it_is_lent(career, decodes):  # noqa: F811
    from tools import bench_fax_v03_full_season as bench

    with closing(L5Store(career.path, run_id=career.run)) as store, _opened(career, store) as rt:
        rt.restore(_ancestor(rt, 1)[0], "rev-restored")
        read = set(strict_events.events_of(rt)[0])
        assert read == set(rt.windows["cp.events"].digests)
        assert slot_inspection(rt.state, rt.cp)["remaining"]
        bench._exec_and_save(rt, "next-slot", "again", save_id="rev-again", timers={})
        played = [d for d in rt.windows["cp.events"].digests if d not in read]
        lent = strict_events.events_of(rt)[0]
        assert played and not lent.keys() & set(played)
        # The next load decodes exactly these, and may then lend them as well.
        decodes.clear()
        with _opened(career, store, decoded=strict_events.events_of(rt)) as other:
            assert len(decodes) == len(played)
            assert set(strict_events.events_of(other)[0]) == set(other.windows["cp.events"].digests)
            with _opened(career, store) as strict:
                assert _window(other) == _window(strict)


def test_a_changed_event_is_decoded_from_its_text(career, decodes):  # noqa: F811
    with closing(L5Store(career.path, run_id=career.run)) as store:
        with _opened(career, store) as rt:
            expected = _window(rt)
            events, sets = strict_events.events_of(rt)
        event = next(e for e in events.values() if getattr(e, "accepted", ()))
        object.__setattr__(event, "accepted", event.accepted[:-1])
        decodes.clear()
        with _opened(career, store, decoded=(events, sets)) as rt:
            assert len(decodes) == 1
            assert _window(rt) == expected


def test_an_equal_event_built_again_is_not_lent(career, decodes):  # noqa: F811
    with closing(L5Store(career.path, run_id=career.run)) as store, _opened(career, store) as rt:
        window = rt.windows["cp.events"]
        window.objs[-1] = window.objs[-1].model_copy()
        assert set(strict_events.events_of(rt)[0]) == set(window.digests[:-1])


def test_nothing_derived_before_a_load_outlives_it(career, decodes):  # noqa: F811
    with closing(L5Store(career.path, run_id=career.run)) as store, _opened(career, store) as rt:
        rt.tour_view()
        with rt._step_scope():
            rt._persist[0]["tournaments"]["derived"] = ((), "before")
        kept = rt._persist
        rt.restore(_ancestor(rt, 1)[0], "rev-restored")
        assert rt._persist is not kept and "derived" not in (rt._persist or ({"tournaments": {}},))[0]["tournaments"]


def test_a_page_of_an_older_revision_decodes_nothing_again(career, decodes, monkeypatch):  # noqa: F811
    from beta_engine.experiment_gen2 import saved_reader

    monkeypatch.setenv(saved_reader.FLAG, "1")
    with closing(L5Store(career.path, run_id=career.run)) as store, _opened(career, store) as rt:
        target = _ancestor(rt, 2)
        decodes.clear()
        with saved_reader.saved_reader(rt, rt.branch_id, rt.pointer_id, target) as reader:
            shown = _window(reader)
        assert decodes == []
        saved_reader.drop(rt)
        with runtime_l5.historical_reader(rt, rt.branch_id, rt.pointer_id, target, semantic=True) as strict:
            assert decodes and shown == _window(strict)


@pytest.mark.parametrize("damage", ["UPDATE l5_blobs SET body=x'00' WHERE digest=?", "DELETE FROM l5_blobs WHERE digest=?"])
def test_a_lent_event_never_hides_damage(career, decodes, damage):  # noqa: F811
    with closing(L5Store(career.path, run_id=career.run)) as store:
        with _opened(career, store) as rt:
            lent = strict_events.events_of(rt)
        store.db.execute(damage, (next(iter(lent[0])),))
        with pytest.raises(G2IntegrityError):
            _opened(career, store, decoded=lent)


@pytest.mark.parametrize("change", ["off", "verify", "replay", "half", "python"])
def test_nothing_is_lent_without_its_conditions(career, decodes, monkeypatch, change):  # noqa: F811
    with closing(L5Store(career.path, run_id=career.run)) as store, _opened(career, store) as rt:
        assert strict_events.events_of(rt)
        if change in ("off", "verify"):
            monkeypatch.setenv(verified_heads.FLAG, change)
        elif change == "replay":
            monkeypatch.setattr(rt, "_replay", True)
        elif change == "half":
            monkeypatch.setattr(rt, "_half_adopted", True)
        else:
            monkeypatch.setattr(rt, "_native_writer", None)
        assert strict_events.events_of(rt) is None


def test_what_is_cyclic_is_collected_now_and_then(career, decodes, monkeypatch):  # noqa: F811
    monkeypatch.setattr(strict_events, "_handed", 0)
    with closing(L5Store(career.path, run_id=career.run)) as store, _opened(career, store) as rt:
        borrowed = []
        for _ in range(2 * strict_events._COLLECT_EVERY):
            assert strict_events.handed_over(rt)
            borrowed.append(rt.borrows_heap)
        assert borrowed.count(False) == 2 and not borrowed[-1]
        monkeypatch.setattr(rt, "head_check", object())  # it may keep the career in more ways
        rt.borrows_heap = False
        assert strict_events.handed_over(rt) and not rt.borrows_heap
        monkeypatch.undo()
