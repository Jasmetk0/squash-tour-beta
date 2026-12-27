"""Merkle DAG blob reachability, batched blob verification, branch info, and provenance extraction."""

from __future__ import annotations

from collections.abc import Iterable, Iterator
from contextlib import closing
from dataclasses import dataclass, field
from typing import Any, Literal

from beta_engine.domain.run_containers import INITIAL_BRANCH_DISPLAY_NAME
from beta_engine.experiment_gen2.l5_storage_health_blobs import inflate_blob
from beta_engine.experiment_gen2.l5_storage_health_types import MANIFEST_KEYS
from beta_engine.experiment_gen2.l5store import EMPTY_SCHEMA, L5Store
from beta_engine.experiment_gen2.portable.models import (
    HEX64_RE,
    CancelCheck,
    ManifestBranchEntry,
    ProgressCallback,
    check_cancelled,
    fail,
    report_progress,
)


def extract_branch_info(
    primary_branch: str,
    branch_id: str,
    chain: list[tuple[str, str, dict[str, Any]]],
    *,
    role: Literal["included", "selected", "dependency"] = "included",
) -> ManifestBranchEntry:
    head_rid, head_root, head_header = chain[0]
    status: Literal["active", "archived"] = (
        "archived" if head_header.get("change_summary", {}).get("branch_status") == "archived" else "active"
    )
    display_name, parent_branch, from_revision = _resolve_branch_lineage_meta(primary_branch, branch_id, chain)
    return ManifestBranchEntry(
        branch_id=branch_id,
        display_name=display_name,
        status=status,
        head_revision_id=head_rid,
        head_root=head_root,
        parent_branch_id=parent_branch,
        from_revision_id=from_revision,
        role=role,
        revision_count=len(chain),
    )


def _resolve_branch_lineage_meta(
    primary_branch: str,
    branch_id: str,
    chain: list[tuple[str, str, dict[str, Any]]],
) -> tuple[str, str | None, str | None]:
    if branch_id == primary_branch:
        return INITIAL_BRANCH_DISPLAY_NAME, None, None
    origin = next(
        (h for _, _, h in reversed(chain) if h["branch_id"] == branch_id and h["kind"] == "g2_ledger_fork"),
        None,
    )
    if origin is None:
        fail("invalid_source_lineage", f"Branch {branch_id} is missing its authenticated fork origin")
    change = origin.get("change_summary") or {}
    display_name = str(change.get("display_name") or branch_id).strip() or branch_id
    parent_branch = (origin.get("fork") or {}).get("source_pointer")
    receipt = change.get("managed_fork_receipt") or change.get("manual_fork_receipt")
    if isinstance(receipt, dict) and receipt.get("reviewed_pointer"):
        parent_branch = receipt["reviewed_pointer"]
    return display_name, parent_branch, origin.get("parent_revision_id")


def _collect_header_components(
    components: Any,
    direct: set[str],
    manifests: set[str],
    manual_states: set[str],
) -> None:
    if not isinstance(components, dict):
        return
    for key, digest in components.items():
        if not isinstance(digest, str):
            continue
        direct.add(digest)
        if key in MANIFEST_KEYS:
            manifests.add(digest)
        elif key == "manual_standalone":
            manual_states.add(digest)


def _collect_one_header_digests(
    header: dict[str, Any],
    direct: set[str],
    summaries: set[str],
    manifests: set[str],
    manual_states: set[str],
) -> None:
    if isinstance(summary := header.get("summary"), str):
        direct.add(summary)
        summaries.add(summary)
    _collect_header_components(header.get("components"), direct, manifests, manual_states)
    if isinstance(top := header.get("top"), dict):
        direct.update(d for d in top.values() if isinstance(d, str))
    if isinstance(steps := header.get("steps"), list):
        direct.update(d for d in steps if isinstance(d, str))


def _collect_manual_match_refs(manual_state: Any, referenced: set[str]) -> None:
    refs = manual_state.get("match_refs") if isinstance(manual_state, dict) else None
    if not isinstance(refs, list):
        return
    for item in refs:
        if isinstance(item, dict) and isinstance(item.get("digest"), str):
            referenced.add(item["digest"])


