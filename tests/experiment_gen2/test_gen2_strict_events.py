"""An event decoded once by this process may only spare the next load that work."""

import json
import os
import sqlite3
import weakref
from contextlib import closing
from functools import partial
from types import SimpleNamespace

import pytest

from beta_engine.application.calendar_global_slot_service import slot_inspection
from beta_engine.domain.matches.models import MatchResult
from beta_engine.experiment_gen2 import graph_codec, history_lookup, runtime_l5, strict_events, verified_heads
from beta_engine.experiment_gen2.compact_history import _content
from beta_engine.experiment_gen2.l5store import L5Store
from beta_engine.experiment_gen2.ledger import G2IntegrityError

SWITCHES = {"G2_L5": "1", "G2_INCR": "1", "G2_K27": "1", "SQUASH_GEN2_CPP_CANONICAL": "on", "G2_CPP_CANONICAL": "on",
            "SQUASH_GEN2_COMPACT_HISTORY": "1", "SQUASH_GEN2_SHARED_FIELD_SETS": "1"}


def _identity(path):
    with closing(sqlite3.connect(path)) as db:
        (header,) = db.execute("SELECT header FROM l5_revisions ORDER BY sequence DESC LIMIT 1").fetchone()
    header = json.loads(header)
    return header["run_id"], header["branch_id"]


def _play_open_week(path):
    """Every match of the current week, without the transition that would close its events."""
    from tools import bench_fax_v03_full_season as bench

    run, branch = _identity(path)
    with (closing(L5Store(path, run_id=run)) as store,
          closing(runtime_l5.L5Runtime.open(store, run, branch)) as rt):
        number = 1000

        def step(action, command, **kwargs):
            nonlocal number
            number += 1
            return bench._exec_and_save(rt, action, command, save_id=f"rev-{number:06d}", timers={}, **kwargs)

        while due := bench.native_entry_portfolio.pending(rt):
            step("resolve-live-entry", due["command_id"], data=due["data"])
        while (slot := slot_inspection(rt.state, rt.cp)) and slot.get("remaining"):
            step("next-slot", f"open-slot-{number}")


@pytest.fixture(scope="module")
def source(tmp_path_factory):
    """A real career in the middle of a season, with its own random numbers and arithmetic."""
    if graph_codec.graph_codec(MatchResult) is None:
        pytest.skip("needs the compiled extension")
    from beta_engine.experiment_gen2 import native_creation
    from tools.make_gen2_recovery_depth import generate

    folder = tmp_path_factory.mktemp("window") / "career"
    path = folder / "source.sqlite"
    with pytest.MonkeyPatch.context() as patch:
        for name in ("SQUASH_GEN2_CPP_CANONICAL", "SQUASH_GEN2_COMPACT_HISTORY"):
            patch.setenv(name, SWITCHES[name])
        patch.setattr(native_creation, "create", partial(
            native_creation.create, weekly_rng="sport-rng.v3", numerics="sport-math.v3.candidate.1"))
        before = dict(os.environ)
        try:
            generate(folder, last=7)
            _play_open_week(path)
        finally:
            os.environ.clear()
            os.environ.update(before)
    return path


@pytest.fixture
def career(source, tmp_path, monkeypatch):
    path = tmp_path / "career.sqlite"
    with closing(sqlite3.connect(source)) as db, closing(sqlite3.connect(path)) as copy:
        db.backup(copy)
    run, branch = _identity(path)
    for name, value in SWITCHES.items():
        monkeypatch.setenv(name, value)
    return SimpleNamespace(path=path, run=run, branch=branch)


def _names(value):
    if isinstance(value, (tuple, list)):
        return [_names(item) for item in value]
    if hasattr(value, "model_fields_set"):
        return type(value), sorted(value.model_fields_set), [_names(item) for item in value.__dict__.values()]
    return type(value)


