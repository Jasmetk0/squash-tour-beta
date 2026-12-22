"""Children may only prove that a valid archived event is irrelevant, never supply data."""
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures.process import BrokenProcessPool

import pytest

from beta_engine.experiment_gen2 import archive_workers, history_lookup, runtime_l5
from beta_engine.experiment_gen2.ledger import G2IntegrityError
from tests.experiment_gen2.test_grouped_finals_match_history import (  # noqa: F401
    archive,
    select_model,
)

EVENTS = archive_workers.MIN_EVENTS + 6


@pytest.fixture
def readers(monkeypatch):
    """The production path over stand-in models, with threads in place of processes."""
    monkeypatch.setenv("SQUASH_GEN2_ARCHIVE_READERS", "1")
    monkeypatch.setattr(runtime_l5, "_event_model", select_model)
    monkeypatch.setattr(archive_workers, "reader_limit", lambda **_: 2)
    monkeypatch.setattr(archive_workers, "ProcessPoolExecutor",
                        lambda max_workers, mp_context: ThreadPoolExecutor(max_workers))


@pytest.fixture
def parent_reads(archive, monkeypatch):  # noqa: F811
    """Events that the parent itself reads, as opposed to its children."""
    texts, original, parent = [], history_lookup.read, archive[0].sink

    def read(sink, digest):
        text = original(sink, digest)
        if sink is parent and '"records"' in text:
            texts.append(text)
        return text

    monkeypatch.setattr(history_lookup, "read", read)
    return texts


def _fill(append):
    first = append([(f"a{n}", "branch") for n in range(EVENTS)])
    second = append([(f"b{n}", "branch") for n in range(EVENTS)])
    return first, second


def test_parent_decodes_only_the_events_that_hold_a_wanted_match(archive, readers, parent_reads):  # noqa: F811
    rt, append = archive
    _fill(append)
    ids = ("b3", f"a{EVENTS - 1}", "a2")
    assert [m.match_id for m in history_lookup.grouped_matches(rt, ids, select_model)] == list(ids)
    assert len(parent_reads) == 3


def test_failures_are_the_serial_ones_at_the_same_position(archive, readers):  # noqa: F811
    rt, append = archive
    first, _ = _fill(append)
    rt.store.db.execute("UPDATE l5_blobs SET body=? WHERE digest=?", (b"bad", first[9]))
    # An event after the last wanted one is not part of this lookup.
    assert history_lookup.grouped_matches(rt, ("a8",), select_model)[0].match_id == "a8"
    with pytest.raises(G2IntegrityError, match="inflate"):
        history_lookup.grouped_matches(rt, ("a20",), select_model)


@pytest.mark.parametrize("failure", [BrokenProcessPool("killed"), OSError("no memory"), RuntimeError("odd")])
def test_a_lost_child_leaves_the_whole_validation_to_the_parent(archive, readers, parent_reads, monkeypatch, failure):  # noqa: F811
    rt, append = archive
    _fill(append)

    def lost(*_):
        raise failure

    monkeypatch.setattr(archive_workers, "_absent", lost)
    assert history_lookup.grouped_matches(rt, ("a20",), select_model)[0].match_id == "a20"
    assert len(parent_reads) == 21


def test_only_a_literal_true_verdict_skips_an_event(archive, readers, monkeypatch):  # noqa: F811
    rt, append = archive
    _fill(append)
    monkeypatch.setattr(archive_workers, "_absent", lambda _, digests, __: ("yes",) * len(digests))
    assert history_lookup.grouped_matches(rt, ("a20",), select_model)[0].match_id == "a20"


def test_off_by_default_and_for_short_histories(archive, readers, monkeypatch):  # noqa: F811
    rt, append = archive
    first, _ = _fill(append)
    groups = [(tuple(first), {"a1"})]
    assert archive_workers.absent_events(rt, groups, select_model) is not None
    assert archive_workers.absent_events(rt, [(tuple(first[:5]), {"a1"})], select_model) is None
    assert archive_workers.absent_events(rt, groups, lambda _: None) is None
    monkeypatch.delenv("SQUASH_GEN2_ARCHIVE_READERS")
    assert archive_workers.absent_events(rt, groups, select_model) is None


def test_a_real_child_process_never_confirms_an_invalid_event(archive, monkeypatch):  # noqa: F811
    monkeypatch.setenv("SQUASH_GEN2_ARCHIVE_READERS", "1")
    monkeypatch.setattr(archive_workers, "reader_limit", lambda **_: 2)
    rt, append = archive
    first, _ = _fill(append)
    with archive_workers.absent_events(rt, [(tuple(first), {"a99"})], runtime_l5._event_model) as absent:
        assert absent.pool is not None
        assert not any(absent(0, index) for index in range(len(first)))
        assert absent.pool is not None  # it answered, it was not lost