def _walk_manual_states(
    store: L5Store,
    manual_states: set[str],
    referenced: set[str],
    authenticated: set[str],
) -> None:
    for ms_digest in sorted(manual_states):
        manual_state = store.get_json(ms_digest)
        authenticated.add(ms_digest)
        _collect_manual_match_refs(manual_state, referenced)


def _collect_manifest_window_digests(manifest: dict[str, Any], referenced: set[str]) -> None:
    seqs = manifest.get("seqs")
    if not isinstance(seqs, dict):
        return
    for part in seqs.values():
        if isinstance(part, dict) and isinstance(part.get("window"), list):
            referenced.update(d for d in part["window"] if isinstance(d, str))


def _walk_manifests(
    store: L5Store,
    manifests: set[str],
    referenced: set[str],
    authenticated: set[str],
) -> None:
    for manifest_digest in sorted(manifests):
        manifest = store.get_json(manifest_digest)
        authenticated.add(manifest_digest)
        for key in ("root_tour", "root_cp"):
            if isinstance(val := manifest.get(key), str):
                referenced.add(val)
        _collect_manifest_window_digests(manifest, referenced)


def _walk_manual_and_manifests(
    store: L5Store,
    manual_states: set[str],
    manifests: set[str],
    referenced: set[str],
    authenticated: set[str],
) -> None:
    _walk_manual_states(store, manual_states, referenced, authenticated)
    _walk_manifests(store, manifests, referenced, authenticated)


def _closed_digests(document: dict[str, Any], field: str, label: str) -> list[str]:
    values = document.get(field, [])
    if not isinstance(values, list) or not all(isinstance(value, str) for value in values):
        fail("invalid_closed_sequence", f"Closed {label} has an invalid {field} list")
    return values


def _is_existing_digest(store: L5Store, value: Any) -> bool:
    if not isinstance(value, str):
        return False
    return bool(HEX64_RE.fullmatch(value)) and store.has_blob(value)


@dataclass(slots=True)
class _ClosedHistory:
    store: L5Store
    referenced: set[str]
    authenticated: set[str]
    processed: dict[str, tuple[str, str]] = field(default_factory=dict)

    def walk_summary(self, digest: str, cancel_check: CancelCheck | None) -> None:
        summary = self.store.get_json(digest)
        self.authenticated.add(digest)
        state_digest = summary.get("state")
        if _is_existing_digest(self.store, state_digest):
            self.referenced.add(state_digest)
        closed = summary.get("closed")
        if isinstance(closed, dict):
            for name, sequence in closed.items():
                self._walk_sequence(name, sequence, cancel_check)

    def _walk_sequence(self, name: str, sequence: Any, cancel_check: CancelCheck | None) -> None:
        if not isinstance(sequence, dict):
            fail("invalid_closed_sequence", f"Closed sequence {name} is malformed")
        for digest in _closed_digests(sequence, "pages", name):
            check_cancelled(cancel_check)
            page = self._visit(digest, "g2.l5.page.v1", name)
            if page is not None:
                self._walk_segments(_closed_digests(page, "segments", digest[:12]), name)
        self._walk_segments(_closed_digests(sequence, "tail", name), name)

    def _walk_segments(self, digests: list[str], name: str) -> None:
        for digest in digests:
            segment = self._visit(digest, "g2.l5.segment.v1", name)
            if segment is not None:
                self.referenced.update(_closed_digests(segment, "elements", digest[:12]))

    def _visit(self, digest: str, kind: str, name: str) -> dict[str, Any] | None:
        expected = (kind, name)
        if digest in self.processed:
            if self.processed[digest] != expected:
                fail("invalid_closed_sequence", f"Closed blob {digest[:12]} has foreign kind/seq")
            return None
        blob = self.store.get_json(digest)
        if not isinstance(blob, dict) or (blob.get("kind"), blob.get("seq")) != expected:
            fail("invalid_closed_sequence", f"Closed blob {digest[:12]} has foreign kind/seq")
        self.referenced.add(digest)
        self.authenticated.add(digest)
        self.processed[digest] = expected
        return blob