@pytest.fixture
def decodes(career, monkeypatch):
    """The texts that were strictly decoded, in this process alone."""
    monkeypatch.setenv(verified_heads.FLAG, "process")
    texts, original = [], history_lookup.decode_checkpoint_event

    def decode(text, model):
        texts.append(bytes(text))
        return original(text, model)

    monkeypatch.setattr(history_lookup, "decode_checkpoint_event", decode)
    return texts


def _opened(career, store, **kwargs):
    return closing(runtime_l5.L5Runtime.open(store, career.run, career.branch, **kwargs))


def _ancestor(rt, back):
    return rt.ancestors()[back]


def _window(rt):
    window = rt.windows["cp.events"]
    contents = [_content([m.result for m in getattr(event, "accepted", ())]) for event in window.objs]
    return (rt.head_root, rt.cp_fp, rt.tour_fingerprint, list(window.digests), contents,
            [rt._canonical_text(event) for event in window.objs], [_names(event) for event in window.objs])


def test_restore_decodes_nothing_again_and_gives_the_same_career(career, decodes, monkeypatch, tmp_path):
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


def test_a_fork_from_an_older_revision_decodes_nothing_again(career, decodes):
    with closing(L5Store(career.path, run_id=career.run)) as store, _opened(career, store) as rt:
        decodes.clear()
        version = store.db.execute("PRAGMA data_version").fetchone()[0]
        rt.fork("other", "rev-other", target_saved=_ancestor(rt, 2), reviewed_version=version)
        assert decodes == []


def test_an_event_of_a_command_is_decoded_before_it_is_lent(career, decodes):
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


def test_a_changed_event_is_decoded_from_its_text(career, decodes):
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


def test_an_equal_event_built_again_is_not_lent(career, decodes):
    with closing(L5Store(career.path, run_id=career.run)) as store, _opened(career, store) as rt:
        window = rt.windows["cp.events"]
        window.objs[-1] = window.objs[-1].model_copy()
        assert set(strict_events.events_of(rt)[0]) == set(window.digests[:-1])


def test_nothing_derived_before_a_load_outlives_it(career, decodes):
    with closing(L5Store(career.path, run_id=career.run)) as store, _opened(career, store) as rt:
        rt.tour_view()
        with rt._step_scope():
            rt._persist[0]["tournaments"]["derived"] = ((), "before")
        kept = rt._persist
        rt.restore(_ancestor(rt, 1)[0], "rev-restored")
        assert rt._persist is not kept and "derived" not in (rt._persist or ({"tournaments": {}},))[0]["tournaments"]


def test_a_page_of_an_older_revision_decodes_nothing_again(career, decodes, monkeypatch):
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


def test_older_positions_lend_to_another_reader_only(career, decodes, monkeypatch, tmp_path):
    """No events are available from the active player's window in this witness."""
    from beta_engine.experiment_gen2 import saved_reader

    monkeypatch.setenv(saved_reader.FLAG, "1")
    results = []
    for mode in ("off", "process"):
        monkeypatch.setenv(verified_heads.FLAG, mode)
        path = tmp_path / f"older-{mode}.sqlite"
        with closing(sqlite3.connect(career.path)) as db, closing(sqlite3.connect(path)) as copy:
            db.backup(copy)
        with closing(L5Store(path, run_id=career.run)) as store, _opened(career, store) as rt:
            rt.strictly_decoded = None
            newer, older, oldest = (_ancestor(rt, back) for back in (1, 2, 4))
            pages, counts = [], []
            for target in (newer, older, oldest, older):
                decodes.clear()
                left = None if rt.kept_reader is None else weakref.ref(rt.kept_reader[1])
                with saved_reader.saved_reader(rt, rt.branch_id, rt.pointer_id, target) as reader:
                    pages.append(_window(reader))
                    size = len(reader.windows["cp.events"].digests)
                    del reader
                counts.append(len(decodes))
                assert left is None or left() is None or mode == "off"
            oldest_size = len(pages[2][3])
            assert counts[0] and counts[1:] == ([0, 0, size - oldest_size] if mode == "process" else
                                                [size, oldest_size, size])
            saved_reader.drop(rt)
            assert rt.kept_reader is None
            results.append(pages)
    assert results[0] == results[1]


