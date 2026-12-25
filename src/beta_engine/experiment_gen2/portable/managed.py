"""Managed Admin export/import coordinator supporting Full, Custom, Compact, replace & independent_copy."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

from beta_engine.domain.run_containers import normalize_run_display_name
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.experiment_gen2.portable.backups import (
    ImportReceiptStore,
    create_verified_safety_backup,
)
from beta_engine.experiment_gen2.portable.container import preview_dict
from beta_engine.experiment_gen2.portable.fs_utils import sha256_bytes, sha256_file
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


def _normalize_target_name(target_display_name: str | None, fallback: str) -> str:
    try:
        return normalize_run_display_name(target_display_name if target_display_name is not None else fallback)
    except ValueError as exc:
        raise PortableArchiveError("invalid_display_name", str(exc)) from exc


def _fast_archive_digest(archive_source: Path | bytes) -> str:
    if isinstance(archive_source, Path):
        return sha256_file(archive_source.resolve(strict=True))[1]
    return sha256_bytes(archive_source)


class ManagedPortableArchiveService:
    """Export/import coordinator bound to one ManagedRegistry installation."""

    def __init__(self, registry, root: Path):
        self._registry = registry
        self._root = Path(root).absolute()
        self._receipts = ImportReceiptStore(self._root)
        self._backups = self._root / "backups"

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

        conflicts: list[dict[str, Any]] = []
        same_run_diff: dict[str, Any] | None = None
        if existing_same_id is not None:
            opened_existing = self._registry.open(existing_same_id.run_id, existing_same_id.branch_id)
            existing_summary = read_existing_run_summary(opened_existing.path, opened_existing.sporting_run_id)
            same_run_diff = compare_same_run(
                existing_same_id.display_name, existing_summary, manifest, staging_sqlite
            )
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
        elif mode == "replace_existing":
            conflicts.append(
                {
                    "code": "replace_target_not_found",
                    "message": "No existing local career with this run_id was found to replace",
                }
            )

        # For independent_copy, ALL existing local display names are forbidden (including the original's name!).
        existing_names = (
            {r.display_name for r in existing_runs}
            if mode == "independent_copy"
            else {r.display_name for r in existing_runs if r.run_id != manifest.run_id}
        )
        suggested_name: str | None = None
        if chosen_name in existing_names:
            label = "Copy" if mode == "independent_copy" else "Imported"
            suggested_name = suggest_unique_name(manifest.display_name, existing_names | {chosen_name}, label=label)
            conflicts.append(
                {
                    "code": "display_name_conflict",
                    "message": f"Display name {chosen_name!r} is already used by another local career",
                    "suggested_display_name": suggested_name,
                }
            )
        return conflicts, same_run_diff, suggested_name, existing_ids

    def _evaluate_import(
        self,
        archive_source: Path | bytes,
        staging_sqlite: Path,
        *,
        mode: ImportMode,
        target_display_name: str | None,
        max_archive_bytes: int,
        progress: ProgressCallback | None = None,
        cancel_check: CancelCheck | None = None,
    ) -> tuple[PortableArchiveManifest, dict[str, Any], str, set[str]]:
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
            manifest, staging_sqlite, mode=mode, chosen_name=chosen_name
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
        return manifest, payload, chosen_name, existing_ids

    def import_preview(
        self,
        archive_source: Path | bytes,
        *,
        mode: ImportMode = "new",
        target_display_name: str | None = None,
        max_archive_bytes: int = DEFAULT_MAX_ARCHIVE_BYTES,
        progress: ProgressCallback | None = None,
        cancel_check: CancelCheck | None = None,
    ) -> dict[str, Any]:
        with TemporaryDirectory(prefix="squash-gen2-imp-preview-") as temp:
            _, preview, _, _ = self._evaluate_import(
                archive_source,
                Path(temp) / "staged.sqlite",
                mode=mode,
                target_display_name=target_display_name,
                max_archive_bytes=max_archive_bytes,
                progress=progress,
                cancel_check=cancel_check,
            )
        return preview

    def _publish_staged(
        self,
        manifest: PortableArchiveManifest,
        preview: dict[str, Any],
        staging: Path,
        *,
        command_id: str,
        expected_preview_fingerprint: str,
        mode: ImportMode,
        chosen_name: str,
        existing_ids: set[str],
        before_replace: Callable[[str], None] | None,
    ) -> tuple[Any, dict[str, Any] | None, dict[str, Any] | None]:
        profile_key = resolve_import_profile_key(manifest, chosen_name, is_independent_copy=mode == "independent_copy")
        if mode == "new":
            registered = self._registry.register_imported(
                command_id=f"import-{command_id}", name=chosen_name, package_key=profile_key, staged_path=staging
            )
            prov = manifest.independent_copy_provenance
            return registered, None, (prov.model_dump(mode="json") if prov else None)

        if mode == "independent_copy":
            new_local_id = allocate_independent_copy_run_id(
                command_id=command_id,
                archive_digest=preview["archive_digest"],
                preview_fingerprint=expected_preview_fingerprint,
                existing_ids=existing_ids | {manifest.run_id, manifest.effective_sporting_run_id},
            )
            provenance = build_independent_copy_provenance(
                manifest, archive_digest=preview["archive_digest"], local_run_id=new_local_id
            )
            attach_independent_copy_to_staged_db(staging, provenance)
            registered = self._registry.register_imported(
                command_id=f"import-{command_id}", name=chosen_name, package_key=profile_key, staged_path=staging
            )
            return registered, None, provenance.model_dump(mode="json")

        if before_replace is not None:
            before_replace(manifest.run_id)
        expected_local_heads = preview["same_run_diff"]["local_branch_heads"]
        safety_backup: dict[str, Any] | None = None

        def create_backup(existing_path: Path, existing_name: str) -> None:
            nonlocal safety_backup
            live_summary = read_existing_run_summary(existing_path, manifest.effective_sporting_run_id)
            if live_summary["has_unsaved_draft"]:
                fail("target_has_unsaved_changes", "Existing local career acquired unsaved changes; aborting replace")
            live_heads = {
                bid: [row["head_revision_id"], row["head_root"]] for bid, row in live_summary["branches"].items()
            }
            if live_heads != expected_local_heads:
                fail("stale_import_preview", "Existing local career HEAD changed before replace; review again")
            safety_backup = create_verified_safety_backup(
                self._backups,
                existing_path,
                run_id=manifest.run_id,
                display_name=existing_name,
                branch_heads=live_heads,
                command_id=command_id,
            )

        registered = self._registry.replace_imported(
            run_id=manifest.run_id,
            name=chosen_name,
            package_key=profile_key,
            staged_path=staging,
            before_swap=create_backup,
        )
        return registered, safety_backup, None

    def import_confirm(
        self,
        archive_source: Path | bytes,
        *,
        command_id: str,
        expected_preview_fingerprint: str,
        explicit_confirmation: bool,
        mode: ImportMode = "new",
        target_display_name: str | None = None,
        before_replace: Callable[[str], None] | None = None,
        max_archive_bytes: int = DEFAULT_MAX_ARCHIVE_BYTES,
        progress: ProgressCallback | None = None,
        cancel_check: CancelCheck | None = None,
    ) -> dict[str, Any]:
        if not explicit_confirmation:
            fail("confirmation_required", "Import requires explicit confirmation")
        if SAFE_ID_RE.fullmatch(command_id) is None:
            fail("invalid_command_id", "Invalid import command_id")
        if HEX64_RE.fullmatch(expected_preview_fingerprint) is None:
            fail("invalid_preview_fingerprint", "Invalid expected_preview_fingerprint")

        fast_digest = _fast_archive_digest(archive_source)
        norm_target = _normalize_target_name(target_display_name, "") if target_display_name is not None else None
        if prior := self._receipts.lookup(
            command_id=command_id,
            archive_digest=fast_digest,
            preview_fingerprint=expected_preview_fingerprint,
            mode=mode,
            target_display_name=norm_target,
        ):
            return prior

        with TemporaryDirectory(prefix=".gen2-imp-confirm-", dir=self._root) as temp:
            staging = Path(temp) / "staged.sqlite"
            manifest, preview, chosen_name, existing_ids = self._evaluate_import(
                archive_source,
                staging,
                mode=mode,
                target_display_name=target_display_name,
                max_archive_bytes=max_archive_bytes,
                progress=progress,
                cancel_check=cancel_check,
            )
            if prior := self._receipts.lookup(
                command_id=command_id,
                archive_digest=preview["archive_digest"],
                preview_fingerprint=expected_preview_fingerprint,
                mode=mode,
                target_display_name=chosen_name,
            ):
                return prior

            if preview["preview_fingerprint"] != expected_preview_fingerprint:
                fail("stale_import_preview", "Import preview is stale; review the current archive and catalogue again")
            if not preview["can_import"]:
                first = preview["conflicts"][0]
                fail(first["code"], first["message"])

            check_cancelled(cancel_check)
            report_progress(progress, "committing", 0, 1)
            registered, safety_backup, copy_prov = self._publish_staged(
                manifest,
                preview,
                staging,
                command_id=command_id,
                expected_preview_fingerprint=expected_preview_fingerprint,
                mode=mode,
                chosen_name=chosen_name,
                existing_ids=existing_ids,
                before_replace=before_replace,
            )
            report_progress(progress, "committing", 1, 1)

            receipt = {
                "schema_version": "gen2_portable_import_receipt.v1",
                "command_id": command_id,
                "mode": mode,
                "archive_digest": preview["archive_digest"],
                "archive_size_bytes": preview["archive_size_bytes"],
                "preview_fingerprint": expected_preview_fingerprint,
                "run_id": registered.run_id,
                "sporting_run_id": manifest.effective_sporting_run_id,
                "branch_id": registered.branch_id,
                "display_name": registered.display_name,
                "profile_key": registered.package_key,
                "restored_branch_ids": [b.branch_id for b in manifest.branches],
                "revision_count": manifest.revision_count,
                "safety_backup": safety_backup,
                "independent_copy_provenance": copy_prov,
            }
            self._receipts.record(
                command_id=command_id,
                archive_digest=preview["archive_digest"],
                preview_fingerprint=expected_preview_fingerprint,
                mode=mode,
                target_display_name=chosen_name,
                receipt=receipt,
            )
            return receipt
