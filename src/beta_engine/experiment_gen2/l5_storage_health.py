"""Read-only diagnostics and Merkle/blob/draft integrity check for Gen II-L5 stores.

CLI entrypoint::

    python -m beta_engine.experiment_gen2.l5_storage_health DATABASE \\
        [--integrity none|quick|full] [--verify-blobs | --no-verify-blobs] \\
        [--run-id RUN_ID] [--budget-seconds FLOAT]

Exit codes match ``beta_engine.storage_check``: ``0`` ok, ``1`` warning,
``2`` critical, ``3`` invalid invocation.

Strictly read-only (SQLite ``mode=ro``): never writes, checkpoints, vacuums,
migrates, repairs, or deletes. Pure stdlib + ``beta_engine.experiment_gen2``
(zero ``sqlalchemy`` imports) so it can inspect a store offline even when the
full application environment is unavailable.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import lzma
import shutil
import sqlite3
import sys
import time
import zlib
from contextlib import closing
from pathlib import Path
from typing import Any

from beta_engine.experiment_gen2.l2 import CP_KEY, HEALTH_KEY, LIFECYCLE_KEY, TOUR_KEY
from beta_engine.experiment_gen2.l5store import (
    FORMAT_L5,
    HEADER_L5,
    MAX_BODY_BYTES,
    XZ_MAGIC,
    digest_text,
)
from beta_engine.experiment_gen2.ledger import GENESIS, draft_link_of, sha, u_text

SCHEMA_VERSION = "gen2_l5_storage_health.v1"
INTEGRITY_MODES = ("none", "quick", "full")
EXIT_CODES = {"ok": 0, "warning": 1, "critical": 2}
MIB = 1024 * 1024
CRITICAL_FREE_FLOOR = 512 * MIB
WARNING_FREE_FLOOR = 2048 * MIB
MAX_INTEGRITY_MESSAGES = 20
MAX_SAMPLES = 20

EXPECTED_TABLES = (
    "l5_meta",
    "l5_blobs",
    "l5_revisions",
    "l5_branches",
    "l5_drafts",
    "l5_index",
)
MANIFEST_KEYS = (TOUR_KEY, CP_KEY, LIFECYCLE_KEY, HEALTH_KEY)

# SQLite primary result codes (low byte of extended error code).
_SQLITE_BUSY_CODES = frozenset({5, 6, 15})  # BUSY, LOCKED, PROTOCOL
_SQLITE_CORRUPT_CODES = frozenset({11, 26})  # CORRUPT, NOTADB

_REASONS: dict[str, tuple[str, str]] = {
    "database_missing": (
        "The Gen II-L5 database file does not exist at this path.",
        "Soubor databáze Gen II-L5 na této cestě neexistuje.",
    ),
    "database_unreadable": (
        "The Gen II-L5 database cannot be opened or read; it may be damaged or locked by the OS.",
        "Databázi Gen II-L5 nelze otevřít ani číst; může být poškozená nebo zamčená systémem.",
    ),
    "database_busy": (
        "Another writer held an exclusive lock on the Gen II-L5 database longer than the read timeout.",
        "Jiný zapisovač držel exkluzivní zámek databáze Gen II-L5 déle než limit čtení.",
    ),
    "integrity_failed": (
        "SQLite reported physical damage. Stop writing and restore a verified backup.",
        "SQLite nahlásil fyzické poškození. Nezapisujte a obnovte ověřenou zálohu.",
    ),
    "integrity_check_incomplete": (
        (
            "The integrity check exceeded its time budget and was stopped so it would not hold "
            "a read snapshot (which keeps the WAL growing). Run the offline check without a tight budget."
        ),
        (
            "Kontrola integrity překročila časový limit a byla zastavena, aby nedržela čtecí "
            "snímek (ten nechává WAL růst). Spusťte offline kontrolu bez krátkého limitu."
        ),
    ),
    "journal_mode_not_wal": (
        "The Gen II-L5 database is not in WAL journal mode.",
        "Databáze Gen II-L5 není v režimu žurnálu WAL.",
    ),
    "free_space_critical": (
        "Free disk space is critically low; a Save or compaction may stop with storage_full.",
        "Volné místo na disku je kriticky nízké; Save nebo komprese může skončit chybou storage_full.",
    ),
    "free_space_low": (
        "Free disk space is low for a long simulation; free space before continuing.",
        "Volného místa na disku je pro dlouhou simulaci málo; před pokračováním místo uvolněte.",
    ),
    "l5_schema_missing": (
        "One or more required Gen II-L5 tables are missing; this is not a complete L5 store.",
        "Chybí jedna nebo více povinných tabulek Gen II-L5; nejde o kompletní L5 úložiště.",
    ),
    "l5_format_invalid": (
        "l5_meta.format is missing or does not equal g2.ledger.l5.v1.",
        "l5_meta.format chybí nebo neodpovídá g2.ledger.l5.v1.",
    ),
    "l5_run_id_missing": (
        "l5_meta.run_id is missing or empty.",
        "l5_meta.run_id chybí nebo je prázdné.",
    ),
    "l5_run_id_mismatch": (
        "l5_meta.run_id does not match the requested --run-id.",
        "l5_meta.run_id neodpovídá zadanému --run-id.",
    ),
    "branch_head_missing": (
        "A branch HEAD pointer references a revision that does not exist in l5_revisions.",
        "Ukazatel HEAD větve odkazuje na revizi, která v l5_revisions neexistuje.",
    ),
    "branch_head_mismatch": (
        "A branch HEAD pointer disagrees with the revision's root or branch_id.",
        "Ukazatel HEAD větve neodpovídá root nebo branch_id dané revize.",
    ),
    "revision_header_corrupt": (
        "A reachable revision header failed JSON, canonical-text, hash, format, or identity verification.",
        "Hlavička dosažitelné revize neprošla kontrolou JSON, kanonického textu, hashe, formátu nebo identity.",
    ),
    "revision_parent_missing": (
        "A reachable revision references a parent revision that does not exist in l5_revisions.",
        "Dosažitelná revize odkazuje na rodičovskou revizi, která v l5_revisions neexistuje.",
    ),
    "revision_parent_mismatch": (
        "A reachable revision's parent_root disagrees with its parent revision's stored root.",
        "parent_root dosažitelné revize neodpovídá uloženému root její rodičovské revize.",
    ),
    "revision_cycle_detected": (
        "A cycle was detected while walking a branch's reachable parent lineage.",
        "Při procházení dosažitelné rodičovské linie větve byl zjištěn cyklus.",
    ),
    "blob_corrupt": (
        "One or more blobs in l5_blobs failed inflation, framing, UTF-8 decoding, or SHA-256 verification.",
        "Jeden nebo více blobů v l5_blobs neprošlo dekompresí, kontrolou ohraničení, UTF-8 nebo SHA-256.",
    ),
    "blob_missing_ref": (
        "One or more digests referenced by reachable revisions or closed segments are missing from l5_blobs.",
        "Jeden nebo více digestů odkazovaných dosažitelnými revizemi nebo uzavřenými segmenty chybí v l5_blobs.",
    ),
    "closed_sequence_invalid": (
        "A closed sequence page or segment failed kind, sequence, contiguity, or base-count checks.",
        "Stránka nebo segment uzavřené sekvence neprošly kontrolou typu, sekvence, návaznosti nebo počtu prvků.",
    ),
    "draft_chain_invalid": (
        "A branch Working Draft journal has a non-contiguous seq, broken parent_link, or invalid link hash.",
        "Žurnál rozpracovaného návrhu (Working Draft) má nespojitý seq, přerušený parent_link nebo neplatný hash link.",
    ),
    "draft_corrupt_body": (
        "A branch Working Draft row has an unreadable, invalid JSON, or malformed body.",
        "Řádek rozpracovaného návrhu (Working Draft) má nečitelné, neplatné JSON nebo poškozené tělo.",
    ),
    "draft_stale_base_root": (
        "A branch has an intact Working Draft journal whose base_root no longer matches the branch HEAD root.",
        "Větev má neporušený žurnál Working Draft, jehož base_root už neodpovídá aktuálnímu HEAD root větve.",
    ),
    "draft_orphan_branch": (
        "l5_drafts contains rows for a branch_id that does not exist in l5_branches.",
        "Tabulka l5_drafts obsahuje řádky pro branch_id, které neexistuje v l5_branches.",
    ),
    "dangling_locator_index": (
        (
            "l5_index contains segment digests absent from l5_blobs. l5_index is an unauthenticated locator "
            "cache and never affects authenticity, but stale entries reduce hit rate and should be investigated."
        ),
        (
            "l5_index obsahuje digesty segmentů, které chybí v l5_blobs. l5_index je neautentizovaná "
            "vyhledávací mezipaměť a nikdy neovlivňuje autenticitu, ale neplatné záznamy snižují úspěšnost vyhledávání."
        ),
    ),
}


def _reason(code: str, severity: str) -> dict[str, str]:
    message, message_cs = _REASONS[code]
    return {"code": code, "severity": severity, "message": message, "message_cs": message_cs}


def _size(path: Path) -> int:
    try:
        return path.stat().st_size
    except FileNotFoundError:
        return 0


def _existing_parent(path: Path) -> Path:
    for candidate in (path.parent, *path.parents):
        if candidate.exists():
            return candidate
    return Path.cwd()


def _status(reasons: list[dict[str, str]]) -> str:
    severities = {reason["severity"] for reason in reasons}
    if "critical" in severities:
        return "critical"
    return "warning" if severities else "ok"


def _space_reason(free: int, critical: int, warning: int) -> dict[str, str] | None:
    if free < critical:
        return _reason("free_space_critical", "critical")
    if free < warning:
        return _reason("free_space_low", "warning")
    return None


def _classify_sqlite_reason(exc: sqlite3.Error) -> str:
    code = getattr(exc, "sqlite_errorcode", None)
    if isinstance(code, int):
        primary = code & 0xFF
        if primary in _SQLITE_CORRUPT_CODES:
            return "integrity_failed"
        if primary in _SQLITE_BUSY_CODES:
            return "database_busy"
    text = str(exc).lower()
    if "not a database" in text or "malformed" in text:
        return "integrity_failed"
    if "database is locked" in text or "table is locked" in text:
        return "database_busy"
    return "database_unreadable"


def _append_unique_reason(reasons: list[dict[str, str]], code: str, severity: str) -> None:
    if not any(r["code"] == code for r in reasons):
        reasons.append(_reason(code, severity))


def _install_budget(connection: sqlite3.Connection, budget_seconds: float | None) -> dict[str, bool]:
    state = {"expired": False}
    if budget_seconds is None:
        return state
    deadline = time.monotonic() + budget_seconds

    def over_budget() -> int:
        state["expired"] = time.monotonic() >= deadline
        return 1 if state["expired"] else 0

    connection.set_progress_handler(over_budget, 1000)
    return state


def _sqlite_facts(connection: sqlite3.Connection) -> dict[str, Any]:
    def pragma(name: str) -> Any:
        return connection.execute(f"PRAGMA {name}").fetchone()[0]

    return {
        "library_version": sqlite3.sqlite_version,
        "page_size": pragma("page_size"),
        "page_count": pragma("page_count"),
        "freelist_count": pragma("freelist_count"),
        "journal_mode": pragma("journal_mode"),
    }


def _check_integrity(
    connection: sqlite3.Connection,
    integrity: str,
    budget_seconds: float | None,
    report: dict[str, Any],
    reasons: list[dict[str, str]],
) -> None:
    budget = _install_budget(connection, budget_seconds)
    statement = "PRAGMA quick_check" if integrity == "quick" else "PRAGMA integrity_check"
    try:
        rows = [row[0] for row in connection.execute(statement).fetchmany(MAX_INTEGRITY_MESSAGES)]
    except sqlite3.OperationalError:
        if not budget["expired"]:
            raise
        report["integrity"].update(ok=None, messages=[f"stopped after the {budget_seconds:g} s budget"])
        reasons.append(_reason("integrity_check_incomplete", "warning"))
        return
    finally:
        connection.set_progress_handler(None, 0)
    report["integrity"].update(ok=rows == ["ok"], messages=rows)
    if rows != ["ok"]:
        _append_unique_reason(reasons, "integrity_failed", "critical")


def _inflate_blob(digest: str, body: Any) -> tuple[str | None, str | None, str | None]:
    """Return ``(codec, text, error)`` matching ``L5Store._inflate`` strictly."""
    if not isinstance(body, (bytes, bytearray)):
        return None, None, "body is not a BLOB"
    data = bytes(body)
    try:
        if data[:6] == XZ_MAGIC:
            codec = "xz"
            inflater = lzma.LZMADecompressor(format=lzma.FORMAT_XZ)
            raw = inflater.decompress(data, MAX_BODY_BYTES)
            if not inflater.eof or inflater.unused_data:
                return codec, None, "truncated or has trailing bytes"
        else:
            codec = "zlib"
            inflater = zlib.decompressobj()
            raw = inflater.decompress(data, MAX_BODY_BYTES)
            if inflater.unconsumed_tail or not inflater.eof or inflater.unused_data:
                return codec, None, "truncated or has trailing bytes"
    except (zlib.error, lzma.LZMAError) as exc:
        return codec, None, f"does not inflate ({exc})"
    if hashlib.sha256(raw).hexdigest() != digest:
        return codec, None, "SHA-256 digest mismatch"
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        return codec, None, f"invalid UTF-8 ({exc})"
    return codec, text, None


def _check_schema_and_meta(
    connection: sqlite3.Connection,
    expected_run_id: str | None,
    reasons: list[dict[str, str]],
) -> tuple[dict[str, Any], bool]:
    present = {
        row[0]
        for row in connection.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
    }
    present_expected = [t for t in EXPECTED_TABLES if t in present]
    missing = [t for t in EXPECTED_TABLES if t not in present]
    schema_info: dict[str, Any] = {
        "ok": True,
        "format": None,
        "run_id": None,
        "expected_run_id": expected_run_id,
        "present_tables": present_expected,
        "missing_tables": missing,
    }
    if missing:
        schema_info["ok"] = False
        _append_unique_reason(reasons, "l5_schema_missing", "critical")
    if "l5_meta" in present:
        meta = dict(connection.execute("SELECT key, value FROM l5_meta").fetchall())
        schema_info["format"] = meta.get("format")
        schema_info["run_id"] = meta.get("run_id")
        if "revision_offset" in meta:
            schema_info["revision_offset"] = meta["revision_offset"]
        if schema_info["format"] != FORMAT_L5:
            schema_info["ok"] = False
            _append_unique_reason(reasons, "l5_format_invalid", "critical")
        if not schema_info["run_id"]:
            schema_info["ok"] = False
            _append_unique_reason(reasons, "l5_run_id_missing", "critical")
        elif expected_run_id is not None and schema_info["run_id"] != expected_run_id:
            schema_info["ok"] = False
            _append_unique_reason(reasons, "l5_run_id_mismatch", "critical")
    return schema_info, not missing


def _verify_revision_row(
    row: tuple[Any, ...],
    stored_run_id: str | None,
) -> tuple[bool, dict[str, Any] | None, str | None]:
    revision_id, branch_id, sequence, root, raw_header = row
    if isinstance(raw_header, (bytes, bytearray)):
        try:
            raw = raw_header.decode("utf-8")
        except UnicodeDecodeError as exc:
            return False, None, f"revision {revision_id}: header is not valid UTF-8 ({exc})"
    elif isinstance(raw_header, str):
        raw = raw_header
    else:
        return False, None, f"revision {revision_id}: header is not text/bytes"
    if digest_text(raw) != root:
        return False, None, f"revision {revision_id}: header SHA-256 does not match stored root"
    try:
        header = json.loads(raw)
    except json.JSONDecodeError as exc:
        return False, None, f"revision {revision_id}: header is not valid JSON ({exc})"
    if not isinstance(header, dict):
        return False, None, f"revision {revision_id}: header JSON is not an object"
    if u_text(header) != raw:
        return False, None, f"revision {revision_id}: header is not canonical JSON"
    if header.get("format") != HEADER_L5:
        return False, None, f"revision {revision_id}: header format is {header.get('format')!r}"
    if stored_run_id is not None and header.get("run_id") != stored_run_id:
        return False, None, f"revision {revision_id}: header run_id is {header.get('run_id')!r}"
    if (
        header.get("revision_id") != revision_id
        or header.get("branch_id") != branch_id
        or header.get("sequence") != sequence
    ):
        return False, None, f"revision {revision_id}: header identity does not match row columns"
    return True, header, None


def _collect_header_refs(
    header: dict[str, Any],
    header_refs: set[str],
    summaries: set[str],
    manifests: set[str],
) -> None:
    summary = header.get("summary")
    if isinstance(summary, str):
        header_refs.add(summary)
        summaries.add(summary)
    components = header.get("components")
    if isinstance(components, dict):
        for key, digest in components.items():
            if isinstance(digest, str):
                header_refs.add(digest)
                if key in MANIFEST_KEYS:
                    manifests.add(digest)
    top = header.get("top")
    if isinstance(top, dict):
        for digest in top.values():
            if isinstance(digest, str):
                header_refs.add(digest)
    steps = header.get("steps")
    if isinstance(steps, list):
        for digest in steps:
            if isinstance(digest, str):
                header_refs.add(digest)


def _check_branches_and_revisions(
    connection: sqlite3.Connection,
    stored_run_id: str | None,
    reasons: list[dict[str, str]],
) -> tuple[dict[str, Any], dict[str, Any], dict[str, str], set[str], set[str], set[str]]:
    branch_rows = connection.execute(
        "SELECT branch_id, head_revision_id, head_root FROM l5_branches ORDER BY branch_id"
    ).fetchall()
    total_revisions = connection.execute("SELECT COUNT(*) FROM l5_revisions").fetchone()[0]
    branch_heads: dict[str, str] = {}
    branch_items: list[dict[str, Any]] = []
    rev_cache: dict[str, tuple[bool, str, dict[str, Any] | None]] = {}
    rev_errors: list[str] = []
    corrupt_count = 0
    missing_parents = 0
    cycles = 0
    header_refs: set[str] = set()
    summaries: set[str] = set()
    manifests: set[str] = set()

    def record_rev_error(msg: str) -> None:
        if len(rev_errors) < MAX_SAMPLES:
            rev_errors.append(msg)

    def fetch_rev(revision_id: str) -> tuple[Any, ...] | None:
        return connection.execute(
            "SELECT revision_id, branch_id, sequence, root, header "
            "FROM l5_revisions WHERE revision_id=?",
            (revision_id,),
        ).fetchone()

    for branch_id, head_rid, head_root in branch_rows:
        branch_heads[branch_id] = head_root
        errors: list[str] = []
        branch_ok = True
        head_row = fetch_rev(head_rid)
        if head_row is None:
            branch_ok = False
            errors.append(f"head revision {head_rid!r} is missing")
            _append_unique_reason(reasons, "branch_head_missing", "critical")
            branch_items.append(
                {
                    "branch_id": branch_id,
                    "head_revision_id": head_rid,
                    "head_root": head_root,
                    "ok": False,
                    "reachable_revisions": 0,
                    "errors": errors,
                }
            )
            continue
        if head_row[1] != branch_id or head_row[3] != head_root:
            branch_ok = False
            errors.append("head pointer disagrees with revision branch_id or root")
            _append_unique_reason(reasons, "branch_head_mismatch", "critical")

        visiting: set[str] = set()
        reachable = 0
        current_rid: str | None = head_rid
        expected_root: str | None = head_root
        while current_rid is not None:
            if current_rid in visiting:
                branch_ok = False
                cycles += 1
                msg = f"cycle detected at revision {current_rid!r}"
                errors.append(msg)
                record_rev_error(msg)
                _append_unique_reason(reasons, "revision_cycle_detected", "critical")
                break
            visiting.add(current_rid)
            cached = rev_cache.get(current_rid)
            if cached is None:
                row = head_row if current_rid == head_rid else fetch_rev(current_rid)
                if row is None:
                    branch_ok = False
                    missing_parents += 1
                    msg = f"parent revision {current_rid!r} is missing"
                    errors.append(msg)
                    record_rev_error(msg)
                    _append_unique_reason(reasons, "revision_parent_missing", "critical")
                    break
                ok, header, err = _verify_revision_row(row, stored_run_id)
                rev_cache[current_rid] = (ok, row[3], header)
                if not ok:
                    corrupt_count += 1
                    branch_ok = False
                    msg = err or f"revision {current_rid!r} header invalid"
                    errors.append(msg)
                    record_rev_error(msg)
                    _append_unique_reason(reasons, "revision_header_corrupt", "critical")
                    break
                if header is not None:
                    _collect_header_refs(header, header_refs, summaries, manifests)
                cached = rev_cache[current_rid]
            ok, actual_root, header = cached
            reachable += 1
            if not ok or header is None:
                branch_ok = False
                errors.append(f"ancestor revision {current_rid!r} failed header verification")
                break
            if expected_root is not None and actual_root != expected_root:
                branch_ok = False
                msg = f"revision {current_rid!r}: stored root differs from expected parent_root"
                errors.append(msg)
                record_rev_error(msg)
                _append_unique_reason(reasons, "revision_parent_mismatch", "critical")
                break
            parent_rid = header.get("parent_revision_id")
            parent_root = header.get("parent_root")
            if parent_rid is None:
                if parent_root is not None:
                    branch_ok = False
                    msg = f"revision {current_rid!r}: rootless revision has non-null parent_root"
                    errors.append(msg)
                    record_rev_error(msg)
                    _append_unique_reason(reasons, "revision_parent_mismatch", "critical")
                break
            if not isinstance(parent_rid, str) or not isinstance(parent_root, str):
                branch_ok = False
                msg = f"revision {current_rid!r}: invalid parent_revision_id/parent_root types"
                errors.append(msg)
                record_rev_error(msg)
                _append_unique_reason(reasons, "revision_parent_mismatch", "critical")
                break
            current_rid, expected_root = parent_rid, parent_root

        branch_items.append(
            {
                "branch_id": branch_id,
                "head_revision_id": head_rid,
                "head_root": head_root,
                "ok": branch_ok,
                "reachable_revisions": reachable,
                "errors": errors[:MAX_SAMPLES],
            }
        )

    branches_info = {
        "count": len(branch_items),
        "ok": all(item["ok"] for item in branch_items),
        "items": branch_items,
    }
    revisions_info = {
        "total_rows": total_revisions,
        "verified_reachable": sum(1 for ok, _, _ in rev_cache.values() if ok),
        "corrupt_count": corrupt_count,
        "missing_parents": missing_parents,
        "cycles": cycles,
        "errors": rev_errors,
    }
    return branches_info, revisions_info, branch_heads, header_refs, summaries, manifests


def _check_blobs(
    connection: sqlite3.Connection,
    *,
    verify_blobs: bool,
    header_refs: set[str],
    summaries: set[str],
    manifests: set[str],
    reasons: list[dict[str, str]],
) -> dict[str, Any]:
    total_blobs = connection.execute("SELECT COUNT(*) FROM l5_blobs").fetchone()[0]
    if not verify_blobs:
        missing_refs: list[str] = []
        wanted = sorted(header_refs)
        present: set[str] = set()
        for i in range(0, len(wanted), 500):
            chunk = wanted[i:i + 500]
            marks = ",".join("?" * len(chunk))
            rows = connection.execute(
                f"SELECT digest FROM l5_blobs WHERE digest IN ({marks})", chunk
            ).fetchall()
            present.update(r[0] for r in rows)
        missing_refs = [d for d in wanted if d not in present]
        if missing_refs:
            _append_unique_reason(reasons, "blob_missing_ref", "critical")
        return {
            "checked": False,
            "total_blobs": total_blobs,
            "verified_blobs": 0,
            "zlib_blobs": None,
            "xz_blobs": None,
            "referenced_blobs": len(header_refs),
            "unreferenced_blobs": None,
            "corrupt_count": 0,
            "corrupt_blobs": [],
            "missing_ref_count": len(missing_refs),
            "missing_refs": missing_refs[:MAX_SAMPLES],
            "closed_sequence_errors": [],
        }

    verified = zlib_count = xz_count = corrupt_count = 0
    corrupt_samples: list[dict[str, str]] = []
    present_digests: set[str] = set()
    corrupt_digests: set[str] = set()
    decoded_meta: dict[str, str] = {}
    referenced_digests: set[str] = set(header_refs)
    seq_errors: list[str] = []

    def record_seq_error(msg: str) -> None:
        if len(seq_errors) < MAX_SAMPLES:
            seq_errors.append(msg)
        _append_unique_reason(reasons, "closed_sequence_invalid", "critical")

    def read_blob_row(digest: str) -> str | None:
        row = connection.execute("SELECT body FROM l5_blobs WHERE digest=?", (digest,)).fetchone()
        if row is None:
            return None
        if digest in corrupt_digests:
            return None
        _, text, err = _inflate_blob(digest, row[0])
        return text if err is None else None

    # Pass 1: stream every blob in l5_blobs and authenticate framing + SHA-256 + UTF-8.
    cursor = connection.execute("SELECT digest, body FROM l5_blobs")
    for digest, body in cursor:
        present_digests.add(digest)
        codec, text, err = _inflate_blob(digest, body)
        if codec == "zlib":
            zlib_count += 1
        elif codec == "xz":
            xz_count += 1
        if err is not None:
            corrupt_count += 1
            corrupt_digests.add(digest)
            if len(corrupt_samples) < MAX_SAMPLES:
                corrupt_samples.append({"digest": digest, "codec": codec or "unknown", "error": err})
            _append_unique_reason(reasons, "blob_corrupt", "critical")
            continue
        verified += 1
        if (digest in summaries or digest in manifests) and text is not None:
            decoded_meta[digest] = text

    # Pass 2: deterministically expand references from valid summaries and manifests.
    parsed_pages: dict[str, dict[str, Any] | None] = {}
    parsed_segments: dict[str, dict[str, Any] | None] = {}

    def load_json_blob(digest: str, cache: dict[str, dict[str, Any] | None]) -> dict[str, Any] | None:
        if digest in cache:
            return cache[digest]
        if digest not in present_digests or digest in corrupt_digests:
            cache[digest] = None
            return None
        text = read_blob_row(digest)
        if text is None:
            cache[digest] = None
            return None
        try:
            obj = json.loads(text)
        except json.JSONDecodeError:
            cache[digest] = None
            return None
        cache[digest] = obj if isinstance(obj, dict) else None
        return cache[digest]

    for manifest_digest in sorted(manifests):
        raw = decoded_meta.get(manifest_digest)
        if raw is None:
            continue
        try:
            manifest = json.loads(raw)
        except json.JSONDecodeError:
            continue
        if not isinstance(manifest, dict):
            continue
        for root_key in ("root_tour", "root_cp"):
            val = manifest.get(root_key)
            if isinstance(val, str):
                referenced_digests.add(val)
        seqs = manifest.get("seqs")
        if isinstance(seqs, dict):
            for part in seqs.values():
                if isinstance(part, dict) and isinstance(part.get("window"), list):
                    for d in part["window"]:
                        if isinstance(d, str):
                            referenced_digests.add(d)

    for summary_digest in sorted(summaries):
        raw = decoded_meta.get(summary_digest)
        if raw is None:
            continue
        try:
            summary = json.loads(raw)
        except json.JSONDecodeError:
            record_seq_error(f"summary {summary_digest[:12]} is not valid JSON")
            continue
        if not isinstance(summary, dict):
            record_seq_error(f"summary {summary_digest[:12]} is not a JSON object")
            continue
        closed = summary.get("closed")
        if not isinstance(closed, dict):
            continue
        for seq_name, seq_data in closed.items():
            if not isinstance(seq_data, dict):
                record_seq_error(f"summary {summary_digest[:12]}: closed[{seq_name!r}] is not an object")
                continue
            pages = seq_data.get("pages", [])
            tail = seq_data.get("tail", [])
            expected_base = seq_data.get("base")
            if not isinstance(pages, list) or not isinstance(tail, list):
                record_seq_error(f"summary {summary_digest[:12]}: closed[{seq_name!r}] has invalid pages/tail")
                continue
            segment_digests: list[str] = []
            complete = True
            for page_digest in pages:
                if not isinstance(page_digest, str):
                    record_seq_error(f"{seq_name}: non-string page digest")
                    complete = False
                    continue
                referenced_digests.add(page_digest)
                page = load_json_blob(page_digest, parsed_pages)
                if page is None:
                    complete = False
                    continue
                if page.get("kind") != "g2.l5.page.v1" or page.get("seq") != seq_name:
                    record_seq_error(f"{seq_name}: page {page_digest[:12]} has foreign kind/seq")
                    complete = False
                    continue
                segs = page.get("segments")
                if not isinstance(segs, list):
                    record_seq_error(f"{seq_name}: page {page_digest[:12]} missing segments list")
                    complete = False
                    continue
                for seg_digest in segs:
                    if isinstance(seg_digest, str):
                        segment_digests.append(seg_digest)
                        referenced_digests.add(seg_digest)
                    else:
                        record_seq_error(f"{seq_name}: page {page_digest[:12]} has non-string segment digest")
                        complete = False
            for seg_digest in tail:
                if isinstance(seg_digest, str):
                    segment_digests.append(seg_digest)
                    referenced_digests.add(seg_digest)
                else:
                    record_seq_error(f"{seq_name}: tail has non-string segment digest")
                    complete = False
            running = 0
            for seg_digest in segment_digests:
                seg = load_json_blob(seg_digest, parsed_segments)
                if seg is None:
                    complete = False
                    continue
                if seg.get("kind") != "g2.l5.segment.v1" or seg.get("seq") != seq_name:
                    record_seq_error(f"{seq_name}: segment {seg_digest[:12]} has foreign kind/seq")
                    complete = False
                    continue
                elements = seg.get("elements")
                if not isinstance(elements, list):
                    record_seq_error(f"{seq_name}: segment {seg_digest[:12]} missing elements list")
                    complete = False
                    continue
                if complete and seg.get("start") != running:
                    record_seq_error(
                        f"{seq_name}: segment {seg_digest[:12]} start={seg.get('start')!r} != {running}"
                    )
                for elem_digest in elements:
                    if isinstance(elem_digest, str):
                        referenced_digests.add(elem_digest)
                running += len(elements)
            if complete:
                if type(expected_base) is not int or expected_base < 0:
                    record_seq_error(f"{seq_name}: invalid or missing base ({expected_base!r})")
                elif running != expected_base:
                    record_seq_error(f"{seq_name}: closed segment elements ({running}) != base ({expected_base})")

    missing_refs = sorted(referenced_digests - present_digests)
    if missing_refs:
        _append_unique_reason(reasons, "blob_missing_ref", "critical")
    unreferenced = len(present_digests - referenced_digests)
    return {
        "checked": True,
        "total_blobs": total_blobs,
        "verified_blobs": verified,
        "zlib_blobs": zlib_count,
        "xz_blobs": xz_count,
        "referenced_blobs": len(referenced_digests),
        "unreferenced_blobs": unreferenced,
        "corrupt_count": corrupt_count,
        "corrupt_blobs": corrupt_samples,
        "missing_ref_count": len(missing_refs),
        "missing_refs": missing_refs[:MAX_SAMPLES],
        "closed_sequence_errors": seq_errors,
    }


def _check_drafts(
    connection: sqlite3.Connection,
    stored_run_id: str | None,
    branch_heads: dict[str, str],
    reasons: list[dict[str, str]],
) -> dict[str, Any]:
    rows = connection.execute(
        "SELECT branch_id, seq, base_root, parent_link, link, body "
        "FROM l5_drafts ORDER BY branch_id, seq"
    ).fetchall()
    grouped: dict[str, list[tuple[Any, ...]]] = {}
    for row in rows:
        grouped.setdefault(row[0], []).append(row[1:])

    items: list[dict[str, Any]] = []
    for branch_id, entries in grouped.items():
        errors: list[str] = []
        chain_ok = True
        orphan = branch_id not in branch_heads
        if orphan:
            errors.append(f"branch {branch_id!r} does not exist in l5_branches")
            _append_unique_reason(reasons, "draft_orphan_branch", "warning")
        expected_seq = 1
        expected_parent = GENESIS
        expected_base: str | None = None
        for seq, base_root, parent_link, link, body in entries:
            body_text: str | None = None
            if isinstance(body, (bytes, bytearray)):
                try:
                    body_text = body.decode("utf-8")
                except UnicodeDecodeError as exc:
                    chain_ok = False
                    errors.append(f"seq {seq}: body is not valid UTF-8 ({exc})")
                    _append_unique_reason(reasons, "draft_corrupt_body", "critical")
            elif isinstance(body, str):
                body_text = body
            else:
                chain_ok = False
                errors.append(f"seq {seq}: body is not bytes/text")
                _append_unique_reason(reasons, "draft_corrupt_body", "critical")

            if body_text is not None:
                try:
                    parsed = json.loads(body_text)
                except json.JSONDecodeError as exc:
                    chain_ok = False
                    errors.append(f"seq {seq}: body is not valid JSON ({exc})")
                    _append_unique_reason(reasons, "draft_corrupt_body", "critical")
                else:
                    if (
                        not isinstance(parsed, dict)
                        or "request" not in parsed
                        or not isinstance(parsed.get("components"), list)
                    ):
                        chain_ok = False
                        errors.append(f"seq {seq}: body JSON missing required request/components fields")
                        _append_unique_reason(reasons, "draft_corrupt_body", "critical")

            if seq != expected_seq:
                chain_ok = False
                errors.append(f"seq {seq}: expected contiguous seq {expected_seq}")
                _append_unique_reason(reasons, "draft_chain_invalid", "critical")
            if not isinstance(base_root, str):
                chain_ok = False
                errors.append(f"seq {seq}: base_root is not text")
                _append_unique_reason(reasons, "draft_chain_invalid", "critical")
            elif expected_base is None:
                expected_base = base_root
            elif base_root != expected_base:
                chain_ok = False
                errors.append(f"seq {seq}: base_root changed mid-draft")
                _append_unique_reason(reasons, "draft_chain_invalid", "critical")
            if not isinstance(parent_link, str) or parent_link != expected_parent:
                chain_ok = False
                errors.append(f"seq {seq}: parent_link does not chain from previous entry")
                _append_unique_reason(reasons, "draft_chain_invalid", "critical")
            if not isinstance(link, str):
                chain_ok = False
                errors.append(f"seq {seq}: link is not text")
                _append_unique_reason(reasons, "draft_chain_invalid", "critical")
            elif (
                body_text is not None
                and stored_run_id is not None
                and isinstance(branch_id, str)
                and isinstance(base_root, str)
                and isinstance(parent_link, str)
                and type(seq) is int
            ):
                computed = draft_link_of(stored_run_id, branch_id, base_root, parent_link, seq, sha(body_text))
                if computed != link:
                    chain_ok = False
                    errors.append(f"seq {seq}: draft link hash mismatch")
                    _append_unique_reason(reasons, "draft_chain_invalid", "critical")
            expected_seq = seq + 1 if type(seq) is int else expected_seq + 1
            expected_parent = link if isinstance(link, str) else expected_parent

        stale = False
        if not orphan and expected_base is not None and expected_base != branch_heads[branch_id]:
            stale = True
            errors.append(
                f"stale draft: base_root {expected_base[:12]} != head_root {branch_heads[branch_id][:12]}"
            )
            _append_unique_reason(reasons, "draft_stale_base_root", "warning")

        items.append(
            {
                "branch_id": branch_id,
                "entries": len(entries),
                "ok": chain_ok and not stale and not orphan,
                "chain_ok": chain_ok,
                "stale": stale,
                "orphan_branch": orphan,
                "base_root": expected_base,
                "errors": errors[:MAX_SAMPLES],
            }
        )

    return {
        "total_rows": len(rows),
        "ok": all(item["ok"] for item in items),
        "branches": items,
    }


def _check_locator_index(
    connection: sqlite3.Connection,
    reasons: list[dict[str, str]],
) -> dict[str, Any]:
    total_rows, distinct_segments = connection.execute(
        "SELECT COUNT(*), COUNT(DISTINCT segment) FROM l5_index"
    ).fetchone()
    dangling_rows, dangling_segments = connection.execute(
        "SELECT COUNT(*), COUNT(DISTINCT i.segment) FROM l5_index i "
        "LEFT JOIN l5_blobs b ON b.digest = i.segment WHERE b.digest IS NULL"
    ).fetchone()
    samples: list[dict[str, Any]] = []
    if dangling_rows:
        sample_rows = connection.execute(
            "SELECT i.kind, i.key, i.segment, i.position FROM l5_index i "
            "LEFT JOIN l5_blobs b ON b.digest = i.segment WHERE b.digest IS NULL "
            "ORDER BY i.kind, i.key, i.segment LIMIT ?",
            (MAX_SAMPLES,),
        ).fetchall()
        samples = [
            {"kind": kind, "key": key, "segment": segment, "position": pos}
            for kind, key, segment, pos in sample_rows
        ]
        _append_unique_reason(reasons, "dangling_locator_index", "warning")
    return {
        "total_rows": total_rows,
        "distinct_segments": distinct_segments,
        "dangling_rows": dangling_rows,
        "dangling_segments": dangling_segments,
        "authenticated": False,
        "sample_dangling": samples,
    }


def _inspect_sqlite(
    path: Path,
    *,
    integrity: str,
    verify_blobs: bool,
    expected_run_id: str | None,
    budget_seconds: float | None,
    report: dict[str, Any],
    reasons: list[dict[str, str]],
) -> None:
    try:
        with closing(sqlite3.connect(f"{path.as_uri()}?mode=ro", uri=True, timeout=5)) as connection:
            report["sqlite"] = _sqlite_facts(connection)
            if str(report["sqlite"]["journal_mode"]).lower() != "wal":
                _append_unique_reason(reasons, "journal_mode_not_wal", "warning")
            if integrity != "none":
                _check_integrity(connection, integrity, budget_seconds, report, reasons)
            schema_info, has_full_schema = _check_schema_and_meta(connection, expected_run_id, reasons)
            report["l5_schema"] = schema_info
            if not has_full_schema:
                return
            stored_run_id = schema_info.get("run_id")
            branches_info, revisions_info, branch_heads, header_refs, summaries, manifests = (
                _check_branches_and_revisions(connection, stored_run_id, reasons)
            )
            report["branches"] = branches_info
            report["revisions"] = revisions_info
            report["blobs"] = _check_blobs(
                connection,
                verify_blobs=verify_blobs,
                header_refs=header_refs,
                summaries=summaries,
                manifests=manifests,
                reasons=reasons,
            )
            report["drafts"] = _check_drafts(connection, stored_run_id, branch_heads, reasons)
            report["locator_index"] = _check_locator_index(connection, reasons)
    except sqlite3.Error as exc:
        code = _classify_sqlite_reason(exc)
        if integrity != "none" and report["integrity"]["ok"] is None:
            report["integrity"].update(ok=False, messages=[str(exc)])
        elif not report["integrity"]["messages"]:
            report["integrity"]["messages"] = [str(exc)]
        _append_unique_reason(reasons, code, "critical")


def inspect_l5_storage(
    database: Path | str,
    *,
    integrity: str = "full",
    verify_blobs: bool = True,
    run_id: str | None = None,
    budget_seconds: float | None = None,
) -> dict[str, Any]:
    """Read-only diagnostic inspection of a Gen II-L5 SQLite store."""
    if integrity not in INTEGRITY_MODES:
        raise ValueError(f"integrity must be one of {', '.join(INTEGRITY_MODES)}")
    if budget_seconds is not None and budget_seconds <= 0:
        raise ValueError("budget_seconds must be positive")
    path = Path(database).resolve()
    wal, shm = Path(str(path) + "-wal"), Path(str(path) + "-shm")
    usage = shutil.disk_usage(_existing_parent(path))
    database_bytes, wal_bytes = _size(path), _size(wal)
    footprint = database_bytes + wal_bytes
    critical = max(CRITICAL_FREE_FLOOR, footprint // 2)
    warning = max(WARNING_FREE_FLOOR, footprint * 2)
    reasons: list[dict[str, str]] = []
    report: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "database": {
            "path": str(path),
            "exists": path.is_file(),
            "database_bytes": database_bytes,
            "wal_bytes": wal_bytes,
            "shared_memory_present": shm.exists(),
        },
        "volume": {"free_bytes": usage.free, "total_bytes": usage.total},
        "sqlite": None,
        "integrity": {"mode": integrity, "ok": None, "messages": []},
        "thresholds": {
            "critical_free_bytes": critical,
            "warning_free_bytes": warning,
            "provisional": True,
        },
        "l5_schema": None,
        "branches": None,
        "revisions": None,
        "blobs": None,
        "drafts": None,
        "locator_index": None,
        "reasons": reasons,
        "status": "ok",
    }
    if report["database"]["exists"]:
        _inspect_sqlite(
            path,
            integrity=integrity,
            verify_blobs=verify_blobs,
            expected_run_id=run_id,
            budget_seconds=budget_seconds,
            report=report,
            reasons=reasons,
        )
    else:
        reasons.append(_reason("database_missing", "critical"))
    space = _space_reason(usage.free, critical, warning)
    if space is not None:
        reasons.append(space)
    report["status"] = _status(reasons)
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Read-only Gen II-L5 storage health check")
    parser.add_argument("database", help="Path to the Gen II-L5 SQLite store file")
    parser.add_argument(
        "--integrity",
        choices=INTEGRITY_MODES,
        default="full",
        help="SQLite integrity check depth (default: full)",
    )
    parser.add_argument(
        "--verify-blobs",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="Decompress and SHA-256 verify all blobs and closed sequences (default: enabled)",
    )
    parser.add_argument(
        "--run-id",
        default=None,
        help="Verify that l5_meta.run_id matches this Run identifier",
    )
    parser.add_argument(
        "--budget-seconds",
        type=float,
        default=None,
        help="Optional time budget in seconds for the SQLite integrity check",
    )
    args = parser.parse_args(argv)
    try:
        report = inspect_l5_storage(
            args.database,
            integrity=args.integrity,
            verify_blobs=args.verify_blobs,
            run_id=args.run_id,
            budget_seconds=args.budget_seconds,
        )
    except (OSError, ValueError) as exc:
        print(json.dumps({"status": "error", "message": str(exc)}), file=sys.stderr)
        return 3
    print(json.dumps(report, indent=2, ensure_ascii=False, sort_keys=True))
    return EXIT_CODES[report["status"]]


if __name__ == "__main__":
    sys.exit(main())
