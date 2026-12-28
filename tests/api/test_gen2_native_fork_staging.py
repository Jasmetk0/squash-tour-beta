"""Stage and cold-reopen genuine nested native fork inputs in Gen II physical storage."""
from contextlib import closing
import json
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory

import pytest

from beta_engine.application.native_fork_runtime_reducer import source_inputs, tour_fingerprint
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.experiment_gen2.internal import check_store
from beta_engine.experiment_gen2.l5store import L5Store
from beta_engine.experiment_gen2.native_fork_staging import _get_record, _restore_scope, open_staged_fork, prepare_staged_next_match
from beta_engine.experiment_gen2.ledger import GENESIS, draft_link_of, sha, u_text
from beta_engine.experiment_gen2.native_fork_draft import (
    activate_native_fork_draft, execute_native_fork_draft, inspect_native_fork_draft,
)
from beta_engine.experiment_gen2.native_fork_saved import save_native_fork_draft, inspect_native_fork_saved
from beta_engine.experiment_gen2.native_fork_restore import (
    restore_native_fork_saved, inspect_native_fork_restored,
)
from beta_engine.experiment_gen2.native_fork_chain import (
    inspect_native_chain, execute_native_chain_next_match, save_native_chain_draft,
    preview_native_chain_restore, restore_native_chain,
)
from beta_engine.infrastructure.db.models import BranchRevisionAuditEventModel, BranchSavedRevisionCheckpointModel
from beta_engine.infrastructure.db.native_fork_runtime_state import load_runtime, native_read_proof_scope
from beta_engine.infrastructure.db.saved_v2_hooks import ENVIRONMENT_VARIABLE
from tests.api.test_calendar_global_slots import ready
from tests.api.test_calendar_tour_flow import command, execute, inspect, save_tour
from tests.api.test_gen2_admin_restore import _digest
from tests.api.test_gen2_internal import invoke
from tests.api.test_native_fork_public_continuation import Tour, fork
from tests.api.test_saved_revision_history_api import ApiServer, _request

pytestmark = pytest.mark.smoke


def run_cli(*args, check=True):
    return subprocess.run(invoke(*args), capture_output=True, text=True, check=check, timeout=120)


def read_private_cli(*args, check=True):
    with TemporaryDirectory(dir=args[1].parent) as directory:
        report = Path(directory) / "report.json"
        process = run_cli(*args, "--report-file", report, check=check)
        assert not process.stdout
        return json.loads(report.read_text(encoding="utf-8")) if check else process


def _check_database_replacement_during_draft_report(path, scope, request, tail, monkeypatch):
    from beta_engine.experiment_gen2 import native_fork_draft
    from beta_engine.experiment_gen2.ledger import G2ConflictError

    original_report = native_fork_draft._report
    for operation in ("inspect", "retry"):
        active = path.with_name(f"draft-{operation}-active.sqlite")
        incoming = path.with_name(f"draft-{operation}-incoming.sqlite")
        shutil.copyfile(path, active)
        shutil.copyfile(path, incoming)
        previous_file = active.stat().st_ino
        incoming_file = incoming.stat().st_ino

        def replace_before_return(*args):
            report = original_report(*args)
            os.replace(incoming, active)
            return report

        with monkeypatch.context() as fault:
            fault.setattr(native_fork_draft, "_report", replace_before_return)
            with pytest.raises(G2ConflictError, match="store file was replaced"):
                if operation == "inspect":
                    inspect_native_fork_draft(active, expected_tail=tail, **scope)
                else:
                    execute_native_fork_draft(active, json.dumps(request), expected_tail=tail, **scope)
        assert active.stat().st_ino == incoming_file != previous_file
        with closing(sqlite3.connect(active)) as db:
            assert db.execute("SELECT COUNT(*) FROM l5_drafts").fetchone() == (1,)
            assert db.execute("SELECT COUNT(*) FROM l5_revisions").fetchone() == (1,)


def _check_chain_replacement_during_report(path, scope, request, monkeypatch):
    from beta_engine.experiment_gen2 import native_fork_chain
    from beta_engine.experiment_gen2.ledger import G2ConflictError

    original = native_fork_chain._draft_report
    for operation in ("inspect", "append"):
        active = path.with_name(f"chain-{operation}-active.sqlite")
        incoming = path.with_name(f"chain-{operation}-incoming.sqlite")
        shutil.copyfile(path, active)
        shutil.copyfile(path, incoming)

        def replace_before_return(*args):
            report = original(*args)
            os.replace(incoming, active)
            return report

        with monkeypatch.context() as fault:
            fault.setattr(native_fork_chain, "_draft_report", replace_before_return)
            with pytest.raises(G2ConflictError, match="store file was replaced"):
                if operation == "inspect":
                    inspect_native_chain(active, expected_tail=GENESIS, **scope)
                else:
                    execute_native_chain_next_match(active, json.dumps(request), expected_tail=GENESIS, **scope)
        assert not incoming.exists()
        assert _digest(active) == _digest(path)


def _check_sqlite_rollback(monkeypatch, table, write):
    original = L5Store.assert_same_file

    def inject(store):
        original(store)
        if table == "revisions":
            store.db.execute(
                "CREATE TEMP TRIGGER abort_save BEFORE INSERT ON main.l5_revisions "
                "BEGIN SELECT RAISE(ROLLBACK, 'write aborted'); END"
            )
        else:
            store.db.execute(
                "CREATE TEMP TRIGGER abort_save BEFORE INSERT ON main.l5_drafts "
                "BEGIN SELECT RAISE(ROLLBACK, 'write aborted'); END"
            )

    with monkeypatch.context() as fault:
        fault.setattr(L5Store, "assert_same_file", inject)
        with pytest.raises(sqlite3.IntegrityError, match="write aborted"):
            write()


