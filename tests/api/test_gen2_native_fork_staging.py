"""Stage and cold-reopen genuine nested native fork inputs in Gen II physical storage."""
import json
import os
import shutil
import sqlite3
import subprocess
import sys
from contextlib import closing

import pytest

from beta_engine.experiment_gen2.internal import check_store
from beta_engine.experiment_gen2.l5store import L5Store
from beta_engine.experiment_gen2.ledger import GENESIS, draft_link_of, sha, u_text
from beta_engine.experiment_gen2.native_fork_chain import (
    execute_native_chain_next_match,
    inspect_native_chain,
    preview_native_chain_restore,
    restore_native_chain,
    save_native_chain_draft,
)
from beta_engine.experiment_gen2.native_fork_draft import (
    activate_native_fork_draft,
    execute_native_fork_draft,
    inspect_native_fork_draft,
)
from beta_engine.experiment_gen2.native_fork_restore import (
    inspect_native_fork_restored,
    restore_native_fork_saved,
)
from beta_engine.experiment_gen2.native_fork_saved import (
    inspect_native_fork_saved,
    save_native_fork_draft,
)
from beta_engine.experiment_gen2.native_fork_staging import (
    _get_record,
    open_staged_fork,
)
from beta_engine.infrastructure.db.saved_v2_hooks import ENVIRONMENT_VARIABLE
from tests.api.gen2_native_fork_input_proof import stage_and_reopen_inputs
from tests.api.gen2_native_fork_staging_checks import (
    _check_chain_replacement_during_report,
    _check_database_replacement_during_draft_report,
    _check_sqlite_rollback,
    assert_native_history_size,
    assert_revision_identity,
    assert_stock_view,
    assert_stored_revision,
    crash_before_commit,
)
from tests.api.gen2_native_fork_staging_checks import (
    read_private_cli as read_private_cli,
)
from tests.api.gen2_native_fork_staging_checks import (
    run_cli as run_cli,
)
from tests.api.gen2_native_fork_stock_oracle import (
    continue_stock,
    execute_and_save_stock,
    restore_stock_base,
    restore_stock_successor,
)
from tests.api.test_gen2_admin_restore import _digest
from tests.api.test_native_fork_public_continuation import Tour
from tests.api.test_saved_revision_history_api import ApiServer

pytestmark = pytest.mark.smoke


