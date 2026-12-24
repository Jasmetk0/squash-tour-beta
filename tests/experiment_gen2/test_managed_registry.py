"""Managed catalogue proof with disposable real SQLite files and native L5."""

import os
import sqlite3
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from dataclasses import replace
from hashlib import sha256
from pathlib import Path

import pytest

from beta_engine.experiment_gen2.l5store import L5Store
from beta_engine.experiment_gen2.managed_registry import (
    ManagedConflictError,
    ManagedIdentity,
    ManagedNotFoundError,
    ManagedPending,
    ManagedRegistry,
    ManagedStorageError,
)
from beta_engine.experiment_gen2.native_empty import (
    _digest,
    _opening,
    audit_manual,
    create_empty,
)


def _stub_init(path, name, package):
    token = sha256(name.encode()).hexdigest()[:20]
    ids = ManagedIdentity(f"run-{token}", f"branch-{token}")
    with closing(sqlite3.connect(path)) as db, db:
        db.execute("CREATE TABLE smoke (name, package, run_id, branch_id)")
        db.execute(
            "INSERT INTO smoke VALUES (?, ?, ?, ?)",
            (name, package, ids.run_id, ids.branch_id),
        )
    return ids


def _stub_inspect(path, name, package):
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as db:
        observed, key, run, branch = db.execute("SELECT * FROM smoke").fetchone()
    if (observed, key) != (name, package):
        raise ValueError("Fixture storage does not match the reviewed origin")
    return ManagedIdentity(run, branch)


def _empty_init(path, name, package):
    assert package is None
    opening = create_empty(path, name=name)
    created = create_empty(path, name=name, confirmation=opening["preview_fingerprint"])
    return ManagedIdentity(
        created["run_id"], created["branch_id"], created["preview_fingerprint"]
    )


def _empty_inspect(path, name, package):
    assert package is None
    opening = _opening(name)
    with closing(L5Store(path, run_id=opening["run_id"])) as store:
        report = audit_manual(store, opening["run_id"], opening["branch_id"])
        assert report["anchor"] == "not-used"
        assert report["head"] == opening["revision_id"]
        assert report["steps"] == 0
    return ManagedIdentity(opening["run_id"], opening["branch_id"], _digest(opening))


def _stub_registry(root, **kwargs):
    kwargs.setdefault("initialize", _stub_init)
    kwargs.setdefault("inspect", _stub_inspect)
    return ManagedRegistry(root, **kwargs)


def test_owned_native_file_and_exact_root_survive_registry_restart(tmp_path):
    root = tmp_path / "private"
    calls = []

    def initialize(path, name, package):
        calls.append(path)
        return _empty_init(path, name, package)

    first = ManagedRegistry(root, initialize=initialize, inspect=_empty_inspect)
    assert first.list_runs() == ()
    career = first.create(command_id="manual-1", name="  Žlutý squash  ")
    assert career.display_name == "Žlutý squash"
    assert career.package_key is None
    assert len(calls) == 1 and not calls[0].exists()
    assert calls[0].parent.name.startswith(".creating-")

    reopened = ManagedRegistry(root, initialize=initialize, inspect=_empty_inspect)
    assert reopened.recover() == ()
    assert reopened.list_runs() == (career,)
    assert reopened.create(command_id="manual-1", name="Žlutý squash") == career
    assert len(calls) == 1
    target = reopened.open(career.run_id, career.branch_id)
    assert target.run == career
    assert target.path.relative_to(root).parts[0] == "runs"
    assert len(target.path.parent.name) == 32
    assert "Žlutý" not in str(target.path)
    assert target.file_identity == (
        target.path.stat().st_dev,
        target.path.stat().st_ino,
    )

    with closing(sqlite3.connect(root / "catalogue.sqlite")) as db:
        assert db.execute(
            "SELECT name FROM sqlite_schema WHERE type = 'table'"
        ).fetchall() == [("managed_run",)]
    with pytest.raises(ManagedNotFoundError):
        reopened.open(career.run_id, "another-branch")
    with pytest.raises(ManagedConflictError):
        reopened.cancel("manual-1")


