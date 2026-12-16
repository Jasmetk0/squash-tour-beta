"""Real scoped loopback native fork API with an independent stock oracle."""
from contextlib import closing, contextmanager
import json
import os
import secrets
import shutil
import sqlite3
import subprocess
import sys
import time
from urllib import error, request

import pytest

from beta_engine.domain.run_revisions import saved_revision_content_hash, saved_revision_checkpoint_content_hash
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.experiment_gen2.internal import check_store
from beta_engine.experiment_gen2.ledger import GENESIS, G2ConflictError, G2IntegrityError, draft_link_of, sha, u_text
from beta_engine.experiment_gen2.native_fork_chain import MULTI_STEP_SCHEMA, inspect_native_chain, save_native_chain_draft, restore_native_chain
from beta_engine.experiment_gen2.l5store import L5Store, digest_text
from beta_engine.experiment_gen2.native_fork_staging import _get_record
from beta_engine.infrastructure.db.models import BranchRevisionAuditEventModel, BranchSavedRevisionCheckpointModel
from beta_engine.infrastructure.db.native_fork_runtime_state import load_runtime
from beta_engine.infrastructure.db.saved_v2_hooks import ENVIRONMENT_VARIABLE
from tests.api.test_calendar_global_slots import ready
from tests.api.test_calendar_tour_flow import command, execute, inspect, save_tour
from tests.api.test_gen2_admin_restore import _digest
from tests.api.test_gen2_internal import invoke
from tests.api.test_gen2_native_fork_slot_batch import _matches
from tests.api.test_gen2_native_fork_staging import run_cli
from tests.api.test_native_fork_public_continuation import Tour, fork
from tests.api.test_saved_revision_history_api import ApiServer, _free_port, _request

pytestmark = pytest.mark.smoke


def _call(method, url, expected, *, capability=None, snapshot=None, body=None, headers=None):
    fields = {}
    if body is not None:
        fields["Content-Type"] = "application/json"
    if capability is not None:
        fields["Authorization"] = "Bearer " + capability
    if snapshot is not None:
        fields["X-Gen2-Snapshot"] = snapshot
    fields.update(headers or {})
    req = request.Request(url, method=method, headers=fields,
                          data=json.dumps(body).encode() if body is not None else None)
    try:
        # Keep the existing actual HTTP acceptance transport timeout.
        with request.urlopen(req, timeout=120) as response:
            status, data = response.status, json.loads(response.read())
    except error.HTTPError as exc:
        with exc:
            status, data = exc.code, json.loads(exc.read())
    assert status == expected, (method, url, status, data)
    return data


@contextmanager
def _serve(path, args, current, tail, capability, *, with_process=False, crash_at=None, web=False):
    port = _free_port()
    base = f"http://127.0.0.1:{port}"
    env = {**os.environ, "SQUASH_NATIVE_FORK_ADMIN_CAPABILITY": capability}
    if crash_at is None:
        invocation = invoke("serve-native-fork", path, *args,
                            "--current-saved-head", current[0], "--current-saved-root", current[1],
                            "--expected-tail", tail, "--port", port)
        if web:
            invocation.append("--web")
    else:
        assert not web, "Crash injection is API-only"
        # The production CLI intentionally strips G2_* at supported runtime
        # configuration. Use the existing test-only post-config injection
        # convention in a disposable child, never a production CLI override.
        assert crash_at in {"native_chain_save_before_commit", "native_chain_save_after_commit",
                            "native_chain_restore_before_commit", "native_chain_restore_after_commit"}
        pins = dict(zip(args[::2], args[1::2], strict=True))
        settings = {"run_id": pins["--run"], "branch_id": pins["--branch"],
                    "expected_head": pins["--saved-head"], "expected_content_hash": pins["--source-content-hash"],
                    "expected_root": pins["--root"], "expected_current_head": current[0],
                    "expected_current_root": current[1], "expected_tail": tail, "port": port}
        invocation = [sys.executable, "-c", """
import json
import os
import sys
from beta_engine.experiment_gen2.internal import configure_internal_runtime
configure_internal_runtime()
os.environ["G2_CRASH"] = sys.argv[3]
from beta_engine.api.gen2_native_fork_admin import create_native_fork_admin_app
import uvicorn
settings = json.loads(sys.argv[2])
app = create_native_fork_admin_app(
    sys.argv[1], capability=os.environ["SQUASH_NATIVE_FORK_ADMIN_CAPABILITY"], **settings)
uvicorn.run(app, host="127.0.0.1", port=settings["port"], workers=1, proxy_headers=False, access_log=False)
""", str(path), json.dumps(settings), crash_at]
    child = subprocess.Popen(invocation, env=env)
    try:
        until = time.monotonic() + 40
        while time.monotonic() < until and child.poll() is None:
            try:
                health = _call("GET", base + "/health", 200, capability=capability)
            except OSError:
                time.sleep(0.1)
            else:
                assert health["engine"] == "gen2-native-fork"
                break
        else:
            raise RuntimeError(f"Native fork Admin failed to start (exit {child.poll()})")
        yield (base, child) if with_process else base
    finally:
        if child.poll() is None:
            child.terminate()
            try:
                child.wait(timeout=10)
            except subprocess.TimeoutExpired:
                child.kill()
                child.wait()


def _rows(path):
    tables = ("l5_meta", "l5_blobs", "l5_revisions", "l5_branches", "l5_drafts", "l5_index",
              "l5_native_fork_audit", "l5_native_fork_restore_checkpoint")
    with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        db.execute("BEGIN")
        return tuple((table, tuple(sorted(db.execute(f"SELECT * FROM {table}").fetchall()))
                      if db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",
                                    (table,)).fetchone() else None) for table in tables)


def _translated_hash(record, *, revision_id, parent_revision_id, change_summary):
    # HTTP chooses fresh IDs independently of the stock oracle. Recompute the
    # actual expected hash with only those generated identities translated.
    return saved_revision_content_hash(
        revision_id=revision_id, run_id=record.run_id, branch_id=record.branch_id,
        sequence=record.sequence, parent_revision_id=parent_revision_id,
        kind=record.kind, payload_schema_version=record.payload_schema_version,
        payload=record.payload, change_summary=change_summary)


def _save_body(report):
    return {"expected_draft_version": report["draft_version"],
            "expected_calendar_tour_fingerprint": report["tour_fingerprint"]}


def test_native_fork_admin_http_execute_save_restore_and_cold_pins(tmp_path, monkeypatch):
    monkeypatch.setenv(ENVIRONMENT_VARIABLE, "saved_v2")
    source, staged, native, oracle = (tmp_path / name for name in (
        "source.sqlite", "staged.sqlite", "native.sqlite", "oracle.sqlite"))
    with ApiServer(database_url=f"sqlite:///{source}") as stock:
        repo = ready(stock, 52, population=8)
        execute(stock, command(inspect(stock), "next-match", name="original-partial"))
        source_head = save_tour(stock)["revision_id"]
        branch = fork(stock, source_head, name="Native HTTP alternative")["branch_id"]
        tour = Tour(stock, branch)
        tour.execute("next-match", "fork-partial")
        head = tour.save()["revision_id"]
        source_record = repo.get_branch_saved_revision(revision_id=head)
        initial = tour.view()
        before = _matches(repo, source_record)
        next_slot = command(initial, "next-slot", name="native-http-batch")
        assert len(before) == 2 and initial["saved"]
    source_digest = _digest(source)
    with closing(sqlite3.connect(source.resolve().as_uri() + "?mode=ro", uri=True)) as src, \
            closing(sqlite3.connect(oracle)) as dst:
        src.backup(dst)
    args = ("--run", "run", "--branch", branch, "--saved-head", head,
            "--source-content-hash", source_record.content_hash)
    stage = json.loads(run_cli("stage-fork-inputs", source, staged, *args).stdout)
    args = (*args, "--root", stage["root"])
    staged_digest = _digest(staged)
    shutil.copyfile(staged, native)
    activated = json.loads(run_cli("activate-native-fork-draft", native, *args).stdout)
    current = (head, activated["migration_root"])
    scope_path = f"/admin/runs/run/branches/{branch}/calendar-tour"
    capability = secrets.token_hex(32)  # process-local, not printed or stored
    with ApiServer(database_url=f"sqlite:///{oracle}") as stock:
        tour = Tour(stock, branch)
        status, stock_preview = _request("POST", tour.url + "/preview", next_slot)
        assert status == 200
        commit = {"command": next_slot, "expected_preview_fingerprint": stock_preview["preview_fingerprint"],
                  "explicit_confirmation": True}
        status, stock_result = _request("POST", tour.url + "/execute", commit)
        assert status == 201
        stock_dirty = tour.view()
        status, stock_save = _request("POST", tour.url + "/save", {
            "expected_draft_version": stock_dirty["draft_version"],
            "expected_calendar_tour_fingerprint": stock_dirty["tour_fingerprint"],
        })
        assert status == 201
        stock_repo = stock.app.state.runtime.repository
        stock_saved = stock_repo.get_branch_saved_revision(revision_id=stock_save["saved_revision"]["revision_id"])
        matches = _matches(stock_repo, stock_saved)
        stock_runtime = load_runtime(stock_saved.payload)
        stock_saved_view = tour.view()
        path = stock.base_url + f"/run-containers/run/branches/{branch}/saved-revisions/{head}"
        status, stock_review = _request("GET", path + "/restore-preflight")
        assert status == 200 and stock_review["can_restore"]
        status, stock_restore = _request("POST", path + "/restore", {
            "expected_head_saved_revision_id": stock_review["saved_head_revision_id"],
            "expected_draft_version": stock_review["draft_version"],
            "expected_current_viewer_branch_id": stock_review["current_viewer_branch_id"],
            "explicit_confirmation": True,
        })
        assert status == 201
        stock_restored = stock_repo.get_branch_saved_revision(revision_id=stock_restore["saved_revision"]["revision_id"])
        stock_restored_view = tour.view()
        with stock_repo._session_factory() as session:
            audit_row = session.get(BranchRevisionAuditEventModel, stock_restore["audit_event_id"])
            cp_row = session.get(BranchSavedRevisionCheckpointModel, stock_restore["safety_checkpoint"]["checkpoint_id"])
            stock_audit = {key: getattr(audit_row, key) for key in
                           ("audit_event_id", "run_id", "branch_id", "saved_revision_id", "event_kind")}
            stock_audit["payload"] = json.loads(audit_row.payload_json)
            stock_checkpoint = {key: getattr(cp_row, key) for key in (
                "checkpoint_id", "run_id", "branch_id", "saved_revision_id", "target_saved_revision_id",
                "restore_saved_revision_id", "kind", "draft_id", "draft_version", "viewer_branch_id",
                "content_hash_algorithm", "content_hash")}
    assert len(matches) == 4

    def call(method, url, status, **kwargs):
        return _call(method, url, status, capability=capability, **kwargs)

    # Startup must reject a false external current root without a write.
    pristine = _rows(native)
    with monkeypatch.context() as startup:
        startup.setenv("SQUASH_NATIVE_FORK_ADMIN_CAPABILITY", capability)
        denied = run_cli("serve-native-fork", native, *args, "--current-saved-head", head,
                         "--current-saved-root", "f"*64, "--expected-tail", GENESIS,
                         "--port", _free_port(), check=False)
    assert denied.returncode != 0 and "HEAD differs from external review anchor" in denied.stderr
    assert _rows(native) == pristine

    with _serve(native, args, current, GENESIS, capability) as first, \
            _serve(native, args, current, GENESIS, capability) as competing:
        url = first + scope_path + "/native-fork"
        other = competing + scope_path + "/native-fork"
        start = call("GET", url, 200)
        assert start["schema_version"] == "gen2_native_fork_snapshot.v1"
        assert start["report"]["matches"] == before and start["report"]["saved"]
        clean_snapshot = start["snapshot"]
        pristine = _rows(native)
        _call("GET", url, 401)
        _call("GET", url, 401, capability=secrets.token_hex(32))
        call("GET", url, 403, headers={"Host": "foreign.example"})
        call("GET", url, 403, headers={"Origin": "https://foreign.example"})
        call("GET", first + scope_path, 404)  # no ordinary L5 or stock route
        call("GET", first + scope_path.replace(f"/branches/{branch}/", "/branches/foreign/") + "/native-fork", 404)
        call("POST", url + "/preview", 409, body=next_slot)
        call("POST", url + "/preview", 415, body=next_slot, snapshot=clean_snapshot,
             headers={"Content-Type": "text/plain"})
        call("POST", url + "/preview", 409, body={**next_slot, "action": "season-transition"}, snapshot=clean_snapshot)
        call("POST", url + "/execute", 422, body={**commit, "explicit_confirmation": 1}, snapshot=clean_snapshot)
        call("POST", url + "/execute", 409, body={**commit, "explicit_confirmation": False}, snapshot=clean_snapshot)
        call("POST", url + "/execute", 409, body={**commit, "expected_preview_fingerprint": "0"*64},
             snapshot=clean_snapshot)
        assert call("POST", url + "/preview", 200, body=next_slot, snapshot=clean_snapshot) == stock_preview
        assert _rows(native) == pristine
        assert call("POST", url + "/execute", 201, body=commit, snapshot=clean_snapshot) == stock_result
        dirty = call("GET", url, 200)
        assert not dirty["report"]["saved"] and dirty["snapshot"] != clean_snapshot
        assert dirty["report"]["matches"] == matches
        assert dirty["report"]["runtime_fingerprint"] == stock_runtime.fingerprint
        assert dirty["report"]["checkpoint_fingerprint"] == stock_dirty["checkpoint_fingerprint"]
        assert dirty["report"]["tour_fingerprint"] == stock_dirty["tour_fingerprint"]
        dirty_rows = _rows(native)
        # Another process must not silently adopt even an identical external draft.
        call("GET", other, 409)
        call("POST", other + "/execute", 409, body=commit, snapshot=clean_snapshot)
        assert call("POST", url + "/execute", 201, body=commit, snapshot=clean_snapshot) == stock_result
        call("POST", url + "/execute", 409, body={**commit, "command": {**next_slot, "command_id": "different"}},
             snapshot=clean_snapshot)
        call("POST", url + "/save", 409, body=_save_body(dirty["report"]), snapshot=clean_snapshot)
        call("GET", url + f"/saved-revisions/{head}/restore-preflight", 409, snapshot=dirty["snapshot"])
        assert _rows(native) == dirty_rows

    # Restart with the exact separately retained dirty position, not a local
    # pointer discovered from the DB, and retry the lost Execute reply.
    with _serve(native, args, current, dirty["report"]["draft_link"], capability) as base:
        url = base + scope_path + "/native-fork"
        assert call("GET", url, 200) == dirty
        assert call("POST", url + "/execute", 201, body=commit, snapshot=clean_snapshot) == stock_result
        saved = call("POST", url + "/save", 201, body=_save_body(dirty["report"]), snapshot=dirty["snapshot"])
        assert saved["schema_version"] == "gen2_native_fork_save_receipt.v1"
        sr = saved["report"]
        assert sr["draft_link"] == GENESIS and sr["verified_revisions"] == 2 and sr["matches"] == matches
        with closing(L5Store(native, run_id="run")) as store:
            actual = _get_record(store, sr["record_root"])
            assert actual.payload == stock_saved.payload and actual.change_summary == stock_saved.change_summary
            assert sr["stock_content_hash"] == _translated_hash(stock_saved, revision_id=sr["saved_head"],
                                                                 parent_revision_id=head,
                                                                 change_summary=stock_saved.change_summary)
        assert sr["draft_version"] == stock_saved_view["draft_version"]
        expected_save_audit = {k: v for k, v in stock_save["audit_event"].items() if k != "created_at"}
        expected_save_audit.update(audit_event_id=sr["audit_event"]["audit_event_id"], saved_revision_id=sr["saved_head"])
        assert sr["audit_event"] == expected_save_audit
        saved_rows = _rows(native)
        call("POST", url + "/save", 409, body=_save_body(dirty["report"]), snapshot=dirty["snapshot"])
        call("GET", url + "/saved-revisions/foreign/restore-preflight", 409, snapshot=saved["snapshot"])
        target_path = url + f"/saved-revisions/{head}"
        review = call("GET", target_path + "/restore-preflight", 200, snapshot=saved["snapshot"])
        assert review["can_restore"] and review["target_root"] == current[1]
        assert review["draft_id"] == stock_checkpoint["draft_id"]
        assert review["draft_version"] == stock_review["draft_version"]
        body = {**review["review"], "explicit_confirmation": True}
        call("POST", target_path + "/restore", 409, body={**body, "explicit_confirmation": False},
             snapshot=saved["snapshot"])
        call("POST", target_path + "/restore", 409, body={**body, "expected_target_root": "0"*64},
             snapshot=saved["snapshot"])
        assert _rows(native) == saved_rows
        restored = call("POST", target_path + "/restore", 201, body=body, snapshot=saved["snapshot"])
        rr = restored["report"]
        assert rr["verified_revisions"] == 3 and rr["previous_saved_head"] == sr["saved_head"]
        assert rr["matches"] == before and rr["previous_matches"] == matches
        assert rr["draft_version"] == stock_restored_view["draft_version"]
        assert rr["tour_fingerprint"] == stock_restored_view["tour_fingerprint"]
        summary = {**stock_restored.change_summary, "previous_head_revision_id": sr["saved_head"]}
        with closing(L5Store(native, run_id="run")) as store:
            actual = _get_record(store, rr["record_root"])
            assert actual.payload == stock_restored.payload and actual.change_summary == summary
            assert rr["stock_content_hash"] == _translated_hash(
                stock_restored, revision_id=rr["saved_head"], parent_revision_id=sr["saved_head"], change_summary=summary)
            assert store.revision_root(sr["saved_head"]) == sr["saved_root"]
            assert store.db.execute("SELECT COUNT(*) FROM l5_revisions").fetchone() == (3,)
            assert store.db.execute("SELECT COUNT(*) FROM l5_native_fork_audit").fetchone() == (2,)
            assert store.db.execute("SELECT COUNT(*) FROM l5_native_fork_restore_checkpoint").fetchone() == (1,)
            assert store.db.execute("SELECT COUNT(*) FROM l5_drafts").fetchone() == (0,)
        assert rr["audit_event"] == {**stock_audit, "audit_event_id": rr["audit_event"]["audit_event_id"],
                                     "saved_revision_id": rr["saved_head"], "payload": summary}
        cp = {**stock_checkpoint, "checkpoint_id": rr["safety_checkpoint"]["checkpoint_id"],
              "saved_revision_id": sr["saved_head"], "restore_saved_revision_id": rr["saved_head"]}
        hash_inputs = {k: v for k, v in cp.items() if k not in {"content_hash_algorithm", "content_hash"}}
        cp["content_hash"] = saved_revision_checkpoint_content_hash(**hash_inputs)
        assert rr["safety_checkpoint"] == cp
        call("POST", target_path + "/restore", 409, body=body, snapshot=saved["snapshot"])

    # Cold restart after Restore and exact immutable read. Replacement of the
    # scoped local database file, even by identical bytes, requires reopening.
    final = (rr["saved_head"], rr["saved_root"])
    with _serve(native, args, final, GENESIS, capability) as base:
        url = base + scope_path + "/native-fork"
        reopened = call("GET", url, 200)
        assert reopened["report"] == rr and reopened["snapshot"] == restored["snapshot"]
        replacement = tmp_path / "replacement.sqlite"
        shutil.copyfile(native, replacement)
        copy_digest = _digest(replacement)
        os.replace(replacement, native)
        call("GET", url, 409)
        call("POST", url + "/preview", 409, body=next_slot, snapshot=reopened["snapshot"])
        assert _digest(native) == copy_digest
    assert _digest(source) == source_digest and _digest(staged) == staged_digest
    with pytest.raises(ValueError, match="Native fork migration needs"):
        check_store(native, "run", branch)
    print("GEN2_NATIVE_FORK_HTTP_PASS", len(before), len(matches), rr["verified_revisions"],
          rr["draft_version"], rr["stock_content_hash"], flush=True)


