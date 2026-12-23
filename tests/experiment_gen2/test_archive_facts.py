"""A remembered validation may only spare the decoding of texts that hold nothing wanted."""
import json
from types import SimpleNamespace

import pytest

from beta_engine.domain.tournaments.calendar_tour import CalendarTourReceipt
from beta_engine.experiment_gen2 import archive_facts, archive_workers, history_lookup
from beta_engine.experiment_gen2 import native_finals_admission as admission
from beta_engine.experiment_gen2.l5store import ClosedSeq, L5Store
from beta_engine.experiment_gen2.ledger import G2IntegrityError
from tests.experiment_gen2.test_grouped_finals_match_history import archive, select_model  # noqa: F401


@pytest.fixture
def decoded(archive, monkeypatch):  # noqa: F811
    """Match IDs of every event that is strictly decoded, with the memo switched on."""
    monkeypatch.setenv(archive_facts.FLAG, "1")
    seen, original = [], history_lookup._accepted

    def accepted(rt, text, model):
        matches = original(rt, text, model)
        seen.extend(match.match_id for match in matches)
        return matches

    monkeypatch.setattr(history_lookup, "_accepted", accepted)
    return seen


def _ids(rt, *ids):
    return [match.match_id for match in history_lookup.grouped_matches(rt, ids, select_model)]


def test_second_lookup_decodes_only_the_wanted_events_again(archive, decoded):  # noqa: F811
    rt, append = archive
    append([(f"m{n}", "branch") for n in range(8)])
    assert _ids(rt, "m5", "m2") == ["m5", "m2"]
    assert decoded == [f"m{n}" for n in range(6)]
    decoded.clear()
    reads = rt.counters.blobs_read
    assert _ids(rt, "m5", "m2") == ["m5", "m2"]
    assert decoded == ["m2", "m5"]
    assert rt.counters.blobs_read - reads >= 6  # every row is still read and authenticated
    decoded.clear()
    # A wanted match behind the known events is found by the same decoder.
    assert _ids(rt, "m7") == ["m7"] and decoded == ["m6", "m7"]


@pytest.mark.parametrize("damage", ["UPDATE l5_blobs SET body=x'00' WHERE digest=?",
                                    "DELETE FROM l5_blobs WHERE digest=?"])
def test_known_event_whose_row_is_damaged_still_fails(archive, decoded, damage):  # noqa: F811
    rt, append = archive
    digests = append([(f"m{n}", "branch") for n in range(4)])
    assert _ids(rt, "m3") == ["m3"]
    rt.store.db.execute(damage, (digests[1],))
    with pytest.raises(G2IntegrityError):
        _ids(rt, "m3")


def test_a_failed_validation_is_never_remembered(archive, decoded, monkeypatch):  # noqa: F811
    rt, append = archive
    append([(f"m{n}", "branch") for n in range(4)])

    def refuse(rt, text, model, original=history_lookup._accepted):
        if '"m1"' in text:
            raise ValueError("invalid event")
        return original(rt, text, model)

    monkeypatch.setattr(history_lookup, "_accepted", refuse)
    for _ in range(2):
        with pytest.raises(ValueError, match="invalid event"):
            _ids(rt, "m3")


def test_facts_belong_to_one_owner_and_one_open_store(archive, decoded):  # noqa: F811
    rt, append = archive
    append([(f"m{n}", "branch") for n in range(3)])
    assert _ids(rt, "m2") == ["m2"]
    decoded.clear()
    rt.branch_id = "another"
    with pytest.raises(G2IntegrityError, match="another Run or Branch"):
        _ids(rt, "m2")
    rt.branch_id = "branch"
    other = L5Store.inspection_reader(rt.store.path, rt.store.run_id, rt.store.file_identity)
    try:
        assert other.archive_facts is None and L5Store.archive_facts is None
    finally:
        other.close()


@pytest.mark.parametrize("change", ["off", "replay"])
def test_memo_is_unused_when_off_or_in_replay(archive, decoded, monkeypatch, change):  # noqa: F811
    rt, append = archive
    append([(f"m{n}", "branch") for n in range(3)])
    if change == "off":
        monkeypatch.delenv(archive_facts.FLAG)
    else:
        rt._replay = True
    for _ in range(2):
        decoded.clear()
        assert _ids(rt, "m2") == ["m2"] and decoded == ["m0", "m1", "m2"]
    assert rt.store.archive_facts is None