class _NativeForkHistoryProof:
    """Compare each durable Fork stage against its independent stock history."""

    def __init__(self, tmp_path, monkeypatch):
        self.tmp_path = tmp_path
        self.monkeypatch = monkeypatch
        monkeypatch.setenv(ENVIRONMENT_VARIABLE, "saved_v2")
        self.stock, self.staged = stage_and_reopen_inputs(tmp_path)
        self.nested_id = self.staged.scope["branch_id"]
        self.nested_head = self.staged.scope["expected_head"]
        self.root = self.staged.scope["expected_root"]

    def compare_stock_history(self):
        # Compare against real production HTTP preview, confirmation and Saved
        # sporting authority on the separate stock oracle. This is NOT a Gen II Save.
        with ApiServer(database_url=f"sqlite:///{self.staged.oracle}") as server:
            tour = Tour(server, self.nested_id)
            self.commit, self.result, self.view, self.stock_save, self.saved, self.stock_saved_view, self.stock_record, self.signed, self.stock_matches = (
                execute_and_save_stock(
                    server, tour, self.stock.clean_version, self.stock.next_command, self.staged.stale, self.staged.collision, self.staged.prepared, self.stock.original_runtime, self.staged.manifest,
                )
            )
            (self.stock_restore_review, self.stock_restored, self.stock_restored_view, self.restored_revision,
             self.restored_stock_record, self.stock_restore_audit, self.stock_restore_checkpoint) = restore_stock_base(
                server, tour, self.nested_id, self.nested_head, self.stock.clean_version, self.stock.original_runtime,
            )
            (self.continued_command, self.continued_preview, self.continued_commit, self.continued_result, self.continued_view,
             self.continued_stock_save, self.continued_saved, self.continued_saved_view, self.continued_record,
             self.continued_signed, self.continued_matches) = continue_stock(
                server, tour, self.stock_restored_view, self.stock.clean_version, self.stock.expected_matches,
            )
            (self.later_review, self.later_restore, self.later_view, self.later_revision, self.later_record,
             self.later_audit, self.later_checkpoint) = restore_stock_successor(
                server, tour, self.nested_id, self.saved, self.stock.clean_version, self.signed,
            )
        self.staged.assert_unchanged()
        with pytest.raises(ValueError, match="does not own"):
            check_store(self.staged.target, "run", self.nested_id)
        print("GEN2_STAGED_NEXT_MATCH_PASS", len(self.stock.expected_matches), len(self.stock_matches), self.stock.clean_version, flush=True)

    def activate_draft(self):
        # Work only on a disposable copy of the already-green staging bundle, not
        # the original source or prior input-proof file. Native draft authority is
        # deliberately incompatible with the normal L5 product runtime.
        self.draftdb = self.tmp_path / "native-draft.sqlite"
        shutil.copyfile(self.staged.target, self.draftdb)
        with self.monkeypatch.context() as fault:
            fault.setenv("G2_FAULT", "native_fork_activate_before_commit")
            with pytest.raises(RuntimeError, match="native_fork_activate_before_commit"):
                activate_native_fork_draft(self.draftdb, **self.staged.scope)
        _check_sqlite_rollback(self.monkeypatch, "revisions", lambda: activate_native_fork_draft(self.draftdb, **self.staged.scope))
        assert open_staged_fork(self.draftdb, **self.staged.scope).fingerprint == self.stock.expected_cp
        self.activated = json.loads(run_cli("activate-native-fork-draft", self.draftdb, *self.staged.args, "--root", self.root).stdout)
        assert self.activated["saved_head"] == self.nested_head and self.activated["draft_version"] == self.stock.clean_version
        assert self.activated["draft_link"] == GENESIS and self.activated["matches"] == self.stock.expected_matches
        assert not self.activated["playable"] and not self.activated["persisted"]
        with pytest.raises(ValueError, match="Native fork migration needs"):
            check_store(self.draftdb, "run", self.nested_id)
        # The ordinary runtime's supported profile must be established before
        # importing it; importing under pytest's stock environment is too early.
        # Require the exact native-authority guard from a real fresh process.
        refusal = subprocess.run([sys.executable, "-c", """
from contextlib import closing
import sys
from beta_engine.experiment_gen2.internal import configure_internal_runtime
configure_internal_runtime()
from beta_engine.experiment_gen2.runtime_l5 import L5Runtime, L5Store
with closing(L5Store(sys.argv[1], run_id="run")) as store:
    L5Runtime.open(store, "run", sys.argv[2], semantic=True)
""", str(self.draftdb), self.nested_id], capture_output=True, text=True, timeout=120)
        assert refusal.returncode != 0 and "Native fork migration needs its dedicated internal draft reader" in refusal.stderr, refusal.stderr
        with closing(L5Store(self.draftdb, run_id="run")) as store:
            with pytest.raises(ValueError, match="Native fork migration needs"):
                store.authenticated_lineage("run", self.nested_id)
        with pytest.raises(ValueError, match="cannot have a playable pointer"):
            activate_native_fork_draft(self.draftdb, **self.staged.scope)
        assert inspect_native_fork_draft(self.draftdb, expected_tail=GENESIS, **self.staged.scope) == self.activated

    def confirm_and_reopen_draft(self):
        # No write for an unconfirmed request, stale tail or wrong preview.
        def execute_draft(request, tail=GENESIS):
            return execute_native_fork_draft(self.draftdb, json.dumps(request), expected_tail=tail, **self.staged.scope)

        with pytest.raises(ValueError):
            execute_draft(dict(self.commit, explicit_confirmation=False))
        with pytest.raises(ValueError, match="tail differs"):
            execute_draft(self.commit, "f" * 64)
        with pytest.raises(ValueError, match="Confirmed preview differs"):
            execute_draft(dict(self.commit, expected_preview_fingerprint="0" * 64))
        with self.monkeypatch.context() as fault:
            fault.setenv("G2_FAULT", "native_fork_draft_before_commit")
            with pytest.raises(RuntimeError, match="native_fork_draft_before_commit"):
                execute_draft(self.commit)
        _check_sqlite_rollback(self.monkeypatch, "drafts", lambda: execute_draft(self.commit))
        with closing(sqlite3.connect(self.draftdb)) as db:
            assert db.execute("SELECT COUNT(*) FROM l5_drafts").fetchone() == (0,)
            assert db.execute("SELECT COUNT(*) FROM l5_revisions").fetchone() == (1,)
        assert inspect_native_fork_draft(self.draftdb, expected_tail=GENESIS, **self.staged.scope) == self.activated

        self.request_file = self.tmp_path / "confirmed-command.json"
        self.request_file.write_text(json.dumps(self.commit), encoding="utf-8")
        self.durable = read_private_cli("execute-native-fork-draft", self.draftdb, *self.staged.args, "--root", self.root,
                                    "--expected-tail", GENESIS, "--command-file", self.request_file)
        assert self.durable["persisted"] and not self.durable["saved"] and not self.durable["playable"]
        assert self.durable["saved_head"] == self.nested_head and self.durable["migration_root"] == self.activated["migration_root"]
        assert self.durable["draft_version"] == self.stock.clean_version + 1 and self.durable["draft_link"] != GENESIS
        assert self.durable["result"] == self.result and self.durable["matches"] == self.stock_matches
        assert self.durable["runtime_fingerprint"] == self.signed.fingerprint
        assert self.durable["checkpoint_fingerprint"] == self.view["checkpoint_fingerprint"]
        assert self.durable["tour_fingerprint"] == self.view["tour_fingerprint"]
        self.link = self.durable["draft_link"]
        # Fresh process cold replay, plus idempotent lost-response retry with the
        # previously reviewed GENESIS tail. The exact row count cannot increase.
        cold = read_private_cli("inspect-native-fork-draft", self.draftdb, *self.staged.args, "--root", self.root,
                                 "--expected-tail", self.link)
        assert cold == self.durable
        assert execute_draft(self.commit) == self.durable
        if os.name == "posix":  # Windows cannot replace the open SQLite file.
            _check_database_replacement_during_draft_report(
                self.draftdb, {**self.staged.scope, "expected_tail": self.link}, self.commit, self.monkeypatch,
            )
        with pytest.raises(ValueError, match="pending command conflicts"):
            execute_draft(dict(self.commit, expected_preview_fingerprint="0" * 64))
        with pytest.raises(ValueError, match="tail differs"):
            inspect_native_fork_draft(self.draftdb, expected_tail=GENESIS, **self.staged.scope)
        with closing(sqlite3.connect(self.draftdb)) as db:
            assert db.execute("SELECT COUNT(*) FROM l5_drafts").fetchone() == (1,)
            assert db.execute("SELECT COUNT(*) FROM l5_revisions").fetchone() == (1,)
            assert db.execute("SELECT head_revision_id, head_root FROM l5_branches").fetchone() == (
                self.nested_head, self.activated["migration_root"])

    def reject_forged_draft(self):
        # A perfectly rehashed journal with altered result is not sporting proof.
        # A rehashed migration pointer must not replace the independently pinned
        # stock input authority either. Test each on another disposable copy.
        forged = self.tmp_path / "native-draft-forged.sqlite"
        shutil.copyfile(self.draftdb, forged)
        with closing(sqlite3.connect(forged)) as db:
            raw = db.execute("SELECT body FROM l5_drafts").fetchone()[0]
            body = json.loads(raw)
            body["runtime_fingerprint"] = "0" * 64
            raw = u_text(body)
            forged_link = draft_link_of("run", self.nested_id, self.activated["migration_root"], GENESIS, 1, sha(raw))
            db.execute("UPDATE l5_drafts SET body=?, link=?", (raw.encode("utf-8"), forged_link))
            db.commit()
        with pytest.raises(ValueError, match="differs from confirmed sporting replay"):
            inspect_native_fork_draft(forged, expected_tail=forged_link, **self.staged.scope)
        foreign_root = self.tmp_path / "native-migration-forged.sqlite"
        shutil.copyfile(self.draftdb, foreign_root)
        with closing(sqlite3.connect(foreign_root)) as db:
            header = json.loads(db.execute("SELECT header FROM l5_revisions").fetchone()[0])
            header["clean_draft_version"] += 1
            raw = u_text(header)
            forged_root = sha(raw)
            db.execute("UPDATE l5_revisions SET root=?, header=?", (forged_root, raw.encode("utf-8")))
            db.execute("UPDATE l5_branches SET head_root=?", (forged_root,))
            db.commit()
        with pytest.raises(ValueError, match="HEAD differs from externally anchored inputs"):
            inspect_native_fork_draft(foreign_root, expected_tail=self.link, **self.staged.scope)
        self.staged.assert_unchanged()
        print("GEN2_NATIVE_FORK_DRAFT_PASS", len(self.stock_matches), self.stock.clean_version, self.durable["draft_version"], flush=True)

    def verify_failed_save(self):
        # Real internal Gen II immutable Save on a separate copy of the exact
        # proven dirty Working Draft. Stock HTTP Save remains an independent oracle.
        self.saveddb = self.tmp_path / "native-saved.sqlite"
        shutil.copyfile(self.draftdb, self.saveddb)
        self.dirty_digest = _digest(self.draftdb)
        assert self.stock_save["previous_viewer_branch_id"] == self.stock_save["viewer_branch_id"]
        self.reviewer = {
            "expected_tail": self.link, "expected_draft_version": self.durable["draft_version"],
            "expected_tour_fingerprint": self.durable["tour_fingerprint"],
            "expected_viewer_branch_id": self.stock_save["viewer_branch_id"],
            "revision_id": self.saved["revision_id"], "audit_event_id": self.stock_save["audit_event"]["audit_event_id"],
        }
        def save_review(**overrides):
            return save_native_fork_draft(self.saveddb, **{**self.reviewer, **overrides}, **self.staged.scope)

        with closing(sqlite3.connect(self.saveddb)) as db:
            initial_blobs = db.execute("SELECT COUNT(*) FROM l5_blobs").fetchone()[0]

        def assert_dirty_after_failure():
            with closing(sqlite3.connect(self.saveddb)) as db:
                assert db.execute("SELECT COUNT(*) FROM l5_revisions").fetchone() == (1,)
                assert db.execute("SELECT COUNT(*) FROM l5_drafts").fetchone() == (1,)
                assert db.execute("SELECT COUNT(*) FROM l5_blobs").fetchone() == (initial_blobs,)
                assert db.execute("SELECT head_revision_id,head_root FROM l5_branches").fetchone() == (
                    self.nested_head, self.activated["migration_root"])
                assert db.execute("SELECT 1 FROM sqlite_master WHERE name='l5_native_fork_audit'").fetchone() is None

        for changes, message in [
            ({"expected_tail": "f" * 64}, "tail differs"),
            ({"expected_draft_version": self.stock.clean_version}, "version is stale"),
            ({"expected_tour_fingerprint": "0" * 64}, "fingerprint is stale"),
            ({"expected_viewer_branch_id": "unreviewed-viewer"}, "unchanged Saved Viewer"),
            ({"revision_id": self.stock.original_head}, "collides with staged history"),
        ]:
            with pytest.raises(ValueError, match=message):
                save_review(**changes)
            assert_dirty_after_failure()
        for fault_name in ("native_fork_save_after_blobs", "native_fork_save_after_revision",
                           "native_fork_save_before_commit"):
            with self.monkeypatch.context() as fault:
                fault.setenv("G2_FAULT", fault_name)
                with pytest.raises(RuntimeError, match=fault_name):
                    save_review()
            assert_dirty_after_failure()

        # Real process death AFTER the HEAD move/audit/draft deletion but BEFORE
        # COMMIT. SQLite must recover the previous dirty draft on a cold open.
        crash_before_commit(self.saveddb, self.reviewer, self.staged.scope, save_native_fork_draft)
        assert_dirty_after_failure()
        assert inspect_native_fork_draft(self.saveddb, expected_tail=self.link, **self.staged.scope) == self.durable
        self.save_review = save_review

    def compare_saved_revision(self):
        self.gen2_saved = json.loads(run_cli("save-native-fork-draft", self.saveddb, *self.staged.args, "--root", self.root,
                                        "--expected-tail", self.link,
                                        "--expected-draft-version", str(self.reviewer["expected_draft_version"]),
                                        "--expected-tour-fingerprint", self.reviewer["expected_tour_fingerprint"],
                                        "--expected-viewer-branch-id", self.reviewer["expected_viewer_branch_id"],
                                        "--revision-id", self.reviewer["revision_id"],
                                        "--audit-event-id", self.reviewer["audit_event_id"]).stdout)
        assert_stock_view(self.gen2_saved, self.stock_saved_view)
        assert self.gen2_saved["saved"] and self.gen2_saved["persisted"] and not self.gen2_saved["playable"]
        assert_revision_identity(self.gen2_saved, self.saved, self.stock_record)
        assert self.gen2_saved["draft_link"] == GENESIS and self.gen2_saved["draft_version"] == self.stock_saved_view["draft_version"]
        assert self.gen2_saved["runtime_fingerprint"] == self.signed.fingerprint
        assert self.gen2_saved["matches"] == self.stock_matches
        assert self.gen2_saved["audit_event"] == {
            k: v for k, v in self.stock_save["audit_event"].items() if k != "created_at"
        }
        assert self.gen2_saved["viewer_branch_id"] == self.stock_save["viewer_branch_id"]
        with closing(L5Store(self.saveddb, run_id="run")) as store:
            assert_stored_revision(store, self.gen2_saved["record_root"], self.stock_record, verify_content_hash=True)
            assert_native_history_size(store.db, dict(revisions=2, drafts=0, audits=1))
            assert store.branch_head("run", self.nested_id) == (self.saved["revision_id"], self.gen2_saved["saved_root"])
            with pytest.raises(ValueError, match="Native fork migration needs"):
                store.authenticated_lineage("run", self.nested_id)
        with pytest.raises(ValueError, match="Native fork migration needs"):
            check_store(self.saveddb, "run", self.nested_id)
        # No extra Save or Execute is permitted on this bounded Saved successor.
        with pytest.raises(ValueError, match="HEAD differs"):
            self.save_review()
        with pytest.raises(ValueError, match="HEAD differs"):
            execute_native_fork_draft(self.saveddb, json.dumps(self.commit), expected_tail=GENESIS, **self.staged.scope)

        self.saved_root = self.gen2_saved["saved_root"]
        self.saved_db_digest = _digest(self.saveddb)
        fresh = json.loads(run_cli("inspect-native-fork-saved", self.saveddb, *self.staged.args, "--root", self.root,
                                  "--new-saved-head", self.saved["revision_id"], "--expected-saved-root", self.saved_root).stdout)
        assert fresh == self.gen2_saved and _digest(self.saveddb) == self.saved_db_digest

    def reject_forged_save(self):
        def inspect_saved_copy(path, anchor=self.saved_root):
            return inspect_native_fork_saved(path, expected_saved_head=self.saved["revision_id"],
                                             expected_saved_root=anchor, **self.staged.scope)

        with pytest.raises(ValueError, match="external review anchor"):
            inspect_saved_copy(self.saveddb, "f" * 64)
        audit_corrupt = self.tmp_path / "native-saved-audit-corrupt.sqlite"
        shutil.copyfile(self.saveddb, audit_corrupt)
        with closing(sqlite3.connect(audit_corrupt)) as db:
            db.execute("UPDATE l5_native_fork_audit SET event_digest=?", ("0" * 64,))
            db.commit()
        with pytest.raises(ValueError, match="audit row differs"):
            inspect_saved_copy(audit_corrupt)
        header_corrupt = self.tmp_path / "native-saved-header-corrupt.sqlite"
        shutil.copyfile(self.saveddb, header_corrupt)
        with closing(sqlite3.connect(header_corrupt)) as db:
            child = json.loads(db.execute("SELECT header FROM l5_revisions WHERE sequence=2").fetchone()[0])
            child["stock_content_hash"] = "0" * 64
            raw = u_text(child)
            child_root = sha(raw)
            db.execute("UPDATE l5_revisions SET header=?,root=? WHERE sequence=2", (raw.encode("utf-8"), child_root))
            db.execute("UPDATE l5_branches SET head_root=?", (child_root,))
            db.commit()
        with pytest.raises(ValueError, match="header differs from complete sporting replay"):
            inspect_saved_copy(header_corrupt, child_root)
        assert _digest(self.saveddb) == self.saved_db_digest and _digest(self.draftdb) == self.dirty_digest
        self.staged.assert_unchanged()
        print("GEN2_NATIVE_FORK_SAVED_PASS", len(self.stock_matches), self.durable["draft_version"],
              self.gen2_saved["draft_version"], self.gen2_saved["stock_content_hash"], flush=True)

    def verify_failed_restore(self):
        # Restore appends a NEW immutable revision and a real safety checkpoint;
        # neither the prior Save nor its history may be rewritten or deleted.
        self.restoredb = self.tmp_path / "native-restored.sqlite"
        shutil.copyfile(self.saveddb, self.restoredb)
        review_args = {"expected_current_head": self.gen2_saved["saved_head"],
                       "expected_current_root": self.gen2_saved["saved_root"], "target_saved_head": self.nested_head}
        self.cli_review = ("--current-saved-head", self.gen2_saved["saved_head"], "--current-saved-root", self.gen2_saved["saved_root"],
                      "--target-saved-head", self.nested_head)
        self.native_review = json.loads(run_cli("preview-native-fork-restore", self.restoredb, *self.staged.args, "--root", self.root,
                                          *self.cli_review).stdout)
        assert {k: self.native_review[k] for k in self.stock_restore_review} == self.stock_restore_review
        assert self.native_review["draft_id"] == self.stock_restored["safety_checkpoint"]["draft_id"]
        self.restore_request = {
            **review_args, "expected_draft_version": self.native_review["draft_version"],
            "expected_current_viewer_branch_id": self.native_review["current_viewer_branch_id"],
            "explicit_confirmation": True, "restore_revision_id": self.restored_revision["revision_id"],
            "checkpoint_id": self.stock_restored["safety_checkpoint"]["checkpoint_id"],
            "audit_event_id": self.stock_restored["audit_event_id"],
        }
        def restore_now(**overrides):
            return restore_native_fork_saved(self.restoredb, **{**self.restore_request, **overrides}, **self.staged.scope)

        with closing(sqlite3.connect(self.restoredb)) as db:
            restore_blobs = db.execute("SELECT COUNT(*) FROM l5_blobs").fetchone()[0]

        def assert_saved_after_restore_failure():
            with closing(sqlite3.connect(self.restoredb)) as db:
                assert_native_history_size(db, dict(revisions=2, drafts=0, audits=1))
                assert db.execute("SELECT COUNT(*) FROM l5_blobs").fetchone() == (restore_blobs,)
                assert db.execute("SELECT head_revision_id,head_root FROM l5_branches").fetchone() == (
                    self.gen2_saved["saved_head"], self.gen2_saved["saved_root"])
                assert db.execute("SELECT 1 FROM sqlite_master WHERE name='l5_native_fork_restore_checkpoint'").fetchone() is None

        for changes, message in [
            ({"explicit_confirmation": False}, "requires explicit confirmation"),
            ({"expected_current_root": "f" * 64}, "external review anchor"),
            ({"target_saved_head": self.stock.original_head}, "not the pinned migrated Saved base"),
            ({"expected_draft_version": self.stock.clean_version}, "review is stale"),
            ({"expected_current_viewer_branch_id": "unreviewed-viewer"}, "review is stale"),
            ({"restore_revision_id": self.stock.primary_head}, "collides with staged history"),
        ]:
            with pytest.raises(ValueError, match=message):
                restore_now(**changes)
            assert_saved_after_restore_failure()
        with self.monkeypatch.context() as fault:
            fault.setenv("G2_FAULT", "native_fork_restore_after_revision")
            with pytest.raises(RuntimeError, match="native_fork_restore_after_revision"):
                restore_now()
        assert_saved_after_restore_failure()
        crash_before_commit(self.restoredb, self.restore_request, self.staged.scope, restore_native_fork_saved)
        assert_saved_after_restore_failure()
        assert inspect_native_fork_saved(self.restoredb, expected_saved_head=self.gen2_saved["saved_head"],
                                         expected_saved_root=self.gen2_saved["saved_root"], **self.staged.scope) == self.gen2_saved
        self.restore_now = restore_now

    def compare_restored_revision(self):
        self.restored = json.loads(run_cli("restore-native-fork-saved", self.restoredb, *self.staged.args, "--root", self.root,
                                     *self.cli_review, "--expected-draft-version", str(self.native_review["draft_version"]),
                                     "--expected-current-viewer-branch-id", self.native_review["current_viewer_branch_id"],
                                     "--explicit-confirmation", "--restore-revision-id", self.restore_request["restore_revision_id"],
                                     "--checkpoint-id", self.restore_request["checkpoint_id"],
                                     "--audit-event-id", self.restore_request["audit_event_id"]).stdout)
        assert_stock_view(self.restored, self.stock_restored_view)
        assert self.restored["saved"] and self.restored["persisted"] and not self.restored["playable"]
        assert_revision_identity(self.restored, self.restored_revision, self.restored_stock_record)
        assert self.restored["target_saved_head"] == self.nested_head and self.restored["previous_saved_head"] == self.saved["revision_id"]
        assert self.restored["draft_link"] == GENESIS and self.restored["draft_version"] == self.stock_restored_view["draft_version"]
        assert self.restored["safety_checkpoint"] == self.stock_restore_checkpoint
        assert self.restored["audit_event"] == self.stock_restore_audit
        assert self.restored["runtime_fingerprint"] == self.stock.original_runtime.fingerprint
        assert self.restored["previous_matches"] == self.stock_matches and self.restored["matches"] == self.stock.expected_matches
        with closing(L5Store(self.restoredb, run_id="run")) as store:
            assert_stored_revision(store, self.restored["record_root"], self.restored_stock_record)
            previous_record = _get_record(store, self.gen2_saved["record_root"])
            assert previous_record.payload == self.stock_record.payload and previous_record.content_hash == self.stock_record.content_hash
            assert_native_history_size(store.db, dict(revisions=3, drafts=0, audits=2, checkpoints=1))
            assert store.branch_head("run", self.nested_id) == (self.restored["saved_head"], self.restored["saved_root"])
            with pytest.raises(ValueError, match="Native fork migration needs"):
                store.authenticated_lineage("run", self.nested_id)
        with pytest.raises(ValueError, match="Native fork migration needs"):
            check_store(self.restoredb, "run", self.nested_id)
        with pytest.raises(ValueError, match="external review anchor"):
            self.restore_now()
        self.restored_digest = _digest(self.restoredb)
        cold = json.loads(run_cli("inspect-native-fork-restored", self.restoredb, *self.staged.args, "--root", self.root,
                                 "--new-saved-head", self.restored["saved_head"], "--expected-saved-root", self.restored["saved_root"]).stdout)
        assert cold == self.restored and _digest(self.restoredb) == self.restored_digest

    def reject_forged_restore(self):
        def inspect_restored_copy(path, anchor=self.restored["saved_root"]):
            return inspect_native_fork_restored(path, expected_saved_head=self.restored["saved_head"],
                                                expected_saved_root=anchor, **self.staged.scope)

        checkpoint_corrupt = self.tmp_path / "native-restored-checkpoint-corrupt.sqlite"
        shutil.copyfile(self.restoredb, checkpoint_corrupt)
        with closing(sqlite3.connect(checkpoint_corrupt)) as db:
            db.execute("UPDATE l5_native_fork_restore_checkpoint SET checkpoint_digest=?", ("0" * 64,))
            db.commit()
        with pytest.raises(ValueError, match="safety checkpoint differs"):
            inspect_restored_copy(checkpoint_corrupt)
        forged_restore = self.tmp_path / "native-restored-header-forged.sqlite"
        shutil.copyfile(self.restoredb, forged_restore)
        with closing(sqlite3.connect(forged_restore)) as db:
            header = json.loads(db.execute("SELECT header FROM l5_revisions WHERE sequence=3").fetchone()[0])
            header["target_root"] = "f" * 64
            raw = u_text(header)
            forged_root = sha(raw)
            db.execute("UPDATE l5_revisions SET header=?,root=? WHERE sequence=3", (raw.encode("utf-8"), forged_root))
            db.execute("UPDATE l5_branches SET head_root=?", (forged_root,))
            db.commit()
        with pytest.raises(ValueError, match="header differs from complete replay"):
            inspect_restored_copy(forged_restore, forged_root)
        assert _digest(self.restoredb) == self.restored_digest and _digest(self.saveddb) == self.saved_db_digest
        assert _digest(self.draftdb) == self.dirty_digest
        self.staged.assert_unchanged()
        print("GEN2_NATIVE_FORK_RESTORE_PASS", len(self.stock_matches), len(self.restored["matches"]),
              self.gen2_saved["draft_version"], self.restored["draft_version"], self.restored["stock_content_hash"],
              self.restored["safety_checkpoint"]["content_hash"], flush=True)

    def confirm_chain_draft(self):
        # A continuation is a new confirmed command bound to the restored HEAD,
        # not a mutation of either prior immutable Saved state.
        self.chain_db = self.tmp_path / "native-chain.sqlite"
        shutil.copyfile(self.restoredb, self.chain_db)
        self.chain_args = {"expected_current_head": self.restored["saved_head"], "expected_current_root": self.restored["saved_root"]}
        self.chain_cli = ("--current-saved-head", self.restored["saved_head"], "--current-saved-root", self.restored["saved_root"])
        assert inspect_native_chain(self.chain_db, expected_tail=GENESIS, **self.chain_args, **self.staged.scope) == {
            **self.restored, "verified_revisions": 3,
        }
        self.request_file.write_text(json.dumps(self.continued_command), encoding="utf-8")
        prepared_chain = read_private_cli("prepare-native-chain-next-match", self.chain_db, *self.staged.args, "--root", self.root,
                                           *self.chain_cli, "--command-file", self.request_file)
        assert prepared_chain["preview"] == self.continued_preview and prepared_chain["result"] == self.continued_result
        assert prepared_chain["matches"] == self.continued_matches
        assert prepared_chain["candidate_checkpoint_fingerprint"] == self.continued_view["checkpoint_fingerprint"]
        assert prepared_chain["saved_head"] == self.restored["saved_head"]
        assert prepared_chain["clean_draft_version"] == self.stock.clean_version + 3
        with pytest.raises(ValueError, match="external review anchor"):
            inspect_native_chain(self.chain_db, expected_tail=GENESIS, **{**self.chain_args, "expected_current_root": "f" * 64}, **self.staged.scope)
        assert _digest(self.chain_db) == self.restored_digest

        def execute_chain(request, tail=GENESIS):
            return execute_native_chain_next_match(self.chain_db, json.dumps(request), expected_tail=tail, **self.chain_args, **self.staged.scope)

        with self.monkeypatch.context() as fault:
            fault.setenv("G2_FAULT", "native_chain_draft_before_commit")
            with pytest.raises(RuntimeError, match="native_chain_draft_before_commit"):
                execute_chain(self.continued_commit)
        assert inspect_native_chain(self.chain_db, expected_tail=GENESIS, **self.chain_args, **self.staged.scope)["verified_revisions"] == 3
        if os.name == "posix":
            _check_chain_replacement_during_report(self.chain_db, {**self.staged.scope, **self.chain_args}, self.continued_commit, self.monkeypatch)
        self.request_file.write_text(json.dumps(self.continued_commit), encoding="utf-8")
        self.chain_draft = read_private_cli("execute-native-chain-next-match", self.chain_db, *self.staged.args, "--root", self.root,
                                        *self.chain_cli, "--expected-tail", GENESIS, "--command-file", self.request_file)
        assert self.chain_draft["saved_root"] == self.restored["saved_root"]
        assert self.chain_draft["migration_root"] == self.restored["migration_root"]
        assert self.chain_draft["draft_version"] == self.continued_view["draft_version"]
        assert self.chain_draft["matches"] == self.continued_matches and self.chain_draft["result"] == self.continued_result
        assert self.chain_draft["runtime_fingerprint"] == self.continued_signed.fingerprint
        assert self.chain_draft["tour_fingerprint"] == self.continued_view["tour_fingerprint"]
        assert self.chain_draft["checkpoint_fingerprint"] == self.continued_view["checkpoint_fingerprint"]
        assert execute_chain(self.continued_commit) == self.chain_draft
        with pytest.raises(ValueError, match="pending command conflicts"):
            execute_chain(dict(self.continued_commit, expected_preview_fingerprint="0" * 64))

    def compare_chain_save(self):
        chain_tail = self.chain_draft["draft_link"]
        chain_review = {
            "expected_tail": chain_tail, "expected_draft_version": self.chain_draft["draft_version"],
            "expected_tour_fingerprint": self.chain_draft["tour_fingerprint"],
            "expected_viewer_branch_id": self.continued_stock_save["viewer_branch_id"],
            "revision_id": self.continued_saved["revision_id"],
            "audit_event_id": self.continued_stock_save["audit_event"]["audit_event_id"],
        }

        def save_chain(**overrides):
            return save_native_chain_draft(self.chain_db, **{**chain_review, **overrides}, **self.chain_args, **self.staged.scope)

        with pytest.raises(ValueError, match="already in history"):
            save_chain(revision_id=self.saved["revision_id"])
        with pytest.raises(ValueError, match="review is stale"):
            save_chain(expected_draft_version=self.stock.clean_version)
        with closing(sqlite3.connect(self.chain_db)) as db:
            chain_blobs = db.execute("SELECT COUNT(*) FROM l5_blobs").fetchone()
        with self.monkeypatch.context() as fault:
            fault.setenv("G2_FAULT", "native_chain_save_before_commit")
            with pytest.raises(RuntimeError, match="native_chain_save_before_commit"):
                save_chain()
        assert inspect_native_chain(self.chain_db, expected_tail=chain_tail, **self.chain_args, **self.staged.scope) == self.chain_draft
        with closing(sqlite3.connect(self.chain_db)) as db:
            assert db.execute("SELECT COUNT(*) FROM l5_blobs").fetchone() == chain_blobs
            assert db.execute("SELECT COUNT(*) FROM l5_revisions").fetchone() == (3,)
            assert db.execute("SELECT COUNT(*) FROM l5_native_fork_audit").fetchone() == (2,)
        self.chain_saved = read_private_cli("save-native-chain-draft", self.chain_db, *self.staged.args, "--root", self.root, *self.chain_cli,
                                        "--expected-tail", chain_tail,
                                        "--expected-draft-version", str(chain_review["expected_draft_version"]),
                                        "--expected-tour-fingerprint", chain_review["expected_tour_fingerprint"],
                                        "--expected-viewer-branch-id", chain_review["expected_viewer_branch_id"],
                                        "--revision-id", chain_review["revision_id"],
                                        "--audit-event-id", chain_review["audit_event_id"])
        assert_stock_view(self.chain_saved, self.continued_saved_view)
        assert self.chain_saved["verified_revisions"] == 4
        assert_revision_identity(self.chain_saved, self.continued_saved, self.continued_record)
        assert self.chain_saved["draft_version"] == self.continued_saved_view["draft_version"]
        assert self.chain_saved["matches"] == self.continued_matches
        assert self.chain_saved["audit_event"] == {k: v for k, v in self.continued_stock_save["audit_event"].items() if k != "created_at"}
        with closing(L5Store(self.chain_db, run_id="run")) as store:
            assert_stored_revision(store, self.chain_saved["record_root"], self.continued_record)
            assert_native_history_size(store.db, dict(revisions=4, audits=3, checkpoints=1, drafts=0))
            assert store.revision_root(self.restored["saved_head"]) == self.restored["saved_root"]
            assert store.revision_root(self.gen2_saved["saved_head"]) == self.gen2_saved["saved_root"]
        self.chain_digest = _digest(self.chain_db)
        self.final_cli = ("--current-saved-head", self.chain_saved["saved_head"], "--current-saved-root", self.chain_saved["saved_root"])
        assert read_private_cli("inspect-native-chain", self.chain_db, *self.staged.args, "--root", self.root, *self.final_cli,
                                  "--expected-tail", GENESIS) == self.chain_saved
        assert _digest(self.chain_db) == self.chain_digest

    def reject_forged_chain(self):
        forged_chain = self.tmp_path / "native-chain-forged.sqlite"
        shutil.copyfile(self.chain_db, forged_chain)
        with closing(sqlite3.connect(forged_chain)) as db:
            header = json.loads(db.execute("SELECT header FROM l5_revisions WHERE sequence=4").fetchone()[0])
            header["parent_root"] = "f" * 64
            raw = u_text(header)
            forged_root = sha(raw)
            db.execute("UPDATE l5_revisions SET header=?,root=? WHERE sequence=4", (raw.encode("utf-8"), forged_root))
            db.execute("UPDATE l5_branches SET head_root=?", (forged_root,))
            db.commit()
        with pytest.raises(ValueError, match="header does not match its bound root"):
            inspect_native_chain(forged_chain, expected_tail=GENESIS, expected_current_head=self.chain_saved["saved_head"],
                                 expected_current_root=forged_root, **self.staged.scope)
        with pytest.raises(ValueError, match="Native fork migration needs"):
            check_store(self.chain_db, "run", self.nested_id)
        assert _digest(self.chain_db) == self.chain_digest and _digest(self.restoredb) == self.restored_digest
        assert _digest(self.saveddb) == self.saved_db_digest and _digest(self.draftdb) == self.dirty_digest
        self.staged.assert_unchanged()
        print("GEN2_NATIVE_FORK_CHAIN_PASS", self.stock.clean_version + 1, self.stock.clean_version + 2, self.stock.clean_version + 3,
              self.chain_draft["draft_version"], self.chain_saved["draft_version"], self.chain_saved["verified_revisions"],
              self.chain_saved["stock_content_hash"], flush=True)

    def verify_failed_chain_restore(self):
        # A generic lineage reader also proves clean pre-Restore nodes.
        pre_restore_review = preview_native_chain_restore(
            self.saveddb, expected_current_head=self.gen2_saved["saved_head"], expected_current_root=self.gen2_saved["saved_root"],
            target_saved_head=self.nested_head, **self.staged.scope)
        assert pre_restore_review == self.native_review
        assert inspect_native_chain(self.saveddb, expected_current_head=self.gen2_saved["saved_head"],
                                    expected_current_root=self.gen2_saved["saved_root"], expected_tail=GENESIS, **self.staged.scope) == {
            **self.gen2_saved, "verified_revisions": 2,
        }

        self.later_db = self.tmp_path / "native-chain-restored.sqlite"
        shutil.copyfile(self.chain_db, self.later_db)
        later_args = {"expected_current_head": self.chain_saved["saved_head"], "expected_current_root": self.chain_saved["saved_root"],
                      "target_saved_head": self.gen2_saved["saved_head"]}
        self.later_cli = (*self.final_cli, "--target-saved-head", self.gen2_saved["saved_head"])
        later_native_review = read_private_cli("preview-native-chain-restore", self.later_db, *self.staged.args, "--root", self.root,
                                                 *self.later_cli)
        assert {k: later_native_review[k] for k in self.later_review} == self.later_review
        assert later_native_review["target_root"] == self.gen2_saved["saved_root"]
        self.later_request = {
            **later_args, "expected_draft_version": later_native_review["draft_version"],
            "expected_current_viewer_branch_id": later_native_review["current_viewer_branch_id"],
            "explicit_confirmation": True, "restore_revision_id": self.later_revision["revision_id"],
            "checkpoint_id": self.later_restore["safety_checkpoint"]["checkpoint_id"], "audit_event_id": self.later_restore["audit_event_id"],
        }

        def restore_chain(**overrides):
            return restore_native_chain(self.later_db, **{**self.later_request, **overrides}, **self.staged.scope)

        for values, message in [
            ({"explicit_confirmation": False}, "requires explicit confirmation"),
            ({"target_saved_head": self.stock.original_head}, "not a verified earlier owned"),
            ({"target_saved_head": self.chain_saved["saved_head"]}, "not a verified earlier owned"),
            ({"expected_draft_version": self.stock.clean_version}, "review is stale"),
            ({"checkpoint_id": self.stock_restore_checkpoint["checkpoint_id"]}, "already exists in history"),
            ({"restore_revision_id": self.restored["saved_head"]}, "already exists in history"),
            ({"audit_event_id": self.gen2_saved["audit_event"]["audit_event_id"]}, "already exists in history"),
        ]:
            with pytest.raises(ValueError, match=message):
                restore_chain(**values)
        with closing(sqlite3.connect(self.later_db)) as db:
            later_blobs = db.execute("SELECT COUNT(*) FROM l5_blobs").fetchone()
        with self.monkeypatch.context() as fault:
            fault.setenv("G2_FAULT", "native_chain_restore_before_commit")
            with pytest.raises(RuntimeError, match="native_chain_restore_before_commit"):
                restore_chain()
        with closing(sqlite3.connect(self.later_db)) as db:
            assert db.execute("SELECT COUNT(*) FROM l5_blobs").fetchone() == later_blobs
            assert_native_history_size(db, dict(revisions=4, checkpoints=1, audits=3))
        assert inspect_native_chain(self.later_db, expected_current_head=self.chain_saved["saved_head"],
                                    expected_current_root=self.chain_saved["saved_root"], expected_tail=GENESIS, **self.staged.scope) == self.chain_saved

    def compare_chain_restore(self):
        later = read_private_cli("restore-native-chain", self.later_db, *self.staged.args, "--root", self.root, *self.later_cli,
                                   "--expected-draft-version", str(self.later_request["expected_draft_version"]),
                                   "--expected-current-viewer-branch-id", self.later_request["expected_current_viewer_branch_id"],
                                   "--explicit-confirmation", "--restore-revision-id", self.later_request["restore_revision_id"],
                                   "--checkpoint-id", self.later_request["checkpoint_id"],
                                   "--audit-event-id", self.later_request["audit_event_id"])
        assert_stock_view(later, self.later_view)
        assert later["verified_revisions"] == 5 and later["draft_version"] == self.later_view["draft_version"]
        assert_revision_identity(later, self.later_revision, self.later_record)
        assert later["runtime_fingerprint"] == self.signed.fingerprint
        assert later["target_saved_head"] == self.gen2_saved["saved_head"] and later["matches"] == self.stock_matches
        assert later["previous_matches"] == self.continued_matches and later["previous_saved_head"] == self.chain_saved["saved_head"]
        assert later["audit_event"] == self.later_audit and later["safety_checkpoint"] == self.later_checkpoint
        with closing(L5Store(self.later_db, run_id="run")) as store:
            assert_stored_revision(store, later["record_root"], self.later_record)
            assert_native_history_size(store.db, dict(revisions=5, audits=4, checkpoints=2, drafts=0))
            assert store.revision_root(self.restored["saved_head"]) == self.restored["saved_root"]
            assert store.revision_root(self.chain_saved["saved_head"]) == self.chain_saved["saved_root"]
        later_digest = _digest(self.later_db)
        assert read_private_cli("inspect-native-chain", self.later_db, *self.staged.args, "--root", self.root,
                                  "--current-saved-head", later["saved_head"], "--current-saved-root", later["saved_root"],
                                  "--expected-tail", GENESIS) == later
        assert _digest(self.later_db) == later_digest and _digest(self.chain_db) == self.chain_digest
        broken_checkpoint = self.tmp_path / "native-chain-second-checkpoint-forged.sqlite"
        shutil.copyfile(self.later_db, broken_checkpoint)
        with closing(sqlite3.connect(broken_checkpoint)) as db:
            db.execute("UPDATE l5_native_fork_restore_checkpoint SET checkpoint_digest=? WHERE checkpoint_id=?",
                       ("0" * 64, self.later_request["checkpoint_id"]))
            db.commit()
        with pytest.raises(ValueError, match="safety checkpoint differs"):
            inspect_native_chain(broken_checkpoint, expected_current_head=later["saved_head"],
                                 expected_current_root=later["saved_root"], expected_tail=GENESIS, **self.staged.scope)
        assert _digest(self.saveddb) == self.saved_db_digest and _digest(self.restoredb) == self.restored_digest
        assert _digest(self.draftdb) == self.dirty_digest
        self.staged.assert_unchanged()
        print("GEN2_NATIVE_FORK_CHAIN_RESTORE_PASS", self.chain_saved["draft_version"], later["draft_version"],
              later["verified_revisions"], later["stock_content_hash"], later["safety_checkpoint"]["content_hash"], flush=True)


def test_stage_native_fork_inputs_reopens_exact_inherited_and_owned_matches(tmp_path, monkeypatch):
    proof = _NativeForkHistoryProof(tmp_path, monkeypatch)
    proof.compare_stock_history()
    proof.activate_draft()
    proof.confirm_and_reopen_draft()
    proof.reject_forged_draft()
    proof.verify_failed_save()
    proof.compare_saved_revision()
    proof.reject_forged_save()
    proof.verify_failed_restore()
    proof.compare_restored_revision()
    proof.reject_forged_restore()
    proof.confirm_chain_draft()
    proof.compare_chain_save()
    proof.reject_forged_chain()
    proof.verify_failed_chain_restore()
    proof.compare_chain_restore()