@dataclass(slots=True)
class BlobReferences:
    """Keep only digests needed for the graph walk while consuming revisions."""

    direct: set[str] = field(default_factory=set)
    summaries: set[str] = field(default_factory=set)
    manifests: set[str] = field(default_factory=set)
    manual_states: set[str] = field(default_factory=set)

    def add_header(self, header: dict[str, Any]) -> None:
        _collect_one_header_digests(header, self.direct, self.summaries, self.manifests, self.manual_states)

    def walk(
        self,
        store: L5Store,
        *,
        cancel_check: CancelCheck | None = None,
    ) -> tuple[set[str], set[str]]:
        referenced = set(self.direct)
        authenticated: set[str] = set()
        _walk_manual_and_manifests(store, self.manual_states, self.manifests, referenced, authenticated)
        history = _ClosedHistory(store, referenced, authenticated)
        for digest in sorted(self.summaries):
            check_cancelled(cancel_check)
            history.walk_summary(digest, cancel_check)
        return referenced, authenticated


def collect_reachable_blobs(
    store: L5Store,
    headers: Iterable[dict[str, Any]],
    *,
    cancel_check: CancelCheck | None = None,
) -> tuple[tuple[str, ...], set[str]]:
    """Walk the exact authenticated Merkle DAG reachable from ``headers``."""
    references = BlobReferences()
    for header in headers:
        references.add_header(header)
    referenced, authenticated = references.walk(store, cancel_check=cancel_check)
    return tuple(sorted(referenced)), authenticated


def iter_source_blobs(
    store: L5Store, digests: tuple[str, ...] | list[str], *, max_bytes: int
) -> Iterator[tuple[str, bytes | None]]:
    """Read ordered packed bodies one row at a time for a sorted digest batch."""
    marks = ",".join("?" * len(digests))
    with closing(store.db.execute(
        f"SELECT digest, CASE WHEN length(body) <= ? THEN body END FROM l5_blobs "
        f"WHERE digest IN ({marks}) ORDER BY digest",
        (max_bytes, *digests),
    )) as rows:
        for expected in digests:
            row = rows.fetchone()
            if row is None or row[0] != expected:
                fail("missing_dependency", f"Reachable blob {expected[:12]} is missing from source store")
            yield row
            del row


def verify_source_blobs(
    store: L5Store,
    blob_digests: tuple[str, ...],
    already_authenticated: set[str],
    *,
    progress: ProgressCallback | None = None,
    cancel_check: CancelCheck | None = None,
) -> None:
    """Batch-verify every reachable source blob not already authenticated during DAG walk."""
    pending = [d for d in blob_digests if d not in already_authenticated]
    total = len(pending)
    for start in range(0, total, 256):
        check_cancelled(cancel_check)
        chunk = pending[start : start + 256]
        marks = ",".join("?" * len(chunk))
        rows = dict(
            store.db.execute(f"SELECT digest, body FROM l5_blobs WHERE digest IN ({marks})", chunk).fetchall()
        )
        for digest in chunk:
            body = rows.get(digest)
            if body is None:
                fail("missing_dependency", f"Reachable blob {digest[:12]} is missing from source store")
            _, _, err = inflate_blob(digest, body)
            if err is not None:
                fail("corrupt_source_blob", f"Source blob {digest[:12]} failed verification: {err}")
        report_progress(progress, "verifying_source", min(start + len(chunk), total), total)


