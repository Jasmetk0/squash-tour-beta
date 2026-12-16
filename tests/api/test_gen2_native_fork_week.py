"""Focused native result confirmation and ordinary week-transition oracle."""
from contextlib import closing
import json
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys

import pytest

from beta_engine.experiment_gen2 import native_fork_chain, native_fork_draft
from beta_engine.experiment_gen2.ledger import GENESIS, sha, u_text
from beta_engine.experiment_gen2.l5store import L5Store
from beta_engine.experiment_gen2.native_fork_chain import (
    inspect_native_chain, prepare_native_chain_week_command, save_native_chain_draft,
)
from beta_engine.experiment_gen2.native_fork_staging import _get_record
from beta_engine.infrastructure.db.native_fork_runtime_state import load_runtime
from beta_engine.infrastructure.db.saved_v2_hooks import ENVIRONMENT_VARIABLE
from tests.api.test_calendar_global_slots import ready
from tests.api.test_calendar_tour_flow import command, execute, inspect, save_tour
from tests.api.test_gen2_admin_restore import _digest
from tests.api.test_gen2_native_fork_slot_batch import _matches
from tests.api.test_gen2_native_fork_staging import run_cli
from tests.api.test_native_fork_public_continuation import Tour, fork
from tests.api.test_saved_revision_history_api import ApiServer, _request

pytestmark = pytest.mark.smoke


def _profile_snapshot(native, args, root, current, *, revisions, digest=None):
    if os.environ.get("SQUASH_NATIVE_CHAIN_PROFILE") != "1":
        return
    script = Path(__file__).resolve().parents[2] / "tools" / "profile_gen2_native_chain.py"
    modes = ("full", "targets", "targets", "full") if revisions > 1 else ("full", "targets")
    samples = []
    before = _digest(native)
    for mode in modes:
        invocation = [sys.executable, str(script), str(native), *args, "--root", root,
                      "--current-saved-head", current["expected_current_head"],
                      "--current-saved-root", current["expected_current_root"],
                      "--expected-tail", GENESIS, "--retain", mode]
        out = subprocess.run(invocation, check=True, capture_output=True, text=True, timeout=120)
        sample = json.loads(out.stdout)
        assert sample["schema_version"] == "gen2_native_chain_profile.v1"
        assert sample["verified_revisions"] == revisions and sample["pending_steps"] == 0
        assert sample["retained_history_states"] == (revisions if mode == "full" else 0)
        if digest is None:
            digest = sample["report_digest"]
        assert sample["report_digest"] == digest
        assert sample["database_bytes"] == native.stat().st_size
        assert _digest(native) == before
        samples.append(sample)
    assert len({s["staged_manifest"]["calls"] for s in samples}) == 1
    print("GEN2_NATIVE_CHAIN_PROFILE", json.dumps(samples, sort_keys=True), flush=True)


