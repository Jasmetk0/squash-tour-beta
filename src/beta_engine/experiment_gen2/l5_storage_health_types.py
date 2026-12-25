"""Shared constants, bilingual reason catalog, and state types for L5 storage health."""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass, field
from typing import Any

from beta_engine.experiment_gen2.l2 import CP_KEY, HEALTH_KEY, LIFECYCLE_KEY, TOUR_KEY

SCHEMA_VERSION = "gen2_l5_storage_health.v1"
INTEGRITY_MODES = ("none", "quick", "full")
EXIT_CODES = {"ok": 0, "warning": 1, "critical": 2}
MIB = 1024 * 1024
CRITICAL_FREE_FLOOR = 512 * MIB
WARNING_FREE_FLOOR = 2048 * MIB
MAX_INTEGRITY_MESSAGES = 20
MAX_SAMPLES = 20
SQLITE_OPEN_TIMEOUT_SECONDS = 5

REQUIRED_TABLES = (
    "l5_meta",
    "l5_blobs",
    "l5_revisions",
    "l5_branches",
    "l5_drafts",
    "l5_index",
)
MANIFEST_KEYS = (TOUR_KEY, CP_KEY, LIFECYCLE_KEY, HEALTH_KEY)

# SQLite primary result codes (low byte of extended error code).
SQLITE_BUSY_CODES = frozenset({5, 6, 15})  # BUSY, LOCKED, PROTOCOL
SQLITE_CORRUPT_CODES = frozenset({11, 26})  # CORRUPT, NOTADB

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


@dataclass(frozen=True)
class InspectionConfig:
    """Immutable options for a single read-only Gen II-L5 inspection."""

    integrity: str
    verify_blobs: bool
    run_id: str | None
    budget_seconds: float | None


@dataclass(frozen=True)
class InspectionState:
    """Mutable report and reason collectors for a single inspection pass."""

    report: dict[str, Any]
    reasons: list[dict[str, str]]


@dataclass(frozen=True)
class GraphRefs:
    """References gathered while verifying branches and reachable revisions."""

    stored_run_id: str | None
    branch_heads: dict[str, str]
    header_refs: set[str]
    summaries: set[str]
    manifests: set[str]
    verify_blobs: bool = True


@dataclass(frozen=True)
class BlobAuditState:
    """Streaming audit state shared across blob verification helpers."""

    connection: sqlite3.Connection
    reasons: list[dict[str, str]]
    present_digests: set[str] = field(default_factory=set)
    corrupt_digests: set[str] = field(default_factory=set)
    corrupt_samples: list[dict[str, str]] = field(default_factory=list)
    decoded_meta: dict[str, str] = field(default_factory=dict)
    referenced_digests: set[str] = field(default_factory=set)
    seq_errors: list[str] = field(default_factory=list)
    parsed_pages: dict[str, dict[str, Any] | None] = field(default_factory=dict)
    parsed_segments: dict[str, dict[str, Any] | None] = field(default_factory=dict)
    counts: dict[str, int] = field(
        default_factory=lambda: {"verified": 0, "zlib": 0, "xz": 0, "columns": 0, "corrupt": 0}
    )


@dataclass(frozen=True)
class ClosedSeqCheckContext:
    """Per-sequence context used while validating closed pages and segments."""

    audit: BlobAuditState
    seq_name: str
    expected_base: Any
    segment_digests: list[str] = field(default_factory=list)


def reason_entry(code: str, severity: str) -> dict[str, str]:
    """Build a bilingual diagnostic reason entry."""
    message, message_cs = _REASONS[code]
    return {"code": code, "severity": severity, "message": message, "message_cs": message_cs}


def append_unique_reason(reasons: list[dict[str, str]], code: str, severity: str) -> None:
    """Append a reason entry once per code, preserving first-seen ordering."""
    if not any(item["code"] == code for item in reasons):
        reasons.append(reason_entry(code, severity))


def compute_status(reasons: list[dict[str, str]]) -> str:
    """Reduce collected reason severities to ok, warning, or critical."""
    severities = {item["severity"] for item in reasons}
    if "critical" in severities:
        return "critical"
    return "warning" if severities else "ok"
