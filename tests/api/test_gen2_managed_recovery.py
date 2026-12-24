"""Generated-only managed catalogues: interruption, storage and Run isolation."""

import sqlite3
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing, contextmanager
from pathlib import Path
from threading import Barrier

import pytest

from beta_engine.experiment_gen2 import managed_profiles, managed_registry, native_empty
from beta_engine.experiment_gen2.l5store import L5Store
from beta_engine.experiment_gen2.native_empty import (
    ManualCommand,
    ManualExecute,
    ManualPosition,
    ManualRuntime,
    audit_manual,
    create_empty,
)
from tests.api.test_gen2_empty_standalone import _position
from tests.application.test_standalone_match_acceptance import _player
from tests.support.gen2_managed import call, create, route, serve_managed


def _prepared(runtime, action, command_id, data):
    command = ManualCommand(
        action=action, command_id=command_id, data=data, **_position(runtime.view())
    )
    fingerprint = runtime.preview(command)["preview_fingerprint"]
    return ManualExecute(command=command, preview_fingerprint=fingerprint, explicit_confirmation=True)


def _new_roster(path):
    name = "Příliš žluťoučký kůň"
    review = create_empty(path, name=name)
    opening = create_empty(path, name=name, confirmation=review["preview_fingerprint"])
    ids = opening["run_id"], opening["branch_id"]
    with closing(L5Store(path, run_id=ids[0])) as store:
        runtime = ManualRuntime(store, *ids)
        for label in ("A", "B"):
            player = _player(label, f"Hráč {label}", technique=81).model_dump(mode="json")
            runtime.execute(_prepared(runtime, "add-player", f"author-{label}", {"player": player}))
        runtime.save(ManualPosition(**_position(runtime.view())))
    return ids


def _simulation(runtime):
    return _prepared(runtime, "simulate", "play-one", {
        "player_a_id": "A", "player_b_id": "B", "seed": 813,
    })


def _rows(store):
    return tuple(
        store.db.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
        for table in ("l5_blobs", "l5_revisions", "l5_drafts")
    )


def _crash_child(path, run, branch, intent, operation, cut):
    """Stop only a disposable test subprocess at the real transaction edge."""
    from os import _exit

    original = native_empty._transaction

    @contextmanager
    def transaction(store):
        with original(store):
            yield
            if cut == "before":
                _exit(79)
        _exit(80)

    with closing(L5Store(Path(path), run_id=run)) as store:
        runtime = ManualRuntime(store, run, branch)
        native_empty._transaction = transaction
        if operation == "simulate":
            runtime.execute(ManualExecute.model_validate_json(intent))
        else:
            runtime.save(ManualPosition.model_validate_json(intent))
    raise AssertionError("Did not reach the native transaction edge")


@pytest.mark.smoke
@pytest.mark.parametrize("operation", ["simulate", "save"])
@pytest.mark.parametrize("cut", ["before", "after"])
def test_crash_at_manual_transaction_boundary_retains_exact_authority(tmp_path, operation, cut):
    path = tmp_path / "Česká kariéra.sqlite"
    ids = _new_roster(path)
    with closing(L5Store(path, run_id=ids[0])) as store:
        runtime = ManualRuntime(store, *ids)
        match = _simulation(runtime)
        if operation == "simulate":
            intent = match
        else:
            runtime.execute(match)
            intent = ManualPosition(**_position(runtime.view()))
        before, counts = runtime.view(), _rows(store)
    isolated = subprocess.run(
        [
            sys.executable, "-c",
            ("from tests.api.test_gen2_managed_recovery import _crash_child; "
             "import sys; _crash_child(*sys.argv[1:])"),
            str(path), *ids, intent.model_dump_json(), operation, cut,
        ],
        capture_output=True, timeout=60, check=False,
    )
    assert isolated.returncode == (79 if cut == "before" else 80), isolated.stderr
    with closing(L5Store(path, run_id=ids[0])) as store:
        runtime = ManualRuntime(store, *ids)
        recovered = runtime.view()
        if cut == "before":
            assert recovered == before
            assert _rows(store) == counts
        elif operation == "simulate":
            assert recovered["saved_head_revision_id"] == before["saved_head_revision_id"]
            assert recovered["saved"] == before["saved"]
            assert recovered["draft_version"] == 1
        else:
            assert recovered["saved_head_revision_id"] != before["saved_head_revision_id"]
            assert recovered["saved"] == before["draft"] and recovered["draft_version"] == 0
            assert _rows(store)[2] == 0

        # The same reviewed command replays at most once. A previously completed
        # Save is recognized by its immutable new revision, not executed again.
        old = runtime.execute(match)
        assert runtime.execute(match) == old
        view = runtime.view()
        saved = runtime.save(ManualPosition(**_position(view))) if view["draft_version"] else view
        assert saved["saved"] == saved["draft"] and saved["draft_version"] == 0
        audit = audit_manual(store, *ids)
        assert audit["steps"] == 3 and audit["head"] == saved["saved_head_revision_id"]
        assert store.db.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
        assert _rows(store)[1:] == (3, 0)