def test_name_reservation_exact_case_package_and_concurrent_retry(tmp_path):
    calls = []

    def initialize(path, name, package):
        calls.append((name, package))
        return _stub_init(path, name, package)

    root = tmp_path / "private"
    first = _stub_registry(root, initialize=initialize)
    second = _stub_registry(root, initialize=initialize)
    with ThreadPoolExecutor(max_workers=2) as engine:
        futures = [
            engine.submit(
                r.create, command_id="cmd-1", name="Case", package_key="reviewed.w52.v1"
            )
            for r in (first, second)
        ]
        left, right = (future.result(timeout=30) for future in futures)
    assert left == right
    assert calls == [("Case", "reviewed.w52.v1")]
    with pytest.raises(ManagedConflictError, match="different inputs"):
        second.create(command_id="cmd-1", name="Case", package_key="reviewed.w52.v2")
    with pytest.raises(ManagedConflictError, match="already in use"):
        second.create(command_id="cmd-2", name="Case")
    other = second.create(command_id="cmd-2", name="case")
    assert other.run_id != left.run_id
    assert first.list_runs() == (left, other)


def test_pending_before_publication_requires_exact_retry_or_cancel(tmp_path):
    calls = []

    def interrupted(path, name, package):
        calls.append((name, package))
        raise RuntimeError("Private failure before writing")

    root = tmp_path / "private"
    broken = _stub_registry(root, initialize=interrupted)
    with pytest.raises(ManagedStorageError, match="retry the same command"):
        broken.create(command_id="first", name="A")
    with pytest.raises(ManagedStorageError, match="retry the same command"):
        broken.create(command_id="second", name="B", package_key="w52")
    assert len(calls) == 2

    resumed = _stub_registry(root)
    assert resumed.recover() == () and resumed.list_runs() == ()
    assert resumed.list_pending() == ()  # unpinned internal receipts are not exposed
    with pytest.raises(ManagedConflictError):
        resumed.create(command_id="first", name="Something else")
    with pytest.raises(ManagedConflictError, match="reserved"):
        resumed.create(command_id="other", name="A")
    resumed.cancel("first")
    resumed.cancel("first")
    with pytest.raises(ManagedConflictError, match="cancelled"):
        resumed.create(command_id="first", name="A")
    a = resumed.create(command_id="third", name="A")
    b = resumed.create(command_id="second", name="B", package_key="w52")
    assert resumed.list_runs() == (a, b)


