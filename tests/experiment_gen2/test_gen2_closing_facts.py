"""Events that this process closed itself: only the wanted ones are decoded again, every row is still proven."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace
from unittest.mock import patch

import pytest

from beta_engine.experiment_gen2 import archive_facts, finals_ahead, history_lookup, runtime_l5
from beta_engine.experiment_gen2.ledger import G2IntegrityError
from tests.experiment_gen2.test_gen2_finals_ahead import (  # noqa: F401
    Child, _ids, _segment, archive, career, select_model,
)


def _closed(rt, append, edition, *, count=5, branch="branch", matches=None):
    """What a transition does: the text goes to the archive and the model that made it is still here."""
    digests = _segment(rt, append, edition, count)
    events = [SimpleNamespace(run_id="run", branch_id=branch, accepted=(SimpleNamespace(match_id=mid),))
              for mid in matches or [f"{edition}:m{n}" for n in range(count)]]
    archive_facts.learn_closed_events(rt, runtime_l5._event_model, events, digests)
    return digests


@pytest.fixture
def closing(career, monkeypatch):  # noqa: F811
    monkeypatch.setenv(archive_facts.CLOSING_FLAG, "1")
    return career


def test_admission_decodes_only_the_finals_without_any_child(closing):
    rt, append, decoded = closing
    for edition in ("D1", "D2"):
        _closed(rt, append, edition)
        finals_ahead.after_save(rt)
    assert not Child.made and not rt.store.finals_ahead._waiting
    counters = rt.counters
    reads = counters.blobs_read + counters.blob_exact_reuses
    assert _ids(rt, "D2:m4", "D1:m4") == ["D2:m4", "D1:m4"]
    assert sorted(decoded) == ["D1:m4", "D2:m4"]
    assert counters.blobs_read + counters.blob_exact_reuses - reads >= 10


def test_a_child_gets_only_what_an_earlier_process_closed(closing):
    rt, append, decoded = closing
    earlier = _segment(rt, append, "D1")
    _closed(rt, append, "D2")
    finals_ahead.after_save(rt)
    assert [child.digests for child in Child.made] == [earlier]
    assert _ids(rt, "D1:m4", "D2:m4") == ["D1:m4", "D2:m4"] and sorted(decoded) == ["D1:m4", "D2:m4"]


@pytest.mark.parametrize("change", ["off", "facts-off", "replay", "foreign"])
def test_nothing_is_learned_without_permission(closing, monkeypatch, change):
    rt, append, decoded = closing
    monkeypatch.delenv(finals_ahead.FLAG)
    if change == "off":
        monkeypatch.delenv(archive_facts.CLOSING_FLAG)
    elif change == "facts-off":
        monkeypatch.delenv(archive_facts.FLAG)
    rt._replay = change == "replay"
    _closed(rt, append, "D1", branch="other" if change == "foreign" else "branch")
    rt._replay = False
    assert _ids(rt, "D1:m4") == ["D1:m4"]
    assert decoded == [f"D1:m{n}" for n in range(5)]


@pytest.mark.parametrize("damage", ["UPDATE l5_blobs SET body=x'00' WHERE digest=?",
                                    "DELETE FROM l5_blobs WHERE digest=?"])
def test_a_damaged_row_still_fails_admission(closing, damage):
    rt, append, _ = closing
    digests = _closed(rt, append, "D1")
    rt.store.db.execute(damage, (digests[2],))
    with pytest.raises(G2IntegrityError):
        _ids(rt, "D1:m4")


def test_verify_decodes_everything_and_rejects_another_answer(closing, monkeypatch):
    rt, append, decoded = closing
    monkeypatch.setenv(archive_facts.FLAG, "verify")
    _closed(rt, append, "D1")
    assert _ids(rt, "D1:m4") == ["D1:m4"] and len(decoded) == 5
    _closed(rt, append, "D2", matches=["D2:m0", "D2:other", "D2:m2", "D2:m3", "D2:m4"])
    with pytest.raises(G2IntegrityError, match="another answer"):
        _ids(rt, "D2:m4")


def test_a_wanted_event_is_decoded_completely_when_a_saved_decision_is_repeated(closing):
    rt, append, decoded = closing
    digest = rt.store.put_blob(json.dumps(
        {"schema_version": "fixture", "records": [["D1:m0", "branch"], ["D1:m1", "branch"]]}))
    seq = rt.closed["cp.events"]
    seq.append(rt.store, [digest], ["match:D1:m0", "match:D1:m1"], start=seq.base)
    event = SimpleNamespace(run_id="run", branch_id="branch", accepted=[
        SimpleNamespace(match_id="D1:m0"), SimpleNamespace(match_id="D1:m1")])
    archive_facts.learn_closed_events(rt, runtime_l5._event_model, [event], [digest])
    with patch.object(history_lookup, "_validated_event", side_effect=AssertionError("not decoded yet")):
        history_lookup.grouped_matches(rt, ("D1:m1",), runtime_l5._event_model, named_only=True)
    assert decoded == ["D1:m0", "D1:m1"]


def test_the_switch_alone_decides_what_a_child_gets(career, monkeypatch):  # noqa: F811
    rt, append, _ = career
    monkeypatch.delenv(archive_facts.CLOSING_FLAG, raising=False)
    digests = _segment(rt, append, "D1")
    assert _ids(rt, "D1:m2") == ["D1:m2"]  # three events are known from now on
    finals_ahead.after_save(rt)
    assert [child.digests for child in Child.made] == [digests]


def _play(folder, enabled):
    """A real short career through its Finals: what admission decoded, and every fact against its text."""
    from beta_engine.experiment_gen2.l5store import L5Store
    from tools.make_gen2_recovery_depth import generate

    decoded, seen = [], {}
    accepted, grouped, opened, close = (
        history_lookup._accepted, history_lookup.grouped_matches, runtime_l5.L5Runtime.open, L5Store.close)
    inside = []

    def counting(rt, text, model):
        if inside:
            decoded.append(len(text))
        return accepted(rt, text, model)

    def admission(*args, **kwargs):
        inside.append(True)
        try:
            return grouped(*args, **kwargs)
        finally:
            inside.pop()

    def opening(store, *args, **kwargs):
        seen["rt"] = rt = opened(store, *args, **kwargs)
        return rt

    def closed(store):
        rt = seen.pop("rt", None)
        if rt is not None and rt.store is store:
            digests = list(rt.closed["cp.events"].element_digests(rt.sink))
            model = runtime_l5._event_model
            facts = store.archive_facts
            seen["events"] = len(digests)
            seen["with_matches"] = 0
            for digest in digests:
                found = facts._match_ids(rt, model, digest)
                matches = {m.match_id for m in accepted(rt, history_lookup.read(rt.sink, digest), model)}
                assert found == (matches if enabled else found)
                seen["with_matches"] += bool(matches)
            seen["root"], seen["head"] = rt.head_root, rt.head_id
        close(store)

    switches = {archive_facts.FLAG: "1", archive_facts.CLOSING_FLAG: "1" if enabled else "0",
                "SQUASH_GEN2_FINALS_AHEAD": "0", "SQUASH_GEN2_FINALS_DIRECT_EVENTS": "0"}
    with (patch.dict(os.environ, switches), patch.object(history_lookup, "_accepted", counting),
          patch.object(history_lookup, "grouped_matches", admission),
          patch.object(runtime_l5.L5Runtime, "open", opening), patch.object(L5Store, "close", closed)):
        generate(folder, last=10)
    return {**seen, "decoded": len(decoded)}


def main():
    with tempfile.TemporaryDirectory() as tmp:
        off, on = (_play(Path(tmp) / name, enabled) for name, enabled in (("off", False), ("on", True)))
    print(json.dumps({"off": off, "on": on}))
    assert (off["root"], off["head"], off["events"]) == (on["root"], on["head"], on["events"])
    assert on["with_matches"] > 1 and 0 < on["decoded"] < off["decoded"]


@pytest.mark.smoke
def test_a_real_career_ends_the_same_and_every_fact_agrees_with_its_text():
    subprocess.run([sys.executable, "-m", "tests.experiment_gen2.test_gen2_closing_facts"], check=True)


if __name__ == "__main__":
    main()
