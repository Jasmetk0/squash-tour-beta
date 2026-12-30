"""Read-only snapshot collectors for Full Archive, Custom Export, and Compact Snapshot."""

from __future__ import annotations

import os
import sqlite3
from collections.abc import Sequence
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from beta_engine.domain.run_containers import normalize_run_display_name
from beta_engine.experiment_gen2.l5store import (
    COMPACT_SNAPSHOT_BASE,
    FAX_SETUP_SCHEMA,
    FORMAT_L5,
    HEADER_L5,
    NATIVE_SCHEMA,
    L5Store,
    digest_text,
    is_native_fork_header,
)
from beta_engine.experiment_gen2.ledger import G2ConflictError, G2IntegrityError, u_text
from beta_engine.experiment_gen2.portable.blobs import (
    collect_reachable_blobs,
    extract_branch_info,
    extract_provenance_and_rng,
)
from beta_engine.experiment_gen2.portable.identity import read_store_identity
from beta_engine.experiment_gen2.portable.manifest_review import archive_viewer_branch
from beta_engine.experiment_gen2.portable.models import (
    COMPACT_OMITTED_AREAS,
    COMPACT_SNAPSHOT_FORMAT,
    COMPACT_SNAPSHOT_SCOPE,
    CUSTOM_ARCHIVE_FORMAT,
    CUSTOM_ARCHIVE_SCOPE,
    FULL_ARCHIVE_FORMAT,
    FULL_ARCHIVE_SCOPE,
    OMITTED_AREAS,
    CancelCheck,
    IndependentCopyProvenance,
    ManifestBranchEntry,
    PortableArchiveError,
    ProgressCallback,
    SourceSnapshot,
    check_cancelled,
    fail,
    report_progress,
)


@dataclass(frozen=True, slots=True)
class _VerifiedSource:
    resolved: Path
    file_identity: tuple[int, int]
    local_run_id: str
    sporting_run_id: str
    copy_provenance: IndependentCopyProvenance | None
    revision_offset: int | None
    branch_rows: list[tuple[str, str, str]]
    chains: dict[str, list[tuple[str, str, dict[str, Any]]]]
    primary_branch: str
    root_header: dict[str, Any]


def _probe_source_meta(resolved: Path) -> tuple[str, str, IndependentCopyProvenance | None]:
    with closing(sqlite3.connect(resolved.as_uri() + "?mode=ro", uri=True, isolation_level=None)) as probe:
        probe.execute("BEGIN")
        try:
            meta = dict(probe.execute("SELECT key, value FROM l5_meta").fetchall())
        except sqlite3.DatabaseError as exc:
            raise PortableArchiveError("invalid_source_store", "Source database is not a valid Gen II L5 store") from exc
    if meta.get("format") != FORMAT_L5 or not meta.get("run_id"):
        fail("invalid_source_store", "Source database is not a valid Gen II L5 store")
    return read_store_identity(meta)


def _authenticate_one_branch(
    store: L5Store,
    sporting_run_id: str,
    branch_id: str,
    head_rid: str,
    head_root: str,
) -> list[tuple[str, str, dict[str, Any]]]:
    try:
        chain = store.authenticated_lineage(sporting_run_id, branch_id, expected_head=(head_rid, head_root))
    except (G2IntegrityError, G2ConflictError, ValueError) as exc:
        raise PortableArchiveError("invalid_source_lineage", str(exc)) from exc
    for _, _, header in chain:
        if is_native_fork_header(header) or header.get("payload_schema_version") == FAX_SETUP_SCHEMA:
            fail(
                "unsupported_source_schema",
                f"Schema {header.get('payload_schema_version')!r} is not supported by portable archive v1",
            )
    return chain


def _authenticate_source_chains(
    store: L5Store,
    sporting_run_id: str,
    branch_rows: list[tuple[str, str, str]],
) -> tuple[dict[str, list[tuple[str, str, dict[str, Any]]]], str, dict[str, Any]]:
    chains: dict[str, list[tuple[str, str, dict[str, Any]]]] = {}
    root_branches: set[str] = set()
    root_header: dict[str, Any] | None = None
    for branch_id, head_rid, head_root in branch_rows:
        chain = _authenticate_one_branch(store, sporting_run_id, branch_id, head_rid, head_root)
        chains[branch_id] = chain
        root_header = chain[-1][2]
        root_branches.add(root_header["branch_id"])

    if len(root_branches) != 1 or root_header is None:
        fail("invalid_source_lineage", "Source branches do not share a single authenticated root")
    primary_branch = next(iter(root_branches))
    if primary_branch not in chains:
        fail("invalid_source_lineage", "Primary opening branch is missing from l5_branches")
    return chains, primary_branch, root_header


