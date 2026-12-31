"""Children of a load may only spare it work: same matches, same failures, at the same place."""

import json
import multiprocessing
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures.process import BrokenProcessPool
from contextlib import nullcontext
from types import SimpleNamespace

import pytest

from beta_engine.experiment_gen2 import (
    archive_facts,
    archive_workers,
    history_lookup,
    inspection_budget,
    load_readers,
    runtime_l5,
)
from beta_engine.experiment_gen2.l5store import L5Store
from beta_engine.experiment_gen2.ledger import G2IntegrityError
from tests.experiment_gen2.stuck_helpers import new_processes_never_start
from tests.experiment_gen2.test_grouped_finals_match_history import (  # noqa: F401
    archive,
    select_model,
)

EVENTS = archive_workers.MIN_EVENTS + 6
FINAL = EVENTS - 4  # events after the final belong to other Editions of the segment


def _name(edition, n):
    return f"{edition}:main:R{n + 1}-N1" if n <= FINAL else f"LATER-{edition}:main:R{n}-N1"


@pytest.fixture
def career(archive, monkeypatch):  # noqa: F811
    """Two closed segments with one direct-entry Edition each, and what the load itself decodes."""
    rt, append = archive
    monkeypatch.setenv("SQUASH_GEN2_ARCHIVE_READERS", "load")
    monkeypatch.setenv("SQUASH_GEN2_FINALS_DIRECT_EVENTS", "0")  # with it the readers stay idle on purpose
    monkeypatch.setenv(archive_facts.FLAG, "1")
    monkeypatch.setattr(runtime_l5, "_event_model", select_model)
    monkeypatch.setattr(load_readers, "_children", lambda: 1)
    digests = {edition: append([(_name(edition, n), "branch") for n in range(EVENTS)]) for edition in ("D1", "D2")}
    segments = rt.closed["cp.events"].segments(rt.store)
    rt.store.index_put([("match", _name(edition, n), segment, 0)
                        for edition, segment in zip(digests, segments, strict=True) for n in range(EVENTS)])
    decoded, original = [], history_lookup._accepted

    def accepted(owner, text, model):
        matches = original(owner, text, model)
        if owner is rt:
            decoded.extend(match.match_id for match in matches)
        return matches

    monkeypatch.setattr(history_lookup, "_accepted", accepted)
    return rt, digests, decoded


@pytest.fixture
def child(monkeypatch):
    """The work of a child in a thread. ``child.go`` lets it begin."""
    state = SimpleNamespace(go=threading.Event(), asked=[], pools=[], validated=load_readers._validated)

    def validated(digest):
        state.go.wait(30)
        state.asked.append(digest)
        return state.validated(digest)

    def pool(max_workers, initializer, initargs, **_):
        state.pools.append(ThreadPoolExecutor(max_workers, initializer=initializer, initargs=initargs))
        return state.pools[-1]

    def start(source):  # the encoder scope of a child lasts as long as its process
        load_readers._source = source
        load_readers._store = L5Store.inspection_reader(source.path, source.run_id, source.identity)

    monkeypatch.setattr(load_readers, "_start", start)
    monkeypatch.setattr(load_readers, "end_readers", lambda _: state.go.set())
    monkeypatch.setattr(load_readers, "_validated", validated)
    monkeypatch.setattr(load_readers, "ProcessPoolExecutor", pool)
    state.go.set()
    yield state
    state.go.set()


def _finals(rt, *editions):
    ids = tuple(_name(edition, FINAL) for edition in editions)
    matches = history_lookup.grouped_matches(rt, ids, select_model, named_only=True)
    assert [match.match_id for match in matches] == list(ids)


def _settled(rt):
    for _ in range(300):
        if all(future.done() for future in rt.store.load_readers.futures.values()):
            return
        time.sleep(0.02)
    raise AssertionError("The child did not finish")


