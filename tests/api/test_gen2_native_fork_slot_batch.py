"""Focused native next-slot batch parity from one generated partial fork."""
from contextlib import closing
import json
import shutil
import sqlite3

import pytest

from beta_engine.application.native_fork_runtime_reducer import source_inputs
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.experiment_gen2.internal import check_store
from beta_engine.experiment_gen2.ledger import GENESIS
from beta_engine.experiment_gen2.l5store import L5Store
from beta_engine.experiment_gen2.native_fork_chain import (
    execute_native_chain_next_slot, inspect_native_chain, prepare_native_chain_next_match,
    save_native_chain_draft,
)
from beta_engine.experiment_gen2.native_fork_staging import _get_record
from beta_engine.infrastructure.db.native_fork_runtime_state import load_runtime, native_read_proof_scope
from beta_engine.infrastructure.db.saved_v2_hooks import ENVIRONMENT_VARIABLE
from tests.api.test_calendar_global_slots import ready
from tests.api.test_calendar_tour_flow import command, execute, inspect, save_tour
from tests.api.test_gen2_admin_restore import _digest
from tests.api.test_gen2_native_fork_staging import run_cli
from tests.api.test_native_fork_public_continuation import Tour, fork
from tests.api.test_saved_revision_history_api import ApiServer, _request

pytestmark = pytest.mark.smoke


def _matches(repo, record):
    with repo._session_factory() as session, native_read_proof_scope():
        return [{"match_id": m.match_id, "branch_id": m.branch_id,
                 "content_hash": canonical_hash(m.model_dump(mode="json"))}
                for m in source_inputs(record, repo, session).checkpoint.played_continuations]