def test_native_fork_admin_http_two_pending_commands_one_save(tmp_path, monkeypatch):
    """Two genuine stock commands share one immutable HEAD until one Save."""
    monkeypatch.setenv(ENVIRONMENT_VARIABLE, "saved_v2")
    source, staged, native, oracle = (tmp_path / name for name in (
        "source.sqlite", "staged.sqlite", "native.sqlite", "oracle.sqlite"))
    with ApiServer(database_url=f"sqlite:///{source}") as stock:
        repo = ready(stock, 52, population=8)
        execute(stock, command(inspect(stock), "next-match", name="original-partial"))
        source_head = save_tour(stock)["revision_id"]
        branch = fork(stock, source_head, name="Native multi-draft alternative")["branch_id"]
        tour = Tour(stock, branch)
        tour.execute("next-match", "fork-partial")
        head = tour.save()["revision_id"]
        record = repo.get_branch_saved_revision(revision_id=head)
        initial = tour.view()
        before = _matches(repo, record)
        assert len(before) == 2 and initial["saved"]
    source_digest = _digest(source)
    with closing(sqlite3.connect(source.resolve().as_uri() + "?mode=ro", uri=True)) as src, \
            closing(sqlite3.connect(oracle)) as dst:
        src.backup(dst)
    args = ("--run", "run", "--branch", branch, "--saved-head", head,
            "--source-content-hash", record.content_hash)
    stage = json.loads(run_cli("stage-fork-inputs", source, staged, *args).stdout)
    args = (*args, "--root", stage["root"])
    staged_digest = _digest(staged)
    shutil.copyfile(staged, native)
    activated = json.loads(run_cli("activate-native-fork-draft", native, *args).stdout)
    current = (head, activated["migration_root"])
    scope = {"run_id": "run", "branch_id": branch, "expected_head": head,
             "expected_content_hash": record.content_hash, "expected_root": stage["root"],
             "expected_current_head": current[0], "expected_current_root": current[1]}
    prefix = f"/admin/runs/run/branches/{branch}/calendar-tour/native-fork"
    capability = secrets.token_hex(32)
    expected = []
    with ApiServer(database_url=f"sqlite:///{oracle}") as stock:
        tour = Tour(stock, branch)
        for action in ("next-match", "next-slot"):
            view = tour.view()
            assert view["saved"] == (action == "next-match")
            cmd = command(view, action, name=f"multi-dirty-{action}")
            status, preview = _request("POST", tour.url + "/preview", cmd)
            assert status == 200
            commit = {"command": cmd, "expected_preview_fingerprint": preview["preview_fingerprint"],
                      "explicit_confirmation": True}
            status, result = _request("POST", tour.url + "/execute", commit)
            assert status == 201
            dirty = tour.view()
            assert not dirty["saved"] and dirty["draft_version"] == initial["draft_version"] + len(expected) + 1
            expected.append((cmd, preview, commit, result, dirty))
        blocked = command(dirty, "confirm-result", name="multi-needs-save", edition_id="parallel-a")
        status, _ = _request("POST", tour.url + "/preview", blocked)
        assert status == 409
        status, stock_save = _request("POST", tour.url + "/save", {
            "expected_draft_version": dirty["draft_version"],
            "expected_calendar_tour_fingerprint": dirty["tour_fingerprint"],
        })
        assert status == 201
        stock_view = tour.view()
        stock_repo = stock.app.state.runtime.repository
        stock_record = stock_repo.get_branch_saved_revision(revision_id=stock_save["saved_revision"]["revision_id"])
        stock_matches = _matches(stock_repo, stock_record)
        stock_runtime = load_runtime(stock_record.payload)
    assert len(stock_matches) == 4

    def call(method, url, status, **kwargs):
        return _call(method, url, status, capability=capability, **kwargs)

    clean = first = second = None
    with _serve(native, args, current, GENESIS, capability) as base:
        url = base + prefix
        clean = call("GET", url, 200)
        for index, (cmd, preview, commit, result, dirty) in enumerate(expected):
            prior = clean if index == 0 else first
            if index:
                # The previous clean snapshot cannot authorize another append.
                call("POST", url + "/execute", 409, body=commit, snapshot=clean["snapshot"])
            assert call("POST", url + "/preview", 200, body=cmd, snapshot=prior["snapshot"]) == preview
            assert call("POST", url + "/execute", 201, body=commit, snapshot=prior["snapshot"]) == result
            observed = call("GET", url, 200)
            report = observed["report"]
            assert report["saved_head"] == head and report["saved_root"] == current[1]
            assert report["draft_version"] == dirty["draft_version"]
            assert report["checkpoint_fingerprint"] == dirty["checkpoint_fingerprint"]
            assert report["tour_fingerprint"] == dirty["tour_fingerprint"]
            assert not report["saved"]
            assert len(report["matches"]) == 3 + index
            assert report["matches"][:2] == before
            assert call("POST", url + "/execute", 201, body=commit, snapshot=prior["snapshot"]) == result
            if index == 0:
                first = observed
            else:
                second = observed
        assert second["report"]["pending_steps"] == 2
        assert second["report"]["previous_draft_link"] == first["report"]["draft_link"]
        assert second["report"]["runtime_fingerprint"] == stock_runtime.fingerprint
        assert second["report"]["matches"] == stock_matches
        rows = _rows(native)
        call("POST", url + "/execute", 409, body=expected[0][2], snapshot=clean["snapshot"])
        call("POST", url + "/execute", 409, body=expected[0][2], snapshot=first["snapshot"])
        call("POST", url + "/preview", 409, body=blocked, snapshot=second["snapshot"])
        call("POST", url + "/save", 409, body=_save_body(first["report"]), snapshot=second["snapshot"])
        call("GET", url + f"/saved-revisions/{head}/restore-preflight", 409, snapshot=second["snapshot"])
        assert _rows(native) == rows
        with closing(sqlite3.connect(native.resolve().as_uri() + "?mode=ro", uri=True)) as db:
            bindings = db.execute("SELECT seq,base_root,parent_link,link FROM l5_drafts ORDER BY seq").fetchall()
            assert bindings == [(1, current[1], GENESIS, first["report"]["draft_link"]),
                                (2, current[1], first["report"]["draft_link"], second["report"]["draft_link"])]
            assert db.execute("SELECT COUNT(*) FROM l5_revisions").fetchone() == (1,)

    # Tampering with the second event, even with a recomputed link and an
    # externally supplied matching fake tail, must fail semantic replay.
    bad = tmp_path / "forged-draft.sqlite"
    shutil.copyfile(native, bad)
    with closing(sqlite3.connect(bad)) as db:
        raw = db.execute("SELECT body FROM l5_drafts WHERE seq=2").fetchone()[0]
        event = json.loads(raw)
        event["runtime_fingerprint"] = "0"*64
        forged = u_text(event)
        fake_tail = draft_link_of("run", branch, current[1], first["report"]["draft_link"], 2, sha(forged))
        db.execute("UPDATE l5_drafts SET body=?,link=? WHERE seq=2", (forged.encode(), fake_tail))
        db.commit()
    with pytest.raises(G2IntegrityError, match="sporting replay"):
        inspect_native_chain(bad, expected_tail=fake_tail, **scope)
    with pytest.raises(ValueError, match="external review anchor"):
        inspect_native_chain(native, expected_tail=first["report"]["draft_link"], **scope)

    # Restart at the exact externally retained second tail. One Save consumes
    # both rows and authenticates each individual history step.
    with _serve(native, args, current, second["report"]["draft_link"], capability) as base:
        url = base + prefix
        assert call("GET", url, 200) == second
        assert call("POST", url + "/execute", 201, body=expected[1][2], snapshot=first["snapshot"]) == expected[1][3]
        saved = call("POST", url + "/save", 201, body=_save_body(second["report"]), snapshot=second["snapshot"])
        sr = saved["report"]
        assert sr["draft_link"] == GENESIS and sr["verified_revisions"] == 2
        assert sr["draft_version"] == stock_view["draft_version"]
        assert sr["tour_fingerprint"] == stock_view["tour_fingerprint"]
        with closing(L5Store(native, run_id="run")) as store:
            header = store.read_header("run", sr["saved_head"], sr["saved_root"])
            assert header["confirmed_draft_schema"] == MULTI_STEP_SCHEMA
            assert "confirmed_step" not in header and len(header["confirmed_steps"]) == 2
            assert header["confirmed_draft_link"] == second["report"]["draft_link"]
            assert [store.get_json(value)["request"] for value in header["confirmed_steps"]] == [
                entry[2] for entry in expected]
            actual = _get_record(store, sr["record_root"])
            assert actual.payload == stock_record.payload and actual.change_summary == stock_record.change_summary
            assert sr["stock_content_hash"] == _translated_hash(
                stock_record, revision_id=sr["saved_head"], parent_revision_id=head,
                change_summary=stock_record.change_summary)
            assert store.revision_root(head) == current[1]
            assert store.db.execute("SELECT COUNT(*) FROM l5_revisions").fetchone() == (2,)
            assert store.db.execute("SELECT COUNT(*) FROM l5_native_fork_audit").fetchone() == (1,)
            assert store.db.execute("SELECT COUNT(*) FROM l5_drafts").fetchone() == (0,)
        expected_audit = {key: value for key, value in stock_save["audit_event"].items() if key != "created_at"}
        expected_audit.update(audit_event_id=sr["audit_event"]["audit_event_id"], saved_revision_id=sr["saved_head"])
        assert sr["audit_event"] == expected_audit
    saved_scope = {**scope, "expected_current_head": sr["saved_head"], "expected_current_root": sr["saved_root"]}
    assert inspect_native_chain(native, expected_tail=GENESIS, **saved_scope) == sr
    # Reordering the immutable steps and recomputing the enclosing header
    # root must not authorize a different sporting order.
    forged_saved = tmp_path / "forged-saved.sqlite"
    shutil.copyfile(native, forged_saved)
    with closing(sqlite3.connect(forged_saved)) as db:
        raw = db.execute("SELECT header FROM l5_revisions WHERE revision_id=?", (sr["saved_head"],)).fetchone()[0]
        bad_header = json.loads(raw)
        bad_header["confirmed_steps"].reverse()
        bad_text = u_text(bad_header)
        bad_root = digest_text(bad_text)
        db.execute("UPDATE l5_revisions SET header=?,root=? WHERE revision_id=?",
                   (bad_text.encode(), bad_root, sr["saved_head"]))
        db.execute("UPDATE l5_branches SET head_root=? WHERE branch_id=?", (bad_root, branch))
        db.commit()
    with pytest.raises(ValueError):
        inspect_native_chain(forged_saved, expected_tail=GENESIS,
                             **{**saved_scope, "expected_current_root": bad_root})
    with _serve(native, args, (sr["saved_head"], sr["saved_root"]), GENESIS, capability) as base:
        url = base + prefix
        assert call("GET", url, 200)["report"] == sr
        review = call("GET", url + f"/saved-revisions/{head}/restore-preflight", 200, snapshot=saved["snapshot"])
        assert review["can_restore"] and review["target_root"] == current[1]
    assert _digest(source) == source_digest and _digest(staged) == staged_digest
    print("GEN2_NATIVE_FORK_MULTI_DRAFT_PASS", len(before), len(stock_matches), sr["verified_revisions"],
          sr["draft_version"], sr["stock_content_hash"], flush=True)


