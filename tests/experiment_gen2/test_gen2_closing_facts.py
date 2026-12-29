"""Events that this process closed itself: only the wanted ones are decoded again, every row is still proven."""
from types import SimpleNamespace

import pytest

from beta_engine.experiment_gen2 import archive_facts, finals_ahead, runtime_l5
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
