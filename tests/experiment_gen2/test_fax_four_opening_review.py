"""Frame-bound opt-in rejects unrelated or incomplete native setup."""

from unittest.mock import Mock

import pytest

from beta_engine.experiment_gen2.fax_four_opening_review import FaxFourOpeningReview
from beta_engine.experiment_gen2.l5store import (
    FAX_SETUP_FOUR_OPENING_FRAME,
    FAX_SETUP_SOURCES,
)
from beta_engine.experiment_gen2.ledger import G2IntegrityError


def _case():
    review = FaxFourOpeningReview(
        run_id="run",
        branch_id="branch",
        frame_revision="frame",
        frame_root="f" * 64,
        world_document="a" * 64,
        calendar_document="b" * 64,
    )
    store = Mock()
    store.db.execute.return_value.fetchone.return_value = None
    store.branch_head.return_value = ("current", "c" * 64)
    store.authenticated_lineage.return_value = [
        (*store.branch_head.return_value, {}),
        ("frame", "f" * 64, {"kind": FAX_SETUP_FOUR_OPENING_FRAME, "sequence": 9}),
        *[(f"prior-{i}", "d" * 64, {}) for i in range(6)],
        ("sources", "e" * 64, {"kind": FAX_SETUP_SOURCES, "steps": ["source"]}),
        ("initial", "1" * 64, {}),
    ]
    store.get_json.return_value = {
        "world_document": review.world_document,
        "calendar_document": review.calendar_document,
    }
    return review, store


def test_continuous_open_verifies_immutable_frame_and_hands_off_to_exact_bounded_replay(
    monkeypatch,
):
    from beta_engine.experiment_gen2 import l5audit

    review, store = _case()
    opener = Mock()
    monkeypatch.setattr(l5audit, "_open_verified_fax_w1_pilot", opener)
    head = store.branch_head.return_value
    assert review.open(store, expected_head=head) is opener.return_value
    opener.assert_called_once_with(
        store,
        "run",
        "branch",
        head,
        four=True,
        four_completion=True,
        four_publication=True,
        four_w2_first_play=True,
        four_w2_completion=True,
        four_w3_publication=True,
        four_w3_completion=True,
        reviewed_from_frame=True,
    )


@pytest.mark.parametrize(
    "reason",
    ("wrong_frame", "wrong_source", "draft", "too_early", "wrong_kind", "stale"),
)
def test_continuous_open_does_not_open_writer_without_its_bound_evidence(
    monkeypatch, reason
):
    from beta_engine.experiment_gen2 import l5audit

    review, store = _case()
    opener = Mock()
    monkeypatch.setattr(l5audit, "_open_verified_fax_w1_pilot", opener)
    head = store.branch_head.return_value
    if reason == "wrong_frame":
        review = review.model_copy(update={"frame_root": "e" * 64})
    elif reason == "wrong_source":
        store.get_json.return_value["world_document"] = "0" * 64
    elif reason == "draft":
        store.db.execute.return_value.fetchone.return_value = (1,)
    elif reason == "too_early":
        del store.authenticated_lineage.return_value[:2]
    elif reason == "wrong_kind":
        store.authenticated_lineage.return_value[1][2]["kind"] = (
            "ordinary-sporting-root"
        )
    else:
        head = ("foreign", "0" * 64)
    with pytest.raises(G2IntegrityError):
        review.open(store, expected_head=head)
    opener.assert_not_called()