def test_the_load_decodes_only_wanted_events_and_nobody_the_ones_after_them(career, child):
    rt, digests, decoded = career
    with load_readers.load_readers(rt, lambda: ("D1", "D2")):
        _settled(rt)
        _finals(rt, "D1")
        _finals(rt, "D2")
    assert decoded == [_name("D1", FINAL), _name("D2", FINAL)]
    assert set(child.asked) >= {*digests["D1"][:FINAL + 1], *digests["D2"][:FINAL + 1]}
    assert len(child.asked) <= 2 * (FINAL + 2)  # one may have begun before the final was known
    assert len(child.pools) == 1 and rt.store.load_readers is None
    # The next load on this store knows every event and needs no child.
    decoded.clear()
    with load_readers.load_readers(rt, lambda: ("D1", "D2")):
        assert rt.store.load_readers is None
        _finals(rt, "D1", "D2")
    assert decoded == [_name("D1", FINAL), _name("D2", FINAL)]


def test_the_load_works_on_what_no_child_has_begun(career, child):
    rt, digests, decoded = career
    child.go.clear()
    with load_readers.load_readers(rt, lambda: ("D1", "D2")):
        for _ in range(300):
            if rt.store.load_readers.futures[digests["D1"][0]].running():
                break
            time.sleep(0.02)
        threading.Timer(1, child.go.set).start()
        _finals(rt, "D1", "D2")
    # Its first event was with the busy child, so it began with the last ones.
    assert decoded[0] == _name("D2", EVENTS - 1) and child.asked == [digests["D1"][0]]


@pytest.mark.parametrize("damage, error", [("UPDATE l5_blobs SET body=x'00' WHERE digest=?", "truncated"),
                                           ("DELETE FROM l5_blobs WHERE digest=?", "missing")])
@pytest.mark.parametrize("moment", ["before", "after"])
def test_damage_fails_like_without_children(career, child, damage, error, moment):
    rt, digests, _ = career
    if moment == "before":
        rt.store.db.execute(damage, (digests["D2"][5],))
    with load_readers.load_readers(rt, lambda: ("D1", "D2")):
        _settled(rt)
        _finals(rt, "D1")
        if moment == "after":  # the child has already validated this row
            rt.store.db.execute(damage, (digests["D2"][5],))
        with pytest.raises(G2IntegrityError, match=error):
            _finals(rt, "D2")
    assert rt.store.load_readers is None


def test_another_encoding_of_the_same_text_is_proven_again(career, child):
    import zlib

    rt, digests, _ = career
    with load_readers.load_readers(rt, lambda: ("D1",)):
        _settled(rt)
        text = rt.store.get_blob(digests["D1"][3])
        rt.store.db.execute("UPDATE l5_blobs SET body=? WHERE digest=?",
                            (zlib.compress(text.encode(), 1), digests["D1"][3]))
        _finals(rt, "D1")


def test_an_invalid_or_foreign_event_fails_like_without_children(career, child, monkeypatch):
    rt, _, _ = career

    def judged(event_owner):
        def model(doc):
            def decode(raw):
                event = select_model(doc).model_validate_json(raw)
                if event.accepted[0].match_id == _name("D1", 9):
                    if event_owner is None:
                        raise ValueError("invalid event")
                    event.branch_id = event_owner
                return event
            return SimpleNamespace(model_validate_json=decode)
        return model

    for owner, error in ((None, "invalid event"), ("other", "another Run or Branch")):
        model = judged(owner)
        monkeypatch.setattr(runtime_l5, "_event_model", model)
        for flag in ("0", "load"):
            monkeypatch.setenv("SQUASH_GEN2_ARCHIVE_READERS", flag)
            with load_readers.load_readers(rt, lambda: ("D1",)), pytest.raises((ValueError, G2IntegrityError), match=error):
                history_lookup.grouped_matches(rt, (_name("D1", FINAL),), model, named_only=True)


@pytest.mark.parametrize("failure", [BrokenProcessPool("killed"), OSError("no memory"), "odd answer"])
def test_a_lost_child_leaves_all_work_to_the_load(career, child, monkeypatch, failure):
    rt, _, decoded = career

    def lost(_):
        if isinstance(failure, str):
            return failure
        raise failure

    child.validated = lost
    with load_readers.load_readers(rt, lambda: ("D1",)):
        _settled(rt)
        _finals(rt, "D1")
    assert decoded == [_name("D1", n) for n in range(FINAL + 1)]


