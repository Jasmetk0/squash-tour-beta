"""EXPERIMENT — DO NOT MERGE. Gen II-L physical store: exactness and fail-closed reads."""

import json

import pytest

from beta_engine.domain.run_revisions import saved_revision_content_hash
from beta_engine.experiment_gen2.ledger import (
    GENESIS,
    HEADER_FORMAT,
    G2IntegrityError,
    G2Store,
    a_text,
    compat_content_hash,
    decompose_payload,
    payload_pieces,
    u_text,
)

TRICKY = ["Ž", "é", "\x7f", "\U0001f3be", " ", "a\"b\\c\n", "plain", 1.5, -0.0, 10**20, None, True]


def test_ascii_form_matches_json_ensure_ascii():
    for value in (TRICKY, {"ž": TRICKY, "k": {"x": "Ølaf"}}):
        assert a_text(u_text(value)) == json.dumps(value, sort_keys=True, separators=(",", ":"))


def _payload(events):
    return {
        "branch": {"branch_id": "b", "display_name": "Časová osa"},
        "content": {
            "calendar_player_sporting_checkpoint": {
                "fingerprint": "f" * 64,
                "state": {"branch_id": "b", "events": events, "run_id": "r", "schema_version": "x"},
            },
            "other": {"names": TRICKY},
        },
        "run": {"run_id": "r"},
    }


def _import(store, payload, *, revision_id="rev-1", parent=None, parent_root=None, sequence=1):
    top, content, cp = decompose_payload(payload)
    link = GENESIS
    for seq, body in enumerate(cp["events"], start=1):
        link = store.put_entry("r", link, seq, body)
    header = {
        "format": HEADER_FORMAT, "run_id": "r", "revision_id": revision_id, "branch_id": "b",
        "sequence": sequence, "parent_revision_id": parent, "parent_root": parent_root, "kind": "k",
        "payload_schema_version": "v", "change_summary": {"summary": "Uložit"},
        "components": {"top": {k: None if v is None else store.put_blob("r", v) for k, v in top.items()},
                       "content": {k: store.put_blob("r", v) for k, v in content.items()}},
        "checkpoint": {"fingerprint": cp["fingerprint"], "frame": store.put_blob("r", cp["frame"]),
                       "ledger": {"length": len(cp["events"]), "link": link}},
    }
    return header, store.put_revision(header), cp["events"]


@pytest.fixture
def store(tmp_path):
    s = G2Store(tmp_path / "t.g2", create=True)
    yield s
    s.close()


def test_reassembly_and_compat_hash_are_exact(store):
    payload = _payload([{"slot": i, "name": "Ž" * i} for i in range(3)])
    header, root, events = _import(store, payload)
    store.move_branch("r", "b", "rev-1", root)
    lineage = store.verify_lineage("r", "b")
    assert lineage.head_events == events
    text = "".join(payload_pieces(header, lineage.blobs, events))
    assert text == json.dumps(payload, sort_keys=True, separators=(",", ":"))
    assert compat_content_hash(header, lineage.blobs, events) == saved_revision_content_hash(
        revision_id="rev-1", run_id="r", branch_id="b", sequence=1, parent_revision_id=None,
        kind="k", payload_schema_version="v", payload=payload, change_summary={"summary": "Uložit"})


def test_shared_prefix_is_stored_once_and_forks_share_it(store):
    h1, r1, _ = _import(store, _payload([{"slot": 0}, {"slot": 1}]))
    h2, r2, _ = _import(store, _payload([{"slot": 0}, {"slot": 1}, {"slot": 2}]),
                        revision_id="rev-2", parent="rev-1", parent_root=r1, sequence=2)
    _import(store, _payload([{"slot": 0}, {"slot": 1}, {"slot": "alt"}]),
            revision_id="rev-3", parent="rev-2", parent_root=r2, sequence=3)
    assert store.db.execute("SELECT count(*) FROM g2_entries").fetchone()[0] == 4


@pytest.mark.parametrize("tamper", [
    "UPDATE g2_entries SET body = CAST(replace(CAST(body AS TEXT), '1', '7') AS BLOB) WHERE seq = 1",
    "DELETE FROM g2_entries WHERE seq = 1",
    "UPDATE g2_blobs SET body = CAST(replace(CAST(body AS TEXT), 'Ž', 'Z') AS BLOB) WHERE instr(CAST(body AS TEXT), 'Ž') > 0",
    "UPDATE g2_revisions SET header = CAST(replace(CAST(header AS TEXT), 'Uložit', 'Uloz') AS BLOB)",
    "UPDATE g2_branches SET head_root = '" + "0" * 64 + "'",
    "UPDATE g2_revisions SET run_id = 'foreign'",
])
def test_every_stored_byte_is_authenticated(store, tamper):
    _, root, _ = _import(store, _payload([{"slot": 1, "n": "Ž"}, {"slot": 2}]))
    store.move_branch("r", "b", "rev-1", root)
    store.verify_lineage("r", "b")
    store.db.execute(tamper)
    with pytest.raises(G2IntegrityError):
        store.verify_lineage("r", "b")