def test_native_fork_slot_batch_from_verified_partial_saved(tmp_path, monkeypatch):
    monkeypatch.setenv(ENVIRONMENT_VARIABLE, "saved_v2")
    source, staged, native, oracle = (tmp_path / name for name in (
        "source.sqlite", "staged.sqlite", "native.sqlite", "oracle.sqlite"))
    with ApiServer(database_url=f"sqlite:///{source}") as stock:
        repo = ready(stock, 52, population=8)
        execute(stock, command(inspect(stock), "next-match", name="original-partial"))
        source_head = save_tour(stock)["revision_id"]
        branch = fork(stock, source_head, name="Batch partial alternative")["branch_id"]
        tour = Tour(stock, branch)
        tour.execute("next-match", "fork-partial")
        head = tour.save()["revision_id"]
        record = repo.get_branch_saved_revision(revision_id=head)
        before = _matches(repo, record)
        view = tour.view()
        next_slot = command(view, "next-slot", name="complete-partial-batch")
        assert len(before) == 2 and view["saved"]
    source_digest = _digest(source)
    with closing(sqlite3.connect(source.resolve().as_uri() + "?mode=ro", uri=True)) as src, \
            closing(sqlite3.connect(oracle)) as dst:
        src.backup(dst)
    args = ("--run", "run", "--branch", branch, "--saved-head", head, "--source-content-hash", record.content_hash)
    stage = json.loads(run_cli("stage-fork-inputs", source, staged, *args).stdout)
    root = stage["root"]
    staged_digest = _digest(staged)
    shutil.copyfile(staged, native)
    scope = {"run_id": "run", "branch_id": branch, "expected_head": head,
             "expected_content_hash": record.content_hash, "expected_root": root}
    activated = json.loads(run_cli("activate-native-fork-draft", native, *args, "--root", root).stdout)
    current = {"expected_current_head": head, "expected_current_root": activated["migration_root"]}
    current_cli = ("--current-saved-head", head, "--current-saved-root", activated["migration_root"])
    request = tmp_path / "command.json"
    request.write_text(json.dumps(next_slot), encoding="utf-8")
    prepared = json.loads(run_cli("prepare-native-chain-next-slot", native, *args, "--root", root,
                                  *current_cli, "--command-file", request).stdout)
    with pytest.raises(ValueError, match="does not match the reviewed action"):
        prepare_native_chain_next_match(native, json.dumps(next_slot), **current, **scope)
    with ApiServer(database_url=f"sqlite:///{oracle}") as stock:
        tour = Tour(stock, branch)
        status, preview = _request("POST", tour.url + "/preview", next_slot)
        assert status == 200 and prepared["preview"] == preview, preview
        commit = {"command": next_slot, "expected_preview_fingerprint": preview["preview_fingerprint"],
                  "explicit_confirmation": True}
        status, result = _request("POST", tour.url + "/execute", commit)
        assert status == 201 and prepared["result"] == result
        assert len(result["match_ids"]) == 2
        dirty = tour.view()
        assert dirty["draft_version"] == view["draft_version"] + 1 and not dirty["saved"]
        status, stock_save = _request("POST", tour.url + "/save", {
            "expected_draft_version": dirty["draft_version"],
            "expected_calendar_tour_fingerprint": dirty["tour_fingerprint"],
        })
        assert status == 201, stock_save
        stock_saved = stock_save["saved_revision"]
        stock_view = tour.view()
        stock_repo = stock.app.state.runtime.repository
        stock_record = stock_repo.get_branch_saved_revision(revision_id=stock_saved["revision_id"])
        matches = _matches(stock_repo, stock_record)
        signed = load_runtime(stock_record.payload)
    assert prepared["matches"] == matches and len(matches) == 4
    old_ids, new_ids = ({m["match_id"]: m for m in rows} for rows in (before, matches))
    assert all(new_ids[mid] == row for mid, row in old_ids.items())
    assert set(new_ids) - set(old_ids) == set(result["match_ids"])
    request.write_text(json.dumps(commit), encoding="utf-8")
    with monkeypatch.context() as fault:
        fault.setenv("G2_FAULT", "native_chain_draft_before_commit")
        with pytest.raises(RuntimeError, match="native_chain_draft_before_commit"):
            execute_native_chain_next_slot(native, json.dumps(commit), expected_tail=GENESIS, **current, **scope)
    assert inspect_native_chain(native, expected_tail=GENESIS, **current, **scope)["draft_version"] == view["draft_version"]
    durable = json.loads(run_cli("execute-native-chain-next-slot", native, *args, "--root", root, *current_cli,
                                 "--expected-tail", GENESIS, "--command-file", request).stdout)
    assert durable["matches"] == matches and durable["result"] == result
    assert durable["runtime_fingerprint"] == signed.fingerprint
    assert durable["checkpoint_fingerprint"] == dirty["checkpoint_fingerprint"]
    assert durable["tour_fingerprint"] == dirty["tour_fingerprint"]
    assert execute_native_chain_next_slot(native, json.dumps(commit), expected_tail=GENESIS, **current, **scope) == durable
    assert inspect_native_chain(native, expected_tail=durable["draft_link"], **current, **scope) == durable
    saved = save_native_chain_draft(native, expected_tail=durable["draft_link"],
                                   expected_draft_version=durable["draft_version"],
                                   expected_tour_fingerprint=durable["tour_fingerprint"],
                                   expected_viewer_branch_id=stock_save["viewer_branch_id"],
                                   revision_id=stock_saved["revision_id"],
                                   audit_event_id=stock_save["audit_event"]["audit_event_id"], **current, **scope)
    assert saved["stock_content_hash"] == stock_saved["content_hash"] == stock_record.content_hash
    assert saved["verified_revisions"] == 2 and saved["draft_version"] == stock_view["draft_version"]
    assert saved["tour_fingerprint"] == stock_view["tour_fingerprint"] and saved["matches"] == matches
    assert saved["audit_event"] == {k: v for k, v in stock_save["audit_event"].items() if k != "created_at"}
    with closing(L5Store(native, run_id="run")) as store:
        report = _get_record(store, saved["record_root"])
        assert report.payload == stock_record.payload and report.change_summary == stock_record.change_summary
        assert store.db.execute("SELECT COUNT(*) FROM l5_revisions").fetchone() == (2,)
        assert store.db.execute("SELECT COUNT(*) FROM l5_drafts").fetchone() == (0,)
        assert store.db.execute("SELECT COUNT(*) FROM l5_native_fork_audit").fetchone() == (1,)
    native_digest = _digest(native)
    assert json.loads(run_cli("inspect-native-chain", native, *args, "--root", root,
                              "--current-saved-head", saved["saved_head"], "--current-saved-root", saved["saved_root"],
                              "--expected-tail", GENESIS).stdout) == saved
    assert _digest(native) == native_digest and _digest(source) == source_digest and _digest(staged) == staged_digest
    with pytest.raises(ValueError, match="Native fork migration needs"):
        check_store(native, "run", branch)
    print("GEN2_NATIVE_FORK_BATCH_SLOT_PASS", len(before), len(result["match_ids"]), len(matches),
          saved["draft_version"], saved["stock_content_hash"], flush=True)
