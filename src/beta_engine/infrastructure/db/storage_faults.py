"""Classification of critical operational storage failures.

A storage fault is an environment failure (disk full, I/O error, writer lock
timeout, memory exhaustion, physically damaged database file), not a
sporting, validation or Saved-integrity conflict. Keeping the two apart matters
for recovery: a valid archive must never be reported as invalid because the
temporary disk ran out, and a transient I/O error must never look like proof
that authenticated Saved history was altered.

This module only CLASSIFIES. It never retries, repairs, deletes or rewrites
anything. A transaction-level diagnosis does not describe the outcome of an
entire operation if that operation may have already written or committed.
"""

from __future__ import annotations

import errno
import sqlite3
from dataclasses import dataclass, replace

# SQLite primary result codes (the low byte of an extended result code).
SQLITE_BUSY = 5
SQLITE_LOCKED = 6
SQLITE_NOMEM = 7
SQLITE_READONLY = 8
SQLITE_IOERR = 10
SQLITE_CORRUPT = 11
SQLITE_FULL = 13
SQLITE_CANTOPEN = 14
SQLITE_PROTOCOL = 15
SQLITE_NOTADB = 26

STORAGE_FULL = "storage_full"
STORAGE_BUSY = "storage_busy"
STORAGE_IO_ERROR = "storage_io_error"
STORAGE_CORRUPT = "storage_corrupt"
MEMORY_EXHAUSTED = "memory_exhausted"

_PRIMARY_KIND = {
    SQLITE_FULL: STORAGE_FULL,
    SQLITE_BUSY: STORAGE_BUSY,
    SQLITE_LOCKED: STORAGE_BUSY,
    SQLITE_PROTOCOL: STORAGE_BUSY,
    SQLITE_IOERR: STORAGE_IO_ERROR,
    SQLITE_CANTOPEN: STORAGE_IO_ERROR,
    SQLITE_READONLY: STORAGE_IO_ERROR,
    SQLITE_CORRUPT: STORAGE_CORRUPT,
    SQLITE_NOTADB: STORAGE_CORRUPT,
    SQLITE_NOMEM: MEMORY_EXHAUSTED,
}

_PRIMARY_NAME = {
    SQLITE_FULL: "SQLITE_FULL",
    SQLITE_BUSY: "SQLITE_BUSY",
    SQLITE_LOCKED: "SQLITE_LOCKED",
    SQLITE_PROTOCOL: "SQLITE_PROTOCOL",
    SQLITE_IOERR: "SQLITE_IOERR",
    SQLITE_CANTOPEN: "SQLITE_CANTOPEN",
    SQLITE_READONLY: "SQLITE_READONLY",
    SQLITE_CORRUPT: "SQLITE_CORRUPT",
    SQLITE_NOTADB: "SQLITE_NOTADB",
    SQLITE_NOMEM: "SQLITE_NOMEM",
}

# sqlite3_errstr() texts, used only when the driver did not attach a code
# (Python < 3.11 or an exception constructed outside the C module).
_MESSAGE_CODE = (
    ("database or disk is full", SQLITE_FULL),
    ("database table is locked", SQLITE_LOCKED),
    ("database is locked", SQLITE_BUSY),
    ("disk i/o error", SQLITE_IOERR),
    ("unable to open database file", SQLITE_CANTOPEN),
    ("attempt to write a readonly database", SQLITE_READONLY),
    ("database disk image is malformed", SQLITE_CORRUPT),
    ("file is not a database", SQLITE_NOTADB),
    ("out of memory", SQLITE_NOMEM),
)

_ERRNO_KIND = {
    errno.ENOSPC: STORAGE_FULL,
    errno.EFBIG: STORAGE_FULL,
    errno.EIO: STORAGE_IO_ERROR,
    errno.EROFS: STORAGE_IO_ERROR,
}
if hasattr(errno, "EDQUOT"):
    _ERRNO_KIND[errno.EDQUOT] = STORAGE_FULL

# What the API can say about the operation. Only use the rollback diagnosis
# for transaction-scoped SQLite failures with application rollback. Raw OS
# and Python allocation failures disclose no transaction or write phase.
ROLLED_BACK = "not_committed_rolled_back"
VERIFY = "unknown_verify_after_restart"
# The same request had already COMMITTED a write before the failure (for
# example Save reloading its audit trail, or a large response being built):
# the operation may have taken effect and must not be repeated blindly.
COMMITTED_VERIFY = "committed_before_failure_verify_state"

