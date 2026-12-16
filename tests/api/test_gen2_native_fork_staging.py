"""Stage and cold-reopen genuine nested native fork inputs in Gen II physical storage."""
from contextlib import closing
import json
import shutil
import sqlite3
import subprocess
import sys

import pytest

from beta_engine.application.native_fork_runtime_reducer import source_inputs, tour_fingerprint
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.experiment_gen2.internal import check_store
from beta_engine.experiment_gen2.l5store import L5Store
from beta_engine.experiment_gen2.native_fork_staging import _get_record, open_staged_fork, prepare_staged_next_match
from beta_engine.experiment_gen2.ledger import GENESIS, draft_link_of, sha, u_text
from beta_engine.experiment_gen2.native_fork_draft import (
    activate_native_fork_draft, execute_native_fork_draft, inspect_native_fork_draft,
)
from beta_engine.experiment_gen2.native_fork_saved import save_native_fork_draft, inspect_native_fork_saved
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

    original_digest = _digest(source)
    args = ("--run", "run", "--branch", nested_id, "--saved-head", nested_head,
            "--source-content-hash", record.content_hash)
    denied = run_cli("stage-fork-inputs", source, rejected, *args[:-1], "0" * 64, check=False)
    assert denied.returncode != 0 and not rejected.exists()
    staged = json.loads(run_cli("stage-fork-inputs", source, target, *args).stdout)
    assert staged["playable"] is False and staged["match_count"] == 3
    assert staged["head"] == nested_head and _digest(source) == original_digest
    assert staged["schema_version"] == "g2.l5.stock_native_fork_inputs.v2"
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
        return run_cli("prepare-staged-fork", target, *args, "--root", root,
                       "--command-file", request_file, check=check)

    # Reconstruct the prior input-only manifest shape on a separate synthetic
    # copy. Old v1 staging remains readable but cannot invent a draft version.
    legacy = tmp_path / "legacy-v1-inputs.sqlite"
    shutil.copyfile(target, legacy)
    with closing(L5Store(legacy, run_id="run")) as store:
        legacy_manifest = {k: v for k, v in manifest.items() if k != "clean_draft_version"}
        legacy_manifest["schema_version"] = "g2.l5.stock_native_fork_inputs.v1"
        legacy_root = store.put_blob(u_text(legacy_manifest))
    legacy_scope = {"run_id": "run", "branch_id": nested_id, "expected_head": nested_head,
                    "expected_content_hash": record.content_hash, "expected_root": legacy_root}
    assert open_staged_fork(legacy, **legacy_scope).fingerprint == expected_cp
    with pytest.raises(ValueError, match="anchored clean draft version v2"):
        prepare_staged_next_match(legacy, json.dumps(next_command), **legacy_scope)

    prepared = json.loads(prepare_from_staging(next_command).stdout)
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
    with closing(sqlite3.connect(draftdb)) as db:
        assert db.execute("SELECT COUNT(*) FROM l5_drafts").fetchone() == (0,)
        assert db.execute("SELECT COUNT(*) FROM l5_revisions").fetchone() == (1,)
    assert inspect_native_fork_draft(draftdb, expected_tail=GENESIS, **scope) == activated

    request_file = tmp_path / "confirmed-command.json"
    request_file.write_text(json.dumps(commit), encoding="utf-8")
    durable = json.loads(run_cli("execute-native-fork-draft", draftdb, *args, "--root", root,
                                "--expected-tail", GENESIS, "--command-file", request_file).stdout)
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
    cold = json.loads(run_cli("inspect-native-fork-draft", draftdb, *args, "--root", root,
                             "--expected-tail", link).stdout)
    assert cold == durable
    assert execute_draft(commit) == durable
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
