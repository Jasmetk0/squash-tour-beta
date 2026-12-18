"""Structural controls; no fake sporting proof or fabricated package."""

import hashlib
from unittest.mock import Mock

import pytest

from beta_engine.api.gen2_admin import create_gen2_admin_app
from beta_engine.experiment_gen2.fax_admin_review import FaxW3AdminReview
from beta_engine.experiment_gen2.fax_neutral_setup import create_neutral_setup
from beta_engine.experiment_gen2.l5store import (
    FAX_FOUR_W3_PUBLICATION_SAVE, FAX_SETUP_SOURCES,
)
from beta_engine.experiment_gen2.ledger import G2IntegrityError

pytestmark = pytest.mark.pr_critical


def _review(**kwargs):
    return FaxW3AdminReview(
        run_id=kwargs.get("run_id", "run"), branch_id=kwargs.get("branch_id", "branch"),
        publication_revision="publication", publication_root="a" * 64,
        world_document="b" * 64, calendar_document="c" * 64,
    )


def _store():
    review = _review()
    store = Mock()
    store.db.execute.return_value.fetchone.return_value = None
    store.branch_head.return_value = ("next", "d" * 64)
    source = {"kind": FAX_SETUP_SOURCES, "steps": ["source"]}
    publication = (
        "publication", review.publication_root,
        {"kind": FAX_FOUR_W3_PUBLICATION_SAVE},
    )
    store.authenticated_lineage.return_value = [
        (*store.branch_head.return_value, {}),
        publication, *([("prefix", "e" * 64, {})] * 30),
        ("sources", "f" * 64, source), ("initial", "1" * 64, {}),
    ]
    store.get_json.return_value = {
        "world_document": review.world_document, "calendar_document": review.calendar_document,
    }
    return store


def test_reopen_checks_descendant_and_reuses_full_semantic_pilot(monkeypatch):
    from beta_engine.experiment_gen2.fax_four_w3_continue import FaxFourW3CompletionRuntime

    store = _store()
    opener = Mock()
    monkeypatch.setattr(FaxFourW3CompletionRuntime, "open", opener)
    head = store.branch_head.return_value
    review = _review()
    assert review.open(store, expected_head=head) is opener.return_value
    store.authenticated_lineage.assert_called_once_with("run", "branch", expected_head=head)
    opener.assert_called_once_with(store, "run", "branch", expected_head=head)

    opener.reset_mock()
    with pytest.raises(G2IntegrityError, match="changed during startup"):
        review.open(store, expected_head=("stale", "a" * 64))
    opener.assert_not_called()


@pytest.mark.parametrize("failure", ["draft", "root", "sources", "range"])
def test_w3_review_rejects_bad_ancestry_and_sources(failure):
    store = _store()
    if failure == "draft":
        store.db.execute.return_value.fetchone.return_value = (1,)
    elif failure == "root":
        store.authenticated_lineage.return_value[1] = (
            "publication", "x" * 64, {"kind": FAX_FOUR_W3_PUBLICATION_SAVE},
        )
    elif failure == "sources":
        store.get_json.return_value["world_document"] = "0" * 64
    else:
        store.authenticated_lineage.return_value.pop(1)
        store.authenticated_lineage.return_value.pop(2)
    with pytest.raises(G2IntegrityError):
        _review().verify(store)


def test_real_admin_factory_does_not_activate_the_inert_signed_origin(tmp_path):
    setup = tmp_path / "inert.sqlite"
    created = create_neutral_setup(setup, display_name="Test only")
    run, branch = created["run_id"], created["branch_id"]
    before = hashlib.sha256(setup.read_bytes()).hexdigest()
    with pytest.raises(G2IntegrityError, match="only bounded W3"):
        create_gen2_admin_app(setup, run, branch, fax_w3_review=_review(run_id=run, branch_id=branch))
    with pytest.raises(ValueError, match="exact pilot owner"):
        create_gen2_admin_app(setup, run, branch, fax_w3_review=_review())
    assert hashlib.sha256(setup.read_bytes()).hexdigest() == before