def test_stage_native_fork_inputs_reopens_exact_inherited_and_owned_matches(tmp_path, monkeypatch):
    monkeypatch.setenv(ENVIRONMENT_VARIABLE, "saved_v2")
    source, target, rejected, corrupt = (tmp_path / name for name in (
        "source.sqlite", "staged.sqlite", "rejected.sqlite", "corrupt.sqlite"))
    with ApiServer(database_url=f"sqlite:///{source}") as stock:
        repo = ready(stock, 52, population=8)
        execute(stock, command(inspect(stock), "next-match", name="original-partial"))
        original_head = save_tour(stock)["revision_id"]
        primary = fork(stock, original_head, name="Primary alternative")
        primary_id = primary["branch_id"]
        primary_tour = Tour(stock, primary_id)
        primary_tour.execute("next-match", "primary-match")
        primary_head = primary_tour.save()["revision_id"]
        nested = fork(stock, primary_head, branch=primary_id, name="Nested alternative")
        nested_id = nested["branch_id"]
        nested_tour = Tour(stock, nested_id)
        nested_tour.execute("next-match", "nested-match")
        nested_head = nested_tour.save()["revision_id"]
        # Advance both ancestors after the nested fork's historic source was bound.
        primary_tour.execute("next-slot", "primary-later")
        primary_later = primary_tour.save()["revision_id"]
        execute(stock, command(inspect(stock), "next-slot", name="original-later"))
        original_later = save_tour(stock)["revision_id"]
        record = repo.get_branch_saved_revision(revision_id=nested_head)
        original_runtime = load_runtime(record.payload)
        clean_view = nested_tour.view()
        assert clean_view["saved_head_revision_id"] == nested_head and clean_view["saved"]
        clean_version = clean_view["draft_version"]
        assert clean_version > 0
        next_command = command(clean_view, "next-match", name="staged-next-match")
        with repo._session_factory() as session, native_read_proof_scope():
            cp = source_inputs(record, repo, session).checkpoint
            expected_matches = [{"match_id": m.match_id, "branch_id": m.branch_id,
                                 "content_hash": canonical_hash(m.model_dump(mode="json"))}
                                for m in cp.played_continuations]
            expected_cp = cp.fingerprint
        assert [m["branch_id"] for m in expected_matches] == ["branch", primary_id, nested_id]

    # Release the stopped stock server's pooled SQLite handles before moving its file.
    repo._engine.dispose()
    original_digest = _digest(source)
    args = ("--run", "run", "--branch", nested_id, "--saved-head", nested_head,
            "--source-content-hash", record.content_hash)
    denied = run_cli("stage-fork-inputs", source, rejected, *args[:-1], "0" * 64, check=False)
    assert denied.returncode != 0 and not rejected.exists()
    staged = json.loads(run_cli("stage-fork-inputs", source, target, *args).stdout)
    assert staged["playable"] is False and staged["match_count"] == 3
    assert staged["head"] == nested_head and _digest(source) == original_digest
    assert staged["schema_version"] == "g2.l5.stock_native_fork_inputs.v3"
    assert staged["clean_draft_version"] == clean_version
    root = staged["root"]
    # No normal runtime pointer may be mounted by check_store.
    with pytest.raises(ValueError, match="does not own"):
        check_store(target, "run", nested_id)
    stat = target.stat()
    with closing(L5Store.inspection_reader(str(target), "run", (stat.st_dev, stat.st_ino))) as store:
        manifest = store.get_json(root)
        assert manifest["clean_draft_version"] == clean_version
        assert {original_head, primary_head, nested_head} <= set(manifest["records"])
        assert original_later not in manifest["records"] and primary_later not in manifest["records"]
        original_digest_ref = manifest["records"][original_head]
        head_ref = store.get_json(manifest["records"][nested_head])
        root_ref = store.get_json(manifest["records"][manifest["dependencies"]["root_saved_revision_id"]])
        # Exact native baseline shared physically as one content-addressed blob;
        # new target journal/slots are stored separately from that immutable root.
        head_parts = head_ref["content"]["native_fork_runtime"]["parts"]
        root_parts = root_ref["content"]["native_fork_runtime"]["parts"]
        assert head_parts[0] == root_parts[0] and head_parts[0]["kind"] == "sub"
        assert head_parts[6]["kind"] == "seq" and len(head_parts[6]["elements"]) == 1
        assert not root_parts[6]["elements"]
        assert store.db.execute("SELECT COUNT(*) FROM l5_branches").fetchone() == (0,)

    # Move the synthetic original away before a fresh-process inspection.
    # No original stock DB path is passed or retained in the staging root.
    # The independent oracle is a disposable stock copy captured BEFORE
    # executing the new command. Neither staged preparation nor oracle
    # execution changes the original generated stock checkpoint.
    oracle = tmp_path / "stock-oracle.sqlite"
    with closing(sqlite3.connect(source.resolve().as_uri() + "?mode=ro", uri=True)) as src, \
            closing(sqlite3.connect(oracle)) as dst:
        src.backup(dst)
    moved = source.with_name("source-independent-copy.sqlite")
    source.rename(moved)
    staged_digest = _digest(target)
    observed = json.loads(run_cli("inspect-fork-inputs", target, *args, "--root", root).stdout)
    assert observed == {"playable": False, "checkpoint_fingerprint": expected_cp,
                        "matches": expected_matches}
    assert _digest(target) == staged_digest and _digest(moved) == original_digest
    # Delete one actual source envelope blob from a separate disposable copy.
    # The externally pinned root is intact; the required historical source is not.
    shutil.copyfile(target, corrupt)
    with closing(sqlite3.connect(corrupt)) as db:
        db.execute("DELETE FROM l5_blobs WHERE digest=?", (original_digest_ref,))
        db.commit()
    assert run_cli("inspect-fork-inputs", corrupt, *args, "--root", root, check=False).returncode != 0
    assert run_cli("inspect-fork-inputs", target, *args, "--root", "f" * 64, check=False).returncode != 0
    assert run_cli("inspect-fork-inputs", target, *args[:-1], "0" * 64,
                   "--root", root, check=False).returncode != 0
    foreign = ("--run", "run", "--branch", primary_id, "--saved-head", nested_head,
               "--source-content-hash", record.content_hash)
    assert run_cli("inspect-fork-inputs", target, *foreign, "--root", root, check=False).returncode != 0
    assert _digest(target) == staged_digest and _digest(moved) == original_digest
    print("GEN2_NATIVE_FORK_INPUTS_PASS", len(expected_matches), len(manifest["records"]), flush=True)

    def prepare_from_staging(cmd, *, check=True):
        request_file = tmp_path / "prepared-command.json"
        request_file.write_text(json.dumps(cmd), encoding="utf-8")
        return read_private_cli("prepare-staged-fork", target, *args, "--root", root,
                       "--command-file", request_file, check=check)

    # Reconstruct the prior input-only manifest shape on a separate synthetic
    # copy. Old v1 staging remains readable but cannot invent a draft version.
    legacy = tmp_path / "legacy-v1-inputs.sqlite"
    shutil.copyfile(target, legacy)
    with closing(L5Store(legacy, run_id="run")) as store:
        legacy_manifest = {k: v for k, v in manifest.items() if k not in {"clean_draft_version", "restore_scope"}}
        legacy_manifest["schema_version"] = "g2.l5.stock_native_fork_inputs.v1"
        legacy_root = store.put_blob(u_text(legacy_manifest))
    legacy_scope = {"run_id": "run", "branch_id": nested_id, "expected_head": nested_head,
                    "expected_content_hash": record.content_hash, "expected_root": legacy_root}
    assert open_staged_fork(legacy, **legacy_scope).fingerprint == expected_cp
    with pytest.raises(ValueError, match="anchored clean draft version v2"):
        prepare_staged_next_match(legacy, json.dumps(next_command), **legacy_scope)

    prepared = prepare_from_staging(next_command)
    # Old v2 bundles still support exactly the previous preparation behavior,
    # but cannot claim the actual stock draft identity required for Restore.
    legacy_v2 = tmp_path / "legacy-v2-inputs.sqlite"
    shutil.copyfile(target, legacy_v2)
    with closing(L5Store(legacy_v2, run_id="run")) as store:
        v2_manifest = {k: v for k, v in manifest.items() if k != "restore_scope"}
        v2_manifest["schema_version"] = "g2.l5.stock_native_fork_inputs.v2"
        v2_root = store.put_blob(u_text(v2_manifest))
    assert prepare_staged_next_match(legacy_v2, json.dumps(next_command),
                                     **{**legacy_scope, "expected_root": v2_root}) == prepared
    with pytest.raises(ValueError, match="anchored stock draft identity v3"):
        _restore_scope(record, v2_manifest)
    assert prepared["playable"] is False and prepared["persisted"] is False
    assert prepared["clean_draft_version"] == clean_version
    assert prepared["matches"][:-1] == expected_matches
    assert prepared["matches"][-1]["branch_id"] == nested_id
    assert len(prepared["matches"]) == 4
    stale = dict(next_command, expected_tour_fingerprint="0" * 64)
    denied_stale = prepare_from_staging(stale, check=False)
    assert denied_stale.returncode != 0 and "Source HEAD or sporting/Tour input changed" in denied_stale.stderr
    collision = dict(next_command, command_id="original-partial")
    denied_collision = prepare_from_staging(collision, check=False)
    assert denied_collision.returncode != 0 and "Command ID collides with existing sporting history" in denied_collision.stderr
    assert _digest(target) == staged_digest and _digest(moved) == original_digest

    # Compare against real production HTTP preview, confirmation and Saved
    # sporting authority on the separate stock oracle. This is NOT a Gen II Save.
    with ApiServer(database_url=f"sqlite:///{oracle}") as server:
        tour = Tour(server, nested_id)
        assert tour.view()["draft_version"] == clean_version
        status, stock_preview = _request("POST", tour.url + "/preview", next_command)
        assert status == 200 and stock_preview == prepared["preview"]
        for invalid in (stale, collision):
            code, _ = _request("POST", tour.url + "/preview", invalid)
            assert 400 <= code < 500
        commit = {"command": next_command, "expected_preview_fingerprint": stock_preview["preview_fingerprint"],
                  "explicit_confirmation": True}
        status, result = _request("POST", tour.url + "/execute", commit)
        assert status == 201 and result == prepared["result"]
        view = tour.view()
        assert view["draft_version"] == clean_version + 1 and not view["saved"]
        assert view["checkpoint_fingerprint"] == prepared["candidate_checkpoint_fingerprint"]
        save_status, stock_save = _request("POST", tour.url + "/save", {
            "expected_draft_version": view["draft_version"],
            "expected_calendar_tour_fingerprint": view["tour_fingerprint"],
        })
        assert save_status == 201, stock_save
        saved = stock_save["saved_revision"]
        stock_saved_view = tour.view()
        assert stock_saved_view["saved"] and stock_saved_view["saved_head_revision_id"] == saved["revision_id"]
        assert stock_saved_view["draft_version"] == clean_version + 2
        stock_repo = server.app.state.runtime.repository
        stock_record = stock_repo.get_branch_saved_revision(revision_id=saved["revision_id"])
        signed = load_runtime(stock_record.payload)
        assert signed.journal[:-1] == original_runtime.journal
        assert signed.journal[-1].request == commit and signed.journal[-1].result == result
        assert signed.journal[-1].draft_version_before == clean_version
        assert signed.tour.receipts[:-1] == original_runtime.tour.receipts
        receipt = signed.tour.receipts[-1]
        assert receipt.command_id == next_command["command_id"]
        assert receipt.request == commit and receipt.result == result
        before_confirmation = signed.model_copy(update={
            "journal": original_runtime.journal,
            "tour": signed.tour.model_copy(update={"receipts": signed.tour.receipts[:-1]}),
        })
        assert before_confirmation.tour.fingerprint == prepared["candidate_tour_fingerprint"]
        assert before_confirmation.fingerprint == prepared["candidate_runtime_fingerprint"]
        assert view["tour_fingerprint"] == tour_fingerprint(signed, clean_version + 1)
        with stock_repo._session_factory() as session, native_read_proof_scope():
            stock_cp = source_inputs(stock_record, stock_repo, session).checkpoint
            stock_matches = [{"match_id": m.match_id, "branch_id": m.branch_id,
                              "content_hash": canonical_hash(m.model_dump(mode="json"))}
                             for m in stock_cp.played_continuations]
        assert stock_matches == prepared["matches"]
        assert manifest["restore_scope"]["draft_id"] == stock_save["working_draft"]["draft_id"]
        assert manifest["restore_scope"]["viewer_branch_id"] == stock_save["viewer_branch_id"]
        # Actual independent production HTTP preflight and Restore on the
        # stock ORACLE only, after capturing the previously verified Save.
        restore_url = server.base_url + f"/run-containers/run/branches/{nested_id}/saved-revisions/{nested_head}"
        restore_status, stock_restore_review = _request("GET", restore_url + "/restore-preflight")
        assert restore_status == 200 and stock_restore_review["can_restore"], stock_restore_review
        restore_status, stock_restored = _request("POST", restore_url + "/restore", {
            "expected_head_saved_revision_id": stock_restore_review["saved_head_revision_id"],
            "expected_draft_version": stock_restore_review["draft_version"],
            "expected_current_viewer_branch_id": stock_restore_review["current_viewer_branch_id"],
            "explicit_confirmation": True,
        })
        assert restore_status == 201, stock_restored
        stock_restored_view = tour.view()
        restored_revision = stock_restored["saved_revision"]
        assert stock_restored_view["saved_head_revision_id"] == restored_revision["revision_id"]
        assert stock_restored_view["saved"] and stock_restored_view["draft_version"] == clean_version + 3
        restored_stock_record = stock_repo.get_branch_saved_revision(revision_id=restored_revision["revision_id"])
        assert load_runtime(restored_stock_record.payload).fingerprint == original_runtime.fingerprint
        # Restore HTTP returns the checkpoint projection and audit ID. Read the
        # actual rows on the disposable oracle for full deterministic equality.
        with stock_repo._session_factory() as session:
            audit_row = session.get(BranchRevisionAuditEventModel, stock_restored["audit_event_id"])
            checkpoint_row = session.get(BranchSavedRevisionCheckpointModel, stock_restored["safety_checkpoint"]["checkpoint_id"])
            assert audit_row is not None and checkpoint_row is not None
            stock_restore_audit = {key: getattr(audit_row, key) for key in (
                "audit_event_id", "run_id", "branch_id", "saved_revision_id", "event_kind")}
            stock_restore_audit["payload"] = json.loads(audit_row.payload_json)
            stock_restore_checkpoint = {key: getattr(checkpoint_row, key) for key in (
                "checkpoint_id", "run_id", "branch_id", "saved_revision_id", "target_saved_revision_id",
                "restore_saved_revision_id", "kind", "draft_id", "draft_version", "viewer_branch_id",
                "content_hash_algorithm", "content_hash")}
            assert {k: stock_restore_checkpoint[k] for k in stock_restored["safety_checkpoint"]} == stock_restored["safety_checkpoint"]

        # An independent second stock HTTP cycle from the restored Saved HEAD.
        continued_command = command(stock_restored_view, "next-match", name="after-restored-next-match")
        status, continued_preview = _request("POST", tour.url + "/preview", continued_command)
        assert status == 200, continued_preview
        continued_commit = {"command": continued_command,
                            "expected_preview_fingerprint": continued_preview["preview_fingerprint"],
                            "explicit_confirmation": True}
        status, continued_result = _request("POST", tour.url + "/execute", continued_commit)
        assert status == 201, continued_result
        continued_view = tour.view()
        assert continued_view["draft_version"] == clean_version + 4 and not continued_view["saved"]
        status, continued_stock_save = _request("POST", tour.url + "/save", {
            "expected_draft_version": continued_view["draft_version"],
            "expected_calendar_tour_fingerprint": continued_view["tour_fingerprint"],
        })
        assert status == 201, continued_stock_save
        continued_saved = continued_stock_save["saved_revision"]
        continued_saved_view = tour.view()
        assert continued_saved_view["saved"] and continued_saved_view["draft_version"] == clean_version + 5
        continued_record = stock_repo.get_branch_saved_revision(revision_id=continued_saved["revision_id"])
        continued_signed = load_runtime(continued_record.payload)
        with stock_repo._session_factory() as session, native_read_proof_scope():
            continued_cp = source_inputs(continued_record, stock_repo, session).checkpoint
            continued_matches = [{"match_id": m.match_id, "branch_id": m.branch_id,
                                  "content_hash": canonical_hash(m.model_dump(mode="json"))}
                                 for m in continued_cp.played_continuations]
        assert continued_matches[:-1] == expected_matches and len(continued_matches) == 4

        # Restore an earlier postmigration native Saved revision, not the
        # original migration base. The oracle keeps all intervening history.
        later_restore_url = server.base_url + f"/run-containers/run/branches/{nested_id}/saved-revisions/{saved['revision_id']}"
        status, later_review = _request("GET", later_restore_url + "/restore-preflight")
        assert status == 200 and later_review["can_restore"], later_review
        status, later_restore = _request("POST", later_restore_url + "/restore", {
            "expected_head_saved_revision_id": later_review["saved_head_revision_id"],
            "expected_draft_version": later_review["draft_version"],
            "expected_current_viewer_branch_id": later_review["current_viewer_branch_id"],
            "explicit_confirmation": True,
        })
        assert status == 201, later_restore
        later_view = tour.view()
        later_revision = later_restore["saved_revision"]
        assert later_view["saved"] and later_view["draft_version"] == clean_version + 6
        later_record = stock_repo.get_branch_saved_revision(revision_id=later_revision["revision_id"])
        assert load_runtime(later_record.payload).fingerprint == signed.fingerprint
        with stock_repo._session_factory() as session:
            later_audit_row = session.get(BranchRevisionAuditEventModel, later_restore["audit_event_id"])
            later_cp_row = session.get(BranchSavedRevisionCheckpointModel, later_restore["safety_checkpoint"]["checkpoint_id"])
            later_audit = {key: getattr(later_audit_row, key) for key in (
                "audit_event_id", "run_id", "branch_id", "saved_revision_id", "event_kind")}
            later_audit["payload"] = json.loads(later_audit_row.payload_json)
            later_checkpoint = {key: getattr(later_cp_row, key) for key in (
                "checkpoint_id", "run_id", "branch_id", "saved_revision_id", "target_saved_revision_id",
                "restore_saved_revision_id", "kind", "draft_id", "draft_version", "viewer_branch_id",
                "content_hash_algorithm", "content_hash")}
    assert _digest(target) == staged_digest and _digest(moved) == original_digest
    with pytest.raises(ValueError, match="does not own"):
        check_store(target, "run", nested_id)
    print("GEN2_STAGED_NEXT_MATCH_PASS", len(expected_matches), len(stock_matches), clean_version, flush=True)

    # Work only on a disposable copy of the already-green staging bundle, not
    # the original source or prior input-proof file. Native draft authority is
    # deliberately incompatible with the normal L5 product runtime.
    draftdb = tmp_path / "native-draft.sqlite"
    shutil.copyfile(target, draftdb)
    scope = {"run_id": "run", "branch_id": nested_id, "expected_head": nested_head,
             "expected_content_hash": record.content_hash, "expected_root": root}
    with monkeypatch.context() as fault:
        fault.setenv("G2_FAULT", "native_fork_activate_before_commit")
        with pytest.raises(RuntimeError, match="native_fork_activate_before_commit"):
            activate_native_fork_draft(draftdb, **scope)
    _check_sqlite_rollback(monkeypatch, "revisions", lambda: activate_native_fork_draft(draftdb, **scope))
    assert open_staged_fork(draftdb, **scope).fingerprint == expected_cp
    activated = json.loads(run_cli("activate-native-fork-draft", draftdb, *args, "--root", root).stdout)
    assert activated["saved_head"] == nested_head and activated["draft_version"] == clean_version
    assert activated["draft_link"] == GENESIS and activated["matches"] == expected_matches
    assert not activated["playable"] and not activated["persisted"]
    with pytest.raises(ValueError, match="Native fork migration needs"):
        check_store(draftdb, "run", nested_id)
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
""", str(draftdb), nested_id], capture_output=True, text=True, timeout=120)
    assert refusal.returncode != 0 and "Native fork migration needs its dedicated internal draft reader" in refusal.stderr, refusal.stderr
    with closing(L5Store(draftdb, run_id="run")) as store:
        with pytest.raises(ValueError, match="Native fork migration needs"):
            store.authenticated_lineage("run", nested_id)
    with pytest.raises(ValueError, match="cannot have a playable pointer"):
        activate_native_fork_draft(draftdb, **scope)
    assert inspect_native_fork_draft(draftdb, expected_tail=GENESIS, **scope) == activated

    # No write for an unconfirmed request, stale tail or wrong preview.
    def execute_draft(request, tail=GENESIS):
        return execute_native_fork_draft(draftdb, json.dumps(request), expected_tail=tail, **scope)

    with pytest.raises(ValueError):
        execute_draft(dict(commit, explicit_confirmation=False))
    with pytest.raises(ValueError, match="tail differs"):
        execute_draft(commit, "f" * 64)
    with pytest.raises(ValueError, match="Confirmed preview differs"):
        execute_draft(dict(commit, expected_preview_fingerprint="0" * 64))
    with monkeypatch.context() as fault:
        fault.setenv("G2_FAULT", "native_fork_draft_before_commit")
        with pytest.raises(RuntimeError, match="native_fork_draft_before_commit"):
            execute_draft(commit)
    _check_sqlite_rollback(monkeypatch, "drafts", lambda: execute_draft(commit))
    with closing(sqlite3.connect(draftdb)) as db:
        assert db.execute("SELECT COUNT(*) FROM l5_drafts").fetchone() == (0,)
        assert db.execute("SELECT COUNT(*) FROM l5_revisions").fetchone() == (1,)
    assert inspect_native_fork_draft(draftdb, expected_tail=GENESIS, **scope) == activated

    request_file = tmp_path / "confirmed-command.json"
    request_file.write_text(json.dumps(commit), encoding="utf-8")
    durable = read_private_cli("execute-native-fork-draft", draftdb, *args, "--root", root,
                                "--expected-tail", GENESIS, "--command-file", request_file)
    assert durable["persisted"] and not durable["saved"] and not durable["playable"]
    assert durable["saved_head"] == nested_head and durable["migration_root"] == activated["migration_root"]
    assert durable["draft_version"] == clean_version + 1 and durable["draft_link"] != GENESIS
    assert durable["result"] == result and durable["matches"] == stock_matches
    assert durable["runtime_fingerprint"] == signed.fingerprint
    assert durable["checkpoint_fingerprint"] == view["checkpoint_fingerprint"]
    assert durable["tour_fingerprint"] == view["tour_fingerprint"]
    link = durable["draft_link"]
    # Fresh process cold replay, plus idempotent lost-response retry with the
    # previously reviewed GENESIS tail. The exact row count cannot increase.
    cold = read_private_cli("inspect-native-fork-draft", draftdb, *args, "--root", root,
                             "--expected-tail", link)
    assert cold == durable
    assert execute_draft(commit) == durable
    if os.name == "posix":  # Windows cannot replace the open SQLite file.
        _check_database_replacement_during_draft_report(draftdb, scope, commit, link, monkeypatch)
    with pytest.raises(ValueError, match="pending command conflicts"):
        execute_draft(dict(commit, expected_preview_fingerprint="0" * 64))
    with pytest.raises(ValueError, match="tail differs"):
        inspect_native_fork_draft(draftdb, expected_tail=GENESIS, **scope)
    with closing(sqlite3.connect(draftdb)) as db:
        assert db.execute("SELECT COUNT(*) FROM l5_drafts").fetchone() == (1,)
        assert db.execute("SELECT COUNT(*) FROM l5_revisions").fetchone() == (1,)
        assert db.execute("SELECT head_revision_id, head_root FROM l5_branches").fetchone() == (
            nested_head, activated["migration_root"])

    # A perfectly rehashed journal with altered result is not sporting proof.
    # A rehashed migration pointer must not replace the independently pinned
    # stock input authority either. Test each on another disposable copy.
    forged = tmp_path / "native-draft-forged.sqlite"
    shutil.copyfile(draftdb, forged)
    with closing(sqlite3.connect(forged)) as db:
        raw = db.execute("SELECT body FROM l5_drafts").fetchone()[0]
        body = json.loads(raw)
        body["runtime_fingerprint"] = "0" * 64
        raw = u_text(body)
        forged_link = draft_link_of("run", nested_id, activated["migration_root"], GENESIS, 1, sha(raw))
        db.execute("UPDATE l5_drafts SET body=?, link=?", (raw.encode("utf-8"), forged_link))
        db.commit()
    with pytest.raises(ValueError, match="differs from confirmed sporting replay"):
        inspect_native_fork_draft(forged, expected_tail=forged_link, **scope)
    foreign_root = tmp_path / "native-migration-forged.sqlite"
    shutil.copyfile(draftdb, foreign_root)
    with closing(sqlite3.connect(foreign_root)) as db:
        header = json.loads(db.execute("SELECT header FROM l5_revisions").fetchone()[0])
        header["clean_draft_version"] += 1
        raw = u_text(header)
        forged_root = sha(raw)
        db.execute("UPDATE l5_revisions SET root=?, header=?", (forged_root, raw.encode("utf-8")))
        db.execute("UPDATE l5_branches SET head_root=?", (forged_root,))
        db.commit()
    with pytest.raises(ValueError, match="HEAD differs from externally anchored inputs"):
        inspect_native_fork_draft(foreign_root, expected_tail=link, **scope)
    assert _digest(target) == staged_digest and _digest(moved) == original_digest
    print("GEN2_NATIVE_FORK_DRAFT_PASS", len(stock_matches), clean_version, durable["draft_version"], flush=True)

    # Real internal Gen II immutable Save on a separate copy of the exact
    # proven dirty Working Draft. Stock HTTP Save remains an independent oracle.
    saveddb = tmp_path / "native-saved.sqlite"
    shutil.copyfile(draftdb, saveddb)
    dirty_digest = _digest(draftdb)
    assert stock_save["previous_viewer_branch_id"] == stock_save["viewer_branch_id"]
    reviewer = {
        "expected_tail": link, "expected_draft_version": durable["draft_version"],
        "expected_tour_fingerprint": durable["tour_fingerprint"],
        "expected_viewer_branch_id": stock_save["viewer_branch_id"],
        "revision_id": saved["revision_id"], "audit_event_id": stock_save["audit_event"]["audit_event_id"],
    }
    def save_review(**overrides):
        return save_native_fork_draft(saveddb, **{**reviewer, **overrides}, **scope)

    with closing(sqlite3.connect(saveddb)) as db:
        initial_blobs = db.execute("SELECT COUNT(*) FROM l5_blobs").fetchone()[0]

    def assert_dirty_after_failure():
        with closing(sqlite3.connect(saveddb)) as db:
            assert db.execute("SELECT COUNT(*) FROM l5_revisions").fetchone() == (1,)
            assert db.execute("SELECT COUNT(*) FROM l5_drafts").fetchone() == (1,)
            assert db.execute("SELECT COUNT(*) FROM l5_blobs").fetchone() == (initial_blobs,)
            assert db.execute("SELECT head_revision_id,head_root FROM l5_branches").fetchone() == (
                nested_head, activated["migration_root"])
            assert db.execute("SELECT 1 FROM sqlite_master WHERE name='l5_native_fork_audit'").fetchone() is None

    for changes, message in [
        ({"expected_tail": "f" * 64}, "tail differs"),
        ({"expected_draft_version": clean_version}, "version is stale"),
        ({"expected_tour_fingerprint": "0" * 64}, "fingerprint is stale"),
        ({"expected_viewer_branch_id": "unreviewed-viewer"}, "unchanged Saved Viewer"),
        ({"revision_id": original_head}, "collides with staged history"),
    ]:
        with pytest.raises(ValueError, match=message):
            save_review(**changes)
        assert_dirty_after_failure()
    for fault_name in ("native_fork_save_after_blobs", "native_fork_save_after_revision",
                       "native_fork_save_before_commit"):
        with monkeypatch.context() as fault:
            fault.setenv("G2_FAULT", fault_name)
            with pytest.raises(RuntimeError, match=fault_name):
                save_review()
        assert_dirty_after_failure()

    # Real process death AFTER the HEAD move/audit/draft deletion but BEFORE
    # COMMIT. SQLite must recover the previous dirty draft on a cold open.
    crashed = subprocess.run([sys.executable, "-c", """
