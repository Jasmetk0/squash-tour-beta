"""Blob inflation, digest verification, and closed-sequence checks for Gen II-L5."""

from __future__ import annotations

import hashlib
import json
import lzma
import sqlite3
import zlib
from typing import Any

from beta_engine.experiment_gen2.column_body import MAGIC as COLUMN_MAGIC
from beta_engine.experiment_gen2.column_body import DamagedColumns, column_text
from beta_engine.experiment_gen2.l5_storage_health_types import (
    MANIFEST_KEYS,
    MAX_SAMPLES,
    BlobAuditState,
    ClosedSeqCheckContext,
    GraphRefs,
    append_unique_reason,
)
from beta_engine.experiment_gen2.l5store import MAX_BODY_BYTES, XZ_MAGIC


def _decompress_xz(data: bytes) -> tuple[bytes | None, str | None]:
    try:
        inflater = lzma.LZMADecompressor(format=lzma.FORMAT_XZ)
        raw = inflater.decompress(data, MAX_BODY_BYTES)
    except lzma.LZMAError as exc:
        return None, f"does not inflate ({exc})"
    if not inflater.eof or inflater.unused_data:
        return None, "truncated or has trailing bytes"
    return raw, None


def _zlib_incomplete(inflater: Any) -> bool:
    if inflater.unconsumed_tail:
        return True
    if not inflater.eof:
        return True
    return bool(inflater.unused_data)


def _decompress_zlib(data: bytes) -> tuple[bytes | None, str | None]:
    try:
        inflater = zlib.decompressobj()
        raw = inflater.decompress(data, MAX_BODY_BYTES)
    except zlib.error as exc:
        return None, f"does not inflate ({exc})"
    if _zlib_incomplete(inflater):
        return None, "truncated or has trailing bytes"
    return raw, None


def _decompress_columns(data: bytes) -> tuple[bytes | None, str | None]:
    try:
        return column_text(data, MAX_BODY_BYTES), None
    except DamagedColumns as exc:
        return None, str(exc)
    except MemoryError:  # the size in a damaged head may be far larger than the text
        return None, "announces more text than this process can hold"


def _verify_blob_digest(digest: str, raw: bytes) -> tuple[str | None, str | None]:
    if hashlib.sha256(raw).hexdigest() != digest:
        return None, "SHA-256 digest mismatch"
    try:
        return raw.decode("utf-8"), None
    except UnicodeDecodeError as exc:
        return None, f"invalid UTF-8 ({exc})"


def inflate_blob(digest: str, body: Any) -> tuple[str | None, str | None, str | None]:
    """Return ``(codec, text, error)`` matching ``L5Store._inflate`` strictly."""
    if not isinstance(body, (bytes, bytearray)):
        return None, None, "body is not a BLOB"
    data = bytes(body)
    if data[:6] == XZ_MAGIC:
        codec, (raw, err) = "xz", _decompress_xz(data)
    elif data[:4] == COLUMN_MAGIC:
        codec, (raw, err) = "columns", _decompress_columns(data)
    else:
        codec, (raw, err) = "zlib", _decompress_zlib(data)
    if err is not None:
        return codec, None, err
    text, err = _verify_blob_digest(digest, raw)  # type: ignore[arg-type]
    return codec, text, err


def _collect_mapping_digests(mapping: Any, target: set[str]) -> None:
    if isinstance(mapping, dict):
        target.update(val for val in mapping.values() if isinstance(val, str))


def _collect_component_refs(components: Any, header_refs: set[str], manifests: set[str]) -> None:
    if not isinstance(components, dict):
        return
    for key, digest in components.items():
        if not isinstance(digest, str):
            continue
        header_refs.add(digest)
        if key in MANIFEST_KEYS:
            manifests.add(digest)


def _collect_summary_refs(summary: Any, header_refs: set[str], summaries: set[str]) -> None:
    if isinstance(summary, str):
        header_refs.add(summary)
        summaries.add(summary)