def _open_verified_source(
    source_path: Path,
    *,
    has_live_unsaved_draft: bool = False,
    cancel_check: CancelCheck | None = None,
) -> _VerifiedSource:
    if has_live_unsaved_draft:
        fail("unsaved_changes", "Save or discard unsaved Working Draft changes before exporting")
    check_cancelled(cancel_check)
    resolved = Path(source_path).resolve(strict=True)
    st = os.stat(resolved)
    file_identity = (st.st_dev, st.st_ino)
    local_run_id, sporting_run_id, copy_prov = _probe_source_meta(resolved)

    with closing(L5Store.inspection_reader(str(resolved), sporting_run_id, file_identity)) as store:
        store.db.execute("BEGIN")
        try:
            if store.db.execute("SELECT COUNT(*) FROM l5_drafts").fetchone()[0] > 0:
                fail("unsaved_changes", "Save or discard unsaved Working Draft changes before exporting")
            meta_rows = dict(store.db.execute("SELECT key, value FROM l5_meta").fetchall())
            revision_offset = int(meta_rows["revision_offset"]) if "revision_offset" in meta_rows else None
            branch_rows = store.db.execute(
                "SELECT branch_id, head_revision_id, head_root FROM l5_branches ORDER BY branch_id"
            ).fetchall()
            if not branch_rows:
                fail("invalid_source_store", "Source Gen II store has no Saved branches")
            chains, primary_branch, root_header = _authenticate_source_chains(store, sporting_run_id, branch_rows)
            store.assert_same_file()
        finally:
            if store.db.in_transaction:
                store.db.execute("ROLLBACK")

    return _VerifiedSource(
        resolved=resolved,
        file_identity=file_identity,
        local_run_id=local_run_id,
        sporting_run_id=sporting_run_id,
        copy_provenance=copy_prov,
        revision_offset=revision_offset,
        branch_rows=branch_rows,
        chains=chains,
        primary_branch=primary_branch,
        root_header=root_header,
    )


def _deduplicate_revisions(
    chains: dict[str, list[tuple[str, str, dict[str, Any]]]],
) -> tuple[tuple[tuple[str, str, int, str, str], ...], list[dict[str, Any]]]:
    unique_revs: dict[str, tuple[str, str, int, str, str]] = {}
    all_headers: list[dict[str, Any]] = []
    for chain in chains.values():
        for rid, root, header in chain:
            if rid in unique_revs:
                continue
            header_text = u_text(header)
            if digest_text(header_text) != root:
                fail("invalid_source_lineage", f"Revision {rid} root mismatch")
            unique_revs[rid] = (rid, header["branch_id"], header["sequence"], root, header_text)
            all_headers.append(header)
    ordered = tuple(sorted(unique_revs.values(), key=lambda row: (row[1], row[2], row[0])))
    return ordered, all_headers


def _reviewed_pointer(receipt: Any) -> str | None:
    if not isinstance(receipt, dict):
        return None
    pointer = receipt.get("reviewed_pointer")
    return pointer if isinstance(pointer, str) else None


def _manual_review_dependency(receipt: Any) -> tuple[str, str | None] | None:
    pointer = _reviewed_pointer(receipt)
    if pointer is None:
        return None
    # The reviewed HEAD can be newer than the actual fork target.
    head = receipt.get("source_head")
    return pointer, head[0] if isinstance(head, list) and head else None


