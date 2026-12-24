"""Phase 2 resilience guards for Gen II-L5 SQLite storage (pure stdlib + L5).

Provides fault classification, deterministic busy-retry policy, rollback-safe
cold compaction, atomic revision commit, and read-only draft-recovery preflight
without modifying ``l5store.py`` or ``runtime_l5.py``.
"""

from __future__ import annotations

import json
import lzma
import sqlite3
import time
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from typing import TypeVar

from beta_engine.experiment_gen2.l5store import XZ_MAGIC, L5Store
from beta_engine.experiment_gen2.ledger import GENESIS, draft_link_of, sha

T = TypeVar("T")

_CODE_CLASSIFICATION: dict[int, tuple[str, bool]] = {
    getattr(sqlite3, "SQLITE_FULL", 13): ("storage_full", True),
    getattr(sqlite3, "SQLITE_BUSY", 5): ("storage_busy", True),
    getattr(sqlite3, "SQLITE_LOCKED", 6): ("storage_busy", True),
    getattr(sqlite3, "SQLITE_IOERR", 10): ("storage_io", False),
    getattr(sqlite3, "SQLITE_CORRUPT", 11): ("storage_corrupt", False),
    getattr(sqlite3, "SQLITE_NOTADB", 26): ("storage_corrupt", False),
}

_NAME_CLASSIFICATION: tuple[tuple[str, str, bool], ...] = (
    ("SQLITE_FULL", "storage_full", True),
    ("SQLITE_BUSY", "storage_busy", True),
    ("SQLITE_LOCKED", "storage_busy", True),
    ("SQLITE_IOERR", "storage_io", False),
    ("SQLITE_CORRUPT", "storage_corrupt", False),
    ("SQLITE_NOTADB", "storage_corrupt", False),
)

_MESSAGE_CLASSIFICATION: tuple[tuple[tuple[str, ...], str, bool], ...] = (
    (("database or disk is full", "disk is full", "max_page_count"), "storage_full", True),
    (("database is locked", "database is busy", "busy", "locked"), "storage_busy", True),
    (("disk i/o error", "i/o error"), "storage_io", False),
    (("malformed", "corrupt", "not a database"), "storage_corrupt", False),
)


@dataclass(frozen=True)
class L5StorageFault:
    """Structured classification of a SQLite storage failure."""

    kind: str
    sqlite_code: int | None
    recoverable: bool
    message: str


class L5StorageFaultError(RuntimeError):
    """Runtime error carrying a classified :class:`L5StorageFault`."""

    def __init__(self, fault: L5StorageFault) -> None:
        self.fault = fault
        super().__init__(f"[{fault.kind}] {fault.message}")


@dataclass(frozen=True)
class L5RetryPolicy:
    """Deterministic bounded retry settings for SQLite busy contention."""

    busy_timeout_ms: int = 5000
    max_attempts: int = 3
    base_delay_ms: int = 10
    max_delay_ms: int = 500

    def __post_init__(self) -> None:
        fields = (self.busy_timeout_ms, self.max_attempts, self.base_delay_ms, self.max_delay_ms)
        if any(isinstance(v, bool) or not isinstance(v, int) for v in fields):
            raise ValueError("L5RetryPolicy fields must be integers, not booleans")
        if min(self.busy_timeout_ms, self.base_delay_ms, self.max_delay_ms) < 0 or self.max_attempts < 1:
            raise ValueError("L5RetryPolicy requires max_attempts >= 1 and non-negative timings")


@dataclass(frozen=True)
class CompactOptions:
    """Parameters for rollback-safe cold-tier xz compaction."""

    preset: int = 6
    batch: int = 64

    def __post_init__(self) -> None:
        if self.batch < 1 or not 0 <= self.preset <= 9:
            raise ValueError("CompactOptions requires batch >= 1 and 0 <= preset <= 9")


@dataclass(frozen=True)
class DraftRecoveryAssessment:
    """Non-mutating preflight assessment of a branch's Working Draft journal."""

    status: str
    entry_count: int
    base_root: str | None
    reasons: tuple[str, ...]


def _classify_by_code(code: int | None, name: str | None) -> tuple[str, bool] | None:
    hit = _CODE_CLASSIFICATION.get(code & 0xFF) if isinstance(code, int) else None
    if hit is not None:
        return hit
    return next(((k, r) for p, k, r in _NAME_CLASSIFICATION if (name or "").startswith(p)), None)


def _classify_by_message(lower: str) -> tuple[str, bool]:
    return next(
        ((k, r) for needles, k, r in _MESSAGE_CLASSIFICATION if any(n in lower for n in needles)),
        ("storage_other", False),
    )