def collect_header_refs(
    header: dict[str, Any], header_refs: set[str], summaries: set[str], manifests: set[str],
) -> None:
    """Gather direct blob digests referenced by a verified revision header."""
    _collect_summary_refs(header.get("summary"), header_refs, summaries)
    _collect_component_refs(header.get("components"), header_refs, manifests)
    _collect_mapping_digests(header.get("top"), header_refs)
    steps = header.get("steps")
    if isinstance(steps, list):
        header_refs.update(digest for digest in steps if isinstance(digest, str))


def _record_seq_error(audit: BlobAuditState, msg: str) -> None:
    if len(audit.seq_errors) < MAX_SAMPLES:
        audit.seq_errors.append(msg)
    append_unique_reason(audit.reasons, "closed_sequence_invalid", "critical")


def _parse_json_object(text: str) -> dict[str, Any] | None:
    try:
        obj = json.loads(text)
    except json.JSONDecodeError:
        return None
    return obj if isinstance(obj, dict) else None


def _fetch_blob_text(audit: BlobAuditState, digest: str) -> str | None:
    if digest not in audit.present_digests or digest in audit.corrupt_digests:
        return None
    row = audit.connection.execute("SELECT body FROM l5_blobs WHERE digest=?", (digest,)).fetchone()
    if row is None:
        return None
    _, text, err = inflate_blob(digest, row[0])
    return text if err is None else None


def _load_json_blob(
    audit: BlobAuditState, digest: str, cache: dict[str, dict[str, Any] | None],
) -> dict[str, Any] | None:
    if digest not in cache:
        text = _fetch_blob_text(audit, digest)
        cache[digest] = None if text is None else _parse_json_object(text)
    return cache[digest]


def _check_blobs_fast(
    connection: sqlite3.Connection, header_refs: set[str], reasons: list[dict[str, str]],
) -> dict[str, Any]:
    total_blobs = connection.execute("SELECT COUNT(*) FROM l5_blobs").fetchone()[0]
    wanted, present = sorted(header_refs), set()
    for offset in range(0, len(wanted), 500):
        chunk = wanted[offset:offset + 500]
        rows = connection.execute(f"SELECT digest FROM l5_blobs WHERE digest IN ({','.join('?' * len(chunk))})", chunk)
        present.update(row[0] for row in rows)
    missing_refs = [digest for digest in wanted if digest not in present]
    if missing_refs:
        append_unique_reason(reasons, "blob_missing_ref", "critical")
    return {
        "checked": False, "total_blobs": total_blobs, "verified_blobs": 0,
        "zlib_blobs": None, "xz_blobs": None, "column_blobs": None, "referenced_blobs": len(header_refs),
        "unreferenced_blobs": None, "corrupt_count": 0, "corrupt_blobs": [],
        "missing_ref_count": len(missing_refs), "missing_refs": missing_refs[:MAX_SAMPLES],
        "closed_sequence_errors": [],
    }


def _record_corrupt_blob(audit: BlobAuditState, digest: str, codec: str | None, err: str) -> None:
    audit.counts["corrupt"] += 1
    audit.corrupt_digests.add(digest)
    if len(audit.corrupt_samples) < MAX_SAMPLES:
        audit.corrupt_samples.append({"digest": digest, "codec": codec or "unknown", "error": err})
    append_unique_reason(audit.reasons, "blob_corrupt", "critical")


def _scan_all_blobs(audit: BlobAuditState, summaries: set[str], manifests: set[str]) -> None:
    meta_digests = summaries | manifests
    for digest, body in audit.connection.execute("SELECT digest, body FROM l5_blobs"):
        audit.present_digests.add(digest)
        codec, text, err = inflate_blob(digest, body)
        if codec in audit.counts:
            audit.counts[codec] += 1
        if err is not None:
            _record_corrupt_blob(audit, digest, codec, err)
            continue
        audit.counts["verified"] += 1
        if digest in meta_digests:
            audit.decoded_meta[digest] = text or ""


