"""Boundary controls for the separately versioned four-Edition Entry receipt."""

from contextlib import closing
from types import SimpleNamespace

import pytest

from beta_engine.application.fax_opening_history import FOLLOWING, HISTORY
from beta_engine.experiment_gen2 import fax_neutral_setup as setup
from beta_engine.experiment_gen2.l5store import (
    FAX_SETUP_FOUR_PRESTART_ENTRY,
    FAX_SETUP_FOUR_PRESTART_HISTORY,
    FAX_SETUP_PRESTART_HISTORY,
    L5Store,
)
from beta_engine.experiment_gen2.ledger import G2ConflictError, G2IntegrityError
from tests.experiment_gen2.test_fax_neutral_setup import _owner, _position


def test_four_entry_needs_exact_stock_history_before_validating():
    following = SimpleNamespace(
        package_versions=(
            SimpleNamespace(package_id=HISTORY, provenance={"following": FOLLOWING}),
        )
    )
    pair = SimpleNamespace(
        package_versions=(SimpleNamespace(package_id=HISTORY, provenance={}),)
    )
    with pytest.raises(G2IntegrityError, match="only the W1 contract"):
        setup._entry_projection(
            None, None, {"kind": FAX_SETUP_PRESTART_HISTORY}, following, None
        )
    with pytest.raises(G2IntegrityError, match="exact reviewed FOLLOWING"):
        setup._entry_projection(
            None, None, {"kind": FAX_SETUP_FOUR_PRESTART_HISTORY}, pair, None
        )


def test_four_entry_refuses_early_and_stale_saved_positions_without_writes(tmp_path):
    path = tmp_path / "neutral.sqlite"
    created = setup.create_neutral_setup(
        path, display_name="Entry cannot precede History"
    )
    scope = _owner(created)
    with closing(L5Store(path, run_id=scope["run_id"])) as store:
        options = dict(**scope, expected_head=_position(created))
        changes = store.db.total_changes
        with pytest.raises(G2ConflictError, match="prestart History Saved child"):
            setup.preview_reviewed_four_edition_prestart_entry(store, **options)
        with pytest.raises(G2ConflictError, match="HEAD changed"):
            setup.confirm_reviewed_four_edition_prestart_entry(
                store,
                **{**options, "expected_head": ("older-root", "c" * 64)},
                expected_review_fingerprint="e" * 64,
            )
        assert store.db.total_changes == changes


@pytest.mark.parametrize(
    ("preview", "phase", "steps", "message"),
    [
        (
            setup.preview_reviewed_prestart_entry,
            "reviewed_four_edition_prestart_history_installed",
            4,
            "exact History mode",
        ),
        (
            setup.preview_reviewed_four_edition_prestart_entry,
            "reviewed_prestart_history_installed",
            4,
            "exact History mode",
        ),
        (
            setup.preview_reviewed_prestart_draw,
            "reviewed_four_edition_prestart_entry_confirmed",
            5,
            "ends at reviewed prestart Entry",
        ),
    ],
)
def test_modes_cannot_cross_or_reach_draw(monkeypatch, preview, phase, steps, message):
    # The boundary acts before any stock resolver or database writer.
    monkeypatch.setattr(
        setup, "audit_setup", lambda *_a, **_kw: {"phase": phase, "steps": steps}
    )
    with pytest.raises(G2ConflictError, match=message):
        preview(
            None,
            run_id="run",
            branch_id="branch",
            expected_head=(FAX_SETUP_FOUR_PRESTART_ENTRY, "0" * 64),
        )