import json
import os
import sys
from beta_engine.experiment_gen2.internal import configure_internal_runtime
configure_internal_runtime()
from beta_engine.experiment_gen2.native_fork_saved import save_native_fork_draft
os.environ["G2_CRASH"] = "native_fork_save_before_commit"
save_native_fork_draft(sys.argv[1], **json.loads(sys.argv[2]), **json.loads(sys.argv[3]))
""", str(saveddb), json.dumps(reviewer), json.dumps(scope)], capture_output=True, text=True, timeout=120)
    assert crashed.returncode == 91, crashed.stderr
    assert_dirty_after_failure()
    assert inspect_native_fork_draft(saveddb, expected_tail=link, **scope) == durable

    gen2_saved = json.loads(run_cli("save-native-fork-draft", saveddb, *args, "--root", root,
                                    "--expected-tail", link,
                                    "--expected-draft-version", str(reviewer["expected_draft_version"]),
                                    "--expected-tour-fingerprint", reviewer["expected_tour_fingerprint"],
                                    "--expected-viewer-branch-id", reviewer["expected_viewer_branch_id"],
                                    "--revision-id", reviewer["revision_id"],
                                    "--audit-event-id", reviewer["audit_event_id"]).stdout)
    assert gen2_saved["saved"] and gen2_saved["persisted"] and not gen2_saved["playable"]
    assert gen2_saved["saved_head"] == saved["revision_id"]
    assert gen2_saved["draft_link"] == GENESIS and gen2_saved["draft_version"] == stock_saved_view["draft_version"]
    assert gen2_saved["stock_sequence"] == saved["sequence"]
    assert gen2_saved["stock_content_hash"] == saved["content_hash"] == stock_record.content_hash
    assert gen2_saved["runtime_fingerprint"] == signed.fingerprint
    assert gen2_saved["checkpoint_fingerprint"] == stock_saved_view["checkpoint_fingerprint"]
    assert gen2_saved["tour_fingerprint"] == stock_saved_view["tour_fingerprint"]
    assert gen2_saved["matches"] == stock_matches
    assert gen2_saved["audit_event"] == {
        k: v for k, v in stock_save["audit_event"].items() if k != "created_at"
    }
    assert gen2_saved["viewer_branch_id"] == stock_save["viewer_branch_id"]
    with closing(L5Store(saveddb, run_id="run")) as store:
        report_record = _get_record(store, gen2_saved["record_root"])
        assert report_record.payload == stock_record.payload
        assert report_record.change_summary == stock_record.change_summary
        assert report_record.content_hash == stock_record.content_hash
        assert store.db.execute("SELECT COUNT(*) FROM l5_revisions").fetchone() == (2,)
        assert store.db.execute("SELECT COUNT(*) FROM l5_drafts").fetchone() == (0,)
        assert store.db.execute("SELECT COUNT(*) FROM l5_native_fork_audit").fetchone() == (1,)
        assert store.branch_head("run", nested_id) == (saved["revision_id"], gen2_saved["saved_root"])
        with pytest.raises(ValueError, match="Native fork migration needs"):
            store.authenticated_lineage("run", nested_id)
    with pytest.raises(ValueError, match="Native fork migration needs"):
        check_store(saveddb, "run", nested_id)
    # No extra Save or Execute is permitted on this bounded Saved successor.
    with pytest.raises(ValueError, match="HEAD differs"):
        save_review()
    with pytest.raises(ValueError, match="HEAD differs"):
        execute_native_fork_draft(saveddb, json.dumps(commit), expected_tail=GENESIS, **scope)

    saved_root = gen2_saved["saved_root"]
    saved_db_digest = _digest(saveddb)
    fresh = json.loads(run_cli("inspect-native-fork-saved", saveddb, *args, "--root", root,
                              "--new-saved-head", saved["revision_id"], "--expected-saved-root", saved_root).stdout)
    assert fresh == gen2_saved and _digest(saveddb) == saved_db_digest

    def inspect_saved_copy(path, anchor=saved_root):
        return inspect_native_fork_saved(path, expected_saved_head=saved["revision_id"],
                                         expected_saved_root=anchor, **scope)

    with pytest.raises(ValueError, match="external review anchor"):
        inspect_saved_copy(saveddb, "f" * 64)
    audit_corrupt = tmp_path / "native-saved-audit-corrupt.sqlite"
    shutil.copyfile(saveddb, audit_corrupt)
    with closing(sqlite3.connect(audit_corrupt)) as db:
        db.execute("UPDATE l5_native_fork_audit SET event_digest=?", ("0" * 64,))
        db.commit()
    with pytest.raises(ValueError, match="audit row differs"):
        inspect_saved_copy(audit_corrupt)
    header_corrupt = tmp_path / "native-saved-header-corrupt.sqlite"
    shutil.copyfile(saveddb, header_corrupt)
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
    assert _digest(saveddb) == saved_db_digest and _digest(draftdb) == dirty_digest
    assert _digest(target) == staged_digest and _digest(moved) == original_digest
    print("GEN2_NATIVE_FORK_SAVED_PASS", len(stock_matches), durable["draft_version"],
          gen2_saved["draft_version"], gen2_saved["stock_content_hash"], flush=True)

    # Restore appends a NEW immutable revision and a real safety checkpoint;
    # neither the prior Save nor its history may be rewritten or deleted.
    restoredb = tmp_path / "native-restored.sqlite"
    shutil.copyfile(saveddb, restoredb)
    review_args = {"expected_current_head": gen2_saved["saved_head"],
                   "expected_current_root": gen2_saved["saved_root"], "target_saved_head": nested_head}
    cli_review = ("--current-saved-head", gen2_saved["saved_head"], "--current-saved-root", gen2_saved["saved_root"],
                  "--target-saved-head", nested_head)
    native_review = json.loads(run_cli("preview-native-fork-restore", restoredb, *args, "--root", root,
                                      *cli_review).stdout)
    assert {k: native_review[k] for k in stock_restore_review} == stock_restore_review
    assert native_review["draft_id"] == stock_restored["safety_checkpoint"]["draft_id"]
    restore_request = {
        **review_args, "expected_draft_version": native_review["draft_version"],
        "expected_current_viewer_branch_id": native_review["current_viewer_branch_id"],
        "explicit_confirmation": True, "restore_revision_id": restored_revision["revision_id"],
        "checkpoint_id": stock_restored["safety_checkpoint"]["checkpoint_id"],
        "audit_event_id": stock_restored["audit_event_id"],
    }
    def restore_now(**overrides):
        return restore_native_fork_saved(restoredb, **{**restore_request, **overrides}, **scope)

    with closing(sqlite3.connect(restoredb)) as db:
        restore_blobs = db.execute("SELECT COUNT(*) FROM l5_blobs").fetchone()[0]

    def assert_saved_after_restore_failure():
        with closing(sqlite3.connect(restoredb)) as db:
            assert db.execute("SELECT COUNT(*) FROM l5_revisions").fetchone() == (2,)
            assert db.execute("SELECT COUNT(*) FROM l5_drafts").fetchone() == (0,)
            assert db.execute("SELECT COUNT(*) FROM l5_native_fork_audit").fetchone() == (1,)
            assert db.execute("SELECT COUNT(*) FROM l5_blobs").fetchone() == (restore_blobs,)
            assert db.execute("SELECT head_revision_id,head_root FROM l5_branches").fetchone() == (
                gen2_saved["saved_head"], gen2_saved["saved_root"])
            assert db.execute("SELECT 1 FROM sqlite_master WHERE name='l5_native_fork_restore_checkpoint'").fetchone() is None

    for changes, message in [
        ({"explicit_confirmation": False}, "requires explicit confirmation"),
        ({"expected_current_root": "f" * 64}, "external review anchor"),
        ({"target_saved_head": original_head}, "not the pinned migrated Saved base"),
        ({"expected_draft_version": clean_version}, "review is stale"),
        ({"expected_current_viewer_branch_id": "unreviewed-viewer"}, "review is stale"),
        ({"restore_revision_id": primary_head}, "collides with staged history"),
    ]:
        with pytest.raises(ValueError, match=message):
            restore_now(**changes)
        assert_saved_after_restore_failure()
    with monkeypatch.context() as fault:
        fault.setenv("G2_FAULT", "native_fork_restore_after_revision")
        with pytest.raises(RuntimeError, match="native_fork_restore_after_revision"):
            restore_now()
    assert_saved_after_restore_failure()
    crashed = subprocess.run([sys.executable, "-c", """