@pytest.mark.smoke
def test_sqlite_full_leaves_the_match_draft_retryable_and_old_save_intact(tmp_path):
    path = tmp_path / "capacity.sqlite"
    ids = _new_roster(path)
    with closing(L5Store(path, run_id=ids[0])) as store:
        runtime = ManualRuntime(store, *ids)
        command = _simulation(runtime)
        receipt = runtime.execute(command)
        before, counts = runtime.view(), _rows(store)
        position = ManualPosition(**_position(before))
        page_count = store.db.execute("PRAGMA page_count").fetchone()[0]
        assert store.db.execute(f"PRAGMA max_page_count={page_count}").fetchone() == (page_count,)
        with pytest.raises(sqlite3.OperationalError) as error:
            runtime.save(position)
        assert error.value.sqlite_errorcode & 255 == sqlite3.SQLITE_FULL
        assert runtime.view() == before and _rows(store) == counts

    # Page ceiling is per connection, so a fresh process is not required for
    # this part; a fresh SQLite/runtime open is necessary to verify the draft.
    with closing(L5Store(path, run_id=ids[0])) as store:
        runtime = ManualRuntime(store, *ids)
        assert runtime.view() == before
        assert runtime.execute(command) == receipt
        saved = runtime.save(position)
        assert saved["saved_head_revision_id"] != before["saved_head_revision_id"]
        assert audit_manual(store, *ids)["steps"] == 3
        assert store.db.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
        assert _rows(store)[1:] == (3, 0)


def _preview_player(client, path, label):
    view = call(client, "GET", path, 200).json()
    command = {
        "action": "add-player", "command_id": f"same-command-{label}", **_position(view),
        "data": {"player": _player(label, f"Český hráč {label}", technique=81).model_dump(mode="json")},
    }
    preview = call(client, "POST", path + "/preview", 200, data=command).json()
    return {"command": command, "preview_fingerprint": preview["preview_fingerprint"], "explicit_confirmation": True}


def _owned_file(root, run_id):
    catalogue = root / "catalogue.sqlite"
    with closing(sqlite3.connect(catalogue.as_uri() + "?mode=ro", uri=True)) as db:
        storage, = db.execute("SELECT storage_id FROM managed_run WHERE run_id = ?", (run_id,)).fetchone()
    return root / "runs" / storage / "career.sqlite"


