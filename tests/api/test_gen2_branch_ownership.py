"""Use real ledger rows, then race two L5 connections on a private native fixture."""

from contextlib import closing
from pathlib import Path
import subprocess
import sys
from unittest.mock import patch

import pytest

from beta_engine.experiment_gen2.l5store import HEADER_L5, L5Store
from beta_engine.experiment_gen2.ledger import G2ConflictError, G2IntegrityError


def _head(store, branch):
    revision = "saved-" + branch
    root = store.put_revision({
        "format": HEADER_L5, "run_id": "run", "branch_id": branch, "sporting_branch_id": "branch",
        "revision_id": revision, "sequence": 1,
    })
    store.move_branch("run", branch, revision, root)
    return revision, root


@pytest.mark.pr_critical
@pytest.mark.parametrize("damage", ["foreign-run", "missing", "foreign-branch", "wrong-root"])
def test_pointer_requires_its_own_saved_head(tmp_path, damage):
    with closing(L5Store(tmp_path / "source.db", create=True)) as store:
        first = _head(store, "branch")
        second = _head(store, "sibling")
        assert store.branch_head("run", "branch") == first
        run = "other" if damage == "foreign-run" else "run"
        if damage != "foreign-run":
            bad = {"missing": ("gone", first[1]), "foreign-branch": second,
                   "wrong-root": (first[0], second[1])}[damage]
            store.db.execute("UPDATE l5_branches SET head_revision_id=?, head_root=? WHERE branch_id='branch'", bad)
        with pytest.raises(G2IntegrityError):
            store.branch_head(run, "branch")
        assert store.branch_head("run", "sibling") == second


def _play(rt, label):
    from beta_engine.application.calendar_tour_service import CalendarTourCommand
    from tests.api.test_calendar_tour_flow import command

    cmd = CalendarTourCommand.model_validate(command(rt.tour_view(), "next-slot", name=label))
    preview = rt.preview(cmd)[0]
    result = rt.execute(dict(command=cmd.model_dump(mode="json"),
                             expected_preview_fingerprint=preview["preview_fingerprint"],
                             explicit_confirmation=True))
    assert result["impact"]["selected_match_ids"] and len(rt.pending) == 1


def _import(source, folder):
    from beta_engine.experiment_gen2.l2 import L2Store, import_run_l2
    from beta_engine.experiment_gen2.runtime_l2 import G2Unsupported, L2Runtime
    from beta_engine.experiment_gen2.runtime_l5 import migrate_from_l2

    l2, live, rejected = (folder / name for name in ("source-l2.db", "live.db", "rejected.db"))
    with closing(L2Store(l2, create=True, compress=True)) as store:
        head = import_run_l2(source, store)["heads"]["branch"]
    assert migrate_from_l2(l2, live)["revision_id"] == head
    with closing(L2Store(l2)) as store, closing(L2Runtime.open(store, "run", "branch")) as runtime:
        _play(runtime, "draft-before-migration")
        journal = store.db.execute("SELECT * FROM g2_drafts").fetchall()
        assert len(journal) == 1
        with pytest.raises(G2Unsupported, match="clean Saved HEAD"):
            migrate_from_l2(l2, rejected)
        assert not rejected.exists() and store.db.execute("SELECT * FROM g2_drafts").fetchall() == journal
    return live, head


def _competing_draft(store, writer, first):
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime

    with closing(L5Runtime.open(store, "run", "branch")) as older:
        with closing(L5Runtime.open(writer, "run", "branch")) as current:
            _play(current, "pending-first")
            expected = current.cp_fp
        before = store.branch_head("run", "branch")
        journal = store.db.execute("SELECT * FROM l5_drafts").fetchall()
        assert len(journal) == 1 and not older.pending and before[0] == first
        with pytest.raises(G2ConflictError, match="Working Draft"):
            older.fork("alternate", "failed-fork")
        with pytest.raises(G2ConflictError, match="Working Draft"):
            older.restore(first, "failed-restore")
        assert not store.db.in_transaction and store.revision_count() == 1
        assert store.branch_head("run", "branch") == before
        assert store.db.execute("SELECT * FROM l5_drafts").fetchall() == journal
        with closing(L5Runtime.open(writer, "run", "branch")) as recovered:
            assert recovered.recovery == {"status": "recovered", "entries": 1}
            assert recovered.cp_fp == expected
            recovered.save("after-match")
        with pytest.raises(G2ConflictError, match="HEAD changed"):
            older.fork("alternate", "failed-stale-fork")


def _race_validation(store, writer, first):
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime

    with closing(L5Runtime.open(store, "run", "branch")) as current:
        load = L5Runtime._load_head

        def competing(probe, *, semantic, head=None):
            load(probe, semantic=semantic, head=head)
            if head:
                writer.put_blob("unrelated change after verifying Restore target")

        with patch.object(L5Runtime, "_load_head", competing):
            with pytest.raises(G2ConflictError, match="history changed"):
                current.restore(first, "stale-validation")
        assert not store.db.in_transaction and store.revision_count() == 2
        assert store.branch_head("run", "branch")[0] == "after-match"
        current.fork("alternate", "fork-head")


def _shared_ancestor(store, first):
    from beta_engine.experiment_gen2.l5audit import lineage, replay_audit
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime

    original = store.branch_head("run", "branch")
    with closing(L5Runtime.open(store, "run", "branch", pointer="alternate")) as fork:
        assert fork.head_id == "fork-head"
        fork.restore(first, "shared-ancestor")
        assert fork.head_id == "shared-ancestor" and fork.header["branch_id"] == "alternate"
        assert store.branch_head("run", "branch") == original
    checked = replay_audit(store, "run", "branch", from_anchor=False)
    assert checked["head"] == original[0] and checked["steps"] == 1 and checked["anchor"] == "not-used"
    sibling = store.branch_head("run", "alternate")
    store.db.execute("UPDATE l5_branches SET head_revision_id=?, head_root=? WHERE branch_id='branch'", sibling)
    with pytest.raises(G2IntegrityError):
        L5Runtime.open(store, "run", "branch")
    with pytest.raises(G2IntegrityError):
        lineage(store, "run", "branch")
    assert lineage(store, "run", "alternate")[-1] == sibling


@pytest.mark.smoke
def test_clean_migration_and_branch_writes_preserve_competing_draft(prepared_slots_w52, tmp_path):
    from tests.api.test_calendar_global_slots import copy_database

    source = tmp_path / "native.db"
    copy_database(prepared_slots_w52[0], source)
    subprocess.run([sys.executable, "-m", "tests.api.test_gen2_branch_ownership", str(source)],
                   check=True, timeout=120)


if __name__ == "__main__":
    from beta_engine.experiment_gen2.internal import configure_internal_runtime

    configure_internal_runtime()
    source = Path(sys.argv[1])
    live, first = _import(source, source.parent)
    with closing(L5Store(live)) as store, closing(L5Store(live)) as writer:
        _competing_draft(store, writer, first)
        _race_validation(store, writer, first)
        _shared_ancestor(store, first)
