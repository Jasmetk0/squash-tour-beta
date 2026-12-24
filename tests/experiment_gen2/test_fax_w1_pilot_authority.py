"""Small malformed-ledger controls; sporting acceptance needs a real reviewed prefix."""

from contextlib import closing

import pytest

from beta_engine.experiment_gen2.l5audit import (
    audit_fax_w1_pilot,
    replay_audit,
    write_anchor,
)
from beta_engine.experiment_gen2.l5store import (
    FAX_SETUP_CREATION,
    FAX_SETUP_FRESH_HEALTH,
    FAX_SETUP_OPENING_FRAME,
    FAX_SETUP_SCHEMA,
    FAX_SETUP_SOURCES,
    FAX_W1_PILOT_SAVE,
    HEADER_L5,
    L5Store,
)
from beta_engine.experiment_gen2.ledger import G2ConflictError, G2IntegrityError


def _append(store, parent, sequence, kind, *, steps=()):
    rid = f"synthetic-{sequence}"
    header = {
        "format": HEADER_L5,
        "revision_id": rid,
        "run_id": "run",
        "branch_id": "branch",
        "sporting_branch_id": "branch",
        "payload_schema_version": FAX_SETUP_SCHEMA,
        "sequence": sequence,
        "kind": kind,
        "parent_revision_id": parent[0] if parent else None,
        "parent_root": parent[1] if parent else None,
        "top": {},
        "steps": list(steps),
    }
    root = store.put_revision(header)
    store.move_branch("run", "branch", rid, root, expected=parent)
    return rid, root


def _forged_prefix(store):
    # The headers bind their physical roots, but no reviewed inputs or W1
    # authority exist. The explicit pilot must never trust the shape alone.
    head = _append(store, None, 1, FAX_SETUP_CREATION)
    for sequence in range(2, 8):
        head = _append(store, head, sequence, FAX_SETUP_SOURCES)
    head = _append(store, head, 8, FAX_SETUP_FRESH_HEALTH)
    return _append(store, head, 9, FAX_SETUP_OPENING_FRAME)


def test_pilot_rejects_stale_forged_and_dirty_authority_without_writes(tmp_path):
    with closing(L5Store(tmp_path / "synthetic.sqlite", create=True)) as store:
        head = _forged_prefix(store)
        before = store.db.total_changes
        store.db.execute("PRAGMA query_only=ON")
        with pytest.raises(G2ConflictError, match="HEAD changed"):
            audit_fax_w1_pilot(
                store, "run", "branch", expected_head=(head[0], "0" * 64)
            )
        with pytest.raises(
            G2IntegrityError, match="Malformed native FAX setup history"
        ):
            audit_fax_w1_pilot(store, "run", "branch", expected_head=head)
        with pytest.raises(ValueError, match="forbid audit anchors"):
            write_anchor(store, "run", "branch", *head, 0)
        with pytest.raises(ValueError, match="anchor-free"):
            replay_audit(store, "run", "branch", anchor=True)
        assert before == store.db.total_changes
        assert not store.db.in_transaction
        store.db.execute("PRAGMA query_only=OFF")
        store.db.execute(
            "INSERT INTO l5_drafts VALUES (?, ?, ?, ?, ? ,?)",
            ("branch", 1, head[1], "prior", "link", b"unreviewed"),
        )
        with pytest.raises(G2ConflictError, match="Working Draft"):
            audit_fax_w1_pilot(store, "run", "branch", expected_head=head)


@pytest.mark.parametrize("steps", [(), ("a", "b")])
def test_pilot_suffix_refuses_empty_or_multiple_steps_per_save(tmp_path, steps):
    with closing(L5Store(tmp_path / "synthetic.sqlite", create=True)) as store:
        head = _forged_prefix(store)
        _append(store, head, 10, FAX_W1_PILOT_SAVE, steps=steps)
        with pytest.raises(G2IntegrityError, match="exactly one step per bounded Save"):
            store.authenticated_lineage("run", "branch")


def test_pilot_suffix_refuses_a_fourth_save_at_w1(tmp_path):
    with closing(L5Store(tmp_path / "synthetic.sqlite", create=True)) as store:
        head = _forged_prefix(store)
        for sequence in range(10, 14):
            head = _append(store, head, sequence, FAX_W1_PILOT_SAVE, steps=("forged",))
        with pytest.raises(G2IntegrityError, match="exactly one step per bounded Save"):
            store.authenticated_lineage("run", "branch")