def _never_answers(*_):
    time.sleep(3600)


@pytest.mark.parametrize("stuck", ["start", "event", "invalid"])
def test_real_children(career, monkeypatch, tmp_path, stuck):
    """Stuck ones are ended, and stand-in events are invalid for the real models of a child."""
    rt, _, decoded = career
    monkeypatch.setattr(load_readers, "STALL_SECONDS", 5)
    monkeypatch.setattr(inspection_budget, "_stalled", False)
    if stuck == "event":
        monkeypatch.setattr(load_readers, "_validated", _never_answers)
    with new_processes_never_start(tmp_path) if stuck == "start" else nullcontext():
        began, threads = time.monotonic(), threading.active_count()
        with load_readers.load_readers(rt, lambda: ("D1", "D2")):
            assert rt.store.load_readers is not None
            _finals(rt, "D1", "D2")
        assert time.monotonic() - began < 60 and set(decoded) >= {_name("D1", n) for n in range(FINAL + 1)}
        assert not multiprocessing.active_children() and threading.active_count() == threads
    assert inspection_budget._stalled is (stuck != "invalid")


def test_children_end_when_the_pool_cannot_start_its_thread(career, monkeypatch):
    rt, _, _ = career

    def start(self):
        raise RuntimeError("can't start new thread")

    with monkeypatch.context() as patch:
        patch.setattr(threading.Thread, "start", start)
        with load_readers.load_readers(rt, lambda: ("D1",)):
            assert rt.store.load_readers.pool is None
    assert not multiprocessing.active_children()


@pytest.mark.parametrize("change", ["off", "facts", "verify", "direct", "replay", "short", "memory", "unknown"])
def test_nothing_starts_without_its_conditions(career, child, monkeypatch, change):
    rt, _, _ = career
    editions = ("D1",)
    if change == "off":
        monkeypatch.setenv("SQUASH_GEN2_ARCHIVE_READERS", "1")
    elif change == "facts":
        monkeypatch.delenv(archive_facts.FLAG)
    elif change == "verify":
        monkeypatch.setenv(archive_facts.FLAG, "verify")
    elif change == "direct":  # finds the matches without the other events
        monkeypatch.setenv("SQUASH_GEN2_FINALS_DIRECT_EVENTS", "1")
    elif change == "replay":
        rt._replay = True
    elif change == "short":
        monkeypatch.setattr(archive_workers, "MIN_EVENTS", EVENTS + 1)
    elif change == "memory":
        monkeypatch.setattr(load_readers, "_children", lambda: 0)
    else:
        editions = ("NOBODY",)
    with load_readers.load_readers(rt, lambda: editions):
        assert rt.store.load_readers is None
    assert not child.pools


def test_children_fit_beside_the_load(monkeypatch):
    monkeypatch.setattr(load_readers, "other_helpers", list)
    for held, limit, expected in ((400, 4, 3), (400, 2, 1), (400, 1, 0), (4900, 4, 3), (5600, 4, 2), (6784, 4, 1), (6785, 4, 0), (None, 4, 0)):
        monkeypatch.setattr(load_readers, "held_mib", lambda held=held: held)
        monkeypatch.setattr(load_readers, "reader_limit", lambda limit=limit, **_: limit)
        assert load_readers._children() == expected
    monkeypatch.setattr(load_readers, "other_helpers", lambda: [object()])
    assert load_readers._children() == 0


def test_a_full_process_loads_with_children(monkeypatch):
    """5 GiB for the program. A new process holds little, one after a season still holds the career it has left."""
    monkeypatch.setattr(load_readers, "other_helpers", list)
    monkeypatch.setattr(inspection_budget, "_cpu_budget", lambda: 4)
    monkeypatch.delenv("SQUASH_GEN2_MAX_READERS", raising=False)
    for held, expected in ((300, 3), (1200, 3), (2300, 2), (3000, 1), (3073, 0)):
        monkeypatch.setattr(load_readers, "held_mib", lambda held=held: held)
        monkeypatch.setattr(inspection_budget, "_available", lambda held=held: (5120 - held) * 1024**2)
        assert load_readers._children() == expected