def test_native_fork_admin_http_shared_read_projections(tmp_path, monkeypatch):
    """Same stock DTOs, two independent authenticated physical stores."""
    monkeypatch.setenv(ENVIRONMENT_VARIABLE, "saved_v2")
    source, staged, native, oracle = (tmp_path / name for name in (
        "source.sqlite", "staged.sqlite", "native.sqlite", "oracle.sqlite"))
    with ApiServer(database_url=f"sqlite:///{source}") as stock:
        repo = ready(stock, 52, population=8)
        execute(stock, command(inspect(stock), "next-match", name="original-partial"))
        source_head = save_tour(stock)["revision_id"]
        branch = fork(stock, source_head, name="Native projected Admin")["branch_id"]
        tour = Tour(stock, branch)
        tour.execute("next-match", "fork-partial")
        head = tour.save()["revision_id"]
        record = repo.get_branch_saved_revision(revision_id=head)
        initial = tour.view()
        before = _matches(repo, record)
        assert len(before) == 2 and initial["saved"]
        player_id = initial["players"][0]["player_id"]
    source_digest = _digest(source)
    with closing(sqlite3.connect(source.resolve().as_uri() + "?mode=ro", uri=True)) as src, \
            closing(sqlite3.connect(oracle)) as dst:
        src.backup(dst)
    args = ("--run", "run", "--branch", branch, "--saved-head", head,
            "--source-content-hash", record.content_hash)
    stage = json.loads(run_cli("stage-fork-inputs", source, staged, *args).stdout)
    args = (*args, "--root", stage["root"])
    staged_digest = _digest(staged)
    shutil.copyfile(staged, native)
    activated = json.loads(run_cli("activate-native-fork-draft", native, *args).stdout)
    current = (head, activated["migration_root"])
    scope_path = f"/admin/runs/run/branches/{branch}/calendar-tour"
    capability = secrets.token_hex(32)
    expected = []
    with ApiServer(database_url=f"sqlite:///{oracle}") as stock:
        tour = Tour(stock, branch)
        playback = stock.base_url + f"/admin/runs/run/branches/{branch}/authoritative-simulation/calendar-continuation"
        def read_stock():
            view = tour.view()
            code, player = _request("GET", tour.url + f"/players/{player_id}")
            assert code == 200
            code, readiness = _request("GET", tour.url + "/prospect-intake/transition-readiness")
            assert code == 200
            return view, player, readiness

        expected.append(read_stock())
        old_match = before[0]["match_id"]
        status, original_replay = _request("GET", playback + f"/{old_match}/replay")
        assert status == 200 and original_replay["exact_replay"]
        cmd = command(initial, "next-match", name="projected-admin-match")
        status, preview = _request("POST", tour.url + "/preview", cmd)
        assert status == 200
        commit = {"command": cmd, "expected_preview_fingerprint": preview["preview_fingerprint"],
                  "explicit_confirmation": True}
        status, result = _request("POST", tour.url + "/execute", commit)
        assert status == 201
        expected.append(read_stock())
        assert not expected[-1][0]["saved"]
        assert "manual_save_required" in expected[-1][2]["blockers"]
        status, _ = _request("GET", playback + f"/{old_match}/replay")
        assert status != 200
        dirty_view = expected[-1][0]
        query = ("/save-status?expected_draft_version=" + str(dirty_view["draft_version"])
                 + "&expected_calendar_tour_fingerprint=" + dirty_view["tour_fingerprint"])
        wrong_query = query.replace(dirty_view["tour_fingerprint"], "0"*64)
        status, stock_not_saved = _request("GET", tour.url + query)
        assert status == 200 and stock_not_saved["status"] == "not_saved"
        stock_saved = tour.save()
        status, stock_status_saved = _request("GET", tour.url + query)
        assert status == 200 and stock_status_saved["status"] == "saved"
        status, stock_superseded = _request("GET", tour.url + wrong_query)
        assert status == 200 and stock_superseded["status"] == "superseded"
        expected.append(read_stock())
        actual_stock = stock.app.state.runtime.repository.get_branch_saved_revision(revision_id=stock_saved["revision_id"])
        after = _matches(stock.app.state.runtime.repository, actual_stock)
        assert len(after) == 3
        latest_match = after[-1]["match_id"]
        status, new_replay = _request("GET", playback + f"/{latest_match}/replay")
        assert status == 200 and new_replay["exact_replay"] and new_replay["source_branch_id"] == branch

    def call(method, url, status, **kwargs):
        return _call(method, url, status, capability=capability, **kwargs)

    def verify_projection(url, expected_state, new_head=None):
        expected_view, expected_player, expected_ready = expected_state
        if new_head:
            expected_view = {**expected_view, "saved_head_revision_id": new_head}
            expected_player = {**expected_player, "saved_head_revision_id": new_head}
            expected_ready = {**expected_ready, "saved_head_revision_id": new_head}
            expected_ready["readiness_fingerprint"] = canonical_hash({
                k: v for k, v in expected_ready.items() if k != "readiness_fingerprint"})
        before_read = _rows(native)
        assert call("GET", url + "/inspection", 200) == expected_view
        assert call("GET", url + f"/players/{player_id}", 200) == expected_player
        assert call("GET", url + "/prospect-intake/transition-readiness", 200) == expected_ready
        assert _rows(native) == before_read

    with _serve(native, args, current, GENESIS, capability) as base:
        url = base + scope_path + "/native-fork"
        clean = call("GET", url, 200)
        verify_projection(url, expected[0])
        assert call("GET", url + f"/matches/{old_match}/replay", 200) == original_replay
        call("GET", url + "/players/nonexistent-player", 409)
        call("GET", url + "/matches/nonexistent-match/replay", 409)
        _call("GET", url + "/inspection", 401)
        call("GET", url + "/inspection", 403, headers={"Origin": "https://foreign.example"})
        assert call("POST", url + "/preview", 200, body=cmd, snapshot=clean["snapshot"]) == preview
        assert call("POST", url + "/execute", 201, body=commit, snapshot=clean["snapshot"]) == result
        dirty = call("GET", url, 200)
        verify_projection(url, expected[1])
        call("GET", url + f"/matches/{old_match}/replay", 409)
        read_before = _rows(native)
        assert call("GET", url + query, 200) == stock_not_saved
        assert _rows(native) == read_before
        # The client keeps the pre-write expectation but discards the entire
        # Save receipt. The still-running authenticated process retains its
        # verified new position; recover the status without resending Save.
        req = request.Request(url + "/save", method="POST",
                              headers={"Content-Type": "application/json",
                                       "Authorization": "Bearer " + capability,
                                       "X-Gen2-Snapshot": dirty["snapshot"]},
                              data=json.dumps(_save_body(dirty["report"])).encode())
        with request.urlopen(req, timeout=120) as response:
            assert response.status == 201
        read_before = _rows(native)
        recovered = call("GET", url + query, 200)
        assert recovered["status"] == "saved"
        sr = call("GET", url, 200)["report"]
        expected_status_saved = {**stock_status_saved, "saved_head_revision_id": sr["saved_head"]}
        assert recovered == expected_status_saved
        assert call("GET", url + wrong_query, 200) == stock_superseded
        call("GET", url + "/save-status", 422)
        assert _rows(native) == read_before
        with closing(sqlite3.connect(native.resolve().as_uri() + "?mode=ro", uri=True)) as db:
            assert db.execute("SELECT COUNT(*) FROM l5_revisions").fetchone() == (2,)
            assert db.execute("SELECT COUNT(*) FROM l5_native_fork_audit").fetchone() == (1,)
            assert db.execute("SELECT COUNT(*) FROM l5_drafts").fetchone() == (0,)
        verify_projection(url, expected[2], new_head=sr["saved_head"])
        assert call("GET", url + f"/matches/{latest_match}/replay", 200) == new_replay
    # A new process with only the old external pins cannot simply trust the
    # local current pointer, even though Save status recovery worked live.
    immutable = _rows(native)
    with monkeypatch.context() as startup:
        startup.setenv("SQUASH_NATIVE_FORK_ADMIN_CAPABILITY", capability)
        denied = run_cli("serve-native-fork", native, *args, "--current-saved-head", current[0],
                         "--current-saved-root", current[1], "--expected-tail", dirty["report"]["draft_link"],
                         "--port", _free_port(), check=False)
    assert denied.returncode != 0 and "HEAD differs from external review anchor" in denied.stderr
    assert _rows(native) == immutable
    with _serve(native, args, (sr["saved_head"], sr["saved_root"]), GENESIS, capability) as base:
        url = base + scope_path + "/native-fork"
        verify_projection(url, expected[2], new_head=sr["saved_head"])
        assert call("GET", url + query, 200) == expected_status_saved
        assert call("GET", url + wrong_query, 200) == stock_superseded
        assert call("GET", url + f"/matches/{latest_match}/replay", 200) == new_replay
    print("GEN2_NATIVE_FORK_SAVE_STATUS_PASS", stock_not_saved["status"],
          recovered["status"], stock_superseded["status"], sr["draft_version"], flush=True)
    assert _digest(source) == source_digest and _digest(staged) == staged_digest
    print("GEN2_NATIVE_FORK_READ_PROJECTION_PASS", len(expected), len(expected[0][0]["players"]),
          len(before), len(after), sr["stock_content_hash"], flush=True)



@pytest.mark.skipif(os.environ.get("SQUASH_NATIVE_FORK_BROWSER_TEST") != "1",
                    reason="Dedicated real Chrome gate requires trusted built client")
