"""Finals may leave unneeded archived events undecoded, never unauthenticated."""
import json

import pytest

from beta_engine.experiment_gen2 import archive_facts, history_lookup
from beta_engine.experiment_gen2.l5store import ClosedSeq
from beta_engine.experiment_gen2.ledger import G2IntegrityError
from tests.experiment_gen2.test_archive_workers import _fill, readers  # noqa: F401
from tests.experiment_gen2.test_grouped_finals_match_history import archive as plain_archive  # noqa: F401
from tests.experiment_gen2.test_grouped_finals_match_history import select_model


def _text(*ids, branch="branch", draw=(), **dumps):
    """A canonical event: its own matches with their field, and a draw that only lists IDs."""
    return json.dumps({"draw": list(draw), "matches": [{"match_id": mid} for mid in ids],
                       "records": [[mid, branch] for mid in ids], "schema_version": "fixture"},
                      separators=(",", ":"), **{"ensure_ascii": False, **dumps})


@pytest.fixture
def archive(plain_archive):
    rt, _ = plain_archive

    def append(records, keys=None):
        every = [mid for mid, _ in records]
        digests = [rt.store.put_blob(_text(mid, branch=branch, draw=every)) for mid, branch in records]
        seq = rt.closed["cp.events"]
        seq.append(rt.store, digests, keys or ["match:" + mid for mid in every], start=seq.base)
        return digests

    return rt, append


@pytest.fixture
def decoded(archive, monkeypatch):  # noqa: F811
    monkeypatch.setenv(history_lookup.DIRECT_FLAG, "1")
    seen, original = [], history_lookup._accepted

    def accepted(rt, text, model):
        seen.extend(mid for mid, _ in json.loads(text)["records"])
        return original(rt, text, model)

    monkeypatch.setattr(history_lookup, "_accepted", accepted)
    return seen


def _ids(rt, *ids, model=select_model, named_only=True):
    matches = history_lookup.grouped_matches(rt, ids, model, named_only=named_only)
    return [match.match_id for match in matches]


@pytest.mark.parametrize("facts", ["0", "1", "verify"])
def test_only_named_events_are_decoded_but_every_row_is_read(archive, decoded, monkeypatch, facts):  # noqa: F811
    monkeypatch.setenv(archive_facts.FLAG, facts)
    rt, append = archive
    append([(f"m{n}", "branch") for n in range(12)])
    reads = rt.counters.blobs_read
    for _ in range(2):
        decoded.clear()
        assert _ids(rt, "m10", "m1") == ["m10", "m1"] and decoded == ["m1", "m10"]
    assert rt.counters.blobs_read - reads >= 2 * 11


@pytest.mark.parametrize("damage", ["UPDATE l5_blobs SET body=x'00' WHERE digest=?",
                                    "DELETE FROM l5_blobs WHERE digest=?"])
def test_a_damaged_unneeded_row_still_stops_the_opening(archive, decoded, damage):  # noqa: F811
    rt, append = archive
    digests = append([(f"m{n}", "branch") for n in range(5)])
    assert _ids(rt, "m4") == ["m4"]
    rt.store.db.execute(damage, (digests[2],))
    with pytest.raises(G2IntegrityError):
        _ids(rt, "m4")


def _refusing(doc):
    """A model that rejects the authenticated content of m1."""
    class Model:
        @staticmethod
        def model_validate_json(text):
            if '"match_id":"m1"' in text:
                raise ValueError("invalid event")
            return select_model(doc).model_validate_json(text)
    return Model


@pytest.mark.parametrize("mode, noticed", [("0", True), ("verify", True), ("1", False)])
def test_what_the_switch_gives_up_and_who_still_notices_it(archive, decoded, monkeypatch, mode, noticed):  # noqa: F811
    monkeypatch.setenv(history_lookup.DIRECT_FLAG, mode)
    rt, append = archive
    append([(f"m{n}", "branch") for n in range(4)])
    if noticed:
        with pytest.raises(ValueError, match="invalid event"):
            _ids(rt, "m3", model=_refusing)
    else:
        assert _ids(rt, "m3", model=_refusing) == ["m3"]
    # The event itself is validated whenever it is needed, and a Replay ignores the switch.
    with pytest.raises(ValueError, match="invalid event"):
        _ids(rt, "m1", model=_refusing)
    with pytest.raises(ValueError, match="invalid event"):
        history_lookup.closed_match(rt, "m1", _refusing)
    rt._replay = True
    rt.match_detail = lambda mid: history_lookup.closed_match(rt, mid, _refusing)
    with pytest.raises(ValueError, match="invalid event"):
        _ids(rt, "m3", model=_refusing)


