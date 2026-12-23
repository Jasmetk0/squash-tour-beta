"""Finals may leave unneeded archived events undecoded, never unauthenticated."""
import json

import pytest

from beta_engine.experiment_gen2 import archive_facts, history_lookup
from beta_engine.experiment_gen2.l5store import ClosedSeq
from beta_engine.experiment_gen2.ledger import G2IntegrityError
from tests.experiment_gen2.test_archive_workers import _fill, readers  # noqa: F401
from tests.experiment_gen2.test_grouped_finals_match_history import archive, select_model  # noqa: F401


@pytest.fixture
def decoded(archive, monkeypatch):  # noqa: F811
    monkeypatch.setenv(history_lookup.DIRECT_FLAG, "1")
    seen, original = [], history_lookup._accepted

    def accepted(rt, text, model):
        seen.extend(mid for mid, _ in json.loads(text)["records"])
        return original(rt, text, model)

    monkeypatch.setattr(history_lookup, "_accepted", accepted)
    return seen


def _ids(rt, *ids, model=select_model):
    return [match.match_id for match in history_lookup.grouped_matches(rt, ids, model)]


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
            if '"m1"' in text:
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
    text = json.dumps({"schema_version": "fixture", "records": [[mid, "branch"]]})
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