def classify_l5_sqlite_error(exc: sqlite3.Error) -> L5StorageFault:
    """Classify a ``sqlite3.Error`` into a structured :class:`L5StorageFault`."""
    raw_code = getattr(exc, "sqlite_errorcode", None)
    code = raw_code if isinstance(raw_code, int) else None
    name = getattr(exc, "sqlite_errorname", None)
    message = str(exc) or exc.__class__.__name__
    hit = _classify_by_code(code, name if isinstance(name, str) else None)
    kind, recoverable = hit if hit is not None else _classify_by_message(message.lower())
    return L5StorageFault(kind=kind, sqlite_code=code, recoverable=recoverable, message=message)


def _is_non_negative_int(value: object) -> bool:
    if isinstance(value, bool):
        return False
    if not isinstance(value, int):
        return False
    return value >= 0


def configure_l5_busy_timeout(store: L5Store, timeout_ms: int = 5000) -> int:
    """Set ``PRAGMA busy_timeout`` on an L5 store connection and return it."""
    if not _is_non_negative_int(timeout_ms):
        raise ValueError("timeout_ms must be a non-negative integer")
    row = _run_sqlite(lambda: store.db.execute(f"PRAGMA busy_timeout = {timeout_ms}").fetchone())
    return int(row[0]) if row is not None else timeout_ms


def _run_sqlite(op: Callable[[], T]) -> T:
    try:
        return op()
    except sqlite3.Error as exc:
        raise L5StorageFaultError(classify_l5_sqlite_error(exc)) from exc


def busy_retry_delay_seconds(attempt: int, policy: L5RetryPolicy) -> float:
    """Return the deterministic exponential delay (capped) after ``attempt``."""
    delay_ms = min(policy.max_delay_ms, policy.base_delay_ms * (2 ** max(0, attempt - 1)))
    return delay_ms / 1000.0


def _raise_terminal_fault(exc: BaseException, fault: L5StorageFault) -> None:
    if isinstance(exc, L5StorageFaultError):
        raise exc
    raise L5StorageFaultError(fault) from exc


def _retry_busy_or_raise(exc: L5StorageFaultError | sqlite3.Error, attempt: int, policy: L5RetryPolicy) -> None:
    fault = exc.fault if isinstance(exc, L5StorageFaultError) else classify_l5_sqlite_error(exc)
    if fault.kind != "storage_busy" or attempt >= policy.max_attempts:
        _raise_terminal_fault(exc, fault)
    delay_s = busy_retry_delay_seconds(attempt, policy)
    if delay_s > 0:
        time.sleep(delay_s)


def run_with_busy_retry(fn: Callable[[], T], policy: L5RetryPolicy = L5RetryPolicy()) -> T:
    """Execute ``fn`` with deterministic bounded retries on ``storage_busy`` only."""
    for attempt in range(1, policy.max_attempts + 1):
        try:
            return fn()
        except (L5StorageFaultError, sqlite3.Error) as exc:
            _retry_busy_or_raise(exc, attempt, policy)
    raise AssertionError("run_with_busy_retry exited retry loop unexpectedly")


def _rollback_if_active(db: sqlite3.Connection) -> None:
    try:
        if not db.in_transaction:
            return
        db.execute("ROLLBACK")
    except sqlite3.Error:
        return


def _run_in_immediate_tx(db: sqlite3.Connection, action: Callable[[], T]) -> T:
    began = False
    try:
        db.execute("BEGIN IMMEDIATE")
        began = True
        result = action()
        db.execute("COMMIT")
        return result
    except sqlite3.Error as exc:
        if began:
            _rollback_if_active(db)
        raise L5StorageFaultError(classify_l5_sqlite_error(exc)) from exc
    except BaseException:
        if began:
            _rollback_if_active(db)
        raise


def _compact_one_blob(store: L5Store, digest: str, body: bytes, preset: int) -> tuple[bytes, str] | None:
    if body[:6] == XZ_MAGIC:
        return None
    text = store._inflate(digest, body)
    packed = lzma.compress(text.encode(), format=lzma.FORMAT_XZ, check=lzma.CHECK_NONE, preset=preset)
    if len(packed) >= len(body) or store._inflate(digest, packed) != text:
        return None
    return packed, digest


def _prepare_compact_batch(
    store: L5Store,
    chunk: list[str],
    options: CompactOptions,
) -> tuple[list[tuple[bytes, str]], int, int]:
    marks = ",".join("?" * len(chunk))
    rows = _run_sqlite(
        lambda: store.db.execute(
            f"SELECT digest, body FROM l5_blobs WHERE digest IN ({marks})",
            chunk,
        ).fetchall()
    )
    before = after = 0
    updates: list[tuple[bytes, str]] = []
    for digest, body in rows:
        before += len(body)
        packed = _compact_one_blob(store, digest, body, options.preset)
        if packed is None:
            after += len(body)
            continue
        updates.append(packed)
        after += len(packed[0])
    return updates, before, after