def test_native_fork_admin_browser_play_save_and_reopen(tmp_path, monkeypatch):
    """One real browser mutation and independent stock Save/replay; no private data."""
    monkeypatch.setenv(ENVIRONMENT_VARIABLE, "saved_v2")
    source, staged, native, oracle = (tmp_path / name for name in (
        "browser-source.sqlite", "browser-staged.sqlite", "browser-native.sqlite", "browser-oracle.sqlite"))
    with ApiServer(database_url=f"sqlite:///{source}") as stock:
        repo = ready(stock, 52, population=8)
        execute(stock, command(inspect(stock), "next-match", name="browser-source-partial"))
        source_head = save_tour(stock)["revision_id"]
        branch = fork(stock, source_head, name="Native browser Admin")["branch_id"]
        tour = Tour(stock, branch)
        tour.execute("next-match", "browser-fork-partial")
        head = tour.save()["revision_id"]
        record = repo.get_branch_saved_revision(revision_id=head)
        initial = tour.view()
        before = _matches(repo, record)
        assert len(before) == 2 and initial["saved"]
    source_digest = _digest(source)
    with closing(sqlite3.connect(source.resolve().as_uri() + "?mode=ro", uri=True)) as src, \
            closing(sqlite3.connect(oracle)) as dst:
        src.backup(dst)
    args = ("--run", "run", "--branch", branch, "--saved-head", head,
            "--source-content-hash", record.content_hash)
    stage = json.loads(run_cli("stage-fork-inputs", source, staged, *args).stdout)
    args = (*args, "--root", stage["root"])
    staged_digest = _digest(staged)
    shutil.copyfile(staged, native)
    activated = json.loads(run_cli("activate-native-fork-draft", native, *args).stdout)
    current = (head, activated["migration_root"])
    scope_path = f"/admin/runs/run/branches/{branch}/calendar-tour/native-fork"
    capability = secrets.token_hex(32)

    def call(method, url, status, **kwargs):
        return _call(method, url, status, capability=capability, **kwargs)

    def browser(base, mode):
        process = subprocess.run(
            ["node", "web/scripts/native-fork-browser.mjs", base.rsplit(":", 1)[1], "run", branch, mode],
            env={**os.environ, "SQUASH_NATIVE_FORK_ADMIN_CAPABILITY": capability},
            capture_output=True, text=True, timeout=600)
        assert process.returncode == 0, process.stderr.replace(capability, '[redacted]')[-1500:]
        lines = [line for line in process.stdout.splitlines()
                 if line.startswith("GEN2_NATIVE_FORK_BROWSER_PASS ")]
        assert len(lines) == 1, "Real browser completion marker missing"
        return json.loads(lines[0].split(" ", 1)[1])

    with _serve(native, args, current, GENESIS, capability, web=True) as base:
        url = base + scope_path
        _call("GET", url + "/browser-inspection", 401)
        clean = call("GET", url + "/browser-inspection", 200)
        assert clean["inspection"] == initial
        actual = browser(base, "play")
        assert actual["before"] == head and actual["after"] != head
        report = call("GET", url, 200)["report"]
        assert report["saved_head"] == actual["after"] and report["saved"]
        saved = call("GET", url + "/browser-inspection", 200)
        assert saved["snapshot"] == actual["snapshot"]
        assert saved["inspection"]["saved"] and saved["inspection"]["saved_head_revision_id"] == actual["after"]

    with ApiServer(database_url=f"sqlite:///{oracle}") as stock:
        tour = Tour(stock, branch)
        cmd = actual["command"]
        assert cmd["action"] == "next-match" and cmd["expected_saved_head"] == head
        status, preview = _request("POST", tour.url + "/preview", cmd)
        assert status == 200
        status, _ = _request("POST", tour.url + "/execute", {"command": cmd,
            "expected_preview_fingerprint": preview["preview_fingerprint"], "explicit_confirmation": True})
        assert status == 201
        stock_saved = tour.save()
        stock_view = tour.view()
        assert {**stock_view, "saved_head_revision_id": report["saved_head"]} == saved["inspection"]
        repo = stock.app.state.runtime.repository
        stock_record = repo.get_branch_saved_revision(revision_id=stock_saved["revision_id"])
        after = _matches(repo, stock_record)
        assert len(after) == len(before) + 1
        latest = next(m["match_id"] for m in after if m["match_id"] not in {x["match_id"] for x in before})
        playback = stock.base_url + f"/admin/runs/run/branches/{branch}/authoritative-simulation/calendar-continuation"
        status, replay = _request("GET", playback + f"/{latest}/replay")
        assert status == 200 and replay["exact_replay"]

    immutable = _rows(native)
    with _serve(native, args, (report["saved_head"], report["saved_root"]), GENESIS, capability, web=True) as base:
        url = base + scope_path
        cold = browser(base, "read")
        assert cold["before"] == cold["after"] == report["saved_head"]
        assert cold["snapshot"] == saved["snapshot"] and cold["command"] is None
        assert call("GET", url + "/browser-inspection", 200) == saved
        assert call("GET", url + f"/matches/{latest}/replay", 200) == replay
    assert _rows(native) == immutable
    assert _digest(source) == source_digest and _digest(staged) == staged_digest
    print("GEN2_NATIVE_FORK_BROWSER_STOCK_PARITY_PASS", len(before), len(after), report["saved_head"], flush=True)


def test_native_fork_admin_http_save_intent_crash_recovery(tmp_path, monkeypatch):
    """The client independently retains the exact future root BEFORE Save."""
    monkeypatch.setenv(ENVIRONMENT_VARIABLE, "saved_v2")
    source, staged, native, oracle = (tmp_path / name for name in (
        "source.sqlite", "staged.sqlite", "native.sqlite", "oracle.sqlite"))
    with ApiServer(database_url=f"sqlite:///{source}") as stock:
        repo = ready(stock, 52, population=8)
        execute(stock, command(inspect(stock), "next-match", name="original-partial"))
        source_head = save_tour(stock)["revision_id"]
        branch = fork(stock, source_head, name="Native retained Save intent")["branch_id"]
        tour = Tour(stock, branch)
        tour.execute("next-match", "fork-partial")
        head = tour.save()["revision_id"]
        record = repo.get_branch_saved_revision(revision_id=head)
        initial = tour.view()
        before = _matches(repo, record)
        assert len(before) == 2 and initial["saved"]
    source_digest = _digest(source)
    with closing(sqlite3.connect(source.resolve().as_uri() + "?mode=ro", uri=True)) as src, \
            closing(sqlite3.connect(oracle)) as dst:
        src.backup(dst)
    args = ("--run", "run", "--branch", branch, "--saved-head", head,
            "--source-content-hash", record.content_hash)
    stage = json.loads(run_cli("stage-fork-inputs", source, staged, *args).stdout)
    args = (*args, "--root", stage["root"])
    staged_digest = _digest(staged)
    shutil.copyfile(staged, native)
    activated = json.loads(run_cli("activate-native-fork-draft", native, *args).stdout)
    current = (head, activated["migration_root"])
    scope = {"run_id": "run", "branch_id": branch, "expected_head": head,
             "expected_content_hash": record.content_hash, "expected_root": stage["root"],
             "expected_current_head": current[0], "expected_current_root": current[1]}
    prefix = f"/admin/runs/run/branches/{branch}/calendar-tour/native-fork"
    capability, nonce = secrets.token_hex(32), secrets.token_hex(32)
    operations = []
    with ApiServer(database_url=f"sqlite:///{oracle}") as stock:
        tour = Tour(stock, branch)
        for action in ("next-match", "next-slot"):
            cmd = command(tour.view(), action, name=f"intent-{action}")
            status, preview = _request("POST", tour.url + "/preview", cmd)
            assert status == 200
            commit = {"command": cmd, "expected_preview_fingerprint": preview["preview_fingerprint"],
                      "explicit_confirmation": True}
            status, result = _request("POST", tour.url + "/execute", commit)
            assert status == 201
            operations.append((cmd, preview, commit, result))
        stock_dirty = tour.view()
        status, stock_save = _request("POST", tour.url + "/save", {
            "expected_draft_version": stock_dirty["draft_version"],
            "expected_calendar_tour_fingerprint": stock_dirty["tour_fingerprint"],
        })
        assert status == 201
        stock_view = tour.view()
        stock_repo = stock.app.state.runtime.repository
        stock_record = stock_repo.get_branch_saved_revision(revision_id=stock_save["saved_revision"]["revision_id"])
        matches = _matches(stock_repo, stock_record)
        assert len(matches) == 4

    def call(method, url, status, **kwargs):
        return _call(method, url, status, capability=capability, **kwargs)

    with _serve(native, args, current, GENESIS, capability) as base:
        url = base + prefix
        clean = call("GET", url, 200)
        observed = clean
        for cmd, preview, commit, result in operations:
            assert call("POST", url + "/preview", 200, body=cmd, snapshot=observed["snapshot"]) == preview
            assert call("POST", url + "/execute", 201, body=commit, snapshot=observed["snapshot"]) == result
            observed = call("GET", url, 200)
        dirty = observed
        assert dirty["report"]["pending_steps"] == 2 and dirty["report"]["matches"] == matches
        request_intent = {**_save_body(dirty["report"]), "nonce": nonce}
        rows = _rows(native)
        plan = call("POST", url + "/save-intent", 200, body=request_intent, snapshot=dirty["snapshot"])
        assert plan["schema_version"] == "gen2_native_fork_save_intent.v1"
        assert call("POST", url + "/save-intent", 200, body=request_intent, snapshot=dirty["snapshot"]) == plan
        another = call("POST", url + "/save-intent", 200, body={**request_intent, "nonce": secrets.token_hex(32)},
                       snapshot=dirty["snapshot"])
        assert another["intent"]["expected_new_root"] != plan["intent"]["expected_new_root"]
        assert another["intent"]["expected_new_head"] != plan["intent"]["expected_new_head"]
        reviewed = {**plan["intent"], "explicit_confirmation": True}
        call("POST", url + "/save-intent/commit", 409, body={**reviewed, "explicit_confirmation": False},
             snapshot=dirty["snapshot"])
        call("POST", url + "/save-intent/commit", 409, body={**reviewed, "expected_new_root": "0"*64},
             snapshot=dirty["snapshot"])
        call("POST", url + "/save-intent/commit", 409, body=reviewed, snapshot=clean["snapshot"])
        assert _rows(native) == rows
    planned_head, planned_root = reviewed["expected_new_head"], reviewed["expected_new_root"]
    assert plan["expected_new_draft_version"] == stock_view["draft_version"]
    assert plan["expected_stock_content_hash"] == _translated_hash(
        stock_record, revision_id=planned_head, parent_revision_id=head, change_summary=stock_record.change_summary)
    planned_scope = {**scope, "expected_current_head": planned_head, "expected_current_root": planned_root}
    held_tail = dirty["report"]["draft_link"]

    # Exercise the actual transactional proposed-root guard, not just HTTP
    # confirmation rejection; all candidate blob writes must roll back.
    audit_id = "gen2-native-audit-" + canonical_hash([
        ["gen2_native_fork_save_intent.v1", dirty["snapshot"], nonce], "audit"])
    with pytest.raises(G2ConflictError, match="intent root"):
        save_native_chain_draft(
            native, expected_tail=held_tail, expected_draft_version=reviewed["expected_draft_version"],
            expected_tour_fingerprint=reviewed["expected_calendar_tour_fingerprint"],
            expected_viewer_branch_id=dirty["report"]["viewer_branch_id"], revision_id=planned_head,
            audit_event_id=audit_id, expected_new_root="0"*64, **scope)
    assert _rows(native) == rows

    # Real SQLite process death with the Save transaction still uncommitted.
    # This copy remains at the pinned OLD position, never the predicted new one.
    precommit = tmp_path / "precommit-crash.sqlite"
    shutil.copyfile(native, precommit)
    with _serve(precommit, args, current, held_tail, capability, with_process=True,
                crash_at="native_chain_save_before_commit") as (base, child):
        with pytest.raises(OSError):
            call("POST", base + prefix + "/save-intent/commit", 201, body=reviewed, snapshot=dirty["snapshot"])
        assert child.wait(timeout=10) == 91
    assert inspect_native_chain(precommit, expected_tail=held_tail, **scope) == dirty["report"]
    assert _rows(precommit) == rows
    with pytest.raises(ValueError, match="external review anchor"):
        inspect_native_chain(precommit, expected_tail=GENESIS, **planned_scope)

    # Real process death AFTER durable commit, BEFORE the transport can return
    # a receipt. Reopen using the externally held *predicted* root only.
    with _serve(native, args, current, held_tail, capability, with_process=True,
                crash_at="native_chain_save_after_commit") as (base, child):
        with pytest.raises(OSError):
            call("POST", base + prefix + "/save-intent/commit", 201, body=reviewed, snapshot=dirty["snapshot"])
        assert child.wait(timeout=10) == 91
    with pytest.raises(ValueError, match="external review anchor"):
        inspect_native_chain(native, expected_tail=held_tail, **scope)
    with _serve(native, args, (planned_head, planned_root), GENESIS, capability) as base:
        url = base + prefix
        sr = call("GET", url, 200)["report"]
        assert sr["saved_head"] == planned_head and sr["saved_root"] == planned_root
        assert sr["stock_content_hash"] == plan["expected_stock_content_hash"]
        assert sr["draft_version"] == plan["expected_new_draft_version"]
        assert sr["matches"] == matches and sr["verified_revisions"] == 2
        query = ("/save-status?expected_draft_version=" + str(reviewed["expected_draft_version"])
                 + "&expected_calendar_tour_fingerprint=" + reviewed["expected_calendar_tour_fingerprint"])
        recovered = call("GET", url + query, 200)
        assert recovered["status"] == "saved" and recovered["saved_head_revision_id"] == planned_head
        with closing(L5Store(native, run_id="run")) as store:
            actual = _get_record(store, sr["record_root"])
            assert actual.payload == stock_record.payload and actual.change_summary == stock_record.change_summary
            assert store.revision_root(head) == current[1]
            assert store.db.execute("SELECT COUNT(*) FROM l5_revisions").fetchone() == (2,)
            assert store.db.execute("SELECT COUNT(*) FROM l5_native_fork_audit").fetchone() == (1,)
            assert store.db.execute("SELECT COUNT(*) FROM l5_drafts").fetchone() == (0,)
        expected_audit = {key: value for key, value in stock_save["audit_event"].items() if key != "created_at"}
        expected_audit.update(audit_event_id=sr["audit_event"]["audit_event_id"], saved_revision_id=sr["saved_head"])
        assert sr["audit_event"] == expected_audit
    assert _digest(source) == source_digest and _digest(staged) == staged_digest
    print("GEN2_NATIVE_FORK_SAVE_INTENT_PASS", "precommit-91", "postcommit-91",
          len(matches), sr["draft_version"], planned_root, flush=True)