def _collect_window_refs(audit: BlobAuditState, part: Any) -> None:
    if isinstance(part, dict):
        window = part.get("window")
        if isinstance(window, list):
            audit.referenced_digests.update(d for d in window if isinstance(d, str))


def _collect_manifest_refs(audit: BlobAuditState, manifest_digest: str) -> None:
    raw = audit.decoded_meta.get(manifest_digest, "")
    manifest = _parse_json_object(raw)
    if manifest is None:
        return
    _collect_mapping_digests({k: manifest.get(k) for k in ("root_tour", "root_cp")}, audit.referenced_digests)
    seqs = manifest.get("seqs")
    if isinstance(seqs, dict):
        for part in seqs.values():
            _collect_window_refs(audit, part)


def _validate_closed_obj(
    ctx: ClosedSeqCheckContext, digest: str, kind_spec: tuple[str, str], list_field: str,
) -> list[Any] | None:
    cache = ctx.audit.parsed_pages if list_field == "segments" else ctx.audit.parsed_segments
    obj = _load_json_blob(ctx.audit, digest, cache)
    if obj is None:
        return None
    label, expected_kind = kind_spec
    if (obj.get("kind"), obj.get("seq")) != (expected_kind, ctx.seq_name):
        _record_seq_error(ctx.audit, f"{ctx.seq_name}: {label} {digest[:12]} has foreign kind/seq")
        return None
    items = obj.get(list_field)
    if not isinstance(items, list):
        _record_seq_error(ctx.audit, f"{ctx.seq_name}: {label} {digest[:12]} missing {list_field} list")
        return None
    return items


def _append_segment_digests(ctx: ClosedSeqCheckContext, items: list[Any], label: str) -> bool:
    complete = True
    for seg_digest in items:
        if isinstance(seg_digest, str):
            ctx.segment_digests.append(seg_digest)
            ctx.audit.referenced_digests.add(seg_digest)
        else:
            _record_seq_error(ctx.audit, f"{ctx.seq_name}: {label} has non-string segment digest")
            complete = False
    return complete


def _collect_page_segments(ctx: ClosedSeqCheckContext, pages: list[Any]) -> bool:
    complete = True
    for page_digest in pages:
        if not isinstance(page_digest, str):
            _record_seq_error(ctx.audit, f"{ctx.seq_name}: non-string page digest")
            complete = False
            continue
        ctx.audit.referenced_digests.add(page_digest)
        segs = _validate_closed_obj(ctx, page_digest, ("page", "g2.l5.page.v1"), "segments")
        complete = bool(segs is not None and _append_segment_digests(ctx, segs, f"page {page_digest[:12]}")) and complete
    return complete


def _check_segment_start(ctx: ClosedSeqCheckContext, seg_digest: str, running: int) -> None:
    seg = ctx.audit.parsed_segments[seg_digest]
    if seg is not None and seg.get("start") != running:
        _record_seq_error(ctx.audit, f"{ctx.seq_name}: segment {seg_digest[:12]} start={seg.get('start')!r} != {running}")


def _verify_closed_segment(
    ctx: ClosedSeqCheckContext, seg_digest: str, running: int, complete: bool,
) -> tuple[int, bool]:
    elements = _validate_closed_obj(ctx, seg_digest, ("segment", "g2.l5.segment.v1"), "elements")
    if elements is None:
        return running, False
    if complete:
        _check_segment_start(ctx, seg_digest, running)
    ctx.audit.referenced_digests.update(d for d in elements if isinstance(d, str))
    return running + len(elements), complete


