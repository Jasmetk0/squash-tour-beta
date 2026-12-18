"""Focus on the separately pinned byte-level W3 journal contract."""

import sqlite3
from contextlib import closing
from types import SimpleNamespace

import pytest

from beta_engine.experiment_gen2.fax_w3_draft_recovery import fingerprint, pinned_slot
from beta_engine.experiment_gen2.ledger import (
    GENESIS,
    G2IntegrityError,
    draft_link_of,
    sha,
    u_text,
)

RUN, BRANCH, HEAD = "r", "b", ("revision", "1" * 64)


def _journal(db, *, command="next-slot", branch=BRANCH, rehash_body=None):
    item = {
        "components": ["x"],
        "request": {"command": {"action": command, "data": {}, "edition_id": None},
                    "explicit_confirmation": True},
    }
    body = u_text(item).encode()
    link = draft_link_of(RUN, branch, HEAD[1], GENESIS, 1, sha(body))
    db.execute(
        "INSERT INTO l5_drafts VALUES (?, 1, ?, ?, ?, ?)",
        (branch, HEAD[1], GENESIS, link, rehash_body if rehash_body is not None else body),
    )
    return fingerprint(RUN, branch, HEAD, link)


@pytest.fixture
def store():
    with closing(sqlite3.connect(":memory:")) as db:
        db.execute(
            "CREATE TABLE l5_drafts(branch_id TEXT, seq INT, base_root TEXT, "
            "parent_link TEXT, link TEXT, body BLOB)"
        )
        yield SimpleNamespace(db=db)


def test_empty_is_not_recovered_by_a_stale_review(store):
    assert pinned_slot(store, RUN, BRANCH, HEAD, None) is None
    with pytest.raises(G2IntegrityError, match="pinned W3 slot"):
        pinned_slot(store, RUN, BRANCH, HEAD, "0" * 64)


def test_pin_exact_journal_before_replay(store):
    pin = _journal(store.db)
    assert pinned_slot(store, RUN, BRANCH, HEAD, pin).request()["command"]["action"] == "next-slot"
    for other_pin in (None, "0" * 64, fingerprint(RUN, BRANCH, ("other", HEAD[1]), "0" * 64)):
        with pytest.raises(G2IntegrityError):
            pinned_slot(store, RUN, BRANCH, HEAD, other_pin)


@pytest.mark.parametrize("command", ["transition", "next-match", "adopt-saved-draw"])
def test_no_other_sporting_command_is_recovered(store, command):
    pin = _journal(store.db, command=command)
    with pytest.raises(G2IntegrityError, match="confirmed next slot"):
        pinned_slot(store, RUN, BRANCH, HEAD, pin)


def test_even_unchanged_link_rejects_modified_body(store):
    pin = _journal(store.db, rehash_body=b"malformed")
    with pytest.raises(G2IntegrityError, match="exact bytes"):
        pinned_slot(store, RUN, BRANCH, HEAD, pin)


def test_foreign_draft_and_second_row_are_not_admitted(store):
    pin = _journal(store.db, branch="other")
    with pytest.raises(G2IntegrityError, match="operator review"):
        pinned_slot(store, RUN, BRANCH, HEAD, pin)
    pin = _journal(store.db)
    with pytest.raises(G2IntegrityError, match="pinned W3 slot"):
        pinned_slot(store, RUN, BRANCH, HEAD, pin)


def test_oversized_body_is_not_loaded(store):
    pin = _journal(store.db, rehash_body=b"x" * (64 * 1024 + 1))
    with pytest.raises(G2IntegrityError, match="operator review"):
        pinned_slot(store, RUN, BRANCH, HEAD, pin)