def test_a_live_decision_still_decodes_every_event(archive, decoded):  # noqa: F811
    rt, append = archive
    append([(f"m{n}", "branch") for n in range(4)])
    assert _ids(rt, "m3", named_only=False) == ["m3"] and decoded == ["m0", "m1", "m2", "m3"]


@pytest.mark.parametrize("historical", [False, True])
def test_only_a_repeated_saved_admission_may_ask_for_named_events(monkeypatch, historical):
    from types import SimpleNamespace

    from beta_engine.experiment_gen2 import fax_finals_race

    asked = []
    rt = SimpleNamespace(grouped_match_details=lambda ids, named_only: asked.append((tuple(ids), named_only)) or ("match",))
    monkeypatch.setattr(fax_finals_race, "checked_champion", lambda rt, ref, match: (ref.match_id, match))
    result = fax_finals_race.checked_champions(rt, [SimpleNamespace(match_id="m")], named_only=historical)
    assert result == (("m", "match"),) and asked == [(("m",), historical)]


def test_a_mere_reference_and_a_second_copy_do_not_change_the_answer(archive, decoded, monkeypatch):  # noqa: F811
    rt, _ = archive
    reference = _text("a")[:-1] + ',"source":{"match_id":"w"}}'
    texts = [reference, _text("b", draw=["w"]), _text("w"), _text("w", "z")]
    seq = rt.closed["cp.events"] = ClosedSeq("cp.events")
    seq.append(rt.store, [rt.store.put_blob(text) for text in texts],
               ["match:a", "match:b", "match:w", "match:z"], start=0)
    assert _ids(rt, "w") == ["w"] and decoded == ["a", "w"]


def test_one_group_falls_back_and_the_others_do_not(archive, decoded):  # noqa: F811
    rt, append = archive
    append([(f"m{n}", "branch") for n in range(3)])
    seq = rt.closed["cp.events"]
    text = _text("\u00e9", ensure_ascii=True)
    seq.append(rt.store, [rt.store.put_blob(text)], ["match:\u00e9"], start=seq.base)
    assert _ids(rt, "\u00e9", "m2") == ["\u00e9", "m2"] and decoded == ["m2", "\u00e9"]


def test_a_needed_event_of_another_owner_is_rejected(archive, decoded):  # noqa: F811
    rt, append = archive
    append([("m0", "branch"), ("m1", "foreign")])
    with pytest.raises(G2IntegrityError, match="another Run or Branch"):
        _ids(rt, "m1")


def test_a_match_missing_from_its_events_fails_as_in_the_complete_pass(archive, decoded, monkeypatch):  # noqa: F811
    rt, append = archive
    append([("m0", "branch"), ("m1", "branch")], keys=["match:m0", "match:absent"])
    for mode in ("0", "1"):
        monkeypatch.setenv(history_lookup.DIRECT_FLAG, mode)
        decoded.clear()
        with pytest.raises(KeyError) as failure:
            _ids(rt, "m0", "absent")
        assert failure.value.args == ("absent",) and decoded[-2:] == ["m0", "m1"]


def test_an_unusual_spelling_falls_back_to_the_complete_pass(archive, decoded, monkeypatch):  # noqa: F811
    rt, _ = archive
    mid = "m\u00e9"
    text = _text(mid, ensure_ascii=True)
    assert mid not in text
    seq = rt.closed["cp.events"] = ClosedSeq("cp.events")
    seq.append(rt.store, [rt.store.put_blob(text)], ["match:" + mid], start=0)
    assert _ids(rt, mid) == [mid]
    monkeypatch.setenv(history_lookup.DIRECT_FLAG, "verify")
    with pytest.raises(G2IntegrityError, match="does not name"):
        _ids(rt, mid)


def test_no_child_process_is_started(archive, decoded, readers, monkeypatch):  # noqa: F811
    from beta_engine.experiment_gen2 import archive_workers

    rt, append = archive
    _fill(append)
    monkeypatch.setattr(archive_workers, "ProcessPoolExecutor", lambda **_: pytest.fail("started a child"))
    assert _ids(rt, "a20", "b3") == ["a20", "b3"] and decoded == ["a20", "b3"]