def test_verify_decodes_everything_and_rejects_another_answer(archive, decoded, monkeypatch):  # noqa: F811
    rt, append = archive
    digests = append([(f"m{n}", "branch") for n in range(3)])
    monkeypatch.setenv(archive_facts.FLAG, "verify")
    for _ in range(2):
        decoded.clear()
        assert _ids(rt, "m2") == ["m2"] and decoded == ["m0", "m1", "m2"]
    facts = rt.store.archive_facts._facts
    facts[digests[0]] = facts[digests[0]]._replace(match_ids=frozenset())
    with pytest.raises(G2IntegrityError, match="another answer"):
        _ids(rt, "m2")


def test_answers_of_children_are_remembered(archive, decoded, monkeypatch):  # noqa: F811
    rt, append = archive
    append([(f"m{n}", "branch") for n in range(5)])
    asked = []

    class Children:
        def __init__(self, groups, skip):
            self.groups, self.skip = groups, skip

        def __enter__(self):
            return self

        def __exit__(self, *_):
            pass

        def __call__(self, group, index):
            asked.append(index)
            return None if index == 4 else (f"m{index}",)

    monkeypatch.setattr(archive_workers, "absent_events", lambda rt, groups, model, skip: Children(groups, skip))
    assert _ids(rt, "m4") == ["m4"] and asked == [0, 1, 2, 3, 4] and decoded == ["m4"]
    asked.clear()
    assert _ids(rt, "m4") == ["m4"] and asked == [4]


@pytest.fixture
def receipts(archive, monkeypatch):  # noqa: F811
    monkeypatch.setenv(archive_facts.FLAG, "1")
    rt, _ = archive
    rt.closed["tour.receipts"] = seq = ClosedSeq("tour.receipts")
    rt.signed = SimpleNamespace(receipts=())

    def append(*rows):
        texts = [json.dumps({"command_id": cid, "request": {}, "result": result}) for cid, result in rows]
        digests = [rt.store.put_blob(text) for text in texts]
        seq.append(rt.store, digests, ["cmd:" + cid for cid, _ in rows], start=seq.base)
        return digests

    seen = []

    class Model:
        @staticmethod
        def model_validate_json(text):
            receipt = CalendarTourReceipt.model_validate_json(text)
            seen.append(receipt.command_id)
            return receipt

    monkeypatch.setattr(admission, "CalendarTourReceipt", Model)
    return rt, append, seen, Model


def test_receipts_are_decoded_once_unless_wanted(receipts):
    rt, append, seen, model = receipts
    append(("a", {}), ("b", {"completed_editions": {"E1": {"n": 1}}}), ("c", {"entry": {"big": [1]}}),
           ("d", {"completed_editions": {"E2": {"n": 2}}}))
    assert admission._terminal_receipts(rt, {"E1"}) == {"E1": {"n": 1}}
    assert seen == ["a", "b", "c", "d"]
    seen.clear()
    assert [r.command_id for r in history_lookup.iter_receipts(rt, ("c",), model)] == ["c"]
    assert admission._terminal_receipts(rt, {"E2"}) == {"E2": {"n": 2}}
    assert seen == ["c", "d"]


def test_known_receipts_still_prove_their_directory_and_uniqueness(receipts):
    rt, append, seen, model = receipts
    append(("a", {}), ("b", {"completed_editions": {"E1": {}}}), ("c", {"completed_editions": {"E1": {}}}))
    for _ in range(2):
        with pytest.raises(ValueError, match="Duplicate Finals source completion"):
            admission._terminal_receipts(rt, {"E1"})
        with pytest.raises(ValueError, match="Missing Finals source completions"):
            admission._terminal_receipts(rt, {"E9"})
    # The same known texts below a directory that names another command.
    segment = json.loads(history_lookup.read(rt.sink, rt.closed["tour.receipts"].tail[0]))
    seq = rt.closed["tour.receipts"] = ClosedSeq("tour.receipts")
    seq.append(rt.store, segment["elements"], ["cmd:a", "cmd:b", "cmd:x"], start=0)
    with pytest.raises(G2IntegrityError, match="key differs"):
        list(history_lookup.iter_receipts(rt, ("a",), model))
