"""Cold-process reports and fault probes for the native Fork persistence test."""

import json
import os
import shutil
import sqlite3
import subprocess
import sys
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

import pytest

from beta_engine.experiment_gen2.l5store import L5Store
from beta_engine.experiment_gen2.ledger import GENESIS
from beta_engine.experiment_gen2.native_fork_chain import (
    execute_native_chain_next_match,
    inspect_native_chain,
)
from beta_engine.experiment_gen2.native_fork_draft import (
    execute_native_fork_draft,
    inspect_native_fork_draft,
)
from beta_engine.experiment_gen2.native_fork_staging import (
    _get_record,
)
from tests.api.test_gen2_admin_restore import _digest
from tests.api.test_gen2_internal import invoke


def assert_revision_identity(report, stock_revision, record):
    assert report["saved_head"] == stock_revision["revision_id"]
    assert report["stock_sequence"] == stock_revision["sequence"]
    assert report["stock_content_hash"] == stock_revision["content_hash"] == record.content_hash


def assert_stock_view(report, view):
    assert report["checkpoint_fingerprint"] == view["checkpoint_fingerprint"]
    assert report["tour_fingerprint"] == view["tour_fingerprint"]


def assert_stored_revision(store, root, expected, *, verify_content_hash=False):
    record = _get_record(store, root)
    assert record.payload == expected.payload
    assert record.change_summary == expected.change_summary
    if verify_content_hash:
        assert record.content_hash == expected.content_hash


_HISTORY_TABLES = {
    "revisions": "l5_revisions",
    "drafts": "l5_drafts",
    "audits": "l5_native_fork_audit",
    "checkpoints": "l5_native_fork_restore_checkpoint",
}


def assert_native_history_size(db, expected):
    for kind, count in expected.items():
        table = _HISTORY_TABLES[kind]
        assert db.execute(f"SELECT COUNT(*) FROM {table}").fetchone() == (count,), table


def crash_before_commit(path, request, scope, operation):
    point = {
        "save_native_fork_draft": "native_fork_save_before_commit",
        "restore_native_fork_saved": "native_fork_restore_before_commit",
    }[operation.__name__]
    script = """
import json
import os
import sys
from importlib import import_module
from beta_engine.experiment_gen2.internal import configure_internal_runtime
configure_internal_runtime()
module, name, point, path, request, scope = sys.argv[1:]
command = getattr(import_module(module), name)
os.environ["G2_CRASH"] = point
command(path, **json.loads(request), **json.loads(scope))
"""
    crashed = subprocess.run(
        [sys.executable, "-c", script, operation.__module__, operation.__name__,
         point, str(path), json.dumps(request), json.dumps(scope)],
        capture_output=True, text=True, timeout=120,
    )
    assert crashed.returncode == 91, crashed.stderr


def run_cli(*args, check=True):
    return subprocess.run(invoke(*args), capture_output=True, text=True, check=check, timeout=120)


def read_private_cli(*args, check=True):
    with TemporaryDirectory(dir=args[1].parent) as directory:
        report = Path(directory) / "report.json"
        process = run_cli(*args, "--report-file", report, check=check)
        assert not process.stdout
        return json.loads(report.read_text(encoding="utf-8")) if check else process


def _check_database_replacement_during_draft_report(path, review, request, monkeypatch):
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
                    inspect_native_fork_draft(active, **review)
                else:
                    execute_native_fork_draft(active, json.dumps(request), **review)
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