def test_native_fork_result_confirmation_and_week_from_complete_slot(tmp_path, monkeypatch):
    monkeypatch.setenv(ENVIRONMENT_VARIABLE, "saved_v2")
    source, staged, native, oracle = (tmp_path / name for name in (
        "source.sqlite", "staged.sqlite", "native.sqlite", "oracle.sqlite"))
    with ApiServer(database_url=f"sqlite:///{source}") as stock:
        repo = ready(stock, 52, population=8)
        execute(stock, command(inspect(stock), "next-slot", name="original-semifinals"))
        source_head = save_tour(stock)["revision_id"]
        branch = fork(stock, source_head, name="Week transition alternative")["branch_id"]
        tour = Tour(stock, branch)
        tour.execute("next-slot", "fork-finals")
        head = tour.save()["revision_id"]
        record = repo.get_branch_saved_revision(revision_id=head)
        matches = _matches(repo, record)
        initial_view = tour.view()
        assert len(matches) == 6 and initial_view["saved"]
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
    request_file = tmp_path / "week-command.json"
    old_roots = [current.copy()]
    _profile_snapshot(native, args, root, current, revisions=1)
    blocked = command(initial_view, "transition", name="before-confirmation")
    with pytest.raises(ValueError, match="Transition blocked"):
        prepare_native_chain_week_command(native, json.dumps(blocked), **current, **scope)

    with ApiServer(database_url=f"sqlite:///{oracle}") as stock:
        tour = Tour(stock, branch)
        status, _ = _request("POST", tour.url + "/preview", blocked)
        assert 400 <= status < 500
        for index, (action, edition) in enumerate((
            ("confirm-result", "parallel-a"), ("confirm-result", "parallel-b"), ("transition", None),
        ), start=1):
            view = tour.view()
            cmd = command(view, action, name=f"native-week-{index}", edition_id=edition)
            request_file.write_text(json.dumps(cmd), encoding="utf-8")
            current_cli = ("--current-saved-head", current["expected_current_head"],
                           "--current-saved-root", current["expected_current_root"])
            prepared = json.loads(run_cli("prepare-native-chain-week-command", native, *args, "--root", root,
                                          *current_cli, "--command-file", request_file).stdout)
            status, preview = _request("POST", tour.url + "/preview", cmd)
            assert status == 200 and prepared["preview"] == preview, preview
            confirm = {"command": cmd, "expected_preview_fingerprint": preview["preview_fingerprint"],
                       "explicit_confirmation": True}
            status, result = _request("POST", tour.url + "/execute", confirm)
            assert status == 201 and prepared["result"] == result
            dirty = tour.view()
            status, stock_save = _request("POST", tour.url + "/save", {
                "expected_draft_version": dirty["draft_version"],
                "expected_calendar_tour_fingerprint": dirty["tour_fingerprint"],
            })
            assert status == 201, stock_save
            saved_revision = stock_save["saved_revision"]
            stock_view = tour.view()
            stock_repo = stock.app.state.runtime.repository
            stock_record = stock_repo.get_branch_saved_revision(revision_id=saved_revision["revision_id"])
            stock_runtime = load_runtime(stock_record.payload)
            assert _matches(stock_repo, stock_record) == matches
            request_file.write_text(json.dumps(confirm), encoding="utf-8")
            durable = json.loads(run_cli("execute-native-chain-week-command", native, *args, "--root", root,
                                         *current_cli, "--expected-tail", GENESIS, "--command-file", request_file).stdout)
            assert durable["matches"] == matches and durable["result"] == result
            assert durable["runtime_fingerprint"] == stock_runtime.fingerprint
            assert durable["checkpoint_fingerprint"] == dirty["checkpoint_fingerprint"]
            assert durable["tour_fingerprint"] == dirty["tour_fingerprint"]
            saved = save_native_chain_draft(
                native, expected_tail=durable["draft_link"], expected_draft_version=durable["draft_version"],
                expected_tour_fingerprint=durable["tour_fingerprint"], expected_viewer_branch_id=stock_save["viewer_branch_id"],
                revision_id=saved_revision["revision_id"], audit_event_id=stock_save["audit_event"]["audit_event_id"],
                **current, **scope)
            assert saved["stock_content_hash"] == stock_record.content_hash == saved_revision["content_hash"]
            assert saved["verified_revisions"] == index + 1 and saved["draft_version"] == stock_view["draft_version"]
            assert saved["tour_fingerprint"] == stock_view["tour_fingerprint"]
            assert saved["audit_event"] == {k: v for k, v in stock_save["audit_event"].items() if k != "created_at"}
            with closing(L5Store(native, run_id="run")) as store:
                proof = _get_record(store, saved["record_root"])
                runtime = load_runtime(proof.payload)
                assert proof.payload == stock_record.payload and proof.change_summary == stock_record.change_summary
                assert runtime.tour.rankings == stock_runtime.tour.rankings
                assert runtime.tour.transitions == stock_runtime.tour.transitions
                assert runtime.lifecycle == stock_runtime.lifecycle and runtime.health == stock_runtime.health
                assert runtime.players == stock_runtime.players
                assert store.db.execute("SELECT COUNT(*) FROM l5_revisions").fetchone() == (index + 1,)
                assert store.db.execute("SELECT COUNT(*) FROM l5_native_fork_audit").fetchone() == (index,)
                assert store.db.execute("SELECT COUNT(*) FROM l5_drafts").fetchone() == (0,)
                for prior in old_roots:
                    assert store.revision_root(prior["expected_current_head"]) == prior["expected_current_root"]
            current = {"expected_current_head": saved["saved_head"], "expected_current_root": saved["saved_root"]}
            old_roots.append(current.copy())
    assert stock_view["state"]["week"]["week"] == initial_view["state"]["week"]["week"] + 1
    assert len(stock_runtime.tour.transitions) > 0
    assert all(a.result_confirmed for a in stock_runtime.tour.editions if a.edition.edition_id in {"parallel-a", "parallel-b"})
    digest = _digest(native)
    cold = json.loads(run_cli("inspect-native-chain", native, *args, "--root", root,
                              "--current-saved-head", saved["saved_head"], "--current-saved-root", saved["saved_root"],
                              "--expected-tail", GENESIS).stdout)
    assert cold == saved
    # Use the real persisted multi-revision chain and count physical staged
    # envelope reads, including the old alias if this test is run on the control.
    original_read = native_fork_draft._read_staged_records
    original_chain = native_fork_chain._chain
    staged_reads, requested_retention, retained_states = [], [], []

    def compare_chain(store, scope, expected_current_head, expected_current_root, *, retain_history=True):
        # Same immutable physical chain and independent transaction for each
        # mode. First replay the full-history control; next use the real
        # non-Restore caller's limited-history path. No validation is bypassed.
        requested_retention.append(retain_history)
        full = not retained_states
        result = original_chain(store, scope, expected_current_head, expected_current_root,
                                retain_history=full or retain_history)
        retained_states.append(tuple(result[2]))
        return result

    def counted_read(store, **kwargs):
        assert store.db.in_transaction
        staged_reads.append(kwargs["expected_root"])
        return original_read(store, **kwargs)

    with monkeypatch.context() as patch:
        patch.setattr(native_fork_draft, "_read_staged_records", counted_read)
        patch.setattr(native_fork_chain, "_chain", compare_chain)
        if hasattr(native_fork_chain, "_read_staged_records"):
            patch.setattr(native_fork_chain, "_read_staged_records", counted_read)
        for expected_reads in (1, 2):
            assert inspect_native_chain(native, expected_tail=GENESIS, **current, **scope) == saved
            assert staged_reads == [root] * expected_reads
    assert requested_retention == [False, False]
    assert retained_states == [tuple(prior["expected_current_head"] for prior in old_roots), ()]
    print("GEN2_NATIVE_CHAIN_RETENTION_PASS", len(retained_states[0]), len(retained_states[1]), flush=True)
    # Neither a persistent cache nor a skipped integrity check may make a
    # later transaction appear faster.
    assert _digest(native) == digest and _digest(source) == source_digest and _digest(staged) == staged_digest
    print("GEN2_NATIVE_STAGED_READS_PASS", len(staged_reads), "reads in 2 independent transactions", flush=True)
    _profile_snapshot(native, args, root, current, revisions=saved["verified_revisions"],
                      digest=sha(u_text(saved)))
    print("GEN2_NATIVE_FORK_WEEK_PASS", len(matches), saved["verified_revisions"],
          stock_view["state"]["week"]["week"], saved["stock_content_hash"], flush=True)