def test_process_loss_after_file_publication_recovers_before_list(tmp_path):
    root = tmp_path / "private"
    # The child commits L5 and atomically publishes, then exits before the
    # catalogue Ready commit. No in-process mocks substitute for SQLite/L5.
    script = """
import os
from pathlib import Path
import sys
from beta_engine.experiment_gen2.managed_registry import ManagedRegistry
from test_managed_registry import _empty_init, _empty_inspect, _opening, _digest
registry = ManagedRegistry(Path(sys.argv[1]), initialize=_empty_init, inspect=_empty_inspect)
registry._ready = lambda *args: os._exit(79)
registry.create(command_id='interrupted', name='Crash recovery', review_fingerprint=_digest(_opening('Crash recovery')))
"""
    test_root = Path(__file__).resolve().parents[2]
    env = os.environ.copy()
    env["PYTHONPATH"] = os.pathsep.join(
        (str(test_root / "src"), str(Path(__file__).parent))
    )
    child = subprocess.run(
        [sys.executable, "-c", script, str(root)], env=env, timeout=30, check=False
    )
    assert child.returncode == 79

    def unexpected_start(*args):
        pytest.fail("A published file must not be initialized again")

    fingerprint = _digest(_opening("Crash recovery"))
    (published,) = (root / "runs").glob("*/career.sqlite")
    before = published.read_bytes()

    def differently_reviewed(path, name, package):
        return replace(_empty_inspect(path, name, package), review_fingerprint="b" * 64)

    wrong_registry = ManagedRegistry(
        root, initialize=unexpected_start, inspect=differently_reviewed
    )
    assert wrong_registry.recover() == () and wrong_registry.list_runs() == ()
    with pytest.raises(ManagedStorageError, match="reserved creation review"):
        wrong_registry.create(
            command_id="interrupted",
            name="Crash recovery",
            review_fingerprint=fingerprint,
        )
    assert published.read_bytes() == before

    registry = ManagedRegistry(
        root, initialize=unexpected_start, inspect=_empty_inspect
    )
    assert registry.list_runs() == ()
    with pytest.raises(ManagedConflictError, match="published"):
        registry.cancel("interrupted")
    (restored,) = registry.recover()
    assert registry.list_runs() == (restored,)
    with pytest.raises(ManagedConflictError, match="different inputs"):
        registry.create(
            command_id="interrupted", name="Crash recovery", review_fingerprint="b" * 64
        )
    assert (
        registry.create(
            command_id="interrupted",
            name="Crash recovery",
            review_fingerprint=fingerprint,
        )
        == restored
    )
    assert registry.open(restored.run_id, restored.branch_id).run == restored
    assert registry.recover() == () and published.read_bytes() == before
    with pytest.raises(ManagedStorageError, match="reserved creation review"):
        wrong_registry.open(restored.run_id, restored.branch_id)
    assert published.read_bytes() == before


@pytest.mark.parametrize("cancel_first", [False, True])
def test_fresh_client_discovers_exact_review_after_process_loss_before_publication(
    tmp_path, cancel_first
):
    root = tmp_path / "private"
    script = """
import os
from pathlib import Path
import sys
from beta_engine.experiment_gen2.managed_registry import ManagedRegistry
from test_managed_registry import _empty_init, _empty_inspect, _opening, _digest

def interrupted(path, name, package):
    _empty_init(path, name, package)
    os._exit(83)

registry = ManagedRegistry(Path(sys.argv[1]), initialize=interrupted, inspect=_empty_inspect)
registry.create(command_id='forgotten-tab', name='Open later', review_fingerprint=_digest(_opening('Open later')))
"""
    test_root = Path(__file__).resolve().parents[2]
    env = os.environ.copy()
    env["PYTHONPATH"] = os.pathsep.join(
        (str(test_root / "src"), str(Path(__file__).parent))
    )
    child = subprocess.run(
        [sys.executable, "-c", script, str(root)], env=env, timeout=30, check=False
    )
    assert child.returncode == 83
    (scratch,) = (root / "runs").glob("*/.creating-*/opening.sqlite")
    original_scratch = scratch.read_bytes()
    assert not list((root / "runs").glob("*/career.sqlite"))

    resumed = ManagedRegistry(root, initialize=_empty_init, inspect=_empty_inspect)
    assert resumed.recover() == () and resumed.list_runs() == ()
    before = (root / "catalogue.sqlite").read_bytes()
    (pending,) = resumed.list_pending()
    assert pending == ManagedPending(
        "forgotten-tab", "Open later", None, _digest(_opening("Open later"))
    )
    assert (root / "catalogue.sqlite").read_bytes() == before
    assert scratch.read_bytes() == original_scratch
    assert not list((root / "runs").glob("*/career.sqlite"))

    if cancel_first:
        resumed.cancel(pending.command_id)
        assert resumed.list_pending() == ()
        with pytest.raises(ManagedConflictError, match="cancelled"):
            resumed.create(
                command_id=pending.command_id,
                name=pending.display_name,
                package_key=pending.package_key,
                review_fingerprint=pending.review_fingerprint,
            )
    created = resumed.create(
        command_id="fresh-confirmation" if cancel_first else pending.command_id,
        name=pending.display_name,
        package_key=pending.package_key,
        review_fingerprint=pending.review_fingerprint,
    )
    assert resumed.list_pending() == () and resumed.list_runs() == (created,)
    assert resumed.open(created.run_id, created.branch_id).run == created
    assert scratch.read_bytes() == original_scratch