def test_native_fork_admin_http_restore_intent_crash_recovery(tmp_path, monkeypatch):
    """Retain the exact future Restore root/checkpoint before touching HEAD."""
    monkeypatch.setenv(ENVIRONMENT_VARIABLE, "saved_v2")
    source, staged, native, oracle = (tmp_path / name for name in (
        "source.sqlite", "staged.sqlite", "native.sqlite", "oracle.sqlite"))
    with ApiServer(database_url=f"sqlite:///{source}") as stock:
        repo = ready(stock, 52, population=8)
        execute(stock, command(inspect(stock), "next-match", name="original-partial"))
        source_head = save_tour(stock)["revision_id"]
        branch = fork(stock, source_head, name="Native retained Restore intent")["branch_id"]
        tour = Tour(stock, branch)
        tour.execute("next-match", "fork-partial")
        head = tour.save()["revision_id"]
        record = repo.get_branch_saved_revision(revision_id=head)
        initial = tour.view()
        before = _matches(repo, record)
        cmd = command(initial, "next-slot", name="restore-intent-slot")
        assert len(before) == 2 and initial["saved"]
    source_digest = _digest(source)
    with closing(sqlite3.connect(source.resolve().as_uri() + "?mode=ro", uri=True)) as src, \
            closing(sqlite3.connect(oracle)) as dst:
        src.backup(dst)
    args = ("--run", "run", "--branch", branch, "--saved-head", head,
            "--source-content-hash", record.content_hash)
    stage = json.loads(run_cli("stage-fork-inputs", source, staged, *args).stdout)
    args = (*args, "--root", stage["root"])
    staged_digest = _digest(staged)
    shutil.copyfile(staged, native)
    activated = json.loads(run_cli("activate-native-fork-draft", native, *args).stdout)
    current = (head, activated["migration_root"])
    scope = {"run_id": "run", "branch_id": branch, "expected_head": head,
             "expected_content_hash": record.content_hash, "expected_root": stage["root"]}
    prefix = f"/admin/runs/run/branches/{branch}/calendar-tour/native-fork"
    capability, nonce = secrets.token_hex(32), secrets.token_hex(32)
    with ApiServer(database_url=f"sqlite:///{oracle}") as stock:
        tour = Tour(stock, branch)
        status, preview = _request("POST", tour.url + "/preview", cmd)
        assert status == 200
        commit = {"command": cmd, "expected_preview_fingerprint": preview["preview_fingerprint"],
                  "explicit_confirmation": True}
        status, result = _request("POST", tour.url + "/execute", commit)
        assert status == 201
        stock_saved = tour.save()
        stock_repo = stock.app.state.runtime.repository
        stock_saved_record = stock_repo.get_branch_saved_revision(revision_id=stock_saved["revision_id"])
        matches = _matches(stock_repo, stock_saved_record)
        path = stock.base_url + f"/run-containers/run/branches/{branch}/saved-revisions/{head}"
        status, stock_review = _request("GET", path + "/restore-preflight")
        assert status == 200 and stock_review["can_restore"]
        status, stock_restore = _request("POST", path + "/restore", {
            "expected_head_saved_revision_id": stock_review["saved_head_revision_id"],
            "expected_draft_version": stock_review["draft_version"],
            "expected_current_viewer_branch_id": stock_review["current_viewer_branch_id"],
            "explicit_confirmation": True,
        })
        assert status == 201
        stock_restored = stock_repo.get_branch_saved_revision(revision_id=stock_restore["saved_revision"]["revision_id"])
        stock_view = tour.view()
        with stock_repo._session_factory() as session:
            audit_row = session.get(BranchRevisionAuditEventModel, stock_restore["audit_event_id"])
            cp_row = session.get(BranchSavedRevisionCheckpointModel, stock_restore["safety_checkpoint"]["checkpoint_id"])
            audit = {key: getattr(audit_row, key) for key in
                     ("audit_event_id", "run_id", "branch_id", "saved_revision_id", "event_kind")}
            audit["payload"] = json.loads(audit_row.payload_json)
            checkpoint = {key: getattr(cp_row, key) for key in (
                "checkpoint_id", "run_id", "branch_id", "saved_revision_id", "target_saved_revision_id",
                "restore_saved_revision_id", "kind", "draft_id", "draft_version", "viewer_branch_id",
                "content_hash_algorithm", "content_hash")}
    assert len(matches) == 4

    def call(method, url, status, **kwargs):
        return _call(method, url, status, capability=capability, **kwargs)

    with _serve(native, args, current, GENESIS, capability) as base:
        url = base + prefix
        clean = call("GET", url, 200)
        assert call("POST", url + "/preview", 200, body=cmd, snapshot=clean["snapshot"]) == preview
        assert call("POST", url + "/execute", 201, body=commit, snapshot=clean["snapshot"]) == result
        dirty = call("GET", url, 200)
        saved = call("POST", url + "/save", 201, body=_save_body(dirty["report"]), snapshot=dirty["snapshot"])
        sr = saved["report"]
        assert sr["matches"] == matches and sr["verified_revisions"] == 2
        target_path = url + f"/saved-revisions/{head}"
        review = call("GET", target_path + "/restore-preflight", 200, snapshot=saved["snapshot"])
        assert review["can_restore"] and review["target_root"] == current[1]
        assert review["draft_id"] == checkpoint["draft_id"] and review["draft_version"] == stock_review["draft_version"]
        request_intent = {**review["review"], "nonce": nonce}
        rows = _rows(native)
        plan = call("POST", target_path + "/restore-intent", 200, body=request_intent, snapshot=saved["snapshot"])
        assert plan["schema_version"] == "gen2_native_fork_restore_intent.v1"
        assert call("POST", target_path + "/restore-intent", 200, body=request_intent, snapshot=saved["snapshot"]) == plan
        alternate = call("POST", target_path + "/restore-intent", 200,
                         body={**request_intent, "nonce": secrets.token_hex(32)}, snapshot=saved["snapshot"])
        assert alternate["intent"]["expected_new_root"] != plan["intent"]["expected_new_root"]
        call("POST", target_path + "/restore-intent", 409,
             body={**request_intent, "expected_target_root": "0"*64}, snapshot=saved["snapshot"])
        reviewed = {**plan["intent"], "explicit_confirmation": True}
        call("POST", target_path + "/restore-intent/commit", 409,
             body={**reviewed, "explicit_confirmation": False}, snapshot=saved["snapshot"])
        call("POST", target_path + "/restore-intent/commit", 409,
             body={**reviewed, "expected_new_root": "0"*64}, snapshot=saved["snapshot"])
        call("POST", target_path + "/restore-intent/commit", 409, body=reviewed, snapshot=clean["snapshot"])
        assert _rows(native) == rows
    planned_head, planned_root = reviewed["expected_new_head"], reviewed["expected_new_root"]
    assert plan["expected_new_draft_version"] == stock_view["draft_version"]
    summary = {**stock_restored.change_summary, "previous_head_revision_id": sr["saved_head"]}
    assert plan["expected_stock_content_hash"] == _translated_hash(
        stock_restored, revision_id=planned_head, parent_revision_id=sr["saved_head"], change_summary=summary)
    binding = ["gen2_native_fork_restore_intent.v1", saved["snapshot"], head, nonce]
    planned_checkpoint = "gen2-native-checkpoint-" + canonical_hash([binding, "checkpoint"])
    planned_audit = "gen2-native-audit-" + canonical_hash([binding, "audit"])
    expected_checkpoint = {**checkpoint, "checkpoint_id": planned_checkpoint, "saved_revision_id": sr["saved_head"],
                           "restore_saved_revision_id": planned_head}
    inputs = {k: v for k, v in expected_checkpoint.items() if k not in {"content_hash_algorithm", "content_hash"}}
    expected_checkpoint["content_hash"] = saved_revision_checkpoint_content_hash(**inputs)
    assert plan["expected_safety_checkpoint_hash"] == expected_checkpoint["content_hash"]
    old_pins = (sr["saved_head"], sr["saved_root"])
    old_scope = {**scope, "expected_current_head": old_pins[0], "expected_current_root": old_pins[1]}
    planned_scope = {**scope, "expected_current_head": planned_head, "expected_current_root": planned_root}
    with pytest.raises(G2ConflictError, match="intent root"):
        restore_native_chain(
            native, target_saved_head=head, expected_draft_version=reviewed["expected_draft_version"],
            expected_current_viewer_branch_id=reviewed["expected_current_viewer_branch_id"], explicit_confirmation=True,
            restore_revision_id=planned_head, checkpoint_id=planned_checkpoint, audit_event_id=planned_audit,
            expected_new_root="0"*64, **old_scope)
    assert _rows(native) == rows

    precommit = tmp_path / "precommit-restore.sqlite"
    shutil.copyfile(native, precommit)
    with _serve(precommit, args, old_pins, GENESIS, capability, with_process=True,
                crash_at="native_chain_restore_before_commit") as (base, child):
        with pytest.raises(OSError):
            call("POST", base + prefix + f"/saved-revisions/{head}/restore-intent/commit", 201,
                 body=reviewed, snapshot=saved["snapshot"])
        assert child.wait(timeout=10) == 91
    assert inspect_native_chain(precommit, expected_tail=GENESIS, **old_scope) == sr
    assert _rows(precommit) == rows
    with pytest.raises(ValueError, match="external review anchor"):
        inspect_native_chain(precommit, expected_tail=GENESIS, **planned_scope)

    with _serve(native, args, old_pins, GENESIS, capability, with_process=True,
                crash_at="native_chain_restore_after_commit") as (base, child):
        with pytest.raises(OSError):
            call("POST", base + prefix + f"/saved-revisions/{head}/restore-intent/commit", 201,
                 body=reviewed, snapshot=saved["snapshot"])
        assert child.wait(timeout=10) == 91
    with pytest.raises(ValueError, match="external review anchor"):
        inspect_native_chain(native, expected_tail=GENESIS, **old_scope)
    with _serve(native, args, (planned_head, planned_root), GENESIS, capability) as base:
        url = base + prefix
        rr = call("GET", url, 200)["report"]
        assert rr["saved_head"] == planned_head and rr["saved_root"] == planned_root
        assert rr["stock_content_hash"] == plan["expected_stock_content_hash"]
        assert rr["draft_version"] == stock_view["draft_version"]
        assert rr["tour_fingerprint"] == stock_view["tour_fingerprint"]
        assert rr["matches"] == before and rr["previous_matches"] == matches and rr["verified_revisions"] == 3
        assert rr["safety_checkpoint"] == expected_checkpoint
        assert rr["audit_event"] == {**audit, "audit_event_id": planned_audit,
                                     "saved_revision_id": planned_head, "payload": summary}
        with closing(L5Store(native, run_id="run")) as store:
            actual = _get_record(store, rr["record_root"])
            assert actual.payload == stock_restored.payload and actual.change_summary == summary
            assert store.revision_root(head) == current[1]
            assert store.revision_root(sr["saved_head"]) == sr["saved_root"]
            assert store.db.execute("SELECT COUNT(*) FROM l5_revisions").fetchone() == (3,)
            assert store.db.execute("SELECT COUNT(*) FROM l5_native_fork_audit").fetchone() == (2,)
            assert store.db.execute("SELECT COUNT(*) FROM l5_native_fork_restore_checkpoint").fetchone() == (1,)
            assert store.db.execute("SELECT COUNT(*) FROM l5_drafts").fetchone() == (0,)
        assert call("GET", url + "/inspection", 200) == {**stock_view, "saved_head_revision_id": planned_head}
    assert _digest(source) == source_digest and _digest(staged) == staged_digest
    print("GEN2_NATIVE_FORK_RESTORE_INTENT_PASS", "precommit-91", "postcommit-91",
          len(matches), len(before), rr["draft_version"], planned_root, expected_checkpoint["content_hash"], flush=True)


def test_native_fork_admin_http_season_boundary_birth_and_cold_pins(tmp_path, monkeypatch):
    _exercise_native_fork_season_boundary(tmp_path, monkeypatch, late_first_source=False)


def test_native_fork_admin_http_late_first_source_epoch(tmp_path, monkeypatch):
    _exercise_native_fork_season_boundary(tmp_path, monkeypatch, late_first_source=True)


def test_native_fork_admin_http_saved_viewer_projection(tmp_path, monkeypatch):
    _exercise_native_fork_season_boundary(tmp_path, monkeypatch, late_first_source=False,
                                          viewer_branch=True)


def test_native_fork_admin_http_signed_viewer_careers(tmp_path, monkeypatch):
    _exercise_native_fork_season_boundary(tmp_path, monkeypatch, late_first_source=False,
                                          viewer_branch=True, viewer_career=True)


def test_native_fork_admin_http_saved_player_career(tmp_path, monkeypatch):
    _exercise_native_fork_season_boundary(tmp_path, monkeypatch, late_first_source=False,
                                          admin_career=True)


