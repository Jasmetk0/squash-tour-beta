"""Cold-process reports and fault probes for the native Fork persistence test."""

from contextlib import closing
import json
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess
from tempfile import TemporaryDirectory

import pytest

from beta_engine.experiment_gen2.l5store import L5Store
from beta_engine.experiment_gen2.native_fork_staging import _restore_scope, open_staged_fork, prepare_staged_next_match
from beta_engine.experiment_gen2.ledger import GENESIS, u_text
from beta_engine.experiment_gen2.native_fork_draft import (
    execute_native_fork_draft, inspect_native_fork_draft,
)
from beta_engine.experiment_gen2.native_fork_chain import (
    inspect_native_chain, execute_native_chain_next_match,
)
from tests.api.test_gen2_admin_restore import _digest
from tests.api.test_gen2_internal import invoke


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


def check_legacy_staging(tmp_path, target, manifest, nested_id, nested_head, record, expected_cp,
                         next_command, prepare_from_staging):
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
    return prepared
