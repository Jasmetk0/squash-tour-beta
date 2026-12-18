"""Small transactional control fixtures. Real sport replay needs a real Run."""

from contextlib import closing
from types import SimpleNamespace

import pytest

from beta_engine.experiment_gen2.fax_w2_terminal_restore import (
    _restore_header,
    audit_fax_w2_terminal_restore,
    restore_fax_w2_to_w1,
    verify_terminal_restore,
)
from beta_engine.experiment_gen2.l5store import (
    FAX_SETUP_CREATION,
    FAX_SETUP_FRESH_HEALTH,
    FAX_SETUP_OPENING_FRAME,
    FAX_SETUP_SCHEMA,
    FAX_SETUP_SOURCES,
    FAX_W1_COMPLETION_SAVE,
    FAX_W1_PILOT_SAVE,
    FAX_W2_PUBLICATION_SAVE,
    HEADER_L5,
    L5Store,
)
from beta_engine.experiment_gen2.ledger import G2ConflictError, G2IntegrityError
from beta_engine.experiment_gen2.runtime_l5 import FaxW2PublicationRuntime, L5Runtime

OWNER = ("run", "branch")
RESTORED = "restored-23"


def _append(store, parent, seq, kind, steps):
    rid = f"synthetic-{seq}"
    header = {
        "format": HEADER_L5,
        "run_id": OWNER[0],
        "branch_id": OWNER[1],
        "sporting_branch_id": OWNER[1],
        "revision_id": rid,
        "sequence": seq,
        "kind": kind,
        "payload_schema_version": FAX_SETUP_SCHEMA,
        "parent_revision_id": parent[0] if parent else None,
        "parent_root": parent[1] if parent else None,
        "steps": steps,
        "change_summary": {},
        "top": {"source": str(seq)},
        "components": {"player_health_state": str(seq)},
        "summary": str(seq),
        "tour_fingerprint": str(seq),
        "checkpoint_fingerprint": str(seq),
    }
    root = store.put_revision(header)
    store.move_branch(*OWNER, rid, root, expected=parent[:2] if parent else None)
    return rid, root, header


@pytest.fixture
def chain(tmp_path):
    with closing(L5Store(tmp_path / "synthetic.sqlite", create=True)) as store:
        p = None
        for seq in range(1, 23):
            if seq == 1:
                kind = FAX_SETUP_CREATION
            elif seq < 8:
                kind = FAX_SETUP_SOURCES
            elif seq == 8:
                kind = FAX_SETUP_FRESH_HEALTH
            elif seq == 9:
                kind = FAX_SETUP_OPENING_FRAME
            elif seq <= 12:
                kind = FAX_W1_PILOT_SAVE
            elif seq <= 21:
                kind = FAX_W1_COMPLETION_SAVE
            else:
                kind = FAX_W2_PUBLICATION_SAVE
            if seq == 22:
                target = p
            p = _append(store, p, seq, kind, [] if seq < 10 else ["synthetic-command"])
        yield store, p, target


def _restore(chain, **changes):
    store, source, target = chain
    arguments = {
        "expected_head": source[:2],
        "expected_target": target[:2],
        "revision_id": RESTORED,
    }
    return restore_fax_w2_to_w1(store, *OWNER, **(arguments | changes))


def _use_transaction_only(monkeypatch, chain):
    # Reuse the real writer transaction. The synthetic rows are deliberately
    # not a sporting proof: stub ONLY independently opening the authority.
    store, source, _ = chain
    rt = SimpleNamespace(
        header=source[2], _replay=False, store=store, run_id=OWNER[0],
        pointer_id=OWNER[1], head_id=source[0], head_root=source[1],
        close=lambda: None,
    )
    rt._check_head = lambda: L5Runtime._check_head(rt)
    rt._clean_branch_write = lambda **kw: L5Runtime._clean_branch_write(rt, **kw)

    @classmethod
    def verified_open(cls, *_args, **_kw):
        return rt

    monkeypatch.setattr(FaxW2PublicationRuntime, "open", verified_open)
    return rt


