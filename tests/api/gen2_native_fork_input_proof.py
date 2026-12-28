"""Stock source preparation and cold proof of an input-only Fork bundle."""

import json
import shutil
import sqlite3
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pytest

from beta_engine.application.native_fork_runtime_reducer import source_inputs
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.experiment_gen2.internal import check_store
from beta_engine.experiment_gen2.l5store import L5Store
from beta_engine.infrastructure.db.native_fork_runtime_state import (
    NativeForkRuntime,
    load_runtime,
    native_read_proof_scope,
)
from tests.api.gen2_native_fork_staging_checks import (
    check_legacy_staging,
    read_private_cli,
    run_cli,
)
from tests.api.test_calendar_global_slots import ready
from tests.api.test_calendar_tour_flow import command, execute, inspect, save_tour
from tests.api.test_gen2_admin_restore import _digest
from tests.api.test_native_fork_public_continuation import Tour, fork
from tests.api.test_saved_revision_history_api import ApiServer


@dataclass(frozen=True)
class StockInput:
    original_head: str
    primary_head: str
    original_runtime: NativeForkRuntime
    clean_version: int
    expected_cp: str
    expected_matches: list[dict[str, str]]
    next_command: dict[str, Any]


@dataclass(frozen=True)
class StagedInput:
    target: Path
    moved: Path
    oracle: Path
    staged_digest: str
    original_digest: str
    args: tuple[str, ...]
    scope: dict[str, str]
    manifest: dict[str, Any]
    prepared: dict[str, Any]
    stale: dict[str, Any]
    collision: dict[str, Any]


def stage_and_reopen_inputs(tmp_path: Path) -> tuple[StockInput, StagedInput]:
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

    prepared = check_legacy_staging(
        tmp_path, target, manifest, nested_id, nested_head, record, expected_cp,
        next_command, prepare_from_staging,
    )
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
    scope = {"run_id": "run", "branch_id": nested_id, "expected_head": nested_head,
             "expected_content_hash": record.content_hash, "expected_root": root}
    stock = StockInput(
        original_head=original_head, primary_head=primary_head, original_runtime=original_runtime,
        clean_version=clean_version, expected_cp=expected_cp, expected_matches=expected_matches,
        next_command=next_command,
    )
    staged_input = StagedInput(
        target=target, moved=moved, oracle=oracle, staged_digest=staged_digest, original_digest=original_digest,
        args=args, scope=scope, manifest=manifest, prepared=prepared, stale=stale, collision=collision,
    )
    return stock, staged_input