def _collect_fork_dependencies(
    header: dict[str, Any],
    chains: dict[str, list[tuple[str, str, dict[str, Any]]]],
) -> list[tuple[str, str | None]]:
    deps: list[tuple[str, str | None]] = []
    parent_rid = header.get("parent_revision_id")
    source = (header.get("fork") or {}).get("source_pointer")
    if isinstance(source, str) and source:
        deps.append((source, parent_rid))
    change = header.get("change_summary") or {}
    reviewed = _reviewed_pointer(change.get("managed_fork_receipt"))
    if reviewed is not None and any(rid == parent_rid for rid, _, _ in chains.get(reviewed, ())):
        deps.append((reviewed, None))
    manual = _manual_review_dependency(change.get("manual_fork_receipt"))
    if manual is not None:
        deps.append(manual)
    return deps


def _resolve_required_index(
    chains: dict[str, list[tuple[str, str, dict[str, Any]]]],
    bid: str,
    target_rid: str | None,
) -> int:
    if bid not in chains:
        fail("missing_dependency", f"Required dependency branch {bid!r} is missing from source store")
    chain = chains[bid]
    if target_rid is None:
        return next((i for i, (_, _, h) in enumerate(chain) if h["branch_id"] == bid and h["sequence"] == 1), 0)
    idx = next((i for i, (rid, _, _) in enumerate(chain) if rid == target_rid), None)
    if idx is None:
        fail("missing_dependency", f"Dependency revision {target_rid!r} not found on branch {bid!r}")
    return idx


def _header_dependencies(
    cur_bid: str,
    rid: str,
    header: dict[str, Any],
    chains: dict[str, list[tuple[str, str, dict[str, Any]]]],
) -> list[tuple[str, str | None]]:
    deps: list[tuple[str, str | None]] = []
    if header["branch_id"] != cur_bid:
        deps.append((header["branch_id"], rid))
    if header["kind"] == "g2_ledger_fork":
        deps.extend(_collect_fork_dependencies(header, chains))
    return deps


def _compute_dependency_closure(
    chains: dict[str, list[tuple[str, str, dict[str, Any]]]],
    primary_branch: str,
    selected_set: set[str],
) -> dict[str, list[tuple[str, str, dict[str, Any]]]]:
    required_index: dict[str, int] = {bid: 0 for bid in selected_set}
    queue = list(selected_set)

    def require(bid: str, target_rid: str | None) -> None:
        idx = _resolve_required_index(chains, bid, target_rid)
        if bid not in required_index or idx < required_index[bid]:
            required_index[bid] = idx
            queue.append(bid)

    while queue:
        cur_bid = queue.pop()
        for rid, _root, header in chains[cur_bid][required_index[cur_bid] :]:
            for dep_bid, dep_rid in _header_dependencies(cur_bid, rid, header, chains):
                require(dep_bid, dep_rid)

    if primary_branch not in required_index:
        require(primary_branch, chains[primary_branch][-1][0])
    return {bid: chains[bid][idx:] for bid, idx in sorted(required_index.items())}


def _assemble_multi_branch_snapshot(
    src: _VerifiedSource,
    included_chains: dict[str, list[tuple[str, str, dict[str, Any]]]],
    *,
    archive_format: Any,
    archive_scope: Any,
    selected_set: set[str] | None,
    display_name_override: str | None,
    profile_key: str | None,
    progress: ProgressCallback | None,
    cancel_check: CancelCheck | None,
) -> SourceSnapshot:
    available = {bid for bid, _, _ in src.branch_rows}
    omitted_branches = tuple(sorted(available - set(included_chains)))
    ordered_revs, all_headers = _deduplicate_revisions(included_chains)

    with closing(L5Store.inspection_reader(str(src.resolved), src.sporting_run_id, src.file_identity)) as store:
        store.db.execute("BEGIN")
        try:
            branch_entries = tuple(
                extract_branch_info(
                    src.primary_branch,
                    bid,
                    included_chains[bid],
                    role="included" if selected_set is None else ("selected" if bid in selected_set else "dependency"),
                )
                for bid in sorted(included_chains)
            )
            blob_digests, authenticated = collect_reachable_blobs(store, all_headers, cancel_check=cancel_check)

            rep_head = included_chains[src.primary_branch][0][2]
            inferred_name, viewer_branch, run_calendar, pkg_prov, rng_contract = extract_provenance_and_rng(
                store, src.root_header, rep_head
            )
            viewer_branch = archive_viewer_branch(viewer_branch, src.primary_branch, branch_entries)
            display_name = normalize_run_display_name(display_name_override or inferred_name)
            store.assert_same_file()
        finally:
            if store.db.in_transaction:
                store.db.execute("ROLLBACK")

    omitted_areas = (*OMITTED_AREAS, "unselected_branches") if omitted_branches else OMITTED_AREAS
    return SourceSnapshot(
        archive_format=archive_format,
        archive_scope=archive_scope,
        local_run_id=src.local_run_id,
        sporting_run_id=src.sporting_run_id,
        primary_branch_id=src.primary_branch,
        viewer_branch_id=viewer_branch,
        display_name=display_name,
        profile_key=profile_key,
        payload_schema_version=rep_head["payload_schema_version"],
        run_calendar=run_calendar,
        revision_offset=src.revision_offset,
        branches=branch_entries,
        omitted_branch_ids=omitted_branches,
        omitted_areas=omitted_areas,
        revisions=ordered_revs,
        blob_digests=blob_digests,
        package_provenance=pkg_prov,
        rng_contract=rng_contract,
        source_heads={bid: (hrid, hroot) for bid, hrid, hroot in src.branch_rows},
        authenticated_blobs=frozenset(authenticated),
        independent_copy_provenance=src.copy_provenance,
    )