@pytest.mark.parametrize("damage", ["memory", "text"])
def test_an_older_position_never_hides_damage_behind_the_last_one(career, decodes, monkeypatch, damage):
    from beta_engine.experiment_gen2 import saved_reader

    monkeypatch.setenv(saved_reader.FLAG, "1")
    with closing(L5Store(career.path, run_id=career.run)) as store, _opened(career, store) as rt:
        rt.strictly_decoded = None
        newer, older = _ancestor(rt, 1), _ancestor(rt, 2)
        with saved_reader.saved_reader(rt, rt.branch_id, rt.pointer_id, newer) as reader:
            event = next(e for e in reader.windows["cp.events"].objs if getattr(e, "accepted", ()))
            window = reader.windows["cp.events"]
            digest = next(digest for digest, obj in zip(window.digests, window.objs, strict=True) if obj is event)
            del window
        decodes.clear()
        if damage == "memory":
            object.__setattr__(event, "accepted", event.accepted[:-1])
            with saved_reader.saved_reader(rt, rt.branch_id, rt.pointer_id, older) as reader:
                shown = _window(reader)
            assert len(decodes) == 1
            with runtime_l5.historical_reader(rt, rt.branch_id, rt.pointer_id, older, semantic=True) as strict:
                assert shown == _window(strict)
        else:
            store.db.execute("UPDATE l5_blobs SET body=x'00' WHERE digest=?", (digest,))
            with pytest.raises(G2IntegrityError), saved_reader.saved_reader(rt, rt.branch_id, rt.pointer_id, older):
                pass
            assert rt.kept_reader is None


def test_adjacent_event_loans_use_only_one_field_set_proof(monkeypatch):
    active, previous = object(), object()
    shared, unrelated = object(), object()
    live_event, prior_event, duplicate = object(), object(), object()
    loans = {active: ({"both": live_event}, shared),
             previous: ({"both": duplicate, "prior": prior_event}, shared)}
    monkeypatch.setattr(strict_events, "events_of", loans.get)
    combined = strict_events.events_beside(active, previous)
    assert combined == ({"both": live_event, "prior": prior_event}, shared)
    assert loans[active][0] == {"both": live_event}  # the lenders retain their maps
    assert loans[previous][0] == {"both": duplicate, "prior": prior_event}
    loans[previous] = loans[previous][0], unrelated
    assert strict_events.events_beside(active, previous) is loans[active]
    loans[active] = None
    assert strict_events.events_beside(active, previous) is loans[previous]
    assert strict_events.events_beside(active, None) is None


@pytest.mark.parametrize("damage", ["UPDATE l5_blobs SET body=x'00' WHERE digest=?", "DELETE FROM l5_blobs WHERE digest=?"])
def test_a_lent_event_never_hides_damage(career, decodes, damage):
    with closing(L5Store(career.path, run_id=career.run)) as store:
        with _opened(career, store) as rt:
            lent = strict_events.events_of(rt)
        store.db.execute(damage, (next(iter(lent[0])),))
        with pytest.raises(G2IntegrityError):
            _opened(career, store, decoded=lent)


@pytest.mark.parametrize("change", ["off", "verify", "replay", "half", "python"])
def test_nothing_is_lent_without_its_conditions(career, decodes, monkeypatch, change):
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


def test_what_is_cyclic_is_collected_now_and_then(career, decodes, monkeypatch):
    monkeypatch.setattr(strict_events, "_handed", 0)
    with closing(L5Store(career.path, run_id=career.run)) as store, _opened(career, store) as rt:
        borrowed = []
        for _ in range(2 * strict_events._COLLECT_EVERY):
            assert strict_events.handed_over(rt)
            borrowed.append(rt.borrows_heap)
        assert borrowed.count(False) == 2 and not borrowed[-1]
        monkeypatch.undo()
