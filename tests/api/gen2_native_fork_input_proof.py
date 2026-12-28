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
from beta_engine.experiment_gen2.ledger import u_text
from beta_engine.experiment_gen2.native_fork_staging import (
    _restore_scope,
    open_staged_fork,
    prepare_staged_next_match,
)
from beta_engine.infrastructure.db.native_fork_runtime_state import (
    NativeForkRuntime,
    load_runtime,
    native_read_proof_scope,
)
from tests.api.gen2_native_fork_staging_checks import (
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

    def assert_unchanged(self):
        assert _digest(self.target) == self.staged_digest
        assert _digest(self.moved) == self.original_digest


class _ColdForkInputProof:
    """Create a nested stock fork and prove the staged bundle can be opened independently."""

    def __init__(self, tmp_path: Path):
        self.tmp_path = tmp_path

    def seed_stock_history(self):
        self.source, self.target, self.rejected, self.corrupt = (self.tmp_path / name for name in (
            "source.sqlite", "staged.sqlite", "rejected.sqlite", "corrupt.sqlite"))
        with ApiServer(database_url=f"sqlite:///{self.source}") as stock:
            repo = ready(stock, 52, population=8)
            execute(stock, command(inspect(stock), "next-match", name="original-partial"))
            self.original_head = save_tour(stock)["revision_id"]
            primary = fork(stock, self.original_head, name="Primary alternative")
            self.primary_id = primary["branch_id"]
            primary_tour = Tour(stock, self.primary_id)
            primary_tour.execute("next-match", "primary-match")
            self.primary_head = primary_tour.save()["revision_id"]
            nested = fork(stock, self.primary_head, branch=self.primary_id, name="Nested alternative")
            self.nested_id = nested["branch_id"]
            nested_tour = Tour(stock, self.nested_id)
            nested_tour.execute("next-match", "nested-match")
            self.nested_head = nested_tour.save()["revision_id"]
            # Advance both ancestors after the nested fork's historic source was bound.
            primary_tour.execute("next-slot", "primary-later")
            self.primary_later = primary_tour.save()["revision_id"]
            execute(stock, command(inspect(stock), "next-slot", name="original-later"))
            self.original_later = save_tour(stock)["revision_id"]
            self.record = repo.get_branch_saved_revision(revision_id=self.nested_head)
            self.original_runtime = load_runtime(self.record.payload)
            clean_view = nested_tour.view()
            assert clean_view["saved_head_revision_id"] == self.nested_head and clean_view["saved"]
            self.clean_version = clean_view["draft_version"]
            assert self.clean_version > 0
            self.next_command = command(clean_view, "next-match", name="staged-next-match")
            with repo._session_factory() as session, native_read_proof_scope():
                cp = source_inputs(self.record, repo, session).checkpoint
                self.expected_matches = [{"match_id": m.match_id, "branch_id": m.branch_id,
                                     "content_hash": canonical_hash(m.model_dump(mode="json"))}
                                    for m in cp.played_continuations]
                self.expected_cp = cp.fingerprint
            assert [m["branch_id"] for m in self.expected_matches] == ["branch", self.primary_id, self.nested_id]

        # Release the stopped stock server's pooled SQLite handles before moving its file.
        repo._engine.dispose()

    def check_physical_bundle(self):
        self.original_digest = _digest(self.source)
        self.args = ("--run", "run", "--branch", self.nested_id, "--saved-head", self.nested_head,
                "--source-content-hash", self.record.content_hash)
        denied = run_cli("stage-fork-inputs", self.source, self.rejected, *self.args[:-1], "0" * 64, check=False)
        assert denied.returncode != 0 and not self.rejected.exists()
        staged = json.loads(run_cli("stage-fork-inputs", self.source, self.target, *self.args).stdout)
        assert staged["playable"] is False and staged["match_count"] == 3
        assert staged["head"] == self.nested_head and _digest(self.source) == self.original_digest
        assert staged["schema_version"] == "g2.l5.stock_native_fork_inputs.v3"
        assert staged["clean_draft_version"] == self.clean_version
        self.root = staged["root"]
        # No normal runtime pointer may be mounted by check_store.
        with pytest.raises(ValueError, match="does not own"):
            check_store(self.target, "run", self.nested_id)
        stat = self.target.stat()
        with closing(L5Store.inspection_reader(str(self.target), "run", (stat.st_dev, stat.st_ino))) as store:
            self.manifest = store.get_json(self.root)
            assert self.manifest["clean_draft_version"] == self.clean_version
            assert {self.original_head, self.primary_head, self.nested_head} <= set(self.manifest["records"])
            assert self.original_later not in self.manifest["records"] and self.primary_later not in self.manifest["records"]
            self.original_digest_ref = self.manifest["records"][self.original_head]
            head_ref = store.get_json(self.manifest["records"][self.nested_head])
            root_ref = store.get_json(self.manifest["records"][self.manifest["dependencies"]["root_saved_revision_id"]])
            # Exact native baseline shared physically as one content-addressed blob;
            # new target journal/slots are stored separately from that immutable root.
            head_parts = head_ref["content"]["native_fork_runtime"]["parts"]
            root_parts = root_ref["content"]["native_fork_runtime"]["parts"]
            assert head_parts[0] == root_parts[0] and head_parts[0]["kind"] == "sub"
            assert head_parts[6]["kind"] == "seq" and len(head_parts[6]["elements"]) == 1
            assert not root_parts[6]["elements"]
            assert store.db.execute("SELECT COUNT(*) FROM l5_branches").fetchone() == (0,)

    def reopen_without_source(self):
        # Move the synthetic original away before a fresh-process inspection.
        # No original stock DB path is passed or retained in the staging root.
        # The independent oracle is a disposable stock copy captured BEFORE
        # executing the new command. Neither staged preparation nor oracle
        # execution changes the original generated stock checkpoint.
        self.oracle = self.tmp_path / "stock-oracle.sqlite"
        with closing(sqlite3.connect(self.source.resolve().as_uri() + "?mode=ro", uri=True)) as src, \
                closing(sqlite3.connect(self.oracle)) as dst:
            src.backup(dst)
        self.moved = self.source.with_name("source-independent-copy.sqlite")
        self.source.rename(self.moved)
        self.staged_digest = _digest(self.target)
        observed = json.loads(run_cli("inspect-fork-inputs", self.target, *self.args, "--root", self.root).stdout)
        assert observed == {"playable": False, "checkpoint_fingerprint": self.expected_cp,
                            "matches": self.expected_matches}
        assert _digest(self.target) == self.staged_digest and _digest(self.moved) == self.original_digest
        # Delete one actual source envelope blob from a separate disposable copy.
        # The externally pinned root is intact; the required historical source is not.
        shutil.copyfile(self.target, self.corrupt)
        with closing(sqlite3.connect(self.corrupt)) as db:
            db.execute("DELETE FROM l5_blobs WHERE digest=?", (self.original_digest_ref,))
            db.commit()
        assert run_cli("inspect-fork-inputs", self.corrupt, *self.args, "--root", self.root, check=False).returncode != 0
        assert run_cli("inspect-fork-inputs", self.target, *self.args, "--root", "f" * 64, check=False).returncode != 0
        assert run_cli("inspect-fork-inputs", self.target, *self.args[:-1], "0" * 64,
                       "--root", self.root, check=False).returncode != 0
        foreign = ("--run", "run", "--branch", self.primary_id, "--saved-head", self.nested_head,
                   "--source-content-hash", self.record.content_hash)
        assert run_cli("inspect-fork-inputs", self.target, *foreign, "--root", self.root, check=False).returncode != 0
        assert _digest(self.target) == self.staged_digest and _digest(self.moved) == self.original_digest
        print("GEN2_NATIVE_FORK_INPUTS_PASS", len(self.expected_matches), len(self.manifest["records"]), flush=True)

    def check_legacy_staging(self, prepare_from_staging):
        # Reconstruct the prior input-only manifest shape on a separate synthetic
        # copy. Old v1 staging remains readable but cannot invent a draft version.
        legacy = self.tmp_path / "legacy-v1-inputs.sqlite"
        shutil.copyfile(self.target, legacy)
        with closing(L5Store(legacy, run_id="run")) as store:
            legacy_manifest = {k: v for k, v in self.manifest.items() if k not in {"clean_draft_version", "restore_scope"}}
            legacy_manifest["schema_version"] = "g2.l5.stock_native_fork_inputs.v1"
            legacy_root = store.put_blob(u_text(legacy_manifest))
        legacy_scope = {"run_id": "run", "branch_id": self.nested_id, "expected_head": self.nested_head,
                        "expected_content_hash": self.record.content_hash, "expected_root": legacy_root}
        assert open_staged_fork(legacy, **legacy_scope).fingerprint == self.expected_cp
        with pytest.raises(ValueError, match="anchored clean draft version v2"):
            prepare_staged_next_match(legacy, json.dumps(self.next_command), **legacy_scope)

        prepared = prepare_from_staging(self.next_command)
        # Old v2 bundles still support exactly the previous preparation behavior,
        # but cannot claim the actual stock draft identity required for Restore.
        legacy_v2 = self.tmp_path / "legacy-v2-inputs.sqlite"
        shutil.copyfile(self.target, legacy_v2)
        with closing(L5Store(legacy_v2, run_id="run")) as store:
            v2_manifest = {k: v for k, v in self.manifest.items() if k != "restore_scope"}
            v2_manifest["schema_version"] = "g2.l5.stock_native_fork_inputs.v2"
            v2_root = store.put_blob(u_text(v2_manifest))
        assert prepare_staged_next_match(legacy_v2, json.dumps(self.next_command),
                                         **{**legacy_scope, "expected_root": v2_root}) == prepared
        with pytest.raises(ValueError, match="anchored stock draft identity v3"):
            _restore_scope(self.record, v2_manifest)
        return prepared

    def prepare_next_match(self):
        def prepare_from_staging(cmd, *, check=True):
            request_file = self.tmp_path / "prepared-command.json"
            request_file.write_text(json.dumps(cmd), encoding="utf-8")
            return read_private_cli("prepare-staged-fork", self.target, *self.args, "--root", self.root,
                           "--command-file", request_file, check=check)

        prepared = self.check_legacy_staging(prepare_from_staging)
        assert prepared["playable"] is False and prepared["persisted"] is False
        assert prepared["clean_draft_version"] == self.clean_version
        assert prepared["matches"][:-1] == self.expected_matches
        assert prepared["matches"][-1]["branch_id"] == self.nested_id
        assert len(prepared["matches"]) == 4
        stale = dict(self.next_command, expected_tour_fingerprint="0" * 64)
        denied_stale = prepare_from_staging(stale, check=False)
        assert denied_stale.returncode != 0 and "Source HEAD or sporting/Tour input changed" in denied_stale.stderr
        collision = dict(self.next_command, command_id="original-partial")
        denied_collision = prepare_from_staging(collision, check=False)
        assert denied_collision.returncode != 0 and "Command ID collides with existing sporting history" in denied_collision.stderr
        assert _digest(self.target) == self.staged_digest and _digest(self.moved) == self.original_digest
        scope = {"run_id": "run", "branch_id": self.nested_id, "expected_head": self.nested_head,
                 "expected_content_hash": self.record.content_hash, "expected_root": self.root}
        stock = StockInput(
            original_head=self.original_head, primary_head=self.primary_head, original_runtime=self.original_runtime,
            clean_version=self.clean_version, expected_cp=self.expected_cp, expected_matches=self.expected_matches,
            next_command=self.next_command,
        )
        staged_input = StagedInput(
            target=self.target, moved=self.moved, oracle=self.oracle, staged_digest=self.staged_digest, original_digest=self.original_digest,
            args=self.args, scope=scope, manifest=self.manifest, prepared=prepared, stale=stale, collision=collision,
        )
        return stock, staged_input


def stage_and_reopen_inputs(tmp_path: Path) -> tuple[StockInput, StagedInput]:
    proof = _ColdForkInputProof(tmp_path)
    proof.seed_stock_history()
    proof.check_physical_bundle()
    proof.reopen_without_source()
    return proof.prepare_next_match()
