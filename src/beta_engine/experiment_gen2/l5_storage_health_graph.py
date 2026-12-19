"""Schema, branch/revision lineage, Working Draft, and locator index checks for Gen II-L5."""

from __future__ import annotations

import json
import sqlite3
from dataclasses import dataclass, field
from typing import Any

from beta_engine.experiment_gen2.l5_storage_health_blobs import collect_header_refs
from beta_engine.experiment_gen2.l5_storage_health_types import (
    MAX_SAMPLES,
    REQUIRED_TABLES,
    GraphRefs,
    append_unique_reason,
)
from beta_engine.experiment_gen2.l5store import FORMAT_L5, HEADER_L5, digest_text
from beta_engine.experiment_gen2.ledger import GENESIS, draft_link_of, sha, u_text

_REV_COLS = "revision_id, branch_id, sequence, root, header"


@dataclass(frozen=True)
class _WalkState:
    connection: sqlite3.Connection
    stored_run_id: str | None
    reasons: list[dict[str, str]]
    rev_cache: dict[str, tuple[bool, str, dict[str, Any] | None]] = field(default_factory=dict)
    rev_errors: list[str] = field(default_factory=list)
    counts: dict[str, int] = field(default_factory=lambda: {"corrupt": 0, "missing_parents": 0, "cycles": 0})
    header_refs: set[str] = field(default_factory=set)
    summaries: set[str] = field(default_factory=set)
    manifests: set[str] = field(default_factory=set)


@dataclass(frozen=True)
class _DraftCtx:
    stored_run_id: str | None
    branch_id: str
    errors: list[str]
    reasons: list[dict[str, str]]


@dataclass(frozen=True)
class _DraftCursor:
    expected_seq: int = 1
    expected_parent: str = GENESIS
    expected_base: str | None = None
    chain_ok: bool = True


def _flag_meta(schema_info: dict[str, Any], reasons: list[dict[str, str]], code: str) -> None:
    schema_info["ok"] = False
    append_unique_reason(reasons, code, "critical")


def _validate_meta(meta: dict[str, Any], info: dict[str, Any], expected_run_id: str | None, reasons: list[dict[str, str]]) -> None:
    info["format"], info["run_id"] = meta.get("format"), meta.get("run_id")
    if "revision_offset" in meta:
        info["revision_offset"] = meta["revision_offset"]
    if info["format"] != FORMAT_L5:
        _flag_meta(info, reasons, "l5_format_invalid")
    if not info["run_id"]:
        _flag_meta(info, reasons, "l5_run_id_missing")
    elif expected_run_id is not None and info["run_id"] != expected_run_id:
        _flag_meta(info, reasons, "l5_run_id_mismatch")


