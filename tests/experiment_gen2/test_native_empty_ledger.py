"""Small adversarial checks for the same store used by native HTTP acceptance."""

from contextlib import closing

import pytest
from pydantic import ValidationError

from beta_engine.experiment_gen2.l5audit import replay_audit
from beta_engine.experiment_gen2.l5store import L5Store
from beta_engine.experiment_gen2.ledger import G2ConflictError, G2IntegrityError
from beta_engine.experiment_gen2.native_empty import (
    ManualCommand, ManualExecute, ManualPosition, ManualRuntime, create_empty,
)
from tests.application.test_standalone_match_acceptance import _player


@pytest.fixture
def local_root(tmp_path):
    path = tmp_path / "empty.sqlite"
    preview = create_empty(path, name="Synthetic ledger acceptance")
    assert not path.exists()
    opening = create_empty(path, name=preview["display_name"], confirmation=preview["preview_fingerprint"])
    return path, opening["run_id"], opening["branch_id"]


def _position(runtime):
    current = runtime.view()
    return ManualPosition(expected_saved_head=current["saved_head_revision_id"],
                          expected_draft_version=current["draft_version"],
                          expected_draft_fingerprint=current["draft_fingerprint"])


def _add(runtime, player_id):
    command = ManualCommand(
        **_position(runtime).model_dump(), action="add-player", command_id=f"add-{player_id}",
        data={"player": _player(player_id, player_id, technique=82).model_dump(mode="json")},
    )
    return ManualExecute(command=command, explicit_confirmation=True,
                         preview_fingerprint=runtime.preview(command)["preview_fingerprint"])


def test_opening_is_parentless_and_has_no_sporting_components(local_root):
    path, run, branch = local_root
    with closing(L5Store(path, run_id=run)) as store:
        report = replay_audit(store, run, branch)
        head, root = report["head"], report["root"]
        header = store.read_header(run, head, root)
        assert report["started_at"] == head and not report["steps"] and not report["revisions"]
        assert header["components"] == {} and header["steps"] == []
        assert header["parent_revision_id"] is None and header["parent_root"] is None
        assert header["tour_fingerprint"] is None and header["checkpoint_fingerprint"] is None


def test_numeric_confirmation_or_stale_second_writer_cannot_append(local_root):
    path, run, branch = local_root
    with closing(L5Store(path, run_id=run)) as store, closing(L5Store(path, run_id=run)) as other:
        first, stale = ManualRuntime(store, run, branch), ManualRuntime(other, run, branch)
        a, b = _add(first, "author-a"), _add(stale, "author-b")
        with pytest.raises(ValidationError):
            ManualExecute.model_validate({**a.model_dump(mode="json"), "explicit_confirmation": 1})
        first.execute(a)
        with pytest.raises(G2ConflictError, match="Working Draft changed"):
            stale.execute(b)
        assert store.db.execute("SELECT COUNT(*) FROM l5_drafts").fetchone() == (1,)
        assert [p["player_id"] for p in first.view()["draft"]["players"]] == ["author-a"]


def test_unbound_draft_is_rejected_without_writing_or_publishing(local_root):
    path, run, branch = local_root
    with closing(L5Store(path, run_id=run)) as store:
        runtime = ManualRuntime(store, run, branch)
        before = store.branch_head(run, branch)
        runtime.execute(_add(runtime, "author-a"))
        store.db.execute("UPDATE l5_drafts SET link=? WHERE branch_id=?", ("0" * 64, branch))
        with pytest.raises(G2IntegrityError, match="does not authenticate"):
            ManualRuntime(store, run, branch)
        assert store.branch_head(run, branch) == before
        assert replay_audit(store, run, branch)["steps"] == 0
        assert store.db.execute("SELECT COUNT(*) FROM l5_drafts").fetchone() == (1,)


def test_saved_hash_checked_before_exposing_authored_roster(local_root):
    path, run, branch = local_root
    with closing(L5Store(path, run_id=run)) as store:
        runtime = ManualRuntime(store, run, branch)
        runtime.execute(_add(runtime, "author-a"))
        runtime.save(_position(runtime))
        head, root = store.branch_head(run, branch)
        header = store.read_header(run, head, root)
        store.db.execute("DELETE FROM l5_blobs WHERE digest=?", (header["components"]["manual_standalone"],))
        with pytest.raises(G2IntegrityError, match="missing"):
            ManualRuntime(store, run, branch)
        assert store.branch_head(run, branch) == (head, root)


def test_v1_empty_root_keeps_its_bytes_after_a_future_creation_default(local_root, monkeypatch):
    from beta_engine.domain.calendar.run_calendar import RunCalendar

    path, run, branch = local_root
    monkeypatch.setattr(RunCalendar, "fax_default", classmethod(lambda cls: cls(52, 1, 2000, 50)))
    preview = create_empty(path.parent / "another-preview.sqlite", name="Synthetic ledger acceptance")
    assert preview["time_frame"]["weeks_per_year"] == 61
    assert preview["preview_fingerprint"] == "ae27dd1be5056edbeece2faa327b115064f056711dea9c47857179c2bb14656e"
    with closing(L5Store(path, run_id=run)) as store:
        report = replay_audit(store, run, branch)
        assert not report["steps"]
        assert report["root"] == "4f4f8797c6585c8236c1a3fa2dc92c1df66f65f9562ab6b3963353b76a7c1a03"