def _exercise_native_fork_season_boundary(tmp_path, monkeypatch, *, late_first_source, viewer_branch=False, viewer_career=False, admin_career=False):
    from beta_engine.domain.calendar.run_calendar import RunCalendar
    from beta_engine.infrastructure.db.run_prospect_source_state import (
        RUN_PROSPECT_ABSENCE_EPOCH_SCHEMA, RUN_PROSPECT_SOURCE_COMPONENT_KEY,
        load_saved_run_prospect_source,
    )
    from tests.api.test_calendar_native_birth_week_execution import sign_prospects

    monkeypatch.setenv(ENVIRONMENT_VARIABLE, "saved_v2")
    source, staged, native, oracle = (tmp_path / name for name in (
        "season-source.sqlite", "season-staged.sqlite", "season-native.sqlite", "season-oracle.sqlite"))
    clock = RunCalendar(4, 1, 2030, 3)
    with ApiServer(database_url=f"sqlite:///{source}") as stock:
        # Use the verified v13/v5 global-slot input format, not a pre-slot
        # historical checkpoint. Actual matches and result confirmations make
        # the final-week Saved state representative of the supported pilot.
        # The original gate signs before the first global Tour receipt.
        # The late variant deliberately reaches the same genuine W4 history
        # with no source, then signs exactly the documented failing operation.
        repo = ready(stock, 4, seasons=3, population=8,
                     before_schedule=None if late_first_source else (
                         lambda repo: sign_prospects(stock, repo, clock, target_week=1, target_season=1)))
        for name in ("season-semifinals", "season-finals"):
            execute(stock, command(inspect(stock), "next-slot", name=name))
            save_tour(stock)
        assert inspect(stock)["next_slot"] is None
        for eid in ("parallel-a", "parallel-b"):
            execute(stock, command(inspect(stock), "confirm-result", name=eid + ":season-confirm", edition_id=eid))
            save_tour(stock)
        source_head = inspect(stock)["saved_head_revision_id"]
        source_record = repo.get_branch_saved_revision(revision_id=source_head)
        content = source_record.payload["content"]
        assert content["calendar_player_sporting_checkpoint"]["state"]["schema_version"] == "calendar_sporting_checkpoint.v13"
        assert content["calendar_tour_authority"]["state"]["schema_version"] == "calendar_tour_authority.v5"
        if late_first_source:
            assert RUN_PROSPECT_SOURCE_COMPONENT_KEY not in content
            prior = source_record
            signed = sign_prospects(stock, repo, clock, target_week=1, target_season=1)
            source_head = signed["revision_id"]
            assert source_head != prior.revision_id
            source_record = repo.get_branch_saved_revision(revision_id=source_head)
            signed_content = source_record.payload["content"]
            for key in ("calendar_player_sporting_checkpoint", "calendar_tour_authority",
                        "player_lifecycle", "player_health_state"):
                assert signed_content[key] == content[key], key
            assert _matches(repo, source_record) == _matches(repo, prior)
            existing = repo.get_branch_saved_revision(revision_id=prior.revision_id)
            assert existing.payload == prior.payload and existing.content_hash == prior.content_hash
            assert repo.verify_branch_saved_revision_hash(revision_id=prior.revision_id)
            epoch = load_saved_run_prospect_source(source_record.payload, run_id="run")
            assert epoch.schema_version == RUN_PROSPECT_ABSENCE_EPOCH_SCHEMA
            assert signed_content[RUN_PROSPECT_SOURCE_COMPONENT_KEY]["epochs"][0] == {
                "effective_from_ordinal": 0, "source": None}
            assert tuple(ordinal for ordinal, _ in epoch.epochs) == (0, 4)
            assert all(epoch.for_week(ordinal).records == ()
                       and epoch.for_week(ordinal).fingerprint == canonical_hash([])
                       for ordinal in range(4))
            assert [r["prospect_id"] for r in epoch.for_week(4).records] == ["born-native-15"]
        branch = fork(stock, source_head, name="Native season boundary")["branch_id"]
        tour = Tour(stock, branch)
        if viewer_branch:
            draft_url = stock.base_url + f"/run-containers/run/branches/{branch}/working-draft"
            code, draft = _request("GET", draft_url)
            assert code == 200
            code, selection = _request("PUT", draft_url + "/viewer-branch", {
                "viewer_branch_id": branch, "expected_draft_version": draft["draft_version"],
            })
            assert code == 200, selection
            code, selection_saved = _request("POST", draft_url + "/save", {
                "expected_draft_version": selection["draft_version"],
            })
            assert code == 201, selection_saved
        initial = tour.view()
        head = initial["saved_head_revision_id"]
        record = repo.get_branch_saved_revision(revision_id=head)
        initial_matches = _matches(repo, record)
        assert len(initial_matches) == 6
        assert initial["saved"] and initial["state"]["week"]["season_index"] == 0
        assert initial["state"]["week"]["week"] == 4
        assert initial["season_transition_blockers"] == []
        assert "born-native-15" not in {row["player_id"] for row in initial["players"]}
        cmd = command(initial, "season-transition", name="native-season-boundary")
    source_digest = _digest(source)
    with closing(sqlite3.connect(source.resolve().as_uri() + "?mode=ro", uri=True)) as src, \
            closing(sqlite3.connect(oracle)) as dst:
        src.backup(dst)
    args = ("--run", "run", "--branch", branch, "--saved-head", head,
            "--source-content-hash", record.content_hash)
    staging = run_cli("stage-fork-inputs", source, staged, *args, check=False)
    assert staging.returncode == 0, staging.stderr
    stage = json.loads(staging.stdout)
    args = (*args, "--root", stage["root"])
    staged_digest = _digest(staged)
    shutil.copyfile(staged, native)
    activated = json.loads(run_cli("activate-native-fork-draft", native, *args).stdout)
    current = (head, activated["migration_root"])
    scope_path = f"/admin/runs/run/branches/{branch}/calendar-tour"
    capability = secrets.token_hex(32)

    viewer_path = "/viewer/runs/run/calendar-tour"
    with ApiServer(database_url=f"sqlite:///{oracle}") as stock:
        tour = Tour(stock, branch)
        if viewer_branch:
            viewer_url = stock.base_url + viewer_path
            status, public_before = _request("GET", viewer_url)
            assert status == 200 and public_before["branch_id"] == branch
            assert public_before["saved_revision_id"] == head and public_before["week_ordinal"] == 3
            status, public_history = _request("GET", viewer_url + "?week_ordinal=2")
            assert status == 200 and public_history["week_ordinal"] == 2
            assert _request("GET", viewer_url + "?week_ordinal=4")[0] == 409
        if viewer_career:
            for suffix in ("/records", "/seasons/0"):
                assert _request("GET", viewer_url + suffix)[0] == 409
        if admin_career:
            assert not viewer_branch
            career_id = initial["players"][0]["player_id"]
            player_suffix = f"/players/{career_id}/career"
            newborn_suffix = "/players/born-native-15/career"
            status, career_before = _request("GET", tour.url + player_suffix)
            assert status == 200 and career_before["saved_head_revision_id"] == head
            assert career_before["as_of_ordinal"] == 3
            assert career_before["overview"]["editions_played"] >= 1
            status, career_history = _request("GET", tour.url + player_suffix + "?as_of_ordinal=2")
            assert status == 200 and career_history["overview"]["editions_played"] == 0
            status, missing_before = _request("GET", tour.url + newborn_suffix)
            assert status == 404
        invalid = {**cmd, "action": "transition"}
        status, _ = _request("POST", tour.url + "/preview", invalid)
        assert status == 409
        status, preview = _request("POST", tour.url + "/preview", cmd)
        assert status == 200 and preview["impact"]["admitted_player_ids"] == ["born-native-15"]
        commit = {"command": cmd, "expected_preview_fingerprint": preview["preview_fingerprint"],
                  "explicit_confirmation": True}
        status, result = _request("POST", tour.url + "/execute", commit)
        assert status == 201
        dirty_view = tour.view()
        assert dirty_view["state"]["week"]["season_index"] == 1
        assert dirty_view["state"]["week"]["week"] == 1
        assert not dirty_view["saved"]
        assert "born-native-15" in {row["player_id"] for row in dirty_view["players"]}
        status, _ = _request("POST", tour.url + "/preview",
                             command(dirty_view, "transition", name="must-save-first"))
        assert status == 409
        if viewer_branch:
            assert _request("GET", viewer_url) == (200, public_before)
            assert _request("GET", viewer_url + "?week_ordinal=4")[0] == 409
        if viewer_career:
            for suffix in ("/records", "/seasons/0"):
                assert _request("GET", viewer_url + suffix)[0] == 409
        if admin_career:
            assert _request("GET", tour.url + player_suffix) == (200, career_before)
            assert _request("GET", tour.url + newborn_suffix) == (404, missing_before)
            assert _request("GET", tour.url + player_suffix + "?as_of_ordinal=4")[0] == 409
        saved = tour.save()
        if viewer_branch:
            status, public_after = _request("GET", viewer_url)
            assert status == 200 and public_after["week_ordinal"] == 4
            assert public_after["saved_revision_id"] == saved["revision_id"]
            status, public_history_after = _request("GET", viewer_url + "?week_ordinal=2")
            assert status == 200 and public_history_after == {
                **public_history, "saved_revision_id": saved["revision_id"]}
        if viewer_career:
            status, season_summary = _request("GET", viewer_url + "/seasons/0")
            assert status == 200 and season_summary["selected"]["completed_edition_count"] == 2
            assert season_summary["selected"]["season_index"] == 0
            assert season_summary["selected"]["last_week_published_ranking"]["week"] == 4
            assert season_summary["saved_head_revision_id"] == saved["revision_id"]
            country = season_summary["selected"]["countries"][0]["country_code"]
            records_query = ("/records?from_season_index=0&as_of_season_index=0"
                             f"&country_code={country}&leaderboard_limit=1")
            expected_career = {"/seasons/0": season_summary}
            for suffix in ("/records", records_query, "/seasons/0?compare_to=0"):
                status, body = _request("GET", viewer_url + suffix)
                assert status == 200, body
                assert body["saved_head_revision_id"] == saved["revision_id"]
                expected_career[suffix] = body
            assert expected_career["/records"]["completed_seasons"] == [0]
            assert expected_career["/records"]["completed_edition_count"] == 2
            filtered = expected_career[records_query]
            assert filtered["country_code"] == country and filtered["leaderboard_limit"] == 1
            assert all(len(entry["leaderboard"]) <= 1 for entry in filtered["records"])
            assert expected_career["/seasons/0?compare_to=0"]["country_deltas"]
            assert all(row["awarded_points_delta"] == 0
                       and row["titles_delta"] == 0 and row["finals_delta"] == 0
                       for row in expected_career["/seasons/0?compare_to=0"]["country_deltas"])
            # This birth is genuine in the new Saved lifecycle, not in closed season zero.
            assert all("born-native-15" not in json.dumps(body) for body in expected_career.values())
            rejected_career = ("/records?as_of_season_index=1", "/seasons/1",
                               "/seasons/0?compare_to=1", "/records?country_code=bad")
            for suffix in rejected_career:
                assert _request("GET", viewer_url + suffix)[0] == 409
        if admin_career:
            status, career_after = _request("GET", tour.url + player_suffix)
            assert status == 200 and career_after["as_of_ordinal"] == 4
            assert career_after["overview"]["editions_played"] == career_before["overview"]["editions_played"]
            status, career_history_after = _request("GET", tour.url + player_suffix + "?as_of_ordinal=2")
            assert status == 200
            assert career_history_after["timeline"] == career_history["timeline"]
            status, born_career = _request("GET", tour.url + newborn_suffix)
            assert status == 200 and born_career["player"]["player_id"] == "born-native-15"
            assert born_career["overview"]["editions_played"] == 0
            assert born_career["as_of_ordinal"] == 4
            status, before_birth = _request("GET", tour.url + newborn_suffix + "?as_of_ordinal=3")
            assert status == 404
            assert _request("GET", tour.url + player_suffix + "?as_of_ordinal=5")[0] == 409
        stock_record = stock.app.state.runtime.repository.get_branch_saved_revision(revision_id=saved["revision_id"])
        stock_matches = _matches(stock.app.state.runtime.repository, stock_record)
        stock_view = tour.view()
        assert stock_matches == initial_matches
        status, player = _request("GET", tour.url + "/players/born-native-15")
        assert status == 200
        status, readiness = _request("GET", tour.url + "/prospect-intake/transition-readiness")
        assert status == 200
        invalid_next = command(stock_view, "season-transition", name="not-last-week")
        status, _ = _request("POST", tour.url + "/preview", invalid_next)
        assert status == 409

    def call(method, url, status, **kwargs):
        return _call(method, url, status, capability=capability, **kwargs)

    with _serve(native, args, current, GENESIS, capability) as base:
        url = base + scope_path + "/native-fork"
        clean = call("GET", url, 200)
        assert call("GET", url + "/inspection", 200) == initial
        pristine = _rows(native)
        if viewer_branch:
            viewer_url = base + viewer_path
            assert call("GET", viewer_url, 200) == public_before
            assert call("GET", viewer_url + "?week_ordinal=2", 200) == public_history
            call("GET", viewer_url + "?week_ordinal=4", 409)
            call("GET", viewer_url + "?week_ordinal=-1", 422)
            _call("GET", viewer_url, 401)
            call("GET", viewer_url, 403, headers={"Origin": "https://foreign.example"})
            call("GET", base + "/viewer/runs/other/calendar-tour", 404)
        else:
            call("GET", base + viewer_path, 409)
        if viewer_career:
            for suffix in ("/records", "/seasons/0"):
                call("GET", viewer_url + suffix, 409)
            _call("GET", viewer_url + "/records", 401)
            call("GET", viewer_url + "/seasons/0", 403, headers={"Origin": "https://foreign.example"})
            call("GET", base + "/viewer/runs/other/calendar-tour/records", 404)
            call("GET", viewer_url + "/records?leaderboard_limit=0", 422)
        if admin_career:
            assert call("GET", url + player_suffix, 200) == career_before
            assert call("GET", url + player_suffix + "?as_of_ordinal=2", 200) == career_history
            assert call("GET", url + newborn_suffix, 404) == missing_before
            _call("GET", url + player_suffix, 401)
            call("GET", url + player_suffix, 403, headers={"Origin": "https://foreign.example"})
            call("GET", url + player_suffix + "?as_of_ordinal=-1", 422)
        assert _rows(native) == pristine
        call("POST", url + "/preview", 409, body=invalid, snapshot=clean["snapshot"])
        assert call("POST", url + "/preview", 200, body=cmd, snapshot=clean["snapshot"]) == preview
        assert _rows(native) == pristine
        assert call("POST", url + "/execute", 201, body=commit, snapshot=clean["snapshot"]) == result
        dirty = call("GET", url, 200)
        assert call("GET", url + "/inspection", 200) == dirty_view
        dirty_rows = _rows(native)
        if viewer_branch:
            assert call("GET", viewer_url, 200) == public_before
            call("GET", viewer_url + "?week_ordinal=4", 409)
            assert _rows(native) == dirty_rows
        if viewer_career:
            for suffix in ("/records", "/seasons/0"):
                call("GET", viewer_url + suffix, 409)
            assert _rows(native) == dirty_rows
        if admin_career:
            assert call("GET", url + player_suffix, 200) == career_before
            assert call("GET", url + newborn_suffix, 404) == missing_before
            call("GET", url + player_suffix + "?as_of_ordinal=4", 409)
            assert _rows(native) == dirty_rows
        call("POST", url + "/preview", 409, body=command(dirty_view, "transition", name="must-save-first"),
             snapshot=dirty["snapshot"])
        assert call("POST", url + "/execute", 201, body=commit, snapshot=clean["snapshot"]) == result
        assert _rows(native) == dirty_rows
        saved = call("POST", url + "/save", 201, body=_save_body(dirty["report"]), snapshot=dirty["snapshot"])
        sr = saved["report"]
        if viewer_branch:
            saved_rows = _rows(native)
            assert call("GET", viewer_url, 200) == {
                **public_after, "saved_revision_id": sr["saved_head"]}
            assert _rows(native) == saved_rows
        if viewer_career:
            for suffix, expected in expected_career.items():
                assert call("GET", viewer_url + suffix, 200) == {
                    **expected, "saved_head_revision_id": sr["saved_head"]}
            for suffix in rejected_career:
                call("GET", viewer_url + suffix, 409)
            assert _rows(native) == saved_rows
        if admin_career:
            saved_career_rows = _rows(native)
            assert call("GET", url + player_suffix, 200) == {
                **career_after, "saved_head_revision_id": sr["saved_head"]}
            assert call("GET", url + newborn_suffix, 200) == {
                **born_career, "saved_head_revision_id": sr["saved_head"]}
            assert call("GET", url + newborn_suffix + "?as_of_ordinal=3", 404) == before_birth
            assert _rows(native) == saved_career_rows
        assert sr["verified_revisions"] == 2 and sr["draft_link"] == GENESIS
        assert sr["matches"] == initial_matches and sr["draft_version"] == stock_view["draft_version"]
        with closing(L5Store(native, run_id="run")) as store:
            actual = _get_record(store, sr["record_root"])
            assert actual.payload == stock_record.payload and actual.change_summary == stock_record.change_summary
            assert sr["stock_content_hash"] == _translated_hash(
                stock_record, revision_id=sr["saved_head"], parent_revision_id=head,
                change_summary=stock_record.change_summary)
            assert store.revision_root(head) == current[1]
            assert store.db.execute("SELECT COUNT(*) FROM l5_revisions").fetchone() == (2,)
            assert store.db.execute("SELECT COUNT(*) FROM l5_drafts").fetchone() == (0,)
    with _serve(native, args, (sr["saved_head"], sr["saved_root"]), GENESIS, capability) as base:
        url = base + scope_path + "/native-fork"
        observed = call("GET", url, 200)
        assert observed["report"] == sr and observed["snapshot"] == saved["snapshot"]
        pristine = _rows(native)
        if viewer_branch:
            viewer_url = base + viewer_path
            assert call("GET", viewer_url, 200) == {
                **public_after, "saved_revision_id": sr["saved_head"]}
            assert call("GET", viewer_url + "?week_ordinal=2", 200) == {
                **public_history_after, "saved_revision_id": sr["saved_head"]}
            call("GET", viewer_url + "?week_ordinal=5", 409)
        if viewer_career:
            for suffix in ("/records", "/seasons/0", records_query):
                assert call("GET", viewer_url + suffix, 200) == {
                    **expected_career[suffix], "saved_head_revision_id": sr["saved_head"]}
        if admin_career:
            assert call("GET", url + player_suffix + "?as_of_ordinal=2", 200) == {
                **career_history_after, "saved_head_revision_id": sr["saved_head"]}
            assert call("GET", url + newborn_suffix, 200) == {
                **born_career, "saved_head_revision_id": sr["saved_head"]}
            call("GET", url + player_suffix + "?as_of_ordinal=5", 409)
            assert _rows(native) == pristine
        expected_view = {**stock_view, "saved_head_revision_id": sr["saved_head"]}
        assert call("GET", url + "/inspection", 200) == expected_view
        assert call("GET", url + "/players/born-native-15", 200) == {
            **player, "saved_head_revision_id": sr["saved_head"]}
        expected_readiness = {**readiness, "saved_head_revision_id": sr["saved_head"]}
        expected_readiness["readiness_fingerprint"] = canonical_hash({
            k: v for k, v in expected_readiness.items() if k != "readiness_fingerprint"})
        assert call("GET", url + "/prospect-intake/transition-readiness", 200) == expected_readiness
        call("POST", url + "/preview", 409, body=command(expected_view, "season-transition", name="not-last-week"),
             snapshot=observed["snapshot"])
        assert _rows(native) == pristine
    assert _digest(source) == source_digest and _digest(staged) == staged_digest
    print("GEN2_NATIVE_FORK_SEASON_BOUNDARY_PASS", "S0W4-to-S1W1", "born-native-15",
          len(initial_matches), sr["draft_version"], sr["stock_content_hash"], flush=True)
    if viewer_branch:
        print("GEN2_NATIVE_FORK_SAVED_VIEWER_PASS", public_before["week_ordinal"],
              public_after["week_ordinal"], sr["saved_head"], flush=True)
    if viewer_career:
        print("GEN2_NATIVE_FORK_SIGNED_VIEWER_CAREERS_PASS",
              season_summary["selected"]["completed_edition_count"],
              len(expected_career["/records"]["records"]), country,
              sr["saved_head"], flush=True)
    if admin_career:
        print("GEN2_NATIVE_FORK_ADMIN_SAVED_CAREER_PASS",
              career_before["overview"]["editions_played"], born_career["player"]["name"],
              born_career["as_of_ordinal"], sr["saved_head"], flush=True)
    if late_first_source:
        print("GEN2_NATIVE_FORK_LATE_FIRST_SOURCE_PASS", epoch.fingerprint,
              prior.content_hash, sr["stock_content_hash"], flush=True)