_KIND_HEAD = {
    STORAGE_FULL: ("The disk holding the engine database is full.",
                   "Disk s databází enginu je plný."),
    STORAGE_BUSY: ("Another writer held the engine database longer than the wait limit.",
                   "Databázi enginu déle než je limit čekání držel jiný zapisovač."),
    STORAGE_IO_ERROR: ("The operating system reported a storage I/O failure for the engine database.",
                       "Operační systém nahlásil chybu vstupu/výstupu úložiště databáze enginu."),
    STORAGE_CORRUPT: ("The engine database file is physically damaged or is not a database.",
                      "Soubor databáze enginu je fyzicky poškozený nebo to není databáze."),
    MEMORY_EXHAUSTED: ("The engine ran out of memory.",
                       "Engine vyčerpal dostupnou paměť."),
}
_COMMITTED_TAIL = (
    "This request had already committed its changes before the failure, so the "
    "operation may have taken effect. Do not repeat it blindly: reload and verify "
    "the current state first.",
    "Tento požadavek už před chybou potvrdil své změny, operace se tedy mohla "
    "provést. Neopakujte ji naslepo: nejprve načtěte a ověřte aktuální stav.",
)

_KIND_TEXT = {
    STORAGE_FULL: (
        507, False, ROLLED_BACK,
        "The disk holding the engine database is full. The failed operation was "
        "rolled back; the last committed and Saved state is preserved. Free disk "
        "space, then repeat the same command.",
        "Disk s databází enginu je plný. Neúspěšná operace byla vrácena zpět; "
        "poslední potvrzený a uložený (Saved) stav zůstal zachován. Uvolněte místo "
        "na disku a zopakujte stejný příkaz.",
    ),
    STORAGE_BUSY: (
        503, True, ROLLED_BACK,
        "Another writer held the engine database longer than the wait limit. The "
        "failed operation was rolled back. Retry the same command after the other "
        "operation finishes.",
        "Databázi enginu déle než je limit čekání držel jiný zapisovač. Neúspěšná "
        "operace byla vrácena zpět. Zopakujte stejný příkaz po dokončení druhé operace.",
    ),
    STORAGE_IO_ERROR: (
        503, False, VERIFY,
        "The operating system reported a storage I/O failure for the engine "
        "database. Stop writing, check the disk, restart the engine and verify the "
        "current state before repeating the command.",
        "Operační systém nahlásil chybu vstupu/výstupu úložiště databáze enginu. "
        "Nepokračujte v zápisech, zkontrolujte disk, restartujte engine a před "
        "opakováním příkazu ověřte aktuální stav.",
    ),
    STORAGE_CORRUPT: (
        500, False, VERIFY,
        "The engine database file is physically damaged or is not a database. Do "
        "not continue writing. Keep the file, run the offline storage check and "
        "restore a verified backup if it fails.",
        "Soubor databáze enginu je fyzicky poškozený nebo to není databáze. "
        "Nepokračujte v zápisech. Soubor ponechte, spusťte offline kontrolu úložiště "
        "a při neúspěchu obnovte ověřenou zálohu.",
    ),
    MEMORY_EXHAUSTED: (
        503, True, ROLLED_BACK,
        "The engine ran out of memory. The failed operation was rolled back; the "
        "last committed state is preserved. Close other work or restart the engine, "
        "then repeat the same command.",
        "Engine vyčerpal dostupnou paměť. Neúspěšná operace byla vrácena zpět; "
        "poslední potvrzený stav zůstal zachován. Ukončete jinou zátěž nebo engine "
        "restartujte a zopakujte stejný příkaz.",
    ),
}


@dataclass(frozen=True)
class StorageFault:
    """A classified environment failure; never a sporting or integrity verdict."""

    kind: str
    source: str  # SQLITE_* name, errno name or "MemoryError"
    http_status: int
    retryable: bool
    failed_operation: str
    message: str
    message_cs: str

    def detail(self) -> dict:
        return {
            "code": self.kind,
            "message": self.message,
            "message_cs": self.message_cs,
            "source": self.source,
            "retryable": self.retryable,
            "failed_operation": self.failed_operation,
        }

    def summary(self) -> str:
        return f"{self.kind} ({self.source}): {self.message}"

    def after_committed_write(self) -> StorageFault:
        """The same fault, raised after this request already committed a write."""
        head, head_cs = _KIND_HEAD[self.kind]
        return replace(
            self,
            retryable=False,
            failed_operation=COMMITTED_VERIFY,
            message=f"{head} {_COMMITTED_TAIL[0]}",
            message_cs=f"{head_cs} {_COMMITTED_TAIL[1]}",
        )