def _extract_package_provenance(store: L5Store, components: dict[str, Any]) -> dict[str, Any]:
    if "run_package_state" not in components:
        return {"packages": [], "entity_count": 0, "unresolved_references": []}
    pkg_comp = store.get_json(components["run_package_state"])
    state = pkg_comp.get("state") if isinstance(pkg_comp, dict) else {}
    versions = state.get("package_versions") or []
    entities = state.get("entities") or []
    available = {(e.get("source_package_id"), e.get("source_entity_id")) for e in entities if isinstance(e, dict)}
    unresolved = [
        {"run_local_id": entity.get("run_local_id"), "reference": ref}
        for entity in entities
        if isinstance(entity, dict)
        for ref in (entity.get("references") or [])
        if isinstance(ref, dict) and (ref.get("source_package_id"), ref.get("source_entity_id")) not in available
    ]
    return {
        "fingerprint": pkg_comp.get("fingerprint"),
        "packages": [
            {
                "package_id": v.get("package_id"),
                "package_type": v.get("package_type"),
                "source_version": v.get("source_version"),
                "source_fingerprint": v.get("source_fingerprint"),
                "explicit_scope": list(v.get("document_explicit_scope") or ()),
            }
            for v in versions
            if isinstance(v, dict)
        ],
        "entity_count": len(entities),
        "unresolved_references": unresolved,
    }


def _extract_rng_contract(
    store: L5Store,
    schema: str | None,
    native_origin: Any,
    components: dict[str, Any],
) -> dict[str, Any]:
    contract: dict[str, Any] = {"payload_schema_version": schema}
    if isinstance(native_origin, dict) and isinstance(native_origin.get("command"), dict):
        cmd = native_origin["command"]
        gen = cmd.get("generation") or {}
        contract.update(
            {
                "bootstrap_seed": gen.get("seed"),
                "world_package_id": gen.get("world_package_id"),
                "target_pool_size": gen.get("target_pool_size"),
                "weekly_rng": cmd.get("weekly_rng"),
                "entry_result_format": cmd.get("entry_result_format"),
                "lifecycle_policy": cmd.get("lifecycle_policy"),
                "initialization_policy": cmd.get("initialization_policy"),
            }
        )
    elif "initial_world" in components:
        world_comp = store.get_json(components["initial_world"])
        wstate = world_comp.get("state") if isinstance(world_comp, dict) else {}
        contract.update(
            {
                "bootstrap_seed": wstate.get("bootstrap_seed"),
                "world_package_id": wstate.get("world_package_id"),
                "weekly_rng": wstate.get("weekly_rng"),
                "entry_result_format": wstate.get("entry_result_format"),
                "lifecycle_policy": wstate.get("lifecycle_policy"),
            }
        )
    return contract


def extract_provenance_and_rng(
    store: L5Store,
    root_header: dict[str, Any],
    head_header: dict[str, Any],
) -> tuple[str, str, dict[str, Any], dict[str, Any], dict[str, Any]]:
    """Return ``(display_name, viewer_branch_id, run_calendar, package_provenance, rng_contract)``."""
    schema = head_header.get("payload_schema_version")
    if schema == EMPTY_SCHEMA:
        origin = root_header["change_summary"]["native_manual_origin"]
        return (
            origin["display_name"],
            origin["viewer_branch_id"],
            origin["time_frame"],
            {"packages": [], "entity_count": 0, "unresolved_references": []},
            {"mode": "manual_exhibition", "schema_version": EMPTY_SCHEMA},
        )

    top = head_header.get("top") or {}
    run_meta = store.get_json(top["run"]) if "run" in top else {}
    summary = store.get_json(head_header["summary"])
    native_origin = (summary.get("facts") or {}).get("native_creation")

    display_name = (
        run_meta.get("display_name")
        or (native_origin.get("display_name") if isinstance(native_origin, dict) else None)
        or head_header["run_id"]
    )
    viewer_branch_id = run_meta.get("viewer_branch_id") or root_header["branch_id"]
    run_calendar = run_meta.get("run_calendar") or (
        (native_origin.get("calendar") or {}) if isinstance(native_origin, dict) else {}
    )
    components = head_header.get("components") or {}
    return (
        str(display_name),
        str(viewer_branch_id),
        run_calendar,
        _extract_package_provenance(store, components),
        _extract_rng_contract(store, schema, native_origin, components),
    )