@pytest.mark.parametrize("changes", [
    {"expected_head": ("not-current", "0" * 64)},
    {"expected_target": ("not-parent", "0" * 64)},
    {"revision_id": "synthetic-21"},
])
def test_restore_refuses_stale_or_foreign_or_reused_ids(chain, changes):
    store, source, _ = chain
    before = tuple(store.db.iterdump())
    with pytest.raises(G2ConflictError):
        _restore(chain, **changes)
    assert store.branch_head(*OWNER) == source[:2]
    assert tuple(store.db.iterdump()) == before


def test_restore_appends_exact_target_and_never_replaces_publication(chain, monkeypatch):
    store, source, target = chain
    _use_transaction_only(monkeypatch, chain)
    original = store.authenticated_lineage(*OWNER, expected_head=source[:2])
    saved = _restore(chain)
    assert saved["sequence"] == 23
    actual = store.authenticated_lineage(*OWNER, expected_head=(RESTORED, saved["root"]))
    assert actual[1:] == original
    report = verify_terminal_restore(actual[0], source, target)
    assert report["steps"] == 13 and report["restore_steps"] == 0
    assert report["tour_fingerprint"] == target[2]["tour_fingerprint"]
    assert store.read_header(OWNER[0], *source[:2]) == source[2]
    # The fixture has no real signed Setup sources, so the public audit must
    # fail closed despite a structurally perfect rollback envelope.
    with pytest.raises(G2IntegrityError):
        audit_fax_w2_terminal_restore(store, *OWNER, expected_head=actual[0][:2])
    with pytest.raises(G2ConflictError):
        _restore(chain)


def test_failed_pointer_move_rolls_back_insert_and_preserves_history(chain, monkeypatch):
    store, source, _ = chain
    _use_transaction_only(monkeypatch, chain)
    before = tuple(store.db.iterdump())

    def unavailable(*_args, **_kwargs):
        raise RuntimeError("artificial pointer publication failure")

    monkeypatch.setattr(store, "move_branch", unavailable)
    with pytest.raises(RuntimeError, match="artificial"):
        _restore(chain)
    assert store.branch_head(*OWNER) == source[:2]
    assert tuple(store.db.iterdump()) == before
    assert not store.db.in_transaction


def test_dirty_draft_cannot_be_stranded_during_write(chain, monkeypatch):
    store, source, _ = chain
    _use_transaction_only(monkeypatch, chain)
    store.db.execute("INSERT INTO l5_drafts VALUES (?, ?, ?, ?, ?, ?)",
                     (OWNER[1], 1, source[1], "prior", "link", b"unreviewed"))
    before = tuple(store.db.iterdump())
    with pytest.raises(G2ConflictError, match="Working Draft"):
        _restore(chain)
    assert tuple(store.db.iterdump()) == before


@pytest.mark.parametrize("field", [
    "top", "components", "tour_fingerprint", "checkpoint_fingerprint", "summary",
    "steps", "parent_root", "sporting_branch_id",
])
def test_rehashed_altered_restore_never_matches_verified_target(chain, field):
    store, source, target = chain
    original = _restore_header(source, target, RESTORED)
    altered = {**original, field: "foreign"}
    root = store.put_revision(altered)
    stored = store.read_header(OWNER[0], RESTORED, root)
    assert stored == altered  # Self-consistent physical SHA is not authority.
    with pytest.raises(G2IntegrityError, match="differs"):
        verify_terminal_restore((RESTORED, root, stored), source, target)


def test_restore_cannot_gain_another_child(chain):
    store, source, target = chain
    header = _restore_header(source, target, RESTORED)
    root = store.put_revision(header)
    store.move_branch(*OWNER, RESTORED, root, expected=source[:2])
    later = _append(store, (RESTORED, root, header), 24, FAX_W1_COMPLETION_SAVE, ["forged"])
    with pytest.raises(G2IntegrityError, match="terminal zero-step|original three-step pilot"):
        store.authenticated_lineage(*OWNER, expected_head=later[:2])
