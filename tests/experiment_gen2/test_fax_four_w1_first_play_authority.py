"""Structural forward edges are not enough to grant four-mode authority."""

from contextlib import closing

import pytest

from beta_engine.experiment_gen2.l5audit import (
    audit_fax_four_w1_first_slot,
    audit_fax_w1_pilot,
)
from beta_engine.experiment_gen2.l5store import (
    FAX_FOUR_W1_PILOT_SAVE,
    FAX_SETUP_CREATION,
    FAX_SETUP_FOUR_FRESH_HEALTH,
    FAX_SETUP_FOUR_OPENING_FRAME,
    FAX_SETUP_FOUR_PRESTART_DRAW,
    FAX_SETUP_FOUR_PRESTART_ENTRY,
    FAX_SETUP_FOUR_PRESTART_HISTORY,
    FAX_SETUP_PACKAGES,
    FAX_SETUP_POPULATION,
    FAX_SETUP_SCHEMA,
    FAX_SETUP_SOURCES,
    FAX_W1_PILOT_SAVE,
    HEADER_L5,
    L5Store,
)
from beta_engine.experiment_gen2.ledger import G2IntegrityError

_KINDS = (
    FAX_SETUP_CREATION,
    FAX_SETUP_SOURCES,
    FAX_SETUP_PACKAGES,
    FAX_SETUP_POPULATION,
    FAX_SETUP_FOUR_PRESTART_HISTORY,
    FAX_SETUP_FOUR_PRESTART_ENTRY,
    FAX_SETUP_FOUR_PRESTART_DRAW,
    FAX_SETUP_FOUR_FRESH_HEALTH,
    FAX_SETUP_FOUR_OPENING_FRAME,
)


def _append(store, parent, seq, kind):
    rid = f"synthetic-{seq}"
    header = {
        "format": HEADER_L5,
        "run_id": "run",
        "branch_id": "branch",
        "sporting_branch_id": "branch",
        "revision_id": rid,
        "sequence": seq,
        "kind": kind,
        "payload_schema_version": FAX_SETUP_SCHEMA,
        "parent_revision_id": parent[0] if parent else None,
        "parent_root": parent[1] if parent else None,
        "steps": ["shape-only"] if parent else [],
        "top": {},
    }
    root = store.put_revision(header)
    store.move_branch("run", "branch", rid, root, expected=parent)
    return rid, root


def _inert(store):
    parent = None
    for i, kind in enumerate(_KINDS, 1):
        parent = _append(store, parent, i, kind)
    return parent


def test_old_pair_cannot_gain_a_child_on_four_frame(tmp_path):
    with closing(L5Store(tmp_path / "fake.sqlite", create=True)) as store:
        p = _inert(store)
        bad = _append(store, p, 10, FAX_W1_PILOT_SAVE)
        with pytest.raises(G2IntegrityError):
            store.authenticated_lineage("run", "branch", expected_head=bad)


def test_same_kind_can_have_at_most_four_steps_but_shape_is_not_authority(tmp_path):
    with closing(L5Store(tmp_path / "fake.sqlite", create=True)) as store:
        p = _inert(store)
        for i in range(10, 14):
            p = _append(store, p, i, FAX_FOUR_W1_PILOT_SAVE)
        assert len(store.authenticated_lineage("run", "branch", expected_head=p)) == 13
        with pytest.raises(G2IntegrityError, match="bounded Saves"):
            audit_fax_w1_pilot(store, "run", "branch", expected_head=p)
        with pytest.raises(G2IntegrityError, match="Malformed native FAX"):
            audit_fax_four_w1_first_slot(store, "run", "branch", expected_head=p)
        p = _append(store, p, 14, FAX_FOUR_W1_PILOT_SAVE)
        with pytest.raises(G2IntegrityError, match="bounded Saved steps"):
            store.authenticated_lineage("run", "branch", expected_head=p)
