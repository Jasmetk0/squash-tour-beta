"""A remembered validation may only spare the decoding of texts that hold nothing wanted."""
import json
from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace

import pytest

from beta_engine.domain.tournaments.calendar_tour import CalendarTourReceipt
from beta_engine.experiment_gen2 import archive_facts, archive_workers, history_lookup
from beta_engine.experiment_gen2 import native_finals_admission as admission
from beta_engine.experiment_gen2.l5store import ClosedSeq, L5Store
from beta_engine.experiment_gen2.ledger import G2IntegrityError
from tests.experiment_gen2.test_archive_workers import _fill, readers  # noqa: F401
from tests.experiment_gen2.test_grouped_finals_match_history import archive, select_model  # noqa: F401

DAMAGE = pytest.mark.parametrize("damage", ["UPDATE l5_blobs SET body=x'00' WHERE digest=?",
                                            "DELETE FROM l5_blobs WHERE digest=?"])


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
    digests = set(append([(f"m{n}", "branch") for n in range(8)])[:6])
    assert _ids(rt, "m5", "m2") == ["m5", "m2"]
    assert decoded == [f"m{n}" for n in range(6)]
    decoded.clear()
    counters = rt.store.counters
    reads = counters.blobs_read + counters.blob_exact_reuses
    assert _ids(rt, "m5", "m2") == ["m5", "m2"]
    assert decoded == ["m2", "m5"]
    # Every row is still read, and is equal to the bytes that were authenticated.
    rt.store.read_trace = {}
    decoded.clear()
    assert _ids(rt, "m5", "m2") == ["m5", "m2"] and digests <= rt.store.read_trace.keys()
    rt.store.read_trace = None
    assert counters.blobs_read + counters.blob_exact_reuses - reads >= 6
    decoded.clear()
    # A wanted match behind the known events is found by the same decoder.
    assert _ids(rt, "m7") == ["m7"] and decoded == ["m6", "m7"]


@DAMAGE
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
    facts, wanted = rt.store.archive_facts, {"m2"}
    first = next(digest for _, digest in facts._facts)
    assert facts.event_without(rt, select_model, first, wanted)
    assert not facts.event_without(rt, lambda _: None, first, wanted)
    for name in ("branch_id", "run_id"):
        original = getattr(rt, name)
        setattr(rt, name, "another")
        assert not facts.event_without(rt, select_model, first, wanted)
        with pytest.raises(G2IntegrityError, match="another Run or Branch"):
            _ids(rt, "m2")
        setattr(rt, name, original)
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
    key = (select_model, digests[0])
    facts[key] = facts[key]._replace(match_ids=frozenset())
    with pytest.raises(G2IntegrityError, match="another answer"):
        _ids(rt, "m2")


@pytest.fixture
def children(readers, monkeypatch):  # noqa: F811
    """Digests given to a child, and how many pools were started."""
    asked, pools, original = [], [], archive_workers._match_ids

    def match_ids(source, digest):
        asked.append(digest)
        return original(source, digest)

    def pool(max_workers, **_):
        pools.append(max_workers)
        return ThreadPoolExecutor(max_workers)

    monkeypatch.setattr(archive_workers, "_match_ids", match_ids)
    monkeypatch.setattr(archive_workers, "ProcessPoolExecutor", pool)
    return asked, pools


def test_answers_of_children_are_remembered(archive, decoded, children):  # noqa: F811
    rt, append = archive
    first, second = _fill(append)
    asked, pools = children
    assert _ids(rt, "a20", "b4") == ["a20", "b4"]
    assert set(first[:21]) <= set(asked) and len(pools) == 1
    asked.clear()
    decoded.clear()
    # Known events that hold the wanted matches do not start a child again.
    assert _ids(rt, "a20", "b4") == ["a20", "b4"]
    assert not asked and len(pools) == 1 and decoded == ["a20", "b4"]
    # A partly known group asks only for the unknown rest.
    assert _ids(rt, "b21") == ["b21"]
    assert len(pools) == 2 and asked and not set(asked) & set(second[:5])


@DAMAGE
def test_known_event_whose_row_is_damaged_still_fails_with_children(archive, decoded, children, damage):  # noqa: F811
    rt, append = archive
    _, second = _fill(append)
    assert _ids(rt, "a20", "b4") == ["a20", "b4"]
    rt.store.db.execute(damage, (second[1],))
    with pytest.raises(G2IntegrityError):
        _ids(rt, "b21")  # starts children for the rest of a known group
    assert len(children[1]) == 2