import json
import os
import sys
from beta_engine.experiment_gen2.internal import configure_internal_runtime
configure_internal_runtime()
from beta_engine.experiment_gen2.native_fork_restore import restore_native_fork_saved
os.environ["G2_CRASH"] = "native_fork_restore_before_commit"
restore_native_fork_saved(sys.argv[1], **json.loads(sys.argv[2]), **json.loads(sys.argv[3]))
""", str(restoredb), json.dumps(restore_request), json.dumps(scope)], capture_output=True, text=True, timeout=120)
    assert crashed.returncode == 91, crashed.stderr
    assert_saved_after_restore_failure()
    assert inspect_native_fork_saved(restoredb, expected_saved_head=gen2_saved["saved_head"],
                                     expected_saved_root=gen2_saved["saved_root"], **scope) == gen2_saved

    restored = json.loads(run_cli("restore-native-fork-saved", restoredb, *args, "--root", root,
                                 *cli_review, "--expected-draft-version", str(native_review["draft_version"]),
                                 "--expected-current-viewer-branch-id", native_review["current_viewer_branch_id"],
                                 "--explicit-confirmation", "--restore-revision-id", restore_request["restore_revision_id"],
                                 "--checkpoint-id", restore_request["checkpoint_id"],
                                 "--audit-event-id", restore_request["audit_event_id"]).stdout)
    assert restored["saved"] and restored["persisted"] and not restored["playable"]
    assert restored["saved_head"] == restored_revision["revision_id"]
    assert restored["target_saved_head"] == nested_head and restored["previous_saved_head"] == saved["revision_id"]
    assert restored["draft_link"] == GENESIS and restored["draft_version"] == stock_restored_view["draft_version"]
    assert restored["stock_sequence"] == restored_revision["sequence"]
    assert restored["stock_content_hash"] == restored_revision["content_hash"] == restored_stock_record.content_hash
    assert restored["safety_checkpoint"] == stock_restore_checkpoint
    assert restored["audit_event"] == stock_restore_audit
    assert restored["runtime_fingerprint"] == original_runtime.fingerprint
    assert restored["checkpoint_fingerprint"] == stock_restored_view["checkpoint_fingerprint"]
    assert restored["tour_fingerprint"] == stock_restored_view["tour_fingerprint"]
    assert restored["previous_matches"] == stock_matches and restored["matches"] == expected_matches
    with closing(L5Store(restoredb, run_id="run")) as store:
        report_record = _get_record(store, restored["record_root"])
        previous_record = _get_record(store, gen2_saved["record_root"])
        assert report_record.payload == restored_stock_record.payload
        assert report_record.change_summary == restored_stock_record.change_summary
        assert previous_record.payload == stock_record.payload and previous_record.content_hash == stock_record.content_hash
        assert store.db.execute("SELECT COUNT(*) FROM l5_revisions").fetchone() == (3,)
        assert store.db.execute("SELECT COUNT(*) FROM l5_drafts").fetchone() == (0,)
        assert store.db.execute("SELECT COUNT(*) FROM l5_native_fork_audit").fetchone() == (2,)
        assert store.db.execute("SELECT COUNT(*) FROM l5_native_fork_restore_checkpoint").fetchone() == (1,)
        assert store.branch_head("run", nested_id) == (restored["saved_head"], restored["saved_root"])
        with pytest.raises(ValueError, match="Native fork migration needs"):
            store.authenticated_lineage("run", nested_id)
    with pytest.raises(ValueError, match="Native fork migration needs"):
        check_store(restoredb, "run", nested_id)
    with pytest.raises(ValueError, match="external review anchor"):
        restore_now()
    restored_digest = _digest(restoredb)
    cold = json.loads(run_cli("inspect-native-fork-restored", restoredb, *args, "--root", root,
                             "--new-saved-head", restored["saved_head"], "--expected-saved-root", restored["saved_root"]).stdout)
    assert cold == restored and _digest(restoredb) == restored_digest

    def inspect_restored_copy(path, anchor=restored["saved_root"]):
        return inspect_native_fork_restored(path, expected_saved_head=restored["saved_head"],
                                            expected_saved_root=anchor, **scope)

    checkpoint_corrupt = tmp_path / "native-restored-checkpoint-corrupt.sqlite"
    shutil.copyfile(restoredb, checkpoint_corrupt)
    with closing(sqlite3.connect(checkpoint_corrupt)) as db:
        db.execute("UPDATE l5_native_fork_restore_checkpoint SET checkpoint_digest=?", ("0" * 64,))
        db.commit()
    with pytest.raises(ValueError, match="safety checkpoint differs"):
        inspect_restored_copy(checkpoint_corrupt)
    forged_restore = tmp_path / "native-restored-header-forged.sqlite"
    shutil.copyfile(restoredb, forged_restore)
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
    assert _digest(restoredb) == restored_digest and _digest(saveddb) == saved_db_digest
    assert _digest(draftdb) == dirty_digest and _digest(target) == staged_digest and _digest(moved) == original_digest
    print("GEN2_NATIVE_FORK_RESTORE_PASS", len(stock_matches), len(restored["matches"]),
          gen2_saved["draft_version"], restored["draft_version"], restored["stock_content_hash"],
          restored["safety_checkpoint"]["content_hash"], flush=True)

    # A continuation is a new confirmed command bound to the restored HEAD,
    # not a mutation of either prior immutable Saved state.
    chain_db = tmp_path / "native-chain.sqlite"
    shutil.copyfile(restoredb, chain_db)
    chain_args = {"expected_current_head": restored["saved_head"], "expected_current_root": restored["saved_root"]}
    chain_cli = ("--current-saved-head", restored["saved_head"], "--current-saved-root", restored["saved_root"])
    assert inspect_native_chain(chain_db, expected_tail=GENESIS, **chain_args, **scope) == {
        **restored, "verified_revisions": 3,
    }
    request_file.write_text(json.dumps(continued_command), encoding="utf-8")
    prepared_chain = read_private_cli("prepare-native-chain-next-match", chain_db, *args, "--root", root,
                                       *chain_cli, "--command-file", request_file)
    assert prepared_chain["preview"] == continued_preview and prepared_chain["result"] == continued_result
    assert prepared_chain["matches"] == continued_matches
    assert prepared_chain["candidate_checkpoint_fingerprint"] == continued_view["checkpoint_fingerprint"]
    assert prepared_chain["saved_head"] == restored["saved_head"]
    assert prepared_chain["clean_draft_version"] == clean_version + 3
    with pytest.raises(ValueError, match="external review anchor"):
        inspect_native_chain(chain_db, expected_tail=GENESIS, **{**chain_args, "expected_current_root": "f" * 64}, **scope)
    assert _digest(chain_db) == restored_digest

    def execute_chain(request, tail=GENESIS):
        return execute_native_chain_next_match(chain_db, json.dumps(request), expected_tail=tail, **chain_args, **scope)

    with monkeypatch.context() as fault:
        fault.setenv("G2_FAULT", "native_chain_draft_before_commit")
        with pytest.raises(RuntimeError, match="native_chain_draft_before_commit"):
            execute_chain(continued_commit)
    assert inspect_native_chain(chain_db, expected_tail=GENESIS, **chain_args, **scope)["verified_revisions"] == 3
    if os.name == "posix":
        _check_chain_replacement_during_report(chain_db, {**scope, **chain_args}, continued_commit, monkeypatch)
    request_file.write_text(json.dumps(continued_commit), encoding="utf-8")
    chain_draft = read_private_cli("execute-native-chain-next-match", chain_db, *args, "--root", root,
                                    *chain_cli, "--expected-tail", GENESIS, "--command-file", request_file)
    assert chain_draft["saved_root"] == restored["saved_root"]
    assert chain_draft["migration_root"] == restored["migration_root"]
    assert chain_draft["draft_version"] == continued_view["draft_version"]
    assert chain_draft["matches"] == continued_matches and chain_draft["result"] == continued_result
    assert chain_draft["runtime_fingerprint"] == continued_signed.fingerprint
    assert chain_draft["tour_fingerprint"] == continued_view["tour_fingerprint"]
    assert chain_draft["checkpoint_fingerprint"] == continued_view["checkpoint_fingerprint"]
    assert execute_chain(continued_commit) == chain_draft
    with pytest.raises(ValueError, match="pending command conflicts"):
        execute_chain(dict(continued_commit, expected_preview_fingerprint="0" * 64))
    chain_tail = chain_draft["draft_link"]
    chain_review = {
        "expected_tail": chain_tail, "expected_draft_version": chain_draft["draft_version"],
        "expected_tour_fingerprint": chain_draft["tour_fingerprint"],
        "expected_viewer_branch_id": continued_stock_save["viewer_branch_id"],
        "revision_id": continued_saved["revision_id"],
        "audit_event_id": continued_stock_save["audit_event"]["audit_event_id"],
    }

    def save_chain(**overrides):
        return save_native_chain_draft(chain_db, **{**chain_review, **overrides}, **chain_args, **scope)

    with pytest.raises(ValueError, match="already in history"):
        save_chain(revision_id=saved["revision_id"])
    with pytest.raises(ValueError, match="review is stale"):
        save_chain(expected_draft_version=clean_version)
    with closing(sqlite3.connect(chain_db)) as db:
        chain_blobs = db.execute("SELECT COUNT(*) FROM l5_blobs").fetchone()
    with monkeypatch.context() as fault:
        fault.setenv("G2_FAULT", "native_chain_save_before_commit")
        with pytest.raises(RuntimeError, match="native_chain_save_before_commit"):
            save_chain()
    assert inspect_native_chain(chain_db, expected_tail=chain_tail, **chain_args, **scope) == chain_draft
    with closing(sqlite3.connect(chain_db)) as db:
        assert db.execute("SELECT COUNT(*) FROM l5_blobs").fetchone() == chain_blobs
        assert db.execute("SELECT COUNT(*) FROM l5_revisions").fetchone() == (3,)
        assert db.execute("SELECT COUNT(*) FROM l5_native_fork_audit").fetchone() == (2,)
    chain_saved = read_private_cli("save-native-chain-draft", chain_db, *args, "--root", root, *chain_cli,
                                    "--expected-tail", chain_tail,
                                    "--expected-draft-version", str(chain_review["expected_draft_version"]),
                                    "--expected-tour-fingerprint", chain_review["expected_tour_fingerprint"],
                                    "--expected-viewer-branch-id", chain_review["expected_viewer_branch_id"],
                                    "--revision-id", chain_review["revision_id"],
                                    "--audit-event-id", chain_review["audit_event_id"])
    assert chain_saved["verified_revisions"] == 4
    assert chain_saved["saved_head"] == continued_saved["revision_id"]
    assert chain_saved["draft_version"] == continued_saved_view["draft_version"]
    assert chain_saved["stock_sequence"] == continued_saved["sequence"]
    assert chain_saved["stock_content_hash"] == continued_record.content_hash == continued_saved["content_hash"]
    assert chain_saved["matches"] == continued_matches
    assert chain_saved["tour_fingerprint"] == continued_saved_view["tour_fingerprint"]
    assert chain_saved["checkpoint_fingerprint"] == continued_saved_view["checkpoint_fingerprint"]
    assert chain_saved["audit_event"] == {k: v for k, v in continued_stock_save["audit_event"].items() if k != "created_at"}
    with closing(L5Store(chain_db, run_id="run")) as store:
        report_record = _get_record(store, chain_saved["record_root"])
        assert report_record.payload == continued_record.payload
        assert report_record.change_summary == continued_record.change_summary
        assert store.db.execute("SELECT COUNT(*) FROM l5_revisions").fetchone() == (4,)
        assert store.db.execute("SELECT COUNT(*) FROM l5_native_fork_audit").fetchone() == (3,)
        assert store.db.execute("SELECT COUNT(*) FROM l5_native_fork_restore_checkpoint").fetchone() == (1,)
        assert store.db.execute("SELECT COUNT(*) FROM l5_drafts").fetchone() == (0,)
        assert store.revision_root(restored["saved_head"]) == restored["saved_root"]
        assert store.revision_root(gen2_saved["saved_head"]) == gen2_saved["saved_root"]
    chain_digest = _digest(chain_db)
    final_cli = ("--current-saved-head", chain_saved["saved_head"], "--current-saved-root", chain_saved["saved_root"])
    assert read_private_cli("inspect-native-chain", chain_db, *args, "--root", root, *final_cli,
                              "--expected-tail", GENESIS) == chain_saved
    assert _digest(chain_db) == chain_digest
    forged_chain = tmp_path / "native-chain-forged.sqlite"
    shutil.copyfile(chain_db, forged_chain)
    with closing(sqlite3.connect(forged_chain)) as db:
        header = json.loads(db.execute("SELECT header FROM l5_revisions WHERE sequence=4").fetchone()[0])
        header["parent_root"] = "f" * 64
        raw = u_text(header)
        forged_root = sha(raw)
        db.execute("UPDATE l5_revisions SET header=?,root=? WHERE sequence=4", (raw.encode("utf-8"), forged_root))
        db.execute("UPDATE l5_branches SET head_root=?", (forged_root,))
        db.commit()
    with pytest.raises(ValueError, match="header does not match its bound root"):
        inspect_native_chain(forged_chain, expected_tail=GENESIS, expected_current_head=chain_saved["saved_head"],
                             expected_current_root=forged_root, **scope)
    with pytest.raises(ValueError, match="Native fork migration needs"):
        check_store(chain_db, "run", nested_id)
    assert _digest(chain_db) == chain_digest and _digest(restoredb) == restored_digest
    assert _digest(saveddb) == saved_db_digest and _digest(draftdb) == dirty_digest
    assert _digest(target) == staged_digest and _digest(moved) == original_digest
    print("GEN2_NATIVE_FORK_CHAIN_PASS", clean_version + 1, clean_version + 2, clean_version + 3,
          chain_draft["draft_version"], chain_saved["draft_version"], chain_saved["verified_revisions"],
          chain_saved["stock_content_hash"], flush=True)

    # A generic lineage reader also proves clean pre-Restore nodes.
    pre_restore_review = preview_native_chain_restore(
        saveddb, expected_current_head=gen2_saved["saved_head"], expected_current_root=gen2_saved["saved_root"],
        target_saved_head=nested_head, **scope)
    assert pre_restore_review == native_review
    assert inspect_native_chain(saveddb, expected_current_head=gen2_saved["saved_head"],
                                expected_current_root=gen2_saved["saved_root"], expected_tail=GENESIS, **scope) == {
        **gen2_saved, "verified_revisions": 2,
    }

    later_db = tmp_path / "native-chain-restored.sqlite"
    shutil.copyfile(chain_db, later_db)
    later_args = {"expected_current_head": chain_saved["saved_head"], "expected_current_root": chain_saved["saved_root"],
                  "target_saved_head": gen2_saved["saved_head"]}
    later_cli = (*final_cli, "--target-saved-head", gen2_saved["saved_head"])
    later_native_review = read_private_cli("preview-native-chain-restore", later_db, *args, "--root", root,
                                             *later_cli)
    assert {k: later_native_review[k] for k in later_review} == later_review
    assert later_native_review["target_root"] == gen2_saved["saved_root"]
    later_request = {
        **later_args, "expected_draft_version": later_native_review["draft_version"],
        "expected_current_viewer_branch_id": later_native_review["current_viewer_branch_id"],
        "explicit_confirmation": True, "restore_revision_id": later_revision["revision_id"],
        "checkpoint_id": later_restore["safety_checkpoint"]["checkpoint_id"], "audit_event_id": later_restore["audit_event_id"],
    }

    def restore_chain(**overrides):
        return restore_native_chain(later_db, **{**later_request, **overrides}, **scope)

    for values, message in [
        ({"explicit_confirmation": False}, "requires explicit confirmation"),
        ({"target_saved_head": original_head}, "not a verified earlier owned"),
        ({"target_saved_head": chain_saved["saved_head"]}, "not a verified earlier owned"),
        ({"expected_draft_version": clean_version}, "review is stale"),
        ({"checkpoint_id": stock_restore_checkpoint["checkpoint_id"]}, "already exists in history"),
        ({"restore_revision_id": restored["saved_head"]}, "already exists in history"),
        ({"audit_event_id": gen2_saved["audit_event"]["audit_event_id"]}, "already exists in history"),
    ]:
        with pytest.raises(ValueError, match=message):
            restore_chain(**values)
    with closing(sqlite3.connect(later_db)) as db:
        later_blobs = db.execute("SELECT COUNT(*) FROM l5_blobs").fetchone()
    with monkeypatch.context() as fault:
        fault.setenv("G2_FAULT", "native_chain_restore_before_commit")
        with pytest.raises(RuntimeError, match="native_chain_restore_before_commit"):
            restore_chain()
    with closing(sqlite3.connect(later_db)) as db:
        assert db.execute("SELECT COUNT(*) FROM l5_blobs").fetchone() == later_blobs
        assert db.execute("SELECT COUNT(*) FROM l5_revisions").fetchone() == (4,)
        assert db.execute("SELECT COUNT(*) FROM l5_native_fork_restore_checkpoint").fetchone() == (1,)
        assert db.execute("SELECT COUNT(*) FROM l5_native_fork_audit").fetchone() == (3,)
    assert inspect_native_chain(later_db, expected_current_head=chain_saved["saved_head"],
                                expected_current_root=chain_saved["saved_root"], expected_tail=GENESIS, **scope) == chain_saved
    later = read_private_cli("restore-native-chain", later_db, *args, "--root", root, *later_cli,
                               "--expected-draft-version", str(later_request["expected_draft_version"]),
                               "--expected-current-viewer-branch-id", later_request["expected_current_viewer_branch_id"],
                               "--explicit-confirmation", "--restore-revision-id", later_request["restore_revision_id"],
                               "--checkpoint-id", later_request["checkpoint_id"],
                               "--audit-event-id", later_request["audit_event_id"])
    assert later["verified_revisions"] == 5 and later["draft_version"] == later_view["draft_version"]
    assert later["saved_head"] == later_revision["revision_id"]
    assert later["stock_sequence"] == later_revision["sequence"]
    assert later["stock_content_hash"] == later_record.content_hash == later_revision["content_hash"]
    assert later["checkpoint_fingerprint"] == later_view["checkpoint_fingerprint"]
    assert later["tour_fingerprint"] == later_view["tour_fingerprint"]
    assert later["runtime_fingerprint"] == signed.fingerprint
    assert later["target_saved_head"] == gen2_saved["saved_head"] and later["matches"] == stock_matches
    assert later["previous_matches"] == continued_matches and later["previous_saved_head"] == chain_saved["saved_head"]
    assert later["audit_event"] == later_audit and later["safety_checkpoint"] == later_checkpoint
    with closing(L5Store(later_db, run_id="run")) as store:
        report_record = _get_record(store, later["record_root"])
        assert report_record.payload == later_record.payload
        assert report_record.change_summary == later_record.change_summary
        assert store.db.execute("SELECT COUNT(*) FROM l5_revisions").fetchone() == (5,)
        assert store.db.execute("SELECT COUNT(*) FROM l5_native_fork_audit").fetchone() == (4,)
        assert store.db.execute("SELECT COUNT(*) FROM l5_native_fork_restore_checkpoint").fetchone() == (2,)
        assert store.db.execute("SELECT COUNT(*) FROM l5_drafts").fetchone() == (0,)
        assert store.revision_root(restored["saved_head"]) == restored["saved_root"]
        assert store.revision_root(chain_saved["saved_head"]) == chain_saved["saved_root"]
    later_digest = _digest(later_db)
    assert read_private_cli("inspect-native-chain", later_db, *args, "--root", root,
                              "--current-saved-head", later["saved_head"], "--current-saved-root", later["saved_root"],
                              "--expected-tail", GENESIS) == later
    assert _digest(later_db) == later_digest and _digest(chain_db) == chain_digest
    broken_checkpoint = tmp_path / "native-chain-second-checkpoint-forged.sqlite"
    shutil.copyfile(later_db, broken_checkpoint)
    with closing(sqlite3.connect(broken_checkpoint)) as db:
        db.execute("UPDATE l5_native_fork_restore_checkpoint SET checkpoint_digest=? WHERE checkpoint_id=?",
                   ("0" * 64, later_request["checkpoint_id"]))
        db.commit()
    with pytest.raises(ValueError, match="safety checkpoint differs"):
        inspect_native_chain(broken_checkpoint, expected_current_head=later["saved_head"],
                             expected_current_root=later["saved_root"], expected_tail=GENESIS, **scope)
    assert _digest(saveddb) == saved_db_digest and _digest(restoredb) == restored_digest
    assert _digest(draftdb) == dirty_digest and _digest(target) == staged_digest and _digest(moved) == original_digest
    print("GEN2_NATIVE_FORK_CHAIN_RESTORE_PASS", chain_saved["draft_version"], later["draft_version"],
          later["verified_revisions"], later["stock_content_hash"], later["safety_checkpoint"]["content_hash"], flush=True)
