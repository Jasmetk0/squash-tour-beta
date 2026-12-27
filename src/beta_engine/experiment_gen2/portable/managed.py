"""Managed Admin export/import coordinator with crash-safe transaction journal & commit boundary."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from contextlib import AbstractContextManager, nullcontext
from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any, get_args

from beta_engine.domain.run_containers import normalize_run_display_name
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.experiment_gen2.managed_registry import ManagedRegistryError
from beta_engine.experiment_gen2.portable.archive_input import ArchiveSource, archive_input_digest
from beta_engine.experiment_gen2.portable.backups import (
    ImportReceiptStore,
    create_verified_safety_backup,
)
from beta_engine.experiment_gen2.portable.container import preview_dict
from beta_engine.experiment_gen2.portable.fs_utils import (
    checkpoint_before_replacement,
    require_closed_sqlite,
    sha256_file,
)
from beta_engine.experiment_gen2.portable.identity import (
    allocate_independent_copy_run_id,
    build_independent_copy_provenance,
    compare_same_run,
    read_existing_run_summary,
    resolve_import_profile_key,
    suggest_unique_name,
)
from beta_engine.experiment_gen2.portable.models import (
    DEFAULT_MAX_ARCHIVE_BYTES,
    HEX64_RE,
    SAFE_ID_RE,
    CancelCheck,
    ExportMode,
    ImportMode,
    PortableArchiveError,
    PortableArchiveManifest,
    ProgressCallback,
    check_cancelled,
    fail,
    report_progress,
)
from beta_engine.experiment_gen2.portable.process_lock import portable_storage_lock
from beta_engine.experiment_gen2.portable.staging import (
    attach_independent_copy_to_staged_db,
    verify_and_stage_l5,
)
from beta_engine.experiment_gen2.portable.standalone import (
    export_compact_snapshot,
    export_custom_archive,
    export_full_archive,
    preview_compact_snapshot,
    preview_custom_export,
    preview_full_export,
)
from beta_engine.experiment_gen2.portable.tx_journal import (
    ImportTransactionJournal,
    recover_portable_storage,
)


def _require_import_mode(mode: ImportMode) -> None:
    if mode not in get_args(ImportMode):
        fail("invalid_import_mode", "Unsupported portable import mode")


def _normalize_target_name(target_display_name: str | None, fallback: str) -> str:
    try:
        return normalize_run_display_name(target_display_name if target_display_name is not None else fallback)
    except ValueError as exc:
        raise PortableArchiveError("invalid_display_name", str(exc)) from exc


ReplacementGuard = Callable[[str], AbstractContextManager[None]]


@dataclass(frozen=True, slots=True)
class _ImportReview:
    manifest: PortableArchiveManifest
    preview: dict[str, Any]
    display_name: str
    existing_run_ids: set[str]

    def require_confirmation(self, expected: str) -> None:
        if self.preview["preview_fingerprint"] != expected:
            fail("stale_import_preview", "Import preview is stale; review the current archive and catalogue again")
        if not self.preview["can_import"]:
            first = self.preview["conflicts"][0]
            fail(first["code"], first["message"])

    def stage_copy_identity(self, mode: ImportMode, command_id: str, staging: Path) -> dict[str, Any] | None:
        provenance = self.manifest.independent_copy_provenance
        if mode == "independent_copy":
            digest = self.preview["archive_digest"]
            local_run_id = allocate_independent_copy_run_id(
                command_id=command_id,
                archive_digest=digest,
                preview_fingerprint=self.preview["preview_fingerprint"],
                existing_ids=self.existing_run_ids | {self.manifest.run_id, self.manifest.effective_sporting_run_id},
            )
            provenance = build_independent_copy_provenance(self.manifest, archive_digest=digest, local_run_id=local_run_id)
            attach_independent_copy_to_staged_db(staging, provenance)
        return provenance.model_dump(mode="json") if provenance is not None else None


def _replacement_context(mode: ImportMode, run_id: str, guard: ReplacementGuard | None) -> AbstractContextManager[None]:
    return guard(run_id) if mode == "replace_existing" and guard is not None else nullcontext()


def _require_unused_command(tx: dict[str, Any] | None) -> None:
    """Only called after the durable receipt lookup found no matching result."""
    if tx is None:
        return
    if tx["state"] in ("rolled_back", "recovered_from_backup"):
        fail("command_id_conflict", "This import was rolled back. Retry with a new command_id")
    if tx["state"] in ("staged", "committing"):
        fail("command_id_conflict", "This import command is already in progress")
    fail("storage_corrupt", "The earlier import has no usable receipt")


def _build_receipt(
    *,
    command_id: str,
    mode: ImportMode,
    preview: dict[str, Any],
    expected_preview_fingerprint: str,
    run_id: str,
    sporting_run_id: str,
    branch_id: str,
    display_name: str,
    profile_key: str | None,
    manifest: PortableArchiveManifest,
    safety_backup: dict[str, Any] | None,
    copy_prov: dict[str, Any] | None,
) -> dict[str, Any]:
    return {
        "schema_version": "gen2_portable_import_receipt.v1",
        "command_id": command_id,
        "mode": mode,
        "archive_digest": preview["archive_digest"],
        "archive_size_bytes": preview["archive_size_bytes"],
        "preview_fingerprint": expected_preview_fingerprint,
        "run_id": run_id,
        "sporting_run_id": sporting_run_id,
        "branch_id": branch_id,
        "display_name": display_name,
        "profile_key": profile_key,
        "restored_branch_ids": [b.branch_id for b in manifest.branches],
        "revision_count": manifest.revision_count,
        "safety_backup": safety_backup,
        "independent_copy_provenance": copy_prov,
    }


def _invoke_fault(fault_hook: Callable[[str], None] | None, point: str) -> None:
    if fault_hook is not None:
        fault_hook(point)


class ManagedPortableArchiveService:
    """Export/import coordinator bound to one ManagedRegistry installation."""

    def __init__(self, registry, root: Path, *, coordinator: Any = None):
        self._registry = registry
        self._root = Path(root).absolute()
        self._coordinator = coordinator
        self._receipts = ImportReceiptStore(self._root)
        self._journal = ImportTransactionJournal(self._receipts)
        self._backups = self._root / "backups"

    @property
    def journal(self) -> ImportTransactionJournal:
        return self._journal

    def recover_startup(
        self,
        *,
        active_job_dirs: frozenset[Path] = frozenset(),
        recovery_fault_hook: Callable[[str], None] | None = None,
        recover_creations: bool = False,
    ) -> dict[str, Any]:
        """Reconcile any crashed import transactions and clean stale ephemeral staging directories."""
        return recover_portable_storage(
            self._root,
            self._registry,
            self._journal,
            active_job_dirs=active_job_dirs,
            recovery_fault_hook=recovery_fault_hook,
            recover_creations=recover_creations,
        )

    def _open_run(self, run_id: str):
        found = next((r for r in self._registry.list_runs() if r.run_id == run_id), None)
        if found is None:
            fail("run_not_found", f"Managed Run {run_id!r} was not found")
        return self._registry.open(run_id, found.branch_id)

    def export_preview(
        self,
        run_id: str,
        *,
        mode: ExportMode = "full_run",
        selected_branch_ids: Sequence[str] | None = None,
        branch_id: str | None = None,
        has_live_unsaved_draft: bool = False,
        progress: ProgressCallback | None = None,
        cancel_check: CancelCheck | None = None,
    ) -> dict[str, Any]:
        opened = self._open_run(run_id)
        common = {
            "display_name": opened.run.display_name,
            "profile_key": opened.run.package_key,
            "has_live_unsaved_draft": has_live_unsaved_draft,
            "progress": progress,
            "cancel_check": cancel_check,
        }
        if mode == "full_run":
            return preview_full_export(opened.path, **common)
        if mode == "custom_branches":
            return preview_custom_export(opened.path, selected_branch_ids=selected_branch_ids or (), **common)
        if mode == "compact_snapshot":
            return preview_compact_snapshot(opened.path, branch_id=branch_id, **common)
        fail("unsupported_export_mode", f"Unsupported export mode: {mode!r}")

    def export_to_file(
        self,
        run_id: str,
        destination: Path,
        *,
        expected_branch_heads: dict[str, list[str] | tuple[str, str]],
        expected_archive_digest: str,
        mode: ExportMode = "full_run",
        selected_branch_ids: Sequence[str] | None = None,
        branch_id: str | None = None,
        has_live_unsaved_draft: bool = False,
        progress: ProgressCallback | None = None,
        cancel_check: CancelCheck | None = None,
    ) -> dict[str, Any]:
        """Stream export directly to a destination file without buffering ZIP in RAM."""
        opened = self._open_run(run_id)
        receipt, _ = self._dispatch_export(
            opened,
            destination,
            mode=mode,
            selected_branch_ids=selected_branch_ids,
            branch_id=branch_id,
            expected_branch_heads=expected_branch_heads,
            expected_archive_digest=expected_archive_digest,
            has_live_unsaved_draft=has_live_unsaved_draft,
            progress=progress,
            cancel_check=cancel_check,
        )
        return receipt

    def export_bytes(
        self,
        run_id: str,
        *,
        expected_branch_heads: dict[str, list[str] | tuple[str, str]],
        expected_archive_digest: str,
        mode: ExportMode = "full_run",
        selected_branch_ids: Sequence[str] | None = None,
        branch_id: str | None = None,
        has_live_unsaved_draft: bool = False,
    ) -> tuple[dict[str, Any], bytes]:
        opened = self._open_run(run_id)
        receipt, raw = self._dispatch_export(
            opened,
            None,
            mode=mode,
            selected_branch_ids=selected_branch_ids,
            branch_id=branch_id,
            expected_branch_heads=expected_branch_heads,
            expected_archive_digest=expected_archive_digest,
            has_live_unsaved_draft=has_live_unsaved_draft,
            progress=None,
            cancel_check=None,
        )
        assert raw is not None
        return receipt, raw

    def _dispatch_export(
        self,
        opened: Any,
        destination: Path | None,
        *,
        mode: ExportMode,
        selected_branch_ids: Sequence[str] | None,
        branch_id: str | None,
        expected_branch_heads: dict[str, list[str] | tuple[str, str]],
        expected_archive_digest: str,
        has_live_unsaved_draft: bool,
        progress: ProgressCallback | None,
        cancel_check: CancelCheck | None,
    ) -> tuple[dict[str, Any], bytes | None]:
        common = {
            "expected_branch_heads": expected_branch_heads,
            "expected_archive_digest": expected_archive_digest,
            "display_name": opened.run.display_name,
            "profile_key": opened.run.package_key,
            "has_live_unsaved_draft": has_live_unsaved_draft,
            "progress": progress,
            "cancel_check": cancel_check,
        }
        if mode == "full_run":
            return export_full_archive(opened.path, destination, **common)
        if mode == "custom_branches":
            return export_custom_archive(
                opened.path, destination, selected_branch_ids=selected_branch_ids or (), **common
            )
        if mode == "compact_snapshot":
            return export_compact_snapshot(opened.path, destination, branch_id=branch_id, **common)
        fail("unsupported_export_mode", f"Unsupported export mode: {mode!r}")

    def _read_existing_with_lease(self, existing_same_id: Any) -> dict[str, Any]:
        run_id = existing_same_id.run_id
        lease = (
            self._coordinator.read_lease(run_id, f"imp-preview-{id(existing_same_id)}")
            if self._coordinator is not None else nullcontext()
        )
        with lease:
            opened = self._registry.open(run_id, existing_same_id.branch_id)
            return read_existing_run_summary(opened.path, opened.sporting_run_id)

    def _check_same_run_conflicts(
        self,
        existing_same_id: Any | None,
        manifest: PortableArchiveManifest,
        staging_sqlite: Path,
        mode: ImportMode,
    ) -> tuple[list[dict[str, Any]], dict[str, Any] | None]:
        if existing_same_id is None:
            if mode == "replace_existing":
                return (
                    [{"code": "replace_target_not_found", "message": "No existing local career with this run_id was found to replace"}],
                    None,
                )
            return [], None

        existing_summary = self._read_existing_with_lease(existing_same_id)
        same_run_diff = compare_same_run(existing_same_id.display_name, existing_summary, manifest, staging_sqlite)
        conflicts: list[dict[str, Any]] = []
        if mode == "new":
            conflicts.append(
                {
                    "code": "same_run_id",
                    "message": "A local career with this run_id already exists; choose Independent Copy or explicit Replace Existing",
                }
            )
        elif mode == "replace_existing" and existing_summary["has_unsaved_draft"]:
            conflicts.append(
                {
                    "code": "target_has_unsaved_changes",
                    "message": "Save or discard unsaved Working Draft changes on the existing local career before replacing it",
                }
            )
        return conflicts, same_run_diff

    def _check_name_conflict(
        self,
        existing_runs: Sequence[Any],
        manifest: PortableArchiveManifest,
        mode: ImportMode,
        chosen_name: str,
    ) -> tuple[dict[str, Any] | None, str | None]:
        existing_names = (
            {r.display_name for r in existing_runs}
            if mode == "independent_copy"
            else {r.display_name for r in existing_runs if r.run_id != manifest.run_id}
        )
        if chosen_name not in existing_names:
            return None, None
        label = "Copy" if mode == "independent_copy" else "Imported"
        suggested = suggest_unique_name(manifest.display_name, existing_names | {chosen_name}, label=label)
        conflict = {
            "code": "display_name_conflict",
            "message": f"Display name {chosen_name!r} is already used by another local career",
            "suggested_display_name": suggested,
        }
        return conflict, suggested

    def _evaluate_conflicts(
        self,
        manifest: PortableArchiveManifest,
        staging_sqlite: Path,
        *,
        mode: ImportMode,
        chosen_name: str,
    ) -> tuple[list[dict[str, Any]], dict[str, Any] | None, str | None, set[str]]:
        existing_runs = self._registry.list_runs()
        existing_ids = {r.run_id for r in existing_runs}
        existing_same_id = next((r for r in existing_runs if r.run_id == manifest.run_id), None)
        conflicts, same_run_diff = self._check_same_run_conflicts(existing_same_id, manifest, staging_sqlite, mode)
        name_conflict, suggested_name = self._check_name_conflict(existing_runs, manifest, mode, chosen_name)
        if name_conflict is not None:
            conflicts.append(name_conflict)
        return conflicts, same_run_diff, suggested_name, existing_ids

    def _evaluate_import(
        self,
        archive_source: ArchiveSource,
        staging_sqlite: Path,
        *,
        mode: ImportMode,
        target_display_name: str | None,
        max_archive_bytes: int,
        progress: ProgressCallback | None = None,
        cancel_check: CancelCheck | None = None,
    ) -> _ImportReview:
        manifest, archive_digest, size = verify_and_stage_l5(
            archive_source,
            staging_sqlite,
            max_archive_bytes=max_archive_bytes,
            progress=progress,
            cancel_check=cancel_check,
        )
        base_preview = preview_dict(manifest, archive_digest=archive_digest, archive_size_bytes=size)
        chosen_name = _normalize_target_name(target_display_name, manifest.display_name)
        conflicts, same_run_diff, suggested_name, existing_ids = self._evaluate_conflicts(
            manifest,
            staging_sqlite,
            mode=mode,
            chosen_name=chosen_name,
        )
        can_import = not conflicts
        preview_fp = canonical_hash(
            [
                "gen2_portable_import_preview.v1",
                archive_digest,
                mode,
                chosen_name,
                same_run_diff["local_branch_heads"] if same_run_diff else None,
                can_import,
            ]
        )
        payload = {
            **base_preview,
            "mode": mode,
            "target_display_name": chosen_name,
            "suggested_display_name": suggested_name,
            "conflicts": conflicts,
            "same_run_diff": same_run_diff,
            "can_import": can_import,
            "preview_fingerprint": preview_fp,
        }
        return _ImportReview(manifest, payload, chosen_name, existing_ids)

    def import_preview(
        self,
        archive_source: ArchiveSource,
        *,
        mode: ImportMode = "new",
        target_display_name: str | None = None,
        max_archive_bytes: int = DEFAULT_MAX_ARCHIVE_BYTES,
        progress: ProgressCallback | None = None,
        cancel_check: CancelCheck | None = None,
    ) -> dict[str, Any]:
        _require_import_mode(mode)
        with TemporaryDirectory(prefix="squash-gen2-imp-preview-") as temp:
            review = self._evaluate_import(
                archive_source,
                Path(temp) / "staged.sqlite",
                mode=mode,
                target_display_name=target_display_name,
                max_archive_bytes=max_archive_bytes,
                progress=progress,
                cancel_check=cancel_check,
            )
        return review.preview

    def _commit_new_or_copy(
        self,
        manifest: PortableArchiveManifest,
        preview: dict[str, Any],
        staging: Path,
        *,
        command_id: str,
        expected_preview_fingerprint: str,
        mode: ImportMode,
        chosen_name: str,
        profile_key: str | None,
        copy_prov: dict[str, Any] | None,
        fault_hook: Callable[[str], None] | None,
    ) -> dict[str, Any]:
        _clean_name, staged_abs, verified = self._registry._prepare_staged_import(
            name=chosen_name, package_key=profile_key, staged_path=staging
        )
        if any(run.run_id == verified.run_id for run in self._registry.list_runs()):
            fail("same_run_id", "A concurrent import already registered this Run")
        staged_sha = sha256_file(staged_abs)[1]
        reg_cmd = f"import-{command_id}"
        _invoke_fault(fault_hook, "before_journal")
        storage_id, home, already = self._registry.reserve_imported_storage(
            command_id=reg_cmd,
            name=chosen_name,
            package_key=profile_key,
            review_fingerprint=verified.review_fingerprint,
        )
        planned = _build_receipt(
            command_id=command_id,
            mode=mode,
            preview=preview,
            expected_preview_fingerprint=expected_preview_fingerprint,
            run_id=verified.run_id,
            sporting_run_id=manifest.effective_sporting_run_id,
            branch_id=verified.branch_id,
            display_name=chosen_name,
            profile_key=profile_key,
            manifest=manifest,
            safety_backup=None,
            copy_prov=copy_prov,
        )
        self._journal.begin_commit(
            command_id=command_id,
            mode=mode,
            archive_digest=preview["archive_digest"],
            preview_fingerprint=expected_preview_fingerprint,
            target_run_id=verified.run_id,
            sporting_run_id=manifest.effective_sporting_run_id,
            target_branch_id=verified.branch_id,
            target_display_name=chosen_name,
            package_key=profile_key,
            staged_dir=staging.parent,
            staged_sha256=staged_sha,
            registry_command_id=reg_cmd,
            target_storage_id=storage_id,
            planned_receipt=planned,
        )
        _invoke_fault(fault_hook, "after_journal_before_swap")
        swap_hook = (lambda: _invoke_fault(fault_hook, "after_swap_before_catalogue_commit")) if fault_hook else None
        try:
            if already is None:
                self._registry.publish_reserved_import(
                    command_id=reg_cmd, staged_path=staged_abs, expected_run_id=verified.run_id,
                    after_file_swap=swap_hook,
                )
        except BaseException:
            # Roll back unpublished reservation ONLY if career.sqlite was never swapped to disk.
            if not (home / "career.sqlite").is_file():
                try:
                    self._registry.cancel(reg_cmd)
                except ManagedRegistryError:
                    pass
                self._journal.mark_terminal(command_id, "rolled_back", note="aborted_before_swap")
            raise
        _invoke_fault(fault_hook, "after_catalogue_before_receipt")
        self._journal.finalize_committed(
            command_id=command_id,
            archive_digest=preview["archive_digest"],
            preview_fingerprint=expected_preview_fingerprint,
            mode=mode,
            target_display_name=chosen_name,
            receipt=planned,
        )
        return planned

    def _commit_replace_existing(
        self,
        manifest: PortableArchiveManifest,
        preview: dict[str, Any],
        staging: Path,
        *,
        command_id: str,
        expected_preview_fingerprint: str,
        chosen_name: str,
        profile_key: str | None,
        before_replace: Callable[[str], None] | None,
        fault_hook: Callable[[str], None] | None,
    ) -> dict[str, Any]:
        if before_replace is not None:
            before_replace(manifest.run_id)
        _clean_name, staged_abs, verified = self._registry._prepare_staged_import(
            name=chosen_name, package_key=profile_key, staged_path=staging, expected_run_id=manifest.run_id
        )
        staged_sha = sha256_file(staged_abs)[1]
        storage_info = self._registry.get_ready_storage_info(manifest.run_id)
        existing_path = Path(str(storage_info["path"]))
        checkpoint_before_replacement(existing_path)
        expected_local_heads = preview["same_run_diff"]["local_branch_heads"]

        live_summary = read_existing_run_summary(existing_path, manifest.effective_sporting_run_id)
        if live_summary["has_unsaved_draft"]:
            fail("target_has_unsaved_changes", "Existing local career acquired unsaved changes; aborting replace")
        live_heads = {
            bid: [row["head_revision_id"], row["head_root"]] for bid, row in live_summary["branches"].items()
        }
        if live_heads != expected_local_heads:
            fail("stale_import_preview", "Existing local career HEAD changed before replace; review again")

        _invoke_fault(fault_hook, "before_journal")
        previous_sha = sha256_file(existing_path)[1]
        safety_backup = create_verified_safety_backup(
            self._backups,
            existing_path,
            run_id=manifest.run_id,
            display_name=str(storage_info["display_name"]),
            branch_heads=live_heads,
            command_id=command_id,
        )
        planned = _build_receipt(
            command_id=command_id,
            mode="replace_existing",
            preview=preview,
            expected_preview_fingerprint=expected_preview_fingerprint,
            run_id=verified.run_id,
            sporting_run_id=manifest.effective_sporting_run_id,
            branch_id=verified.branch_id,
            display_name=chosen_name,
            profile_key=profile_key,
            manifest=manifest,
            safety_backup=safety_backup,
            copy_prov=None,
        )
        self._journal.begin_commit(
            command_id=command_id,
            mode="replace_existing",
            archive_digest=preview["archive_digest"],
            preview_fingerprint=expected_preview_fingerprint,
            target_run_id=verified.run_id,
            sporting_run_id=manifest.effective_sporting_run_id,
            target_branch_id=verified.branch_id,
            target_display_name=chosen_name,
            package_key=profile_key,
            staged_dir=staging.parent,
            staged_sha256=staged_sha,
            registry_command_id=None,
            target_storage_id=str(storage_info["storage_id"]),
            previous_sha256=previous_sha,
            previous_display_name=str(storage_info["display_name"]),
            previous_package_key=(
                str(storage_info["package_key"]) if storage_info["package_key"] is not None else None
            ),
            safety_backup=safety_backup,
            planned_receipt=planned,
        )
        _invoke_fault(fault_hook, "after_journal_before_swap")

        def verify_unchanged_before_swap(dest_path: Path, _existing_name: str) -> None:
            require_closed_sqlite(dest_path)
            if sha256_file(dest_path)[1] != previous_sha:
                fail("stale_import_preview", "Existing local career changed after safety backup; aborting replace")

        swap_hook = (lambda: _invoke_fault(fault_hook, "after_swap_before_catalogue_commit")) if fault_hook else None
        try:
            self._registry.replace_imported(
                run_id=manifest.run_id,
                name=chosen_name,
                package_key=profile_key,
                staged_path=staged_abs,
                before_swap=verify_unchanged_before_swap,
                after_file_swap=swap_hook,
            )
        except BaseException:
            if existing_path.is_file() and sha256_file(existing_path)[1] == previous_sha:
                self._journal.mark_terminal(command_id, "rolled_back", note="replace_aborted_before_swap")
            raise
        _invoke_fault(fault_hook, "after_catalogue_before_receipt")
        self._journal.finalize_committed(
            command_id=command_id,
            archive_digest=preview["archive_digest"],
            preview_fingerprint=expected_preview_fingerprint,
            mode="replace_existing",
            target_display_name=chosen_name,
            receipt=planned,
        )
        return planned

    def _reconcile_if_pending(
        self,
        command_id: str,
        *,
        read_digest: Callable[[], str],
        fingerprint: str,
        mode: ImportMode,
        target_name: str | None,
        replacement_guard: ReplacementGuard | None,
    ) -> dict[str, Any] | None:
        tx = self._journal.get_by_command(command_id)
        if tx is None:
            return None
        if tx["state"] == "needs_attention":
            fail("storage_corrupt", "The earlier import needs recovery attention")
        if tx["state"] not in ("staged", "committing"):
            return tx
        if (tx["preview_fingerprint"], tx["mode"]) != (fingerprint, mode) or (
            target_name is not None and tx["target_display_name"] != target_name
        ) or tx["archive_digest"] != read_digest():
            fail("command_id_conflict", "Import command_id was already used with different inputs")
        with _replacement_context(mode, tx["target_run_id"], replacement_guard):
            report = recover_portable_storage(self._root, self._registry, self._journal, retry_command_id=command_id)
        if report["needs_attention"]:
            issue = report["needs_attention"][0]
            fail(issue.get("code", "storage_corrupt"), "The earlier import could not be reconciled")
        return self._journal.get_by_command(command_id)

    def import_confirm(
        self,
        archive_source: ArchiveSource,
        *,
        command_id: str,
        expected_preview_fingerprint: str,
        explicit_confirmation: bool,
        mode: ImportMode = "new",
        target_display_name: str | None = None,
        before_replace: Callable[[str], None] | None = None,
        enter_commit: Callable[[], bool] | None = None,
        fault_hook: Callable[[str], None] | None = None,
        replacement_guard: ReplacementGuard | None = None,
        max_archive_bytes: int = DEFAULT_MAX_ARCHIVE_BYTES,
        progress: ProgressCallback | None = None,
        cancel_check: CancelCheck | None = None,
    ) -> dict[str, Any]:
        _require_import_mode(mode)
        if explicit_confirmation is not True:
            fail("confirmation_required", "Import requires explicit confirmation")
        if SAFE_ID_RE.fullmatch(command_id) is None:
            fail("invalid_command_id", "Invalid import command_id")
        if HEX64_RE.fullmatch(expected_preview_fingerprint) is None:
            fail("invalid_preview_fingerprint", "Invalid expected_preview_fingerprint")

        norm_target = _normalize_target_name(target_display_name, "") if target_display_name is not None else None

        def read_digest() -> str:
            return archive_input_digest(archive_source, max_archive_bytes)

        previous_tx = self._reconcile_if_pending(
            command_id, read_digest=read_digest, fingerprint=expected_preview_fingerprint,
            mode=mode, target_name=norm_target, replacement_guard=replacement_guard,
        )
        if prior := self._receipts.lookup(
            command_id=command_id,
            archive_digest=read_digest,
            preview_fingerprint=expected_preview_fingerprint,
            mode=mode,
            target_display_name=norm_target,
        ):
            return prior
        _require_unused_command(previous_tx)

        with TemporaryDirectory(prefix=".gen2-imp-confirm-", dir=self._root) as temp:
            staging = Path(temp) / "staged.sqlite"
            review = self._evaluate_import(
                archive_source,
                staging,
                mode=mode,
                target_display_name=target_display_name,
                max_archive_bytes=max_archive_bytes,
                progress=progress,
                cancel_check=cancel_check,
            )
            manifest, preview, chosen_name = review.manifest, review.preview, review.display_name
            if prior := self._receipts.lookup(
                command_id=command_id,
                archive_digest=preview["archive_digest"],
                preview_fingerprint=expected_preview_fingerprint,
                mode=mode,
                target_display_name=chosen_name,
            ):
                return prior

            review.require_confirmation(expected_preview_fingerprint)
            copy_prov_dict = review.stage_copy_identity(mode, command_id, staging)

            profile_key = resolve_import_profile_key(
                manifest, chosen_name, is_independent_copy=mode == "independent_copy"
            )
            check_cancelled(cancel_check)
            if enter_commit is not None and not enter_commit():
                fail("operation_cancelled", "Archive operation was cancelled before commit boundary")
            report_progress(progress, "committing", 0, 1)
            with _replacement_context(mode, manifest.run_id, replacement_guard), portable_storage_lock(self._root):
                if prior := self._receipts.lookup(
                    command_id=command_id,
                    archive_digest=preview["archive_digest"],
                    preview_fingerprint=expected_preview_fingerprint,
                    mode=mode,
                    target_display_name=chosen_name,
                ):
                    return prior
                _require_unused_command(self._journal.get_by_command(command_id))
                if mode == "replace_existing":
                    receipt = self._commit_replace_existing(
                        manifest,
                        preview,
                        staging,
                        command_id=command_id,
                        expected_preview_fingerprint=expected_preview_fingerprint,
                        chosen_name=chosen_name,
                        profile_key=profile_key,
                        before_replace=before_replace,
                        fault_hook=fault_hook,
                    )
                else:
                    receipt = self._commit_new_or_copy(
                        manifest,
                        preview,
                        staging,
                        command_id=command_id,
                        expected_preview_fingerprint=expected_preview_fingerprint,
                        mode=mode,
                        chosen_name=chosen_name,
                        profile_key=profile_key,
                        copy_prov=copy_prov_dict,
                        fault_hook=fault_hook,
                    )
            report_progress(progress, "committing", 1, 1)
            return receipt