@pytest.mark.smoke
def test_two_managed_processes_keep_czech_careers_isolated_through_cold_restart(tmp_path):
    # This is deliberately not the user catalogue: nested Unicode components
    # force both the registry and native SQLite URI/open paths to carry them.
    parent = tmp_path / "Příliš žluťoučký sklad" / "Řešení příštího ročníku"
    parent.mkdir(parents=True)
    root = parent / "Moje testovací kariéry"
    with serve_managed(root) as (first, _, first_process):
        a = create(first, "Šárka v Říčanech", "manual-v1", "create-A")
        b = create(first, "Šárka v Žatci", "manual-v1", "create-B")
        review = call(first, "POST", "/admin/gen2/runs/preview", 200, data={
            "display_name": "Žaneta a Štěpán", "profile_id": "manual-v1",
        }).json()
        create_c = {**review, "command_id": "create-C"}
        barrier = Barrier(2, timeout=30)

        def confirm_c(client):
            barrier.wait()
            return call(client, "POST", "/admin/gen2/runs/confirm", 201, data=create_c).json()

        with serve_managed(root) as (other, _, __), ThreadPoolExecutor(max_workers=2) as requests:
            left, right = (requests.submit(confirm_c, client) for client in (first, other))
            c = left.result(timeout=45)
            assert right.result(timeout=45) == c
        a_url, b_url, c_url = (route(row, "standalone-match") for row in (a, b, c))
        assert len({row["run_id"] for row in (a, b, c)}) == 3
        assert len({row["branch_id"] for row in (a, b, c)}) == 3
        assert call(first, "GET", route({**a, "branch_id": b["branch_id"]}, "standalone-match"), 404)
        paths = {row["run_id"]: _owned_file(root, row["run_id"]) for row in (a, b, c)}
        assert len({path.parent for path in paths.values()}) == 3
        assert len({(path.stat().st_dev, path.stat().st_ino) for path in paths.values()}) == 3
        assert all(path.name == "career.sqlite" and path.parent.parent == root / "runs" for path in paths.values())
        b_opening = call(first, "GET", b_url, 200).json()
        a_command = _preview_player(first, a_url, "A")  # leaves A in first process cache
        with serve_managed(root) as (second, _, __):
            b_command = _preview_player(second, b_url, "A")  # same command ID; distinct Run
            call(second, "POST", b_url + "/execute", 201, data=b_command)
            fresh_a_command = _preview_player(second, a_url, "B")
            call(second, "POST", a_url + "/execute", 201, data=fresh_a_command)
            # Process one still has the old view. Never interpret the foreign
            # or stale position against the new draft, even with exact shape.
            call(first, "POST", a_url + "/execute", 409, data=a_command)
            current = call(first, "GET", a_url, 200).json()
            assert current["saved"]["players"] == [] and current["saved"]["match"] is None
            assert [item["player_id"] for item in current["draft"]["players"]] == ["B"]
            exact = call(second, "POST", a_url + "/execute", 201, data=fresh_a_command).json()
            assert call(first, "POST", a_url + "/execute", 201, data=fresh_a_command).json() == exact
            call(first, "POST", a_url + "/save", 201, data=_position(current))
            saved_a = call(first, "GET", a_url, 200).json()
            assert call(first, "GET", c_url, 200).json()["draft_version"] == 0
            # After switching, B's independent draft is restored from its
            # journal, without changes in its signed opening.
            current_b = call(first, "GET", b_url, 200).json()
            assert current_b["saved"] == b_opening["saved"]
            assert [item["player_id"] for item in current_b["draft"]["players"]] == ["A"]
        first_process.kill()
        first_process.wait(timeout=10)

    corrupt = paths[c["run_id"]]
    # Replace bytes of one synthetic closed file only. This is a bad input
    # control, not a way to repair or interact with a user directory.
    corrupt.write_bytes(b"fixture that is not SQLite")
    damaged = corrupt.read_bytes()
    with serve_managed(root) as (restarted, _, __):
        assert {item["run_id"] for item in call(restarted, "GET", "/admin/gen2/runs", 200).json()["runs"]} == set(paths)
        rejected = call(restarted, "GET", c_url, 409).json()
        assert "could not be opened" in rejected["detail"]
        assert call(restarted, "GET", a_url, 200).json() == saved_a
        assert call(restarted, "GET", b_url, 200).json() == current_b
        assert corrupt.read_bytes() == damaged
    for run, steps in ((a, 1), (b, 0)):
        with closing(L5Store(paths[run["run_id"]], run_id=run["run_id"])) as store:
            assert audit_manual(store, run["run_id"], run["branch_id"])["steps"] == steps
            assert store.db.execute("PRAGMA integrity_check").fetchall() == [("ok",)]