def compact_cold_safe(
    store: L5Store,
    digests: Iterable[str],
    options: CompactOptions = CompactOptions(),
) -> dict[str, int]:
    """Re-compress cold blobs to xz (``CHECK_NONE``) in rollback-safe batches."""
    wanted = sorted(set(digests))
    before = after = done = 0
    for start in range(0, len(wanted), options.batch):
        chunk = wanted[start:start + options.batch]
        updates, chunk_before, chunk_after = _prepare_compact_batch(store, chunk, options)
        before += chunk_before
        after += chunk_after
        if updates:
            _run_in_immediate_tx(
                store.db,
                lambda u=updates: store.db.executemany("UPDATE l5_blobs SET body=? WHERE digest=?", u),
            )
            done += len(updates)
    return {"blobs": len(wanted), "recompressed": done, "bytes_before": before, "bytes_after": after}


def commit_revision_atomic_safe(
    store: L5Store,
    header: dict,
    expected_head: tuple[str, str] | None = None,
) -> str:
    """Atomically write a revision and advance its branch HEAD with rollback guard."""

    def _write() -> str:
        root = store.put_revision(header)
        store.move_branch(
            header["run_id"],
            header["branch_id"],
            header["revision_id"],
            root,
            expected=expected_head,
        )
        return root

    return _run_in_immediate_tx(store.db, _write)


def _decode_draft_body(body: bytes | str) -> tuple[str | None, str | None]:
    try:
        text = body.decode("utf-8") if isinstance(body, (bytes, bytearray)) else body
        parsed = json.loads(text)
    except UnicodeDecodeError:
        return None, "draft_body_invalid_utf8"
    except (json.JSONDecodeError, TypeError):
        return None, "draft_body_invalid_json"
    if not isinstance(parsed, dict) or "request" not in parsed:
        return None, "draft_body_missing_request"
    return text, None


def _verify_draft_chain(store: L5Store, branch_id: str, rows: list[tuple]) -> str | None:
    expected_parent, expected_base = GENESIS, rows[0][1]
    for seq_expected, (seq, base_root, parent_link, link, body) in enumerate(rows, start=1):
        checks = (
            (seq != seq_expected, "draft_sequence_gap_or_duplicate"),
            (base_root != expected_base, "draft_inconsistent_base_root"),
            (parent_link != expected_parent, "draft_broken_parent_link"),
        )
        mismatch = next((reason for bad, reason in checks if bad), None)
        if mismatch is not None:
            return mismatch
        text, body_err = _decode_draft_body(body)
        if body_err is not None or text is None:
            return body_err or "draft_body_decode_error"
        if draft_link_of(store.run_id, branch_id, base_root, parent_link, seq, sha(text)) != link:
            return "draft_link_digest_mismatch"
        expected_parent = link
    return None


def _read_draft_state(store: L5Store, branch_id: str) -> tuple[list[tuple], tuple | None]:
    rows = _run_sqlite(
        lambda: store.db.execute(
            "SELECT seq, base_root, parent_link, link, body FROM l5_drafts WHERE branch_id=? ORDER BY seq",
            (branch_id,),
        ).fetchall()
    )
    head_row = (
        _run_sqlite(
            lambda: store.db.execute(
                "SELECT head_root FROM l5_branches WHERE branch_id=?",
                (branch_id,),
            ).fetchone()
        )
        if rows
        else None
    )
    return rows, head_row


def preflight_draft_recovery(store: L5Store, branch_id: str) -> DraftRecoveryAssessment:
    """Inspect ``l5_drafts`` without mutating the store."""
    rows, head_row = _read_draft_state(store, branch_id)
    if not rows:
        return DraftRecoveryAssessment("empty", 0, None, ())
    first_base = rows[0][1]
    chain_error = _verify_draft_chain(store, branch_id, rows)
    if chain_error is not None:
        return DraftRecoveryAssessment("corrupt", len(rows), first_base, (chain_error,))
    if head_row is None:
        return DraftRecoveryAssessment("corrupt", len(rows), first_base, ("branch_head_missing",))
    if first_base != head_row[0]:
        return DraftRecoveryAssessment("stale", len(rows), first_base, ("draft_base_root_differs_from_head",))
    return DraftRecoveryAssessment("recoverable", len(rows), first_base, ())
