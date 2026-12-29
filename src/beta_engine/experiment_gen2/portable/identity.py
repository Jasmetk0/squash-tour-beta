"""Local vs sporting identity separation, independent_copy provenance, and conflict diffing."""

from __future__ import annotations

import os
import sqlite3
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from beta_engine.domain.run_containers import (
    RUN_DISPLAY_NAME_MAX_LENGTH,
    normalize_run_display_name,
)
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.experiment_gen2.l2 import TOUR_KEY
from beta_engine.experiment_gen2.l5store import EMPTY_SCHEMA, L5Store
from beta_engine.experiment_gen2.portable.fs_utils import dumps_canonical, loads_strict
from beta_engine.experiment_gen2.portable.models import (
    COMPACT_SNAPSHOT_FORMAT,
    IMPORTED_MANUAL_PROFILE_KEY,
    IMPORTED_NATIVE_PROFILE_KEY,
    INDEPENDENT_COPY_SCHEMA,
    SAFE_ID_RE,
    IndependentCopyProvenance,
    PortableArchiveError,
    PortableArchiveManifest,
    fail,
)

META_LOCAL_RUN_ID = "local_run_id"
META_INDEPENDENT_COPY_PROVENANCE = "independent_copy_provenance"


def read_store_identity(meta: dict[str, str]) -> tuple[str, str, IndependentCopyProvenance | None]:
    """Return ``(local_run_id, sporting_run_id, provenance)`` from ``l5_meta``, strictly validated."""
    sporting_run_id = meta.get("run_id")
    if not sporting_run_id:
        fail("invalid_source_store", "Store metadata is missing sporting run_id")
    local_run_id = meta.get(META_LOCAL_RUN_ID)
    raw_prov = meta.get(META_INDEPENDENT_COPY_PROVENANCE)

    if local_run_id is None and raw_prov is None:
        return sporting_run_id, sporting_run_id, None
    if local_run_id is None or raw_prov is None:
        fail("invalid_source_store", "Incomplete independent_copy identity metadata in l5_meta")

    provenance = parse_independent_copy_provenance(
        loads_strict(raw_prov),
        expected_local_run_id=local_run_id,
        expected_sporting_run_id=sporting_run_id,
    )
    return local_run_id, sporting_run_id, provenance


def parse_independent_copy_provenance(
    raw: Any,
    *,
    expected_local_run_id: str,
    expected_sporting_run_id: str,
) -> IndependentCopyProvenance:
    try:
        prov = IndependentCopyProvenance.model_validate(raw)
    except ValidationError as exc:
        raise PortableArchiveError("invalid_manifest", f"Invalid independent_copy provenance: {exc}") from exc
    if prov.local_run_id != expected_local_run_id or prov.sporting_run_id != expected_sporting_run_id:
        fail("invalid_manifest", "independent_copy provenance disagrees with local_run_id or sporting_run_id")
    if prov.local_run_id == prov.sporting_run_id:
        fail("invalid_manifest", "independent_copy local_run_id must differ from sporting_run_id")
    if SAFE_ID_RE.fullmatch(prov.local_run_id) is None:
        fail("invalid_manifest", "independent_copy local_run_id has invalid syntax")
    return prov


def _validate_explicit_local_run_id(local_run_id: str, existing_ids: set[str]) -> str:
    if SAFE_ID_RE.fullmatch(local_run_id) is None:
        fail("invalid_local_run_id", "Requested local_run_id has invalid syntax")
    if local_run_id in existing_ids:
        fail("local_run_id_conflict", f"Requested local_run_id {local_run_id!r} already exists")
    return local_run_id


@dataclass(frozen=True, slots=True)
class CopyIdentitySeed:
    command_id: str
    archive_digest: str
    preview_fingerprint: str

    def candidate(self, attempt: int) -> str:
        seed = [INDEPENDENT_COPY_SCHEMA, self.command_id, self.archive_digest, self.preview_fingerprint, attempt]
        return f"run-copy-{canonical_hash(seed)[:24]}"


def allocate_independent_copy_run_id(
    seed: CopyIdentitySeed,
    existing_ids: set[str],
    *,
    explicit_local_run_id: str | None = None,
) -> str:
    """Allocate a deterministic, collision-free local_run_id for independent_copy."""
    if explicit_local_run_id is not None:
        return _validate_explicit_local_run_id(explicit_local_run_id, existing_ids)
    for attempt in range(1000):
        candidate = seed.candidate(attempt)
        if candidate not in existing_ids:
            return candidate
    fail("local_run_id_conflict", "Unable to allocate a unique local_run_id for independent copy")