def test_native_fork_admin_http_walkover_and_played_slot_parity(tmp_path, monkeypatch):
    """Actual stock fork withdrawal; played and non-played results stay distinct."""
    from tests.api.test_calendar_native_group_withdrawal import checkpoint
    from tests.api.test_calendar_native_groups import ready_groups

    monkeypatch.setenv(ENVIRONMENT_VARIABLE, "saved_v2")
    source, staged, native, oracle, reverse = (tmp_path / name for name in (
        "wo-source.sqlite", "wo-staged.sqlite", "wo-native.sqlite",
        "wo-oracle.sqlite", "wo-reverse.sqlite"))
    with ApiServer(database_url=f"sqlite:///{source}") as stock:
        repo = ready_groups(stock, groups=1, hybrid=False, group_win_points=0)
        execute(stock, command(inspect(stock), "next-slot", name="first-group-day"))
        origin = save_tour(stock)["revision_id"]
        source_record = repo.get_branch_saved_revision(revision_id=origin)
        content = source_record.payload["content"]
        assert content["calendar_player_sporting_checkpoint"]["state"]["schema_version"] == "calendar_sporting_checkpoint.v13"
        assert content["calendar_tour_authority"]["state"]["schema_version"] == "calendar_tour_authority.v5"
        pid = checkpoint(stock).played_continuations[-1].result.loser_player_id
        branch = fork(stock, origin, name="Native W/O oracle")["branch_id"]
        tour = Tour(stock, branch)
        tour.execute("withdraw-group", "actual-withdrawal", edition_id="native-groups",
                     data={"player_id": pid, "reason_category": "injury"})
        head = tour.save()["revision_id"]
        record = repo.get_branch_saved_revision(revision_id=head)
        initial = tour.view()
        before = _matches(repo, record)
        assert initial["saved"] and len(before) == 2
        slot = initial["next_slot"]
        wo_id = next(m["match_id"] for m in slot["matches"] if m.get("completion") == "walkover")
        played_id = next(m["match_id"] for m in slot["matches"] if m.get("completion") != "walkover")
        assert slot["remaining"] == 2
        assert initial["groups"]["native-groups"]["withdrawals"][0]["player_id"] == pid
    source_digest = _digest(source)
    with closing(sqlite3.connect(source.resolve().as_uri() + "?mode=ro", uri=True)) as src, \
            closing(sqlite3.connect(oracle)) as dst:
        src.backup(dst)
    args = ("--run", "run", "--branch", branch, "--saved-head", head,
            "--source-content-hash", record.content_hash)
    staging = run_cli("stage-fork-inputs", source, staged, *args, check=False)
    assert staging.returncode == 0, staging.stderr
    stage = json.loads(staging.stdout)
    args = (*args, "--root", stage["root"])
    staged_digest = _digest(staged)
    shutil.copyfile(staged, native)
    activated = json.loads(run_cli("activate-native-fork-draft", native, *args).stdout)
    current = (head, activated["migration_root"])
    shutil.copyfile(native, reverse)
    scope_path = f"/admin/runs/run/branches/{branch}/calendar-tour/native-fork"
    scope = {"run_id": "run", "branch_id": branch, "expected_head": head,
             "expected_content_hash": record.content_hash, "expected_root": stage["root"],
             "expected_current_head": current[0], "expected_current_root": current[1]}
    capability = secrets.token_hex(32)

    expected = []
    with ApiServer(database_url=f"sqlite:///{oracle}") as stock:
        tour = Tour(stock, branch)
        for index, (action, data) in enumerate((
            ("next-match", {"match_id": wo_id}), ("next-slot", None), ("next-slot", None),
        )):
            view = tour.view()
            cmd = command(view, action, name=f"wo-forward-{index}", data=data)
            status, preview = _request("POST", tour.url + "/preview", cmd)
            assert status == 200, preview
            commit = {"command": cmd, "expected_preview_fingerprint": preview["preview_fingerprint"],
                      "explicit_confirmation": True}
            status, result = _request("POST", tour.url + "/execute", commit)
            assert status == 201, result
            dirty = tour.view()
            assert not dirty["saved"] and dirty["draft_version"] == initial["draft_version"] + index + 1
            if index == 0:
                assert preview["impact"]["walkover_match_ids"] == [wo_id]
                assert result["match_ids"] == [wo_id] and dirty["players"] == initial["players"]
            elif index == 1:
                assert result["match_ids"] == [played_id]
            else:
                assert len(result["match_ids"]) == 2
                assert len(result["impact"]["walkover_match_ids"]) == 1
            expected.append((cmd, preview, commit, result, dirty))
        assert tour.view()["next_slot"] is None
        saved = tour.save()
        stock_repo = stock.app.state.runtime.repository
        stock_record = stock_repo.get_branch_saved_revision(revision_id=saved["revision_id"])
        stock_matches = _matches(stock_repo, stock_record)
        stock_runtime = load_runtime(stock_record.payload)
        stock_view = tour.view()
        group = stock_view["groups"]["native-groups"]
        assert len(stock_matches) == 4 and len(group["walkovers"]) == 2
        assert len(stock_view["edition_evidence"]["native-groups"]["matches"]) == 4
        assert all(m["rally_count"] > 0 for m in stock_view["edition_evidence"]["native-groups"]["matches"])

    def call(method, url, status, **kwargs):
        return _call(method, url, status, capability=capability, **kwargs)

    with _serve(native, args, current, GENESIS, capability) as base:
        url = base + scope_path
        clean = call("GET", url, 200)
        assert call("GET", url + "/inspection", 200) == initial
        pristine = _rows(native)
        cmd, preview, commit, result, dirty = expected[0]
        assert call("POST", url + "/preview", 200, body=cmd, snapshot=clean["snapshot"]) == preview
        assert _rows(native) == pristine
        assert call("POST", url + "/execute", 201, body=commit, snapshot=clean["snapshot"]) == result
        first = call("GET", url, 200)
        assert first["report"]["matches"] == before
        assert call("GET", url + "/inspection", 200) == dirty
        assert call("GET", url + "/inspection", 200)["players"] == initial["players"]
        assert call("POST", url + "/execute", 201, body=commit, snapshot=clean["snapshot"]) == result

    # An attacker rehashing a changed W/O receipt still cannot pass replay.
    bad = tmp_path / "forged-walkover.sqlite"
    shutil.copyfile(native, bad)
    with closing(sqlite3.connect(bad)) as db:
        raw = db.execute("SELECT body FROM l5_drafts WHERE seq=1").fetchone()[0]
        event = json.loads(raw)
        event["result"]["impact"]["walkover_match_ids"] = []
        forged = u_text(event)
        fake_tail = draft_link_of("run", branch, current[1], GENESIS, 1, sha(forged))
        db.execute("UPDATE l5_drafts SET body=?,link=? WHERE seq=1", (forged.encode(), fake_tail))
        db.commit()
    with pytest.raises(G2IntegrityError, match="sporting replay"):
        inspect_native_chain(bad, expected_tail=fake_tail, **scope)

    # Reopen at the real externally retained W/O tail before continuing.
    with _serve(native, args, current, first["report"]["draft_link"], capability) as base:
        url = base + scope_path
        assert call("GET", url, 200) == first
        previous = first
        for index, (cmd, preview, commit, result, dirty) in enumerate(expected[1:], 1):
            call("POST", url + "/execute", 409, body=commit, snapshot=clean["snapshot"])
            assert call("POST", url + "/preview", 200, body=cmd, snapshot=previous["snapshot"]) == preview
            assert call("POST", url + "/execute", 201, body=commit, snapshot=previous["snapshot"]) == result
            previous = call("GET", url, 200)
            assert call("GET", url + "/inspection", 200) == dirty
            assert len(previous["report"]["matches"]) == 2 + index
            if index == 1:
                second = previous
                second_view = dirty
        assert previous["report"]["pending_steps"] == 3
        assert previous["report"]["runtime_fingerprint"] == stock_runtime.fingerprint
        assert previous["report"]["matches"] == stock_matches
        saved = call("POST", url + "/save", 201, body=_save_body(previous["report"]), snapshot=previous["snapshot"])
        sr = saved["report"]
        assert sr["verified_revisions"] == 2 and sr["draft_link"] == GENESIS
        with closing(L5Store(native, run_id="run")) as store:
            actual = _get_record(store, sr["record_root"])
            assert actual.payload == stock_record.payload and actual.change_summary == stock_record.change_summary
            assert sr["stock_content_hash"] == _translated_hash(
                stock_record, revision_id=sr["saved_head"], parent_revision_id=head,
                change_summary=stock_record.change_summary)
            runtime = load_runtime(actual.payload)
            owned_wo = tuple(w for slot in runtime.global_slots for w in slot.walkovers)
            assert len(owned_wo) == 2 and all(w.branch_id == branch and w.result.loser_player_id == pid for w in owned_wo)
            assert {w.match_id for w in owned_wo}.isdisjoint({m["match_id"] for m in sr["matches"]})
            assert store.db.execute("SELECT COUNT(*) FROM l5_revisions").fetchone() == (2,)
            assert store.db.execute("SELECT COUNT(*) FROM l5_drafts").fetchone() == (0,)

    # Resolve the same frozen slot in the reverse order on a separate copy:
    # actual match first, W/O-only next-slot second. Sporting state is equal,
    # even though the receipt/journal order itself is deliberately different.
    with _serve(reverse, args, current, GENESIS, capability) as base:
        url = base + scope_path
        old = call("GET", url, 200)
        played = command(initial, "next-match", name="wo-reverse-first", data={"match_id": played_id})
        preview = call("POST", url + "/preview", 200, body=played, snapshot=old["snapshot"])
        assert preview["impact"]["snapshot_fingerprint"] == expected[0][1]["impact"]["snapshot_fingerprint"]
        commit = {"command": played, "expected_preview_fingerprint": preview["preview_fingerprint"],
                  "explicit_confirmation": True}
        result = call("POST", url + "/execute", 201, body=commit, snapshot=old["snapshot"])
        assert result["match_ids"] == [played_id]
        other = call("GET", url, 200)
        other_view = call("GET", url + "/inspection", 200)
        assert other_view["next_slot"]["snapshot_fingerprint"] == preview["impact"]["snapshot_fingerprint"]
        cmd = command(other_view, "next-slot", name="wo-reverse-last")
        preview = call("POST", url + "/preview", 200, body=cmd, snapshot=other["snapshot"])
        assert preview["impact"]["walkover_match_ids"] == [wo_id]
        commit = {"command": cmd, "expected_preview_fingerprint": preview["preview_fingerprint"],
                  "explicit_confirmation": True}
        call("POST", url + "/execute", 201, body=commit, snapshot=other["snapshot"])
        reverse_end = call("GET", url, 200)["report"]
        reverse_view = call("GET", url + "/inspection", 200)
        assert reverse_end["checkpoint_fingerprint"] == second["report"]["checkpoint_fingerprint"]
        assert reverse_end["matches"] == second["report"]["matches"]
        assert reverse_view["players"] == second_view["players"] == other_view["players"]
        assert reverse_view["groups"] == second_view["groups"]

    with _serve(native, args, (sr["saved_head"], sr["saved_root"]), GENESIS, capability) as base:
        url = base + scope_path
        assert call("GET", url, 200)["report"] == sr
        pristine = _rows(native)
        assert call("GET", url + "/inspection", 200) == {**stock_view, "saved_head_revision_id": sr["saved_head"]}
        call("GET", url + f"/matches/{wo_id}/replay", 409)
        assert _rows(native) == pristine
    assert _digest(source) == source_digest and _digest(staged) == staged_digest
    print("GEN2_NATIVE_FORK_WALKOVER_PASS", len(before), len(stock_matches), len(owned_wo),
          sr["verified_revisions"], sr["stock_content_hash"], flush=True)