def _scope_registry(root):
    def initialize(path, name, key):
        assert key is None
        opening = create_empty(path, name=name)
        saved = create_empty(path, name=name, confirmation=opening["preview_fingerprint"])
        return managed_registry.ManagedIdentity(
            saved["run_id"], saved["branch_id"], saved["preview_fingerprint"]
        )

    return managed_registry.ManagedRegistry(
        root, initialize=initialize, inspect=managed_profiles.inspect_identity
    )


def test_sqlite_catalogue_writer_contention_preserves_reservation(tmp_path, monkeypatch):
    root = tmp_path / "lock"
    registry = _scope_registry(root)
    pending = {"command_id": "one", "name": "Žofie pod zámkem",
               "review_fingerprint": create_empty(tmp_path / "unused.sqlite",
                                                  name="Žofie pod zámkem")["preview_fingerprint"]}
    original = sqlite3.connect

    def fast_wait(*args, **kwargs):
        # Keep the real SQLite lock and error path. Reduce only this test's
        # wait; the production busy timeout remains unchanged.
        kwargs["timeout"] = 0
        return original(*args, **kwargs)

    with closing(original(root / "catalogue.sqlite", isolation_level=None)) as writer:
        writer.execute("BEGIN IMMEDIATE")
        with monkeypatch.context() as patch:
            patch.setattr(managed_registry.sqlite3, "connect", fast_wait)
            with pytest.raises(managed_registry.ManagedConflictError, match="busy"):
                registry.create(**pending)
        assert registry.list_runs() == registry.list_pending() == ()
        writer.execute("ROLLBACK")
    first = registry.create(**pending)
    assert registry.create(**pending) == first
    assert registry.list_runs() == (first,) and registry.list_pending() == ()


@pytest.mark.skipif(sys.platform != "win32", reason="requires actual Windows file sharing")
def test_windows_sharing_denial_retains_exact_unpublished_review(tmp_path, monkeypatch):
    # This file handle is opened only on the fresh synthetic staging file. It
    # permits readers/writers, but ordinary Windows rename needs delete sharing.
    import ctypes
    from ctypes import wintypes

    create_file = ctypes.WinDLL("Kernel32", use_last_error=True).CreateFileW
    create_file.argtypes = (
        wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, wintypes.LPVOID,
        wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE,
    )
    create_file.restype = wintypes.HANDLE
    close_handle = ctypes.WinDLL("Kernel32", use_last_error=True).CloseHandle
    close_handle.argtypes = (wintypes.HANDLE,)
    close_handle.restype = wintypes.BOOL
    original = managed_registry.os.replace

    def deny_sharing(source, target):
        assert Path(source).name == "opening.sqlite" and Path(target).name == "career.sqlite"
        handle = create_file(str(source), 0x80000000, 0x00000003, None, 3, 0x80, None)
        if handle == ctypes.c_void_p(-1).value:
            raise ctypes.WinError(ctypes.get_last_error())
        try:
            original(source, target)
        finally:
            assert close_handle(handle)

    root = tmp_path / "Zamčené kariéry"
    registry = _scope_registry(root)
    name = "Bezpečné opakování"
    pin = create_empty(tmp_path / "unused.sqlite", name=name)["preview_fingerprint"]
    with monkeypatch.context() as patch:
        patch.setattr(managed_registry.os, "replace", deny_sharing)
        with pytest.raises(managed_registry.ManagedStorageError) as error:
            registry.create(command_id="lock-one", name=name, review_fingerprint=pin)
    cause = error.value.__cause__
    assert isinstance(cause, PermissionError) and cause.winerror in (5, 32)
    assert registry.list_runs() == ()
    assert registry.list_pending() == (managed_registry.ManagedPending("lock-one", name, None, pin),)
    assert not list((root / "runs").glob("*/career.sqlite"))
    restarted = _scope_registry(root)
    assert restarted.recover() == ()
    recovered = restarted.create(command_id="lock-one", name=name, review_fingerprint=pin)
    assert restarted.list_pending() == () and restarted.list_runs() == (recovered,)