def build_independent_copy_provenance(
    manifest: PortableArchiveManifest,
    *,
    archive_digest: str,
    local_run_id: str,
) -> IndependentCopyProvenance:
    """Build versioned provenance linking a new local_run_id to immutable sporting history."""
    sporting_run_id = manifest.effective_sporting_run_id
    if local_run_id == sporting_run_id or local_run_id == manifest.run_id:
        fail("local_run_id_conflict", "Independent copy must receive a new local_run_id distinct from source")
    return IndependentCopyProvenance(
        local_run_id=local_run_id,
        sporting_run_id=sporting_run_id,
        source_local_run_id=manifest.run_id,
        source_archive_format=manifest.format,
        source_archive_digest=archive_digest,
        source_primary_branch_id=manifest.primary_branch_id,
        source_branch_heads={b.branch_id: [b.head_revision_id, b.head_root] for b in manifest.branches},
    )


def write_independent_copy_meta(db: sqlite3.Connection, provenance: IndependentCopyProvenance) -> None:
    """Persist local_run_id and independent_copy_provenance into l5_meta without altering history."""
    db.execute("INSERT OR REPLACE INTO l5_meta VALUES (?, ?)", (META_LOCAL_RUN_ID, provenance.local_run_id))
    db.execute(
        "INSERT OR REPLACE INTO l5_meta VALUES (?, ?)",
        (META_INDEPENDENT_COPY_PROVENANCE, dumps_canonical(provenance.model_dump(mode="json")).decode("utf-8")),
    )


def suggest_unique_name(base_name: str, existing_names: set[str], *, label: str = "Imported") -> str:
    clean = normalize_run_display_name(base_name)
    for idx in range(1, 10_000):
        suffix = f" ({label} {idx})"
        prefix = clean[: max(1, RUN_DISPLAY_NAME_MAX_LENGTH - len(suffix))].rstrip()
        candidate = normalize_run_display_name(prefix + suffix)
        if candidate not in existing_names:
            return candidate
    fail("display_name_conflict", "Unable to allocate a unique display name")


def read_existing_run_summary(path: Path, sporting_run_id: str) -> dict[str, Any]:
    """Read-only summary of an existing local Gen II Run for same-run_id diffing."""
    st = os.stat(path)
    identity = (st.st_dev, st.st_ino)
    with closing(L5Store.inspection_reader(str(path), sporting_run_id, identity)) as store:
        store.db.execute("BEGIN")
        try:
            draft_count = store.db.execute("SELECT COUNT(*) FROM l5_drafts").fetchone()[0]
            rows = store.db.execute(
                "SELECT branch_id, head_revision_id, head_root FROM l5_branches ORDER BY branch_id"
            ).fetchall()
            branches = _summarize_branches(store, sporting_run_id, rows)
            store.assert_same_file()
        finally:
            if store.db.in_transaction:
                store.db.execute("ROLLBACK")
    return {"sporting_run_id": sporting_run_id, "has_unsaved_draft": draft_count > 0, "branches": branches}


def _summarize_branches(
    store: L5Store,
    sporting_run_id: str,
    rows: list[tuple[str, str, str]],
) -> dict[str, dict[str, Any]]:
    branches: dict[str, dict[str, Any]] = {}
    for bid, hrid, hroot in rows:
        chain = store.authenticated_lineage(sporting_run_id, bid, expected_head=(hrid, hroot))
        head_header = chain[0][2]
        week = None
        if head_header.get("payload_schema_version") != EMPTY_SCHEMA and TOUR_KEY in head_header.get("components", {}):
            week = store.get_json(head_header["components"][TOUR_KEY])["frame"]["week"]
        branches[bid] = {
            "branch_id": bid,
            "head_revision_id": hrid,
            "head_root": hroot,
            "revision_count": len(chain),
            "week": week,
            "roots": {r for _, r, _ in chain},
        }
    return branches