def test_verify_compares_the_answers_of_children(archive, decoded, children, monkeypatch):  # noqa: F811
    rt, append = archive
    first, _ = _fill(append)
    monkeypatch.setenv(archive_facts.FLAG, "verify")
    assert _ids(rt, "a20") == _ids(rt, "a20") == ["a20"] and len(children[1]) == 2
    facts, key = rt.store.archive_facts._facts, (select_model, first[3])
    facts[key] = facts[key]._replace(match_ids=frozenset({"x"}))
    with pytest.raises(G2IntegrityError, match="another answer"):
        _ids(rt, "a20")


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

    def counted(original):
        class Model:
            @staticmethod
            def model_validate_json(text):
                receipt = original.model_validate_json(text)
                seen.append(receipt.command_id)
                return receipt
        return Model

    model = counted(CalendarTourReceipt)
    monkeypatch.setattr(admission, "CalendarTourReceipt", model)
    monkeypatch.setattr(admission, "_ReceiptCompletions", counted(admission._ReceiptCompletions))
    return rt, append, seen, model


ROW = '{"command_id":"a","request":%s,"result":%s}'


@pytest.mark.parametrize("text", [
    ROW % ("{}", "{}"),
    ROW % ('{"x":[1,2.5,null,{"y":"\\u00e9"}]}', '{"entry":{"big":[1]},"completed_editions":{"E1":{"n":[1,{"m":2}]}}}'),
    ROW % ("{}", '{"completed_editions":{"E1":1,"E1":2}}'),
    ROW % ("{}", '{"completed_editions":{"E1":1},"completed_editions":{"E2":2}}'),
    ROW % ("{}", '{"completed_editions":null}'),
    ROW % ("{}", '{"completed_editions":["E1"]}'),
    ROW % ('{"n":' + "9" * 400 + "}", '{"n":-0.0}'),
    ROW % ('{"n":NaN}', '{"n":Infinity}'),
    ROW % ("{}", '{"x":' + "[" * 150 + "]" * 150 + "}"),
    ROW % ("{}", '{"x":' + "[" * 300 + "]" * 300 + "}"),
    ROW % ("[]", "{}"), ROW % ("null", "{}"), ROW % ("{}", "[]"), ROW % ('"{}"', "{}"), ROW % ("{}", "1"),
    ROW % ('{"x":01}', "{}"), ROW % ('{"x":1,}', "{}"), ROW % ('{"x":tru}', "{}"), ROW % ('{"x":"\\ud800"}', "{}"),
    ROW % ('{"x":"\n"}', "{}"), ROW % ("{}", '{"x":"\\q"}'), ROW % ("{}", '{"x":1') , ROW % ("{}", "{}") + " x",
    ROW % ("{1:2}", "{}"),
    '{"command_id":1,"request":{},"result":{}}', '{"command_id":"a","request":{}}',
    '{"command_id":"a","request":{},"result":{},"more":1}',
    '{"command_id":"a","request":[],"request":{},"result":{}}',
    '{"command_id":"a","command_id":"b","request":{},"result":{}}',
    "[]", "", "null",
])
def test_completions_accept_exactly_the_texts_of_a_receipt(text):
    try:
        whole = CalendarTourReceipt.model_validate_json(text)
    except ValueError:
        with pytest.raises(ValueError):
            admission._ReceiptCompletions.model_validate_json(text)
        return
    part = admission._ReceiptCompletions.model_validate_json(text)
    assert part.command_id == whole.command_id
    assert part.result.completed_editions == whole.result.get("completed_editions", {})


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


@DAMAGE
def test_known_receipt_whose_row_is_damaged_still_fails(receipts, damage):
    rt, append, _, model = receipts
    digests = append(("a", {}), ("b", {"completed_editions": {"E1": {"n": 1}}}), ("c", {}))
    assert admission._terminal_receipts(rt, {"E1"}) == {"E1": {"n": 1}}
    rt.store.db.execute(damage, (digests[0],))
    with pytest.raises(G2IntegrityError):
        admission._terminal_receipts(rt, {"E1"})
    with pytest.raises(G2IntegrityError):
        list(history_lookup.iter_receipts(rt, ("c",), model))


def test_verify_decodes_and_compares_receipts(receipts, monkeypatch):
    rt, append, seen, model = receipts
    monkeypatch.setenv(archive_facts.FLAG, "verify")
    (digest,) = append(("a", {}))
    for _ in range(2):
        assert admission._terminal_receipts(rt, set()) == {}
    assert seen == ["a", "a"]
    facts = rt.store.archive_facts._facts
    facts[model, digest] = facts[model, digest]._replace(command_id="other")
    with pytest.raises(G2IntegrityError, match="another answer"):
        admission._terminal_receipts(rt, set())
