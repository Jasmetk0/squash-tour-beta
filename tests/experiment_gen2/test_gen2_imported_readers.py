"""An empty Portable locator table can only affect the scheduling of strict archive reads."""

import zlib

import pytest

from beta_engine.experiment_gen2 import archive_facts, l5store, load_readers
from beta_engine.experiment_gen2.ledger import G2IntegrityError
from tests.experiment_gen2.test_grouped_finals_match_history import archive  # noqa: F401
from tests.experiment_gen2.test_load_readers import (
    EVENTS,
    FINAL,
    _finals,
    _name,
    _settled,
    career,  # noqa: F401
    child,  # noqa: F401
)


@pytest.fixture
def imported(career, monkeypatch):  # noqa: F811
    rt, _, _ = career
    rt.store.db.execute("DELETE FROM l5_index")
    monkeypatch.setattr(load_readers, "reader_limit", lambda **_: 4)
    return career


def test_the_same_validated_finalists_are_returned_without_creating_cache_rows(imported, child):  # noqa: F811
    rt, _, decoded = imported
    before = rt.store.db.total_changes
    with load_readers.load_readers(rt, lambda: ("D1", "D2")):
        assert rt.store.load_readers is not None
        _settled(rt)
        _finals(rt, "D2", "D1")
    assert set(decoded) == {_name("D1", FINAL), _name("D2", FINAL)}
    assert rt.store.db.total_changes == before
    assert not list(rt.store.db.execute("SELECT * FROM l5_index"))
    assert rt.store.load_readers is None and len(child.pools) == 1
    with load_readers.load_readers(rt, lambda: ("D1", "D2")):
        assert rt.store.load_readers is None
        _finals(rt, "D1", "D2")


@pytest.mark.parametrize("frozen", [False, True])
def test_numeric_round_and_two_editions_sharing_a_segment(archive, monkeypatch, frozen):  # noqa: F811
    rt, append = archive
    if frozen:
        monkeypatch.setattr(l5store, "PAGE", 2)
    append([("One:main:R9-N1", "branch"), ("Other:main:R20-N2", "branch")])
    append([("One:main:R10-N1", "branch"), ("Two:more:main:R4-N1", "branch")])
    seq = rt.closed["cp.events"]
    destination = seq.segments(rt.store)[1]
    assert bool(seq.pages) is frozen
    changes = rt.store.db.total_changes
    assert load_readers._unindexed_hints(rt, {"One", "Two:more"}) == {
        destination: {"One:main:R10-N1", "Two:more:main:R4-N1"},
    }
    assert changes == rt.store.db.total_changes


@pytest.mark.parametrize("variant", ["none", "limit", "replay", "verify", "off", "indexed", "partial", "poison"])
def test_no_extra_scan_in_other_modes(imported, child, monkeypatch, variant):  # noqa: F811
    rt, _, _ = imported
    editions = ("D1", "D2")
    if variant == "none":
        editions = ()
    elif variant == "limit":
        monkeypatch.setattr(load_readers, "reader_limit", lambda **_: 1)
    elif variant == "replay":
        rt._replay = True
    elif variant == "verify":
        monkeypatch.setenv(archive_facts.FLAG, "verify")
    elif variant == "off":
        monkeypatch.setenv("SQUASH_GEN2_ARCHIVE_READERS", "0")
    else:
        first = rt.closed["cp.events"].segments(rt.store)[0]
        if variant == "indexed":
            rt.store.index_put([("match", _name("D1", FINAL), first, 0)])
        elif variant == "partial":
            rt.store.index_put([("match", "Other:main:R4-N2", first, 0)])
        else:
            rt.store.index_put([("match", _name("D1", FINAL), "e" * 64, 0)])

    def forbidden(*args):
        pytest.fail("Extra segment scan")

    monkeypatch.setattr(load_readers, "_unindexed_hints", forbidden)
    with load_readers.load_readers(rt, lambda: editions):
        if variant == "indexed":
            _settled(rt)
        else:
            assert rt.store.load_readers is None
        if variant in ("partial", "poison", "indexed"):
            _finals(rt, "D1", "D2")


@pytest.mark.parametrize("mode", ["repacked", "before", "after", "later"])
def test_a_hint_never_proves_the_actual_stored_row(imported, child, mode):  # noqa: F811
    rt, digests, _ = imported
    digest = digests["D2"][-1 if mode == "later" else 3]
    stmt = "UPDATE l5_blobs SET body=? WHERE digest=?"
    if mode in ("before", "later"):
        rt.store.db.execute(stmt, (b"\x00", digest))
    with load_readers.load_readers(rt, lambda: ("D1", "D2")):
        _settled(rt)
        _finals(rt, "D1")
        if mode == "after":
            rt.store.db.execute(stmt, (b"\x00", digest))
        if mode == "repacked":
            replacement = zlib.compress(rt.store.get_utf8_bytes(digest), 1)
            rt.store.db.execute(stmt, (replacement, digest))
        if mode in ("repacked", "later"):
            _finals(rt, "D2")
        else:
            with pytest.raises(G2IntegrityError, match="truncated"):
                _finals(rt, "D2")
    assert rt.store.load_readers is None


@pytest.mark.parametrize("enabled", ["0", "load"])
@pytest.mark.parametrize("case", ["missing", "foreign", "inherited", "wrong-round"])
def test_segment_keys_do_not_prove_presence_or_ownership(
        imported, archive, child, monkeypatch, enabled, case):  # noqa: F811
    rt, _, _ = imported
    monkeypatch.setenv("SQUASH_GEN2_ARCHIVE_READERS", enabled)
    rt.pointer_id = "child"
    _, append = archive
    records = [(_name("D3", n), rt.branch_id) for n in range(EVENTS)]
    keys = ["match:" + mid for mid, _ in records]
    if case == "missing":
        records[FINAL] = ("other:main:R27-N1", rt.branch_id)
    if case == "foreign":
        # A match owned by the pointer instead of the sporting owner is foreign.
        records[FINAL] = (_name("D3", FINAL), rt.pointer_id)
    if case == "wrong-round":
        keys.append("match:D3:main:R1000-N1")
    append(records, keys=keys)
    with load_readers.load_readers(rt, lambda: ("D3",)):
        if enabled == "load":
            _settled(rt)
        else:
            assert rt.store.load_readers is None
        if case == "missing":
            with pytest.raises(KeyError):
                _finals(rt, "D3")
        elif case == "foreign":
            with pytest.raises(G2IntegrityError, match="another Run or Branch"):
                _finals(rt, "D3")
        else:
            _finals(rt, "D3")
    assert rt.store.load_readers is None
    assert not list(rt.store.db.execute("SELECT * FROM l5_index"))


def test_lost_worker_repeats_validation_in_the_parent(imported, child):  # noqa: F811
    rt, _, decoded = imported

    def fail(_):
        raise OSError("no reader")

    child.validated = fail
    with load_readers.load_readers(rt, lambda: ("D1",)):
        _settled(rt)
        _finals(rt, "D1")
    assert decoded == [_name("D1", n) for n in range(FINAL + 1)]