def test_a_known_event_is_read_without_its_other_matches(career, monkeypatch):
    """Only where a Saved decision is repeated, and only from the canonical form of a slot."""
    rt, _, _ = career
    slot = '{"accepted":[{"audit_reason":"","match_id":"a"},{"audit_reason":"","match_id":"b"}],"authorities":[]}'
    odd = json.dumps(json.loads(slot))
    texts = {rt.store.put_blob(text): text for text in (slot, odd)}
    for digest, text in texts.items():
        part, whole = history_lookup._validated_event(rt, digest, {"b"})
        assert whole == (text == odd) and json.loads(part)["accepted"][-1]["match_id"] == "b"
        assert len(json.loads(part)["accepted"]) == (2 if whole else 1)
        assert history_lookup._validated_event(rt, digest, {"b", "missing"}) == (text, True)


def test_what_was_left_out_of_a_known_event_is_not_forgotten(career, monkeypatch):
    rt, _, _ = career
    monkeypatch.setenv("SQUASH_GEN2_ARCHIVE_READERS", "0")
    monkeypatch.setattr(history_lookup, "_hinted_event_model", lambda _: None)  # a stand-in slot
    names = [_name("SHARED", 0), _name("SHARED", FINAL)]
    slot = json.dumps({
        "accepted": [{"audit_reason": "", "match_id": name} for name in names],
        "authorities": [], "records": [[name, "branch"] for name in names],
    }, separators=(",", ":"))
    digest = rt.store.put_blob(slot)
    rt.closed["cp.events"].append(rt.store, [digest], ["match:" + names[1]], start=rt.closed["cp.events"].base)

    def model(doc):  # like the real one: only what the text still holds
        def decode(text):
            event = select_model(doc).model_validate_json(text)
            left = {row["match_id"] for row in json.loads(text)["accepted"]}
            event.accepted = tuple(match for match in event.accepted if match.match_id in left)
            return event
        return SimpleNamespace(model_validate_json=decode)

    for _ in range(2):  # the second time without the other match
        (match,) = history_lookup.grouped_matches(rt, names[1:], model, named_only=True)
        assert match.match_id == names[1]
        assert rt.store.archive_facts.wanted_in_event(rt, model, digest, set(names)) == set(names)


def test_a_repeated_event_never_gives_its_answer_to_another(career, monkeypatch):
    rt, _, _ = career
    monkeypatch.setenv("SQUASH_GEN2_ARCHIVE_READERS", "0")
    texts = [json.dumps({"schema_version": "fixture", "records": [[name, "branch"]]}) for name in "abc"]
    first, second, third = map(rt.store.put_blob, texts)
    seq = rt.closed["cp.events"]
    seq.append(rt.store, [first, first, second, third], ["match:a", "x", "match:b", "match:c"], start=seq.base)
    (match,) = history_lookup.grouped_matches(rt, ("c",), select_model, named_only=True)
    facts = rt.store.archive_facts
    assert match.match_id == "c"
    assert [facts.wanted_in_event(rt, select_model, d, set("abc")) for d in (first, second, third)] == [{"a"}, {"b"}, {"c"}]


def test_a_child_gives_no_answer_about_another_file(career, monkeypatch):
    rt, digests, _ = career
    store = SimpleNamespace(read_trace=None, assert_same_file=lambda: None)

    def validated(source, store, digest):
        store.read_trace[digest] = b"packed"
        return ("m",), frozenset({"cup"})

    monkeypatch.setattr(archive_workers, "validated_event", validated)
    monkeypatch.setattr(load_readers, "_store", store)
    assert load_readers._validated("d") == (("m",), b"packed", frozenset({"cup"}))

    def replaced():
        raise G2IntegrityError("The career file was replaced")

    store.assert_same_file = replaced
    assert load_readers._validated("d") is None