def check_meta_and_schema(connection: sqlite3.Connection, expected_run_id: str | None, reasons: list[dict[str, str]]) -> tuple[dict[str, Any], bool]:
    """Verify required L5 tables and ``l5_meta`` format/run_id entries."""
    present = {r[0] for r in connection.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    missing = [t for t in REQUIRED_TABLES if t not in present]
    info: dict[str, Any] = {
        "ok": not missing, "format": None, "run_id": None, "expected_run_id": expected_run_id,
        "present_tables": [t for t in REQUIRED_TABLES if t in present], "missing_tables": missing,
    }
    if missing:
        append_unique_reason(reasons, "l5_schema_missing", "critical")
    if "l5_meta" in present:
        _validate_meta(dict(connection.execute("SELECT key, value FROM l5_meta")), info, expected_run_id, reasons)
    return info, not missing


def _decode_utf8(raw_value: Any, prefix: str, types_msg: str) -> tuple[str | None, str | None]:
    if isinstance(raw_value, str):
        return raw_value, None
    if not isinstance(raw_value, (bytes, bytearray)):
        return None, f"{prefix}: {types_msg}"
    try:
        return raw_value.decode("utf-8"), None
    except UnicodeDecodeError as exc:
        return None, f"{prefix}: {types_msg.split(' is not ')[0]} is not valid UTF-8 ({exc})"


def _parse_header_json(revision_id: str, raw: str) -> tuple[dict[str, Any] | None, str | None]:
    try:
        header = json.loads(raw)
    except json.JSONDecodeError as exc:
        return None, f"revision {revision_id}: header is not valid JSON ({exc})"
    if not isinstance(header, dict):
        return None, f"revision {revision_id}: header JSON is not an object"
    if u_text(header) != raw:
        return None, f"revision {revision_id}: header is not canonical JSON"
    return header, None


def _validate_header_identity(row: tuple[Any, ...], header: dict[str, Any], stored_run_id: str | None) -> str | None:
    revision_id, branch_id, sequence, _root, _raw = row
    if header.get("format") != HEADER_L5:
        return f"revision {revision_id}: header format is {header.get('format')!r}"
    if stored_run_id is not None and header.get("run_id") != stored_run_id:
        return f"revision {revision_id}: header run_id is {header.get('run_id')!r}"
    if (header.get("revision_id"), header.get("branch_id"), header.get("sequence")) != (revision_id, branch_id, sequence):
        return f"revision {revision_id}: header identity does not match row columns"
    return None


def _verify_revision_row(row: tuple[Any, ...], stored_run_id: str | None) -> tuple[bool, dict[str, Any] | None, str | None]:
    rid, _bid, _seq, root, raw_header = row
    raw, err = _decode_utf8(raw_header, f"revision {rid}", "header is not text/bytes")
    if raw is None:
        return False, None, err
    if digest_text(raw) != root:
        return False, None, f"revision {rid}: header SHA-256 does not match stored root"
    header, err = _parse_header_json(rid, raw)
    if header is None:
        return False, None, err
    identity_err = _validate_header_identity(row, header, stored_run_id)
    return (False, None, identity_err) if identity_err else (True, header, None)


def _fetch_revision(connection: sqlite3.Connection, revision_id: str) -> tuple[Any, ...] | None:
    return connection.execute(f"SELECT {_REV_COLS} FROM l5_revisions WHERE revision_id=?", (revision_id,)).fetchone()


def _record_rev_error(state: _WalkState, msg: str, errors: list[str], reason_code: str) -> None:
    errors.append(msg)
    if len(state.rev_errors) < MAX_SAMPLES:
        state.rev_errors.append(msg)
    append_unique_reason(state.reasons, reason_code, "critical")


def _cache_verified_revision(state: _WalkState, row: tuple[Any, ...], errors: list[str]) -> tuple[bool, str, dict[str, Any] | None] | None:
    rid = row[0]
    ok, header, err = _verify_revision_row(row, state.stored_run_id)
    state.rev_cache[rid] = (ok, row[3], header)
    if not ok:
        state.counts["corrupt"] += 1
        _record_rev_error(state, err or f"revision {rid!r} header invalid", errors, "revision_header_corrupt")
        return None
    collect_header_refs(header, state.header_refs, state.summaries, state.manifests)  # type: ignore[arg-type]
    return state.rev_cache[rid]


def _load_cached_revision(state: _WalkState, rid: str, errors: list[str], head_row: tuple[Any, ...] | None) -> tuple[bool, str, dict[str, Any] | None] | None:
    if rid in state.rev_cache:
        return state.rev_cache[rid]
    row = head_row if head_row is not None else _fetch_revision(state.connection, rid)
    if row is None:
        state.counts["missing_parents"] += 1
        _record_rev_error(state, f"parent revision {rid!r} is missing", errors, "revision_parent_missing")
        return None
    return _cache_verified_revision(state, row, errors)


def _next_parent_ref(rid: str, header: dict[str, Any]) -> tuple[str | None, str | None, str | None]:
    parent_rid, parent_root = header.get("parent_revision_id"), header.get("parent_root")
    if parent_rid is None:
        return None, None, f"revision {rid!r}: rootless revision has non-null parent_root" if parent_root is not None else None
    if not all(isinstance(v, str) for v in (parent_rid, parent_root)):
        return None, None, f"revision {rid!r}: invalid parent_revision_id/parent_root types"
    return parent_rid, parent_root, None


def _check_walk_step(rid: str, cached: tuple[bool, str, dict[str, Any] | None], expected_root: str | None) -> tuple[bool, tuple[str | None, str | None], str | None]:
    ok, actual_root, header = cached
    if not ok or header is None:
        return False, (None, None), f"ancestor revision {rid!r} failed header verification"
    if expected_root is not None and actual_root != expected_root:
        return False, (None, None), f"revision {rid!r}: stored root differs from expected parent_root"
    parent_rid, parent_root, err = _next_parent_ref(rid, header)
    return (False, (None, None), err) if err else (True, (parent_rid, parent_root), None)


def _record_walk_stop(state: _WalkState, cached_ok: bool, err: str | None, errors: list[str]) -> None:
    if cached_ok:
        _record_rev_error(state, err or "", errors, "revision_parent_mismatch")
    else:
        errors.append(err or "")


def _walk_parent_chain(state: _WalkState, head_row: tuple[Any, ...], head_root: str) -> tuple[bool, int, list[str]]:
    errors, visiting, reachable = [], set(), 0
    current_rid, expected_root = head_row[0], head_root
    while current_rid is not None:
        if current_rid in visiting:
            state.counts["cycles"] += 1
            _record_rev_error(state, f"cycle detected at revision {current_rid!r}", errors, "revision_cycle_detected")
            return False, reachable, errors
        visiting.add(current_rid)
        cached = _load_cached_revision(state, current_rid, errors, head_row if reachable == 0 else None)
        if cached is None:
            return False, reachable, errors
        reachable += 1
        ok, next_pair, err = _check_walk_step(current_rid, cached, expected_root)
        if not ok:
            _record_walk_stop(state, cached[0], err, errors)
            return False, reachable, errors
        current_rid, expected_root = next_pair
    return True, reachable, errors


def _inspect_branch(state: _WalkState, branch_row: tuple[Any, ...]) -> dict[str, Any]:
    bid, head_rid, head_root = branch_row
    head_row = _fetch_revision(state.connection, head_rid)
    if head_row is None:
        append_unique_reason(state.reasons, "branch_head_missing", "critical")
        return {"branch_id": bid, "head_revision_id": head_rid, "head_root": head_root, "ok": False, "reachable_revisions": 0, "errors": [f"head revision {head_rid!r} is missing"]}
    mismatch = (head_row[1], head_row[3]) != (bid, head_root)
    prefix = ["head pointer disagrees with revision branch_id or root"] if mismatch else []
    if mismatch:
        append_unique_reason(state.reasons, "branch_head_mismatch", "critical")
    walk_ok, reachable, walk_errors = _walk_parent_chain(state, head_row, head_root)
    return {"branch_id": bid, "head_revision_id": head_rid, "head_root": head_root, "ok": not mismatch and walk_ok, "reachable_revisions": reachable, "errors": (prefix + walk_errors)[:MAX_SAMPLES]}


def check_branches_and_revisions(connection: sqlite3.Connection, stored_run_id: str | None, reasons: list[dict[str, str]]) -> tuple[dict[str, Any], dict[str, Any], GraphRefs]:
    """Validate branch HEAD pointers and reachable revision lineages."""
    branch_rows = connection.execute("SELECT branch_id, head_revision_id, head_root FROM l5_branches ORDER BY branch_id").fetchall()
    total_revisions = connection.execute("SELECT COUNT(*) FROM l5_revisions").fetchone()[0]
    state = _WalkState(connection=connection, stored_run_id=stored_run_id, reasons=reasons)
    items = [_inspect_branch(state, row) for row in branch_rows]
    branches_info = {"count": len(items), "ok": all(item["ok"] for item in items), "items": items}
    revisions_info = {"total_rows": total_revisions, "verified_reachable": sum(1 for ok, _, _ in state.rev_cache.values() if ok), "corrupt_count": state.counts["corrupt"], "missing_parents": state.counts["missing_parents"], "cycles": state.counts["cycles"], "errors": state.rev_errors}
    return branches_info, revisions_info, GraphRefs(stored_run_id, {r[0]: r[2] for r in branch_rows}, state.header_refs, state.summaries, state.manifests)


def _draft_err(ctx: _DraftCtx, msg: str, code: str = "draft_chain_invalid") -> bool:
    ctx.errors.append(msg)
    append_unique_reason(ctx.reasons, code, "critical")
    return False


def _decode_draft_body(ctx: _DraftCtx, seq: Any, body: Any) -> str | None:
    text, err = _decode_utf8(body, f"seq {seq}", "body is not bytes/text")
    if err is not None:
        _draft_err(ctx, err, "draft_corrupt_body")
    return text


def _validate_draft_json(ctx: _DraftCtx, seq: Any, body_text: str) -> bool:
    try:
        parsed = json.loads(body_text)
    except json.JSONDecodeError as exc:
        return _draft_err(ctx, f"seq {seq}: body is not valid JSON ({exc})", "draft_corrupt_body")
    ok = isinstance(parsed, dict) and "request" in parsed and isinstance(parsed.get("components"), list)
    return True if ok else _draft_err(ctx, f"seq {seq}: body JSON missing required request/components fields", "draft_corrupt_body")


def _check_base_root(ctx: _DraftCtx, seq: Any, base_root: Any, expected: str | None) -> tuple[bool, str | None]:
    if not isinstance(base_root, str):
        return _draft_err(ctx, f"seq {seq}: base_root is not text"), expected
    if expected is None:
        return True, base_root
    return (True, expected) if base_root == expected else (_draft_err(ctx, f"seq {seq}: base_root changed mid-draft"), expected)


def _check_draft_links(ctx: _DraftCtx, entry: tuple[Any, ...], cursor: _DraftCursor) -> bool:
    seq, _base_root, parent_link, link, _body = entry
    ok = seq == cursor.expected_seq or _draft_err(ctx, f"seq {seq}: expected contiguous seq {cursor.expected_seq}")
    if parent_link != cursor.expected_parent or not isinstance(parent_link, str):
        ok = _draft_err(ctx, f"seq {seq}: parent_link does not chain from previous entry")
    if not isinstance(link, str):
        ok = _draft_err(ctx, f"seq {seq}: link is not text")
    return ok


def _verify_draft_hash(ctx: _DraftCtx, entry: tuple[Any, ...], body_text: str | None) -> bool:
    seq, base_root, parent_link, link, _body = entry
    if not all(isinstance(v, str) for v in (body_text, ctx.stored_run_id, ctx.branch_id, base_root, parent_link, link)) or type(seq) is not int:
        return True
    computed = draft_link_of(ctx.stored_run_id, ctx.branch_id, base_root, parent_link, seq, sha(body_text))  # type: ignore[arg-type]
    return True if computed == link else _draft_err(ctx, f"seq {seq}: draft link hash mismatch")


def _advance_cursor(cursor: _DraftCursor, entry: tuple[Any, ...], next_base: str | None, row_ok: bool) -> _DraftCursor:
    seq, _base_root, _parent_link, link, _body = entry
    next_seq = seq + 1 if type(seq) is int else cursor.expected_seq + 1
    next_parent = link if isinstance(link, str) else cursor.expected_parent
    return _DraftCursor(next_seq, next_parent, next_base, cursor.chain_ok and row_ok)


def _check_draft_row(ctx: _DraftCtx, entry: tuple[Any, ...], cursor: _DraftCursor) -> _DraftCursor:
    seq, base_root, _parent_link, _link, body = entry
    body_text = _decode_draft_body(ctx, seq, body)
    body_ok = body_text is not None and _validate_draft_json(ctx, seq, body_text)
    base_ok, next_base = _check_base_root(ctx, seq, base_root, cursor.expected_base)
    row_ok = all((body_ok, base_ok, _check_draft_links(ctx, entry, cursor), _verify_draft_hash(ctx, entry, body_text)))
    return _advance_cursor(cursor, entry, next_base, row_ok)


def _draft_staleness(ctx: _DraftCtx, base: str | None, head: str | None) -> bool:
    if base is None:
        return False
    if head is None:
        return False
    if base == head:
        return False
    ctx.errors.append(f"stale draft: base_root {base[:12]} != head_root {head[:12]}")
    append_unique_reason(ctx.reasons, "draft_stale_base_root", "warning")
    return True


def _inspect_draft_branch(ctx: _DraftCtx, entries: list[tuple[Any, ...]], branch_heads: dict[str, str]) -> dict[str, Any]:
    orphan = ctx.branch_id not in branch_heads
    if orphan:
        ctx.errors.append(f"branch {ctx.branch_id!r} does not exist in l5_branches")
        append_unique_reason(ctx.reasons, "draft_orphan_branch", "warning")
    cursor = _DraftCursor()
    for entry in entries:
        cursor = _check_draft_row(ctx, entry, cursor)
    stale = _draft_staleness(ctx, cursor.expected_base, branch_heads.get(ctx.branch_id))
    ok = cursor.chain_ok and not stale and not orphan
    return {"branch_id": ctx.branch_id, "entries": len(entries), "ok": ok, "chain_ok": cursor.chain_ok, "stale": stale, "orphan_branch": orphan, "base_root": cursor.expected_base, "errors": ctx.errors[:MAX_SAMPLES]}


def check_drafts(connection: sqlite3.Connection, stored_run_id: str | None, branch_heads: dict[str, str], reasons: list[dict[str, str]]) -> dict[str, Any]:
    """Validate Working Draft journal continuity, link hashes, and base roots."""
    rows = connection.execute("SELECT branch_id, seq, base_root, parent_link, link, body FROM l5_drafts ORDER BY branch_id, seq").fetchall()
    grouped: dict[str, list[tuple[Any, ...]]] = {}
    for row in rows:
        grouped.setdefault(row[0], []).append(row[1:])
    items = [_inspect_draft_branch(_DraftCtx(stored_run_id, bid, [], reasons), entries, branch_heads) for bid, entries in grouped.items()]
    return {"total_rows": len(rows), "ok": all(item["ok"] for item in items), "branches": items}


def check_locator_index(connection: sqlite3.Connection, reasons: list[dict[str, str]]) -> dict[str, Any]:
    """Report dangling segment digests in the unauthenticated ``l5_index`` cache."""
    dangling_sql = "FROM l5_index i LEFT JOIN l5_blobs b ON b.digest = i.segment WHERE b.digest IS NULL"
    total_rows, distinct_segments = connection.execute("SELECT COUNT(*), COUNT(DISTINCT segment) FROM l5_index").fetchone()
    dangling_rows, dangling_segments = connection.execute(f"SELECT COUNT(*), COUNT(DISTINCT i.segment) {dangling_sql}").fetchone()
    samples: list[dict[str, Any]] = []
    if dangling_rows:
        sample_rows = connection.execute(f"SELECT i.kind, i.key, i.segment, i.position {dangling_sql} ORDER BY i.kind, i.key, i.segment LIMIT ?", (MAX_SAMPLES,)).fetchall()
        samples = [{"kind": k, "key": key, "segment": seg, "position": pos} for k, key, seg, pos in sample_rows]
        append_unique_reason(reasons, "dangling_locator_index", "warning")
    return {"total_rows": total_rows, "distinct_segments": distinct_segments, "dangling_rows": dangling_rows, "dangling_segments": dangling_segments, "authenticated": False, "sample_dangling": samples}