def _saved_head_relation(local: dict[str, Any], archive: dict[str, Any]) -> str:
    """Compare authenticated roots, never week, revision count or post-fork sequence."""
    local_head, archive_head = local["head_root"], archive["head_root"]
    if local_head == archive_head:
        return "identical"
    if local_head in archive["roots"]:
        return "archive_ahead"
    if archive_head in local["roots"]:
        return "local_ahead"
    return "diverged"


def _branch_relation(ex: dict[str, Any] | None, im: dict[str, Any] | None) -> str:
    if ex is None:
        assert im is not None  # The caller walks the union of both branch sets.
        return "only_in_archive"
    if im is None:
        return "only_in_local"
    return _saved_head_relation(ex, im)


def _branch_snapshot(row: dict[str, Any] | None) -> dict[str, Any] | None:
    if row is None:
        return None
    return {
        "head_revision_id": row["head_revision_id"],
        "head_root": row["head_root"],
        "revision_count": row["revision_count"],
        "week": row["week"],
    }


def _overall_relation(relations: set[str]) -> str:
    if relations == {"identical"}:
        return "identical"
    if relations <= {"identical", "archive_ahead", "only_in_archive"}:
        return "archive_ahead"
    if relations <= {"identical", "local_ahead", "only_in_local"}:
        return "local_ahead"
    return "diverged"


def compare_same_run(
    existing_run_name: str,
    existing_summary: dict[str, Any],
    manifest: PortableArchiveManifest,
    staged_path: Path,
) -> dict[str, Any]:
    imported_summary = read_existing_run_summary(staged_path, manifest.effective_sporting_run_id)
    existing_branches = existing_summary["branches"]
    imported_branches = imported_summary["branches"]
    all_bids = sorted(set(existing_branches) | set(imported_branches))

    branch_diffs = []
    relations: set[str] = set()
    for bid in all_bids:
        ex, im = existing_branches.get(bid), imported_branches.get(bid)
        rel = _branch_relation(ex, im)
        relations.add(rel)
        branch_diffs.append(
            {
                "branch_id": bid,
                "relation": rel,
                "local": _branch_snapshot(ex),
                "archive": _branch_snapshot(im),
            }
        )

    return {
        "run_id": manifest.run_id,
        "sporting_run_id": manifest.effective_sporting_run_id,
        "local_display_name": existing_run_name,
        "archive_display_name": manifest.display_name,
        "local_has_unsaved_draft": existing_summary["has_unsaved_draft"],
        "overall_relation": _overall_relation(relations),
        "branches": branch_diffs,
        "local_branch_heads": {
            bid: [row["head_revision_id"], row["head_root"]] for bid, row in existing_branches.items()
        },
        "available_resolutions": {
            "replace_existing": {
                "supported": existing_summary["sporting_run_id"] == manifest.effective_sporting_run_id,
                "requires_safety_backup": True,
                "blocked_by_unsaved_draft": existing_summary["has_unsaved_draft"],
            },
            "independent_copy": {
                "supported": True,
                "schema_version": INDEPENDENT_COPY_SCHEMA,
                "requires_unique_display_name": True,
                "preserves_sporting_run_id": True,
                "rng_identity_policy": "preserve_sporting_run_id_no_implicit_reseed",
            },
        },
    }


def resolve_import_profile_key(
    manifest: PortableArchiveManifest,
    target_display_name: str,
    *,
    staging: Path,
    is_independent_copy: bool = False,
) -> str:
    """Choose the managed catalogue profile_key for an imported Gen II career."""
    from beta_engine.experiment_gen2 import managed_profiles as profiles

    if manifest.payload_schema_version == EMPTY_SCHEMA:
        return IMPORTED_MANUAL_PROFILE_KEY
    has_copy_provenance = is_independent_copy or manifest.independent_copy_provenance is not None
    if manifest.format == COMPACT_SNAPSHOT_FORMAT or has_copy_provenance:
        return IMPORTED_NATIVE_PROFILE_KEY
    if manifest.profile_key and target_display_name == manifest.display_name:
        try:
            profiles.resolve_profile(manifest.profile_key)
            if manifest.profile_key == profiles.W52_CAMPAIGN:
                # The exporting installation supplies the label. Only a
                # verified, matching opening can select the ATP recipe.
                profiles.inspect_identity(
                    staging, target_display_name, manifest.profile_key, require_reviewed_generation=True,
                )
            return manifest.profile_key
        except ValueError:
            pass
    return IMPORTED_NATIVE_PROFILE_KEY