def collect_full_snapshot(
    source_path: Path,
    *,
    display_name_override: str | None = None,
    profile_key: str | None = None,
    has_live_unsaved_draft: bool = False,
    progress: ProgressCallback | None = None,
    cancel_check: CancelCheck | None = None,
) -> SourceSnapshot:
    report_progress(progress, "preparing", 0, 1)
    src = _open_verified_source(source_path, has_live_unsaved_draft=has_live_unsaved_draft, cancel_check=cancel_check)
    return _assemble_multi_branch_snapshot(
        src,
        src.chains,
        archive_format=FULL_ARCHIVE_FORMAT,
        archive_scope=FULL_ARCHIVE_SCOPE,
        selected_set=None,
        display_name_override=display_name_override,
        profile_key=profile_key,
        progress=progress,
        cancel_check=cancel_check,
    )


def collect_custom_snapshot(
    source_path: Path,
    selected_branch_ids: Sequence[str],
    *,
    display_name_override: str | None = None,
    profile_key: str | None = None,
    has_live_unsaved_draft: bool = False,
    progress: ProgressCallback | None = None,
    cancel_check: CancelCheck | None = None,
) -> SourceSnapshot:
    if not selected_branch_ids:
        fail("invalid_branch_selection", "Custom export requires at least one selected branch")
    selected_list = [str(bid) for bid in selected_branch_ids]
    if len(set(selected_list)) != len(selected_list):
        fail("invalid_branch_selection", "Custom export branch selection contains duplicate branch_ids")

    report_progress(progress, "preparing", 0, 1)
    src = _open_verified_source(source_path, has_live_unsaved_draft=has_live_unsaved_draft, cancel_check=cancel_check)
    unknown = sorted(set(selected_list) - {bid for bid, _, _ in src.branch_rows})
    if unknown:
        fail("unknown_branch_id", f"Selected branch_ids do not exist in this Run: {', '.join(unknown)}")

    selected_set = set(selected_list)
    included_chains = _compute_dependency_closure(src.chains, src.primary_branch, selected_set)
    return _assemble_multi_branch_snapshot(
        src,
        included_chains,
        archive_format=CUSTOM_ARCHIVE_FORMAT,
        archive_scope=CUSTOM_ARCHIVE_SCOPE,
        selected_set=selected_set,
        display_name_override=display_name_override,
        profile_key=profile_key,
        progress=progress,
        cancel_check=cancel_check,
    )