def test_wrong_origin_is_not_opened_or_reinitialized(tmp_path):
    registry = _stub_registry(tmp_path / "private")
    a = registry.create(command_id="a", name="A")
    b = registry.create(command_id="b", name="B")
    path_a = registry.open(a.run_id, a.branch_id).path
    path_b = registry.open(b.run_id, b.branch_id).path
    path_a.write_bytes(path_b.read_bytes())
    with pytest.raises(ManagedStorageError, match="native identity verification"):
        registry.open(a.run_id, a.branch_id)
    with pytest.raises(ManagedStorageError, match="native identity verification"):
        registry.create(command_id="a", name="A")
    assert path_a.read_bytes() == path_b.read_bytes()
    assert registry.open(b.run_id, b.branch_id).run == b


@pytest.mark.skipif(
    os.name != "posix", reason="POSIX private directory and file link contract"
)
def test_private_root_and_linked_career_refused(tmp_path):
    too_open = tmp_path / "shared"
    too_open.mkdir(mode=0o755)
    with pytest.raises(ManagedStorageError, match="private"):
        _stub_registry(too_open)
    actual = tmp_path / "private"
    actual.mkdir(mode=0o700)
    link = tmp_path / "alias"
    link.symlink_to(actual)
    with pytest.raises(ManagedStorageError, match="linked"):
        _stub_registry(link)

    registry = _stub_registry(actual)
    career = registry.create(command_id="only", name="Only")
    path = registry.open(career.run_id, career.branch_id).path
    local_copy = tmp_path / "noncatalogue.sqlite"
    path.rename(local_copy)
    path.symlink_to(local_copy)
    with pytest.raises(ManagedStorageError, match="linked"):
        registry.open(career.run_id, career.branch_id)
    path.unlink()
    path.hardlink_to(local_copy)
    with pytest.raises(ManagedStorageError, match="unlinked"):
        registry.open(career.run_id, career.branch_id)


def test_unrelated_or_structurally_changed_catalogue_refused(tmp_path):
    root = tmp_path / "private"
    root.mkdir(mode=0o700)
    db_path = root / "catalogue.sqlite"
    with closing(sqlite3.connect(db_path)) as db, db:
        db.execute("CREATE TABLE unrelated (keep)")
    with pytest.raises(ManagedStorageError, match="unknown format"):
        _stub_registry(root)
    with closing(sqlite3.connect(db_path)) as db:
        assert db.execute("SELECT name FROM sqlite_schema").fetchone() == ("unrelated",)
    db_path.rename(root / "old.sqlite")
    registry = _stub_registry(root)
    with closing(sqlite3.connect(db_path)) as db, db:
        db.execute("DROP INDEX managed_run_name")
    with pytest.raises(ManagedStorageError, match="schema is not intact"):
        registry.list_runs()


def test_fingerprint_validation_and_previous_catalogue_version_fail_closed(tmp_path):
    root = tmp_path / "private"
    registry = _stub_registry(root)
    with pytest.raises(ValueError, match="fingerprint"):
        registry.create(command_id="new", name="A", review_fingerprint="wrong")
    # The invalid request must not reserve the command/name. Then emulate an
    # older schema marker and refuse it without dropping the existing record.
    registry.create(command_id="new", name="A")
    catalogue = root / "catalogue.sqlite"
    with closing(sqlite3.connect(catalogue)) as db, db:
        db.execute("PRAGMA user_version = 1")
    before = catalogue.read_bytes()
    with pytest.raises(ManagedStorageError, match="unknown format"):
        _stub_registry(root)
    assert catalogue.read_bytes() == before