_UNCONFIRMED_CAUSES = {
    STORAGE_FULL: ("The engine storage is full.", "Úložiště enginu je plné."),
    STORAGE_BUSY: ("The engine database is busy.", "Databáze enginu je zaneprázdněná."),
    MEMORY_EXHAUSTED: ("The engine ran out of memory.", "Enginu došla dostupná paměť."),
}


def require_storage_outcome_verification(fault: StorageFault) -> StorageFault:
    """Keep the cause and status, but never promise rollback or safe retry."""
    if fault.failed_operation == VERIFY:
        return fault
    cause_en, cause_cs = _UNCONFIRMED_CAUSES[fault.kind]
    return replace(
        fault,
        failed_operation=VERIFY,
        retryable=False,
        message=f"{cause_en} The outcome is not confirmed. Verify the current state before repeating the command.",
        message_cs=f"{cause_cs} Výsledek operace není potvrzený. Před opakováním příkazu ověřte aktuální stav.",
    )


class StorageUnavailableError(RuntimeError):
    """Raised where a storage fault would otherwise be reported as a domain error.

    Deliberately NOT a ValueError: routers translate ValueError into 409
    conflicts, which would hide an environment failure as invalid input.
    """

    def __init__(self, fault: StorageFault, operation: str | None = None):
        self.fault = fault
        self.operation = operation
        prefix = f"{operation}: " if operation else ""
        super().__init__(prefix + fault.summary())


def _fault(kind: str, source: str) -> StorageFault:
    status, retryable, outcome, message, message_cs = _KIND_TEXT[kind]
    return StorageFault(kind, source, status, retryable, outcome, message, message_cs)


def _sqlite_code(exc: sqlite3.Error) -> int | None:
    code = getattr(exc, "sqlite_errorcode", None)
    if isinstance(code, int):
        return code & 0xFF
    text = str(exc).lower()
    for needle, primary in _MESSAGE_CODE:
        if needle in text:
            return primary
    return None


def _classify_sqlite(exc: sqlite3.Error) -> StorageFault | None:
    primary = _sqlite_code(exc)
    kind = _PRIMARY_KIND.get(primary)
    if kind is None:
        return None
    name = getattr(exc, "sqlite_errorname", None) or _PRIMARY_NAME[primary]
    return _fault(kind, str(name))


def _classify_os(exc: OSError) -> StorageFault | None:
    if isinstance(exc, (ConnectionError, TimeoutError)):
        return None  # network/timeouts are not storage faults
    kind = _ERRNO_KIND.get(exc.errno)
    if kind is None:
        return None
    return require_storage_outcome_verification(_fault(kind, errno.errorcode.get(exc.errno, str(exc.errno))))


def _classify_one(exc: BaseException) -> StorageFault | None:
    if isinstance(exc, StorageUnavailableError):
        return exc.fault
    if isinstance(exc, MemoryError):
        return require_storage_outcome_verification(_fault(MEMORY_EXHAUSTED, "MemoryError"))
    if isinstance(exc, sqlite3.Error):
        return _classify_sqlite(exc)
    if isinstance(exc, OSError):
        return _classify_os(exc)
    return None


def classify_storage_error(exc: BaseException | None) -> StorageFault | None:
    """Return the storage fault behind ``exc`` (its DBAPI ``orig`` or cause chain)."""
    seen: set[int] = set()
    pending = [exc]
    while pending and len(seen) < 32:
        current = pending.pop(0)
        if current is None or id(current) in seen:
            continue
        seen.add(id(current))
        fault = _classify_one(current)
        if fault is not None:
            return fault
        orig = getattr(current, "orig", None)
        if isinstance(orig, BaseException):
            pending.append(orig)
        pending.append(current.__cause__)
        pending.append(current.__context__)
    return None


def is_missing_schema_object(exc: BaseException) -> bool:
    """True only for an absent table/column of an older database, never a fault."""
    if classify_storage_error(exc) is not None:
        return False
    text = str(getattr(exc, "orig", exc)).lower()
    return "no such table" in text or "no such column" in text