def test_native_fork_admin_http_withdrawal_authority_parity(tmp_path, monkeypatch):
    """Sign a withdrawal on the migrated fork, then resolve its non-played slot."""
    from tests.api.test_calendar_native_group_withdrawal import checkpoint
    from tests.api.test_calendar_native_groups import ready_groups

    monkeypatch.setenv(ENVIRONMENT_VARIABLE, "saved_v2")
    source, staged, native, oracle = (tmp_path / name for name in (
        "withdraw-source.sqlite", "withdraw-staged.sqlite", "withdraw-native.sqlite",
        "withdraw-oracle.sqlite"))
    with ApiServer(database_url=f"sqlite:///{source}") as stock:
        repo = ready_groups(stock, groups=1, hybrid=False, group_win_points=0)
        execute(stock, command(inspect(stock), "next-slot", name="first-group-day"))
        origin = save_tour(stock)["revision_id"]
        content = repo.get_branch_saved_revision(revision_id=origin).payload["content"]
        assert content["calendar_player_sporting_checkpoint"]["state"]["schema_version"] == "calendar_sporting_checkpoint.v13"
        assert content["calendar_tour_authority"]["state"]["schema_version"] == "calendar_tour_authority.v5"
        pid = checkpoint(stock).played_continuations[-1].result.loser_player_id
        branch = fork(stock, origin, name="Native withdrawal authority")["branch_id"]
        tour = Tour(stock, branch)
        # Preserve the frozen second-day slot and actual fork-owned play;
        # choose the pairing that does not contain the future withdrawn player.
        other = next(m for m in tour.view()["next_slot"]["matches"]
                     if pid not in (m["player_a_id"], m["player_b_id"]))
        tour.execute("next-match", "other-second-day", data={"match_id": other["match_id"]})
        head = tour.save()["revision_id"]
        original = repo.get_branch_saved_revision(revision_id=head)
        initial = tour.view()
        before = _matches(repo, original)
        assert initial["saved"] and len(before) == 3
        assert initial["next_slot"]["remaining"] == 1
        assert not initial["groups"]["native-groups"].get("withdrawals")

    source_digest = _digest(source)
    with closing(sqlite3.connect(source.resolve().as_uri() + "?mode=ro", uri=True)) as src, \
            closing(sqlite3.connect(oracle)) as dst:
        src.backup(dst)
    args = ("--run", "run", "--branch", branch, "--saved-head", head,
            "--source-content-hash", original.content_hash)
    stage = json.loads(run_cli("stage-fork-inputs", source, staged, *args).stdout)
    args = (*args, "--root", stage["root"])
    staged_digest = _digest(staged)
    shutil.copyfile(staged, native)
    activated = json.loads(run_cli("activate-native-fork-draft", native, *args).stdout)
    current = (head, activated["migration_root"])
    scope = {"run_id": "run", "branch_id": branch, "expected_head": head,
             "expected_content_hash": original.content_hash, "expected_root": stage["root"],
             "expected_current_head": current[0], "expected_current_root": current[1]}
    scope_path = f"/admin/runs/run/branches/{branch}/calendar-tour/native-fork"
    capability = secrets.token_hex(32)
    cmd = command(initial, "withdraw-group", name="reviewed-withdrawal",
                  edition_id="native-groups", data={"player_id": pid,
                  "reason_category": "injury", "note": "Reviewed generated fixture"})
    bad_commands = [
        {**cmd, "expected_saved_head": "foreign"},
        {**cmd, "edition_id": "foreign"},
        {**cmd, "data": {**cmd["data"], "player_id": "foreign"}},
        {**cmd, "data": {"player_id": pid}},
        {**cmd, "data": {**cmd["data"], "reason_category": "invented"}},
    ]

    with ApiServer(database_url=f"sqlite:///{oracle}") as stock:
        tour = Tour(stock, branch)
        for bad in bad_commands:
            assert _request("POST", tour.url + "/preview", bad)[0] == 409
        code, preview = _request("POST", tour.url + "/preview", cmd)
        assert code == 200, preview
        assert tour.view() == initial
        commit = {"command": cmd, "expected_preview_fingerprint": preview["preview_fingerprint"],
                  "explicit_confirmation": True}
        code, result = _request("POST", tour.url + "/execute", commit)
        assert code == 201, result
        assert _request("POST", tour.url + "/execute", commit) == (201, result)
        dirty = tour.view()
        assert dirty["players"] == initial["players"] and not dirty["saved"]
        assert len(result["remaining_walkover_match_ids"]) == 2
        assert len(dirty["groups"]["native-groups"]["withdrawals"]) == 1
        duplicate = command(dirty, "withdraw-group", name="duplicate-withdrawal",
                            edition_id="native-groups", data=cmd["data"])
        assert _request("POST", tour.url + "/preview", duplicate)[0] == 409
        wo_id = next(m["match_id"] for m in dirty["next_slot"]["matches"]
                     if m.get("completion") == "walkover")
        wo_cmd = command(dirty, "next-slot", name="withdrawal-induced-wo")
        code, wo_preview = _request("POST", tour.url + "/preview", wo_cmd)
        assert code == 200, wo_preview
        wo_commit = {"command": wo_cmd, "expected_preview_fingerprint": wo_preview["preview_fingerprint"],
                     "explicit_confirmation": True}
        code, wo_result = _request("POST", tour.url + "/execute", wo_commit)
        assert code == 201, wo_result
        assert wo_result["match_ids"] == [wo_id]
        assert wo_result["impact"]["walkover_match_ids"] == [wo_id]
        second_dirty = tour.view()
        assert second_dirty["players"] == initial["players"]
        saved = tour.save()
        stock_repo = stock.app.state.runtime.repository
        stock_record = stock_repo.get_branch_saved_revision(revision_id=saved["revision_id"])
        stock_matches = _matches(stock_repo, stock_record)
        stock_runtime = load_runtime(stock_record.payload)
        stock_view = tour.view()
        assert stock_matches == before

    def call(method, url, status, **kwargs):
        return _call(method, url, status, capability=capability, **kwargs)

    with _serve(native, args, current, GENESIS, capability) as base:
        url = base + scope_path
        clean = call("GET", url, 200)
        assert "withdraw-group" in clean["supported_actions"]
        assert call("GET", url + "/inspection", 200) == initial
        pristine = _rows(native)
        for bad in bad_commands:
            call("POST", url + "/preview", 409, body=bad, snapshot=clean["snapshot"])
            assert _rows(native) == pristine
        assert call("POST", url + "/preview", 200, body=cmd, snapshot=clean["snapshot"]) == preview
        call("POST", url + "/execute", 409, body={**commit, "explicit_confirmation": False},
             snapshot=clean["snapshot"])
        call("POST", url + "/execute", 409, body={**commit, "expected_preview_fingerprint": "f" * 64},
             snapshot=clean["snapshot"])
        assert _rows(native) == pristine
        assert call("POST", url + "/execute", 201, body=commit, snapshot=clean["snapshot"]) == result
        first = call("GET", url, 200)
        assert first["report"]["matches"] == before
        assert call("GET", url + "/inspection", 200) == dirty
        assert call("POST", url + "/execute", 201, body=commit, snapshot=clean["snapshot"]) == result
        pristine = _rows(native)
        call("POST", url + "/preview", 409, body=duplicate, snapshot=first["snapshot"])
        assert _rows(native) == pristine

    forged_db = tmp_path / "forged-withdrawal.sqlite"
    shutil.copyfile(native, forged_db)
    with closing(sqlite3.connect(forged_db)) as db:
        event = json.loads(db.execute("SELECT body FROM l5_drafts WHERE seq=1").fetchone()[0])
        event["result"]["withdrawal"]["reason_category"] = "travel"
        raw = u_text(event)
        fake_tail = draft_link_of("run", branch, current[1], GENESIS, 1, sha(raw))
        db.execute("UPDATE l5_drafts SET body=?,link=? WHERE seq=1", (raw.encode(), fake_tail))
        db.commit()
    with pytest.raises(G2IntegrityError, match="sporting replay"):
        inspect_native_chain(forged_db, expected_tail=fake_tail, **scope)

    with _serve(native, args, current, first["report"]["draft_link"], capability) as base:
        url = base + scope_path
        assert call("GET", url, 200) == first
        assert call("GET", url + "/inspection", 200) == dirty
        call("POST", url + "/execute", 409, body=wo_commit, snapshot=clean["snapshot"])
        assert call("POST", url + "/preview", 200, body=wo_cmd, snapshot=first["snapshot"]) == wo_preview
        assert call("POST", url + "/execute", 201, body=wo_commit, snapshot=first["snapshot"]) == wo_result
        pending = call("GET", url, 200)
        assert pending["report"]["pending_steps"] == 2
        assert pending["report"]["matches"] == before
        assert pending["report"]["runtime_fingerprint"] == stock_runtime.fingerprint
        assert call("GET", url + "/inspection", 200) == second_dirty
        sr = call("POST", url + "/save", 201, body=_save_body(pending["report"]),
                  snapshot=pending["snapshot"])["report"]
        assert sr["verified_revisions"] == 2 and sr["draft_link"] == GENESIS
        with closing(L5Store(native, run_id="run")) as store:
            actual = _get_record(store, sr["record_root"])
            assert actual.payload == stock_record.payload and actual.change_summary == stock_record.change_summary
            assert sr["stock_content_hash"] == _translated_hash(
                stock_record, revision_id=sr["saved_head"], parent_revision_id=head,
                change_summary=stock_record.change_summary)
            runtime = load_runtime(actual.payload)
            owned = [w for slot in runtime.global_slots for w in slot.group_withdrawals]
            walkovers = [w for slot in runtime.global_slots for w in slot.walkovers]
            assert len(owned) == len(walkovers) == 1
            assert owned[0].model_dump(mode="json") == result["withdrawal"]
            assert walkovers[0].withdrawal_fingerprint == owned[0].fingerprint
            assert walkovers[0].match_id == wo_id and walkovers[0].branch_id == branch
            assert store.db.execute("SELECT COUNT(*) FROM l5_drafts").fetchone() == (0,)

    with _serve(native, args, (sr["saved_head"], sr["saved_root"]), GENESIS, capability) as base:
        url = base + scope_path
        assert call("GET", url, 200)["report"] == sr
        assert call("GET", url + "/inspection", 200) == {**stock_view, "saved_head_revision_id": sr["saved_head"]}
        call("GET", url + f"/matches/{wo_id}/replay", 409)
    assert _digest(source) == source_digest and _digest(staged) == staged_digest
    print("GEN2_NATIVE_FORK_WITHDRAWAL_PASS", len(before), len(owned), len(walkovers),
          sr["verified_revisions"], sr["stock_content_hash"], flush=True)
