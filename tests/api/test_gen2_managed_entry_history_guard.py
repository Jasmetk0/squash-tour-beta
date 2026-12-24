"""Historic Entry navigation cannot invent a publication from Saved commands."""

from types import SimpleNamespace

import pytest

from beta_engine.api import gen2_managed_entry_history as history
from beta_engine.experiment_gen2 import native_entry_portfolio
from beta_engine.experiment_gen2.ledger import G2IntegrityError


def test_rejects_receipt_not_bound_to_exact_saved_request(monkeypatch):
    command = {"command_id": "native-portfolio:decide:2:1", "action": "resolve-live-entry",
               "data": {"schema_version": native_entry_portfolio.SCHEMA, "stage": "decide", "ordinal": 1}}
    request = {"command": command, "expected_preview_fingerprint": "expected"}
    edition = SimpleNamespace(
        dates=lambda: {"main_open": SimpleNamespace(ordinal=2), "qualification_close": SimpleNamespace(ordinal=5)},
        decision_slots_per_week=2,
    )
    receipt = SimpleNamespace(request={**request, "expected_preview_fingerprint": "different"}, result={
        "entry": {"portfolio": "verified", "stage": "decide", "week": 2, "ordinal": 1},
    })
    monkeypatch.setattr(native_entry_portfolio, "receipt", lambda probe, command_id: receipt)
    probe = SimpleNamespace(native_qmain=SimpleNamespace(fingerprint="verified"))
    with pytest.raises(G2IntegrityError, match="unrelated"):
        history._entry_step(probe, edition, request)


def bind(monkeypatch, headers):
    rows = [(f"rev{i}", "root", {"steps": steps}) for i, steps in enumerate(headers)]
    reads = []
    probe = SimpleNamespace(
        run_id="run", pointer_id="viewer", head_id="rev0", native_qmain=object(),
        store=SimpleNamespace(get_json=lambda step: reads.append(step) or (None if step is None else {"step": step})),
        clock=SimpleNamespace(position_at_ordinal=lambda week: SimpleNamespace(season_index=0, season_week=week + 1)),
    )
    edition = SimpleNamespace(dates=lambda: {"main_open": SimpleNamespace(ordinal=0)})
    monkeypatch.setattr(history, "_saved_view", lambda opened, rev, project, **kwargs: project(probe, rows, 0))
    monkeypatch.setattr(history, "viewer_publication", lambda probe, edition_id: ([], {"week": 2, "slot": 2}))
    monkeypatch.setattr(history.native_qmain, "owned_edition", lambda pilot, edition_id: edition)
    monkeypatch.setattr(history, "_entry_step", lambda probe, edition, request: request["step"])
    return reads


def test_uses_only_last_applicable_slot_in_one_atomic_save(monkeypatch):
    reads = bind(monkeypatch, [[(2, 1), (2, 2)], [(1, 2)], [(0, 1)]])
    result = history.viewer_entry_history(None, edition_id="known")
    assert result["rows"] == [{"revision_id": "rev0", "season_index": 0, "week": 3, "slot": 2},
                              {"revision_id": "rev1", "season_index": 0, "week": 2, "slot": 2},
                              {"revision_id": "rev2", "season_index": 0, "week": 1, "slot": 1}]
    assert (2, 1) not in reads


def test_budget_does_not_inspect_or_link_partial_save(monkeypatch):
    reads = bind(monkeypatch, [[(3, 1)], [(2, 1), (2, 2), (2, 3)]])
    monkeypatch.setattr(history, "_MAX_STEPS", 2)
    result = history.viewer_entry_history(None, edition_id="known")
    assert reads == [(3, 1)]
    assert result["history_limited"] and result["next_before_revision_id"] == "rev0"
    assert result["rows"][0]["revision_id"] == "rev0"


def test_rejects_same_or_future_slot_reappearing_in_active_lineage(monkeypatch):
    bind(monkeypatch, [[(2, 1)], [(2, 1)]])
    with pytest.raises(G2IntegrityError, match="not monotone"):
        history.viewer_entry_history(None, edition_id="known")

def test_signed_non_object_step_fails_closed_before_older_publication(monkeypatch):
    reads = bind(monkeypatch, [[None], [(0, 1)]])
    with pytest.raises(G2IntegrityError, match="Invalid Saved Viewer step"):
        history.viewer_entry_history(None, edition_id="known")
    assert reads == [None]


@pytest.mark.parametrize("other", [
    {"schema_version": "native_edition_draft_commit.v1"},
    {"command": {"command_id": "unrelated-transition", "action": "transition"}},
])
def test_well_formed_unrelated_step_is_not_a_publication(other):
    assert history._entry_step(None, None, other) is None
