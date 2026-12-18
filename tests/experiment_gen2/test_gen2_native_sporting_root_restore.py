"""Semantic predecessor checks on already-authenticated structural rows."""

from types import SimpleNamespace

import pytest

from beta_engine.experiment_gen2.edition_drafts import transparent_sporting_root
from beta_engine.experiment_gen2.l5store import NATIVE_CREATION, NATIVE_SCHEMA


def _case():
    root = {
        "revision_id": "root",
        "branch_id": "original",
        "kind": NATIVE_CREATION,
        "sequence": 1,
        "parent_revision_id": None,
        "parent_root": None,
        "payload_schema_version": NATIVE_SCHEMA,
        "summary": "opening-summary",
        "top": {"run": "frozen"},
        "tour_fingerprint": "opening-tour",
        "checkpoint_fingerprint": "opening-cp",
        "components": {"sport": "opening"},
        "steps": [],
        "change_summary": {},
    }
    fork = {
        **root,
        "revision_id": "fork-root",
        "branch_id": "fork",
        "kind": "g2_ledger_fork",
        "parent_revision_id": "root",
        "parent_root": "root-hash",
        "fork": {"source_pointer": "original"},
    }
    played = {
        **fork,
        "revision_id": "played",
        "kind": "calendar_tour_authority",
        "sequence": 2,
        "parent_revision_id": "fork-root",
        "parent_root": "fork-hash",
        "components": {"sport": "played"},
        "steps": ["real-play"],
    }
    restored = {
        **root,
        "revision_id": "restored",
        "branch_id": "fork",
        "kind": "branch_restore_saved_revision",
        "sequence": 3,
        "parent_revision_id": "played",
        "parent_root": "played-hash",
        "change_summary": {
            "previous_head_revision_id": "played",
            "target_saved_revision_id": "root",
        },
    }
    active = {
        **played,
        "revision_id": "continued",
        "sequence": 4,
        "parent_revision_id": "restored",
        "parent_root": "restored-hash",
    }
    chain = [
        ("continued", "continued-hash", active),
        ("restored", "restored-hash", restored),
        ("played", "played-hash", played),
        ("fork-root", "fork-hash", fork),
        ("root", "root-hash", root),
    ]
    rt = SimpleNamespace(
        header=active,
        head_id="continued",
        head_root="continued-hash",
        run_id="run",
        pointer_id="fork",
        store=SimpleNamespace(authenticated_lineage=lambda *_args: chain),
    )
    return rt, restored


def test_sporting_root_follows_exact_restore_not_abandoned_physical_future():
    rt, _ = _case()
    assert transparent_sporting_root(
        rt, actual_root="root", first_saved_head="fork-root"
    )
    assert transparent_sporting_root(
        rt, actual_root="root", first_saved_head="restored"
    )
    assert not transparent_sporting_root(
        rt, actual_root="root", first_saved_head="played"
    )


@pytest.mark.parametrize(
    "tamper", ["target", "future", "parent", "step", "content", "kind", "anchor"]
)
def test_sporting_root_refuses_nontransparent_restore(tamper):
    rt, restored = _case()
    if tamper == "target":
        restored["change_summary"]["target_saved_revision_id"] = "unreachable"
    elif tamper == "future":
        restored["change_summary"]["target_saved_revision_id"] = "continued"
    elif tamper == "parent":
        restored["change_summary"]["previous_head_revision_id"] = "fork-root"
    elif tamper == "step":
        restored["steps"] = ["unexpected-sport"]
    elif tamper == "content":
        restored["components"] = {**restored["components"], "sport": "another-opening"}
    elif tamper == "kind":
        restored["kind"] = "calendar_tour_authority"
    else:
        rt.head_root = "unrelated-hash"
    assert not transparent_sporting_root(
        rt, actual_root="root", first_saved_head="restored"
    )