def _build_compact_header(
    sporting_run_id: str,
    target_branch: str,
    head_rid: str,
    head_root: str,
    head_header: dict[str, Any],
    root_header: dict[str, Any],
    native_origin: dict[str, Any],
) -> tuple[str, str, str, dict[str, Any]]:
    seed = {"source_branch_id": target_branch, "source_revision_id": head_rid, "source_root": head_root}
    compact_rev_id = "compact-base-" + digest_text(u_text(seed))[:32]
    compact_origin = {
        "schema_version": "gen2_l5_compact_snapshot_origin.v1",
        "source_branch_id": target_branch,
        "source_revision_id": head_rid,
        "source_root": head_root,
        "source_sequence": head_header["sequence"],
        "original_root_revision_id": root_header["revision_id"],
        "original_root_kind": root_header["kind"],
        "native_creation": native_origin,
    }
    compact_header = {
        "format": HEADER_L5,
        "payload_schema_version": NATIVE_SCHEMA,
        "run_id": sporting_run_id,
        "branch_id": target_branch,
        "sporting_branch_id": head_header["sporting_branch_id"],
        "revision_id": compact_rev_id,
        "sequence": 1,
        "parent_revision_id": None,
        "parent_root": None,
        "kind": COMPACT_SNAPSHOT_BASE,
        "top": head_header["top"],
        "components": head_header["components"],
        "summary": head_header["summary"],
        "steps": [],
        "change_summary": {"kind": COMPACT_SNAPSHOT_BASE, "compact_snapshot_origin": compact_origin},
        "tour_fingerprint": head_header["tour_fingerprint"],
        "checkpoint_fingerprint": head_header["checkpoint_fingerprint"],
    }
    compact_text = u_text(compact_header)
    return compact_rev_id, digest_text(compact_text), compact_text, compact_header


_QMAIN_ANCESTRY_SCOPES: frozenset[tuple[str, ...]] = frozenset(
    {
        ("native_qmain_edition",),
        ("native_qmain_mixed_pair.v1",),
        ("native_qmain_mixed_geometry_pair.v1",),
        ("native_qmain_mixed_campaign.v1",),
        ("native_qmain_padded_pair.v1",),
        ("native_qmain_reviewed_campaign.v1",),
        ("native_qmain_auto_edition.v1",),
        ("native_entry_portfolio_edition.v1",),
    }
)


def _has_qmain_ancestry_editions(store: L5Store, head_header: dict[str, Any]) -> bool:
    tour_digest = (head_header.get("components") or {}).get("calendar_tour_authority")
    if not isinstance(tour_digest, str):
        return False
    tour_doc = store.get_json(tour_digest)
    if not isinstance(tour_doc, dict):
        return False
    if (tour_doc.get("frame") or {}).get("editions"):
        return True
    editions_seq = (tour_doc.get("seqs") or {}).get("tour.editions")
    return isinstance(editions_seq, dict) and int(editions_seq.get("count") or 0) > 0


def _assert_compact_snapshot_compatible(
    store: L5Store,
    head_header: dict[str, Any],
    native_origin: dict[str, Any],
) -> None:
    """Reject compact snapshot when sporting integrity proofs require prior Saved revision ancestry."""
    edition_pkg = native_origin.get("edition_package")
    if isinstance(edition_pkg, dict) and edition_pkg.get("publication_enabled") is False:
        fail(
            "compact_snapshot_unsupported_schema",
            "Compact snapshot is not supported for unplayed non-publication FAX reference Runs",
        )
    pkg_digest = (head_header.get("components") or {}).get("run_package_state")
    if not isinstance(pkg_digest, str):
        return
    raw_pkg = store.get_json(pkg_digest)
    pkg_state = raw_pkg.get("state", raw_pkg) if isinstance(raw_pkg, dict) else {}
    versions = pkg_state.get("package_versions") if isinstance(pkg_state, dict) else None
    if not isinstance(versions, list):
        return
    has_qmain_pkg = any(
        isinstance(v, dict)
        and isinstance(v.get("document_explicit_scope"), list)
        and tuple(v["document_explicit_scope"]) in _QMAIN_ANCESTRY_SCOPES
        for v in versions
    )
    if has_qmain_pkg and _has_qmain_ancestry_editions(store, head_header):
        fail(
            "compact_snapshot_requires_saved_ancestry",
            "Compact snapshot is not supported for careers with Q/Main or Entry Portfolio "
            "Saved-ancestry proofs; export a Full or Custom archive instead",
        )