def _verify_closed_base(ctx: ClosedSeqCheckContext, running: int) -> None:
    base = ctx.expected_base
    if type(base) is not int or base < 0:
        _record_seq_error(ctx.audit, f"{ctx.seq_name}: invalid or missing base ({base!r})")
    elif running != base:
        _record_seq_error(ctx.audit, f"{ctx.seq_name}: closed segment elements ({running}) != base ({base})")


def _run_segment_audit(ctx: ClosedSeqCheckContext) -> int | None:
    running, complete = 0, True
    for seg_digest in ctx.segment_digests:
        running, seg_ok = _verify_closed_segment(ctx, seg_digest, running, complete)
        complete = complete and seg_ok
    return running if complete else None


def _verify_closed_sequence(
    audit: BlobAuditState, seq_name: str, seq_data: Any, summary_label: str,
) -> None:
    if not isinstance(seq_data, dict):
        _record_seq_error(audit, f"summary {summary_label}: closed[{seq_name!r}] is not an object")
        return
    pages, tail = seq_data.get("pages", []), seq_data.get("tail", [])
    if not all(isinstance(part, list) for part in (pages, tail)):
        _record_seq_error(audit, f"summary {summary_label}: closed[{seq_name!r}] has invalid pages/tail")
        return
    ctx = ClosedSeqCheckContext(audit=audit, seq_name=seq_name, expected_base=seq_data.get("base"))
    complete = _collect_page_segments(ctx, pages)
    complete = _append_segment_digests(ctx, tail, "tail") and complete
    running = _run_segment_audit(ctx)
    if complete and running is not None:
        _verify_closed_base(ctx, running)


def _check_summary_closed_seqs(audit: BlobAuditState, summary_digest: str) -> None:
    raw = audit.decoded_meta.get(summary_digest)
    if raw is None:
        return
    label = summary_digest[:12]
    summary = _parse_json_object(raw)
    if summary is None:
        _record_seq_error(audit, f"summary {label} is not a valid JSON object")
        return
    closed = summary.get("closed")
    if isinstance(closed, dict):
        for seq_name, seq_data in closed.items():
            _verify_closed_sequence(audit, seq_name, seq_data, label)


def _collect_all_referenced_digests(
    audit: BlobAuditState, summaries: set[str], manifests: set[str],
) -> None:
    for manifest_digest in sorted(manifests):
        _collect_manifest_refs(audit, manifest_digest)
    for summary_digest in sorted(summaries):
        _check_summary_closed_seqs(audit, summary_digest)


def check_blobs(
    connection: sqlite3.Connection, graph: GraphRefs, reasons: list[dict[str, str]],
) -> dict[str, Any]:
    """Authenticate blobs (when enabled) and verify referenced digests and closed sequences."""
    if not graph.verify_blobs:
        return _check_blobs_fast(connection, graph.header_refs, reasons)
    total_blobs = connection.execute("SELECT COUNT(*) FROM l5_blobs").fetchone()[0]
    audit = BlobAuditState(connection=connection, reasons=reasons, referenced_digests=set(graph.header_refs))
    _scan_all_blobs(audit, graph.summaries, graph.manifests)
    _collect_all_referenced_digests(audit, graph.summaries, graph.manifests)
    missing_refs = sorted(audit.referenced_digests - audit.present_digests)
    if missing_refs:
        append_unique_reason(reasons, "blob_missing_ref", "critical")
    return {
        "checked": True, "total_blobs": total_blobs,
        "verified_blobs": audit.counts["verified"],
        "zlib_blobs": audit.counts["zlib"], "xz_blobs": audit.counts["xz"],
        "column_blobs": audit.counts["columns"],
        "referenced_blobs": len(audit.referenced_digests),
        "unreferenced_blobs": len(audit.present_digests - audit.referenced_digests),
        "corrupt_count": audit.counts["corrupt"], "corrupt_blobs": audit.corrupt_samples,
        "missing_ref_count": len(missing_refs), "missing_refs": missing_refs[:MAX_SAMPLES],
        "closed_sequence_errors": audit.seq_errors,
    }