def collect_compact_snapshot(
    source_path: Path,
    *,
    branch_id: str | None = None,
    display_name_override: str | None = None,
    profile_key: str | None = None,
    has_live_unsaved_draft: bool = False,
    progress: ProgressCallback | None = None,
    cancel_check: CancelCheck | None = None,
) -> SourceSnapshot:
    from beta_engine.experiment_gen2.portable.compact_ancestry import (
        require_compact_sporting_root,
    )

    report_progress(progress, "preparing", 0, 1)
    src = _open_verified_source(source_path, has_live_unsaved_draft=has_live_unsaved_draft, cancel_check=cancel_check)
    target_branch = src.primary_branch if branch_id is None else str(branch_id)
    if target_branch not in src.chains:
        fail("unknown_branch_id", f"Target branch {target_branch!r} does not exist in this Run")

    chain = src.chains[target_branch]
    head_rid, head_root, head_header = chain[0]
    schema = head_header.get("payload_schema_version")
    if schema != NATIVE_SCHEMA:
        fail(
            "compact_snapshot_unsupported_schema",
            f"Compact snapshot requires native Tour schema {NATIVE_SCHEMA!r} (got {schema!r}); "
            "use Full or Custom archive for manual/exhibition Runs",
        )

    with closing(L5Store.inspection_reader(str(src.resolved), src.sporting_run_id, src.file_identity)) as store:
        store.db.execute("BEGIN")
        try:
            summary = store.get_json(head_header["summary"])
            facts = summary.get("facts") if isinstance(summary, dict) else None
            native_origin = facts.get("native_creation") if isinstance(facts, dict) else None
            if not isinstance(native_origin, dict) or "migrated_from" in facts:
                fail("compact_snapshot_unsupported_schema", "Source branch lacks authenticated native_creation facts")
            _assert_compact_snapshot_compatible(store, head_header, native_origin)
            require_compact_sporting_root(store, head_header, summary, head_root=head_root, cancel_check=cancel_check)

            orig_info = extract_branch_info(src.primary_branch, target_branch, chain, role="selected")
            compact_rev_id, compact_root, compact_text, compact_header = _build_compact_header(
                src.sporting_run_id, target_branch, head_rid, head_root, head_header, src.root_header, native_origin
            )
            blob_digests, authenticated = collect_reachable_blobs(store, [compact_header], cancel_check=cancel_check)
            inferred_name, _viewer, run_calendar, pkg_prov, rng_contract = extract_provenance_and_rng(
                store, src.root_header, head_header
            )
            display_name = normalize_run_display_name(display_name_override or inferred_name)
            store.assert_same_file()
        finally:
            if store.db.in_transaction:
                store.db.execute("ROLLBACK")

    dropped_branches = tuple(sorted(bid for bid, _, _ in src.branch_rows if bid != target_branch))
    dropped_revisions = max(0, len(chain) - 1)
    branch_entry = ManifestBranchEntry(
        branch_id=target_branch,
        display_name=orig_info.display_name,
        status=orig_info.status,
        head_revision_id=compact_rev_id,
        head_root=compact_root,
        parent_branch_id=None,
        from_revision_id=None,
        role="selected",
        revision_count=1,
    )
    return SourceSnapshot(
        archive_format=COMPACT_SNAPSHOT_FORMAT,
        archive_scope=COMPACT_SNAPSHOT_SCOPE,
        local_run_id=src.local_run_id,
        sporting_run_id=src.sporting_run_id,
        primary_branch_id=target_branch,
        viewer_branch_id=target_branch,
        display_name=display_name,
        profile_key=profile_key,
        payload_schema_version=NATIVE_SCHEMA,
        run_calendar=run_calendar,
        revision_offset=(src.revision_offset or 0) + dropped_revisions,
        branches=(branch_entry,),
        omitted_branch_ids=dropped_branches,
        omitted_areas=COMPACT_OMITTED_AREAS,
        revisions=((compact_rev_id, target_branch, 1, compact_root, compact_text),),
        blob_digests=blob_digests,
        package_provenance=pkg_prov,
        rng_contract=rng_contract,
        source_heads={bid: (hrid, hroot) for bid, hrid, hroot in src.branch_rows},
        authenticated_blobs=frozenset(authenticated),
        compact_source={
            "source_branch_id": target_branch,
            "source_revision_id": head_rid,
            "source_root": head_root,
            "source_sequence": head_header["sequence"],
            "dropped_revision_count": dropped_revisions,
            "dropped_branch_ids": list(dropped_branches),
            "includes_prior_saved_revisions": False,
        },
        independent_copy_provenance=src.copy_provenance,
    )
