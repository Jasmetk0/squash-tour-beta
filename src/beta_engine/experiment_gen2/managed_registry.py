"""Private opt-in catalogue for native L5 files; never stores sporting history."""

import os
import re
import sqlite3
import stat
from collections.abc import Callable, Iterator
from contextlib import closing, contextmanager
from dataclasses import dataclass, field
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

from beta_engine.domain.run_containers import normalize_run_display_name

_APPLICATION_ID = 0x47524332  # GRC2
_SCHEMA_VERSION = 2
_SUFFIXES = ("", "-journal", "-wal", "-shm")
_KEY = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9._:-]{0,127}")
_STORAGE_ID = re.compile(r"[a-f0-9]{32}")
_REVIEW_SHA = re.compile(r"[a-f0-9]{64}")
_CREATE_TABLE = """
CREATE TABLE managed_run (
    command_id TEXT PRIMARY KEY NOT NULL,
    display_name TEXT NOT NULL,
    package_key TEXT,
    review_fingerprint TEXT CHECK (review_fingerprint IS NULL OR length(review_fingerprint) = 64),
    storage_id TEXT UNIQUE NOT NULL,
    state TEXT NOT NULL,
    run_id TEXT UNIQUE,
    branch_id TEXT,
    CHECK (
        (state IN ('creating', 'cancelled') AND run_id IS NULL AND branch_id IS NULL) OR
        (state = 'ready' AND run_id IS NOT NULL AND branch_id IS NOT NULL)
    )
)
""".strip()
_CREATE_INDEX = (
    "CREATE UNIQUE INDEX managed_run_name ON managed_run(display_name) "
    "WHERE state IN ('creating', 'ready')"
)


class ManagedRegistryError(RuntimeError):
    """Base error safe to show in the local operator UI."""


class ManagedConflictError(ManagedRegistryError):
    """An existing reservation or a different request prevents this operation."""


class ManagedNotFoundError(ManagedRegistryError):
    """No ready catalogue entry in the supplied exact Run and Branch scope."""


class ManagedStorageError(ManagedRegistryError):
    """The configured storage does not pass managed ownership checks."""


@dataclass(frozen=True)
class ManagedIdentity:
    run_id: str
    branch_id: str
    review_fingerprint: str | None = None
    sporting_run_id: str | None = None


@dataclass(frozen=True)
class ManagedRun:
    run_id: str
    branch_id: str
    display_name: str
    package_key: str | None


@dataclass(frozen=True)
class ManagedPending:
    """The minimum reviewed reservation needed to resume on a fresh client."""

    command_id: str
    display_name: str
    package_key: str | None
    review_fingerprint: str


@dataclass(frozen=True)
class ManagedOpen:
    """Server-only filesystem handle; API responses must serialize `run` only."""

    run: ManagedRun
    path: Path
    file_identity: tuple[int, int]
    # The open runtime of this very file, when it may answer Viewer pages (see saved_reader.vouch).
    career: object = field(default=None, compare=False, repr=False)
    sporting_run_id_override: str | None = None

    @property
    def sporting_run_id(self) -> str:
        return self.sporting_run_id_override or self.run.run_id


def _key(value: str) -> str:
    if not isinstance(value, str) or _KEY.fullmatch(value) is None:
        raise ValueError("Invalid managed catalogue identifier")
    return value


def _review_sha(value: str | None) -> str | None:
    if value is not None and (
        not isinstance(value, str) or _REVIEW_SHA.fullmatch(value) is None
    ):
        raise ValueError("Invalid managed creation review fingerprint")
    return value


def _stat(path: Path) -> os.stat_result | None:
    try:
        info = path.lstat()
    except FileNotFoundError:
        return None
    if stat.S_ISLNK(info.st_mode) or (
        getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
    ):
        raise ManagedStorageError("Managed storage cannot contain linked paths")
    return info


def _own(info: os.stat_result) -> None:
    if hasattr(os, "geteuid") and info.st_uid != os.geteuid():
        raise ManagedStorageError("Managed storage must be owned by this operator")


def _directory(path: Path, *, private: bool = True) -> os.stat_result:
    info = _stat(path)
    if info is None or not stat.S_ISDIR(info.st_mode):
        raise ManagedStorageError("Managed storage directory is unavailable")
    if private:
        _own(info)
        if os.name == "posix" and info.st_mode & 0o077:
            raise ManagedStorageError(
                "Managed storage directory must be private (0700)"
            )
    return info


def _identity(info: os.stat_result) -> tuple[int, int]:
    return info.st_dev, info.st_ino


def _mkdir_private(path: Path) -> os.stat_result:
    try:
        path.mkdir(mode=0o700)
    except FileExistsError:
        pass
    return _directory(path)


def _file(path: Path, *, require_main: bool = False) -> os.stat_result | None:
    main = None
    for suffix in _SUFFIXES:
        info = _stat(path.with_name(path.name + suffix))
        if info is None:
            continue
        _own(info)
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
            raise ManagedStorageError(
                "Managed storage must use ordinary unlinked files"
            )
        if not suffix:
            main = info
        elif main is None:
            raise ManagedStorageError(
                "Managed storage has a sidecar without its database"
            )
    if main is None and require_main:
        raise ManagedStorageError("The registered Run database is unavailable")
    return main


def _require_no_sidecars(path: Path) -> None:
    if any(_stat(path.with_name(path.name + suffix)) is not None for suffix in _SUFFIXES[1:]):
        raise ManagedStorageError("Close the career database before replacing its SQLite file")


def _sync(path: Path, *, directory: bool = False) -> None:
    if directory and os.name != "posix":
        # Ordinary process restart is supported; portable directory fsync is not.
        return
    flags = (os.O_RDONLY if directory else os.O_RDWR) | getattr(os, "O_BINARY", 0)
    flags |= getattr(os, "O_NOFOLLOW", 0)
    if directory:
        flags |= getattr(os, "O_DIRECTORY", 0)
    descriptor = os.open(path, flags)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


class ManagedRegistry:
    """One single-operator catalogue, separate from the stock Run registry.

    Both callbacks are trusted server adapters. `initialize` produces a complete
    independently readable L5 file in a supplied fresh directory. `inspect`
    authoritatively validates the requested name and versioned package origin,
    exact current branch, and on-disk Run identity. It must not write history.
    For pinned reservations, both adapters return the fingerprint of the exact
    native origin independently retrieved or written to that file.
    """

    def __init__(
        self,
        root: Path,
        *,
        initialize: Callable[[Path, str, str | None], ManagedIdentity],
        inspect: Callable[[Path, str, str | None], ManagedIdentity],
    ):
        self._root = Path(root).absolute()
        if self._root == self._root.parent or ".." in self._root.parts:
            raise ManagedStorageError("Select a dedicated managed storage directory")
        try:
            for parent in reversed(self._root.parents):
                _directory(parent, private=False)
            self._root_identity = _identity(_mkdir_private(self._root))
            self._runs = self._root / "runs"
            self._runs_identity = _identity(_mkdir_private(self._runs))
            self._db = self._root / "catalogue.sqlite"
            self._initialize = initialize
            self._inspect = inspect
            with self._transaction(bootstrap=True) as db:
                current_id = db.execute("PRAGMA application_id").fetchone()[0]
                version = db.execute("PRAGMA user_version").fetchone()[0]
                if current_id == 0 and version == 0:
                    if db.execute("SELECT 1 FROM sqlite_schema LIMIT 1").fetchone():
                        raise ManagedStorageError(
                            "Managed storage catalogue has an unknown format"
                        )
                    db.execute(_CREATE_TABLE)
                    db.execute(_CREATE_INDEX)
                    db.execute(f"PRAGMA application_id = {_APPLICATION_ID}")
                    db.execute(f"PRAGMA user_version = {_SCHEMA_VERSION}")
                else:
                    self._require_schema(db)
            self._db_identity = _identity(_file(self._db, require_main=True))
            _sync(self._root, directory=True)
            _sync(self._root.parent, directory=True)
        except OSError as exc:
            raise ManagedStorageError(
                "Cannot establish private managed storage"
            ) from exc

    @staticmethod
    def _require_schema(db: sqlite3.Connection) -> None:
        if (
            db.execute("PRAGMA application_id").fetchone()[0] != _APPLICATION_ID
            or db.execute("PRAGMA user_version").fetchone()[0] != _SCHEMA_VERSION
        ):
            raise ManagedStorageError("Managed storage catalogue has an unknown format")
        rows = db.execute(
            "SELECT name, sql FROM sqlite_schema WHERE sql IS NOT NULL ORDER BY name"
        ).fetchall()
        if [tuple(row) for row in rows] != [
            ("managed_run", _CREATE_TABLE),
            ("managed_run_name", _CREATE_INDEX),
        ]:
            raise ManagedStorageError("Managed storage catalogue schema is not intact")

    def _check_root(self) -> None:
        for parent in reversed(self._root.parents):
            _directory(parent, private=False)
        if (
            _identity(_directory(self._root)) != self._root_identity
            or _identity(_directory(self._runs)) != self._runs_identity
        ):
            raise ManagedStorageError(
                "Managed storage moved; restart with the correct location"
            )

    @contextmanager
    def _connection(self, *, bootstrap: bool = False) -> Iterator[sqlite3.Connection]:
        try:
            self._check_root()
            initial_file = _file(self._db, require_main=not bootstrap)
            if not bootstrap and _identity(initial_file) != self._db_identity:
                raise ManagedStorageError(
                    "Managed catalogue moved; restart with the correct location"
                )
            mode = "rwc" if bootstrap else "rw"
            with closing(
                sqlite3.connect(
                    self._db.as_uri() + f"?mode={mode}",
                    uri=True,
                    timeout=15,
                    isolation_level=None,
                )
            ) as db:
                db.row_factory = sqlite3.Row
                db.execute("PRAGMA trusted_schema = OFF")
                db.execute("PRAGMA synchronous = FULL")
                if not bootstrap:
                    self._require_schema(db)
                yield db
                if (
                    not bootstrap
                    and _identity(_file(self._db, require_main=True))
                    != self._db_identity
                ):
                    raise ManagedStorageError(
                        "Managed catalogue moved; restart with the correct location"
                    )
        except sqlite3.IntegrityError:
            raise
        except sqlite3.Error as exc:
            code = getattr(exc, "sqlite_errorcode", 0) & 255
            if code in (
                sqlite3.SQLITE_BUSY,
                sqlite3.SQLITE_LOCKED,
            ):
                raise ManagedConflictError(
                    "Managed storage is busy; retry the same command"
                ) from exc
            raise ManagedStorageError(
                "Managed catalogue storage failed validation"
            ) from exc
        except OSError as exc:
            raise ManagedStorageError(
                "Managed catalogue storage is unavailable"
            ) from exc

    @contextmanager
    def _transaction(self, *, bootstrap: bool = False) -> Iterator[sqlite3.Connection]:
        with self._connection(bootstrap=bootstrap) as db:
            db.execute("BEGIN IMMEDIATE")
            with db:
                yield db
                if (
                    not bootstrap
                    and _identity(_file(self._db, require_main=True))
                    != self._db_identity
                ):
                    raise ManagedStorageError(
                        "Managed catalogue moved; restart with the correct location"
                    )

    @staticmethod
    def _run(row: sqlite3.Row) -> ManagedRun:
        return ManagedRun(
            row["run_id"],
            row["branch_id"],
            row["display_name"],
            row["package_key"],
        )

    def _home(self, row: sqlite3.Row) -> Path:
        return self._home_for_storage_id(row["storage_id"])

    def _home_for_storage_id(self, storage_id: str) -> Path:
        self._check_root()
        if not isinstance(storage_id, str) or _STORAGE_ID.fullmatch(storage_id) is None:
            raise ManagedStorageError(
                "Managed catalogue contains an invalid storage identity"
            )
        return self._runs / storage_id

    def _recovery_path(self, row: sqlite3.Row) -> Path:
        home = self._home(row)
        if _stat(home) is not None:
            _directory(home)
        return home / "career.sqlite"

    def reserved_import_recovery_path(self, command_id: str, storage_id: str) -> Path:
        """Resolve a journal slot only when it matches the named reservation."""
        with self._connection() as db:
            row = self._reserved_import_row(db, _key(command_id), storage_id)
        return self._recovery_path(row)

    def replacement_recovery_path(self, run_id: str, storage_id: str) -> Path:
        """Resolve the ready career's validated slot even if its database is missing."""
        row = self._ready_run_row(run_id)
        if row["storage_id"] != storage_id:
            raise ManagedConflictError("Replacement journal differs from the target Run storage slot")
        return self._recovery_path(row)

    def _verified(
        self, path: Path, row: sqlite3.Row
    ) -> tuple[ManagedIdentity, tuple[int, int]]:
        before = _file(path, require_main=True)
        try:
            value = self._inspect(path, row["display_name"], row["package_key"])
            if not isinstance(value, ManagedIdentity):
                raise TypeError("Registry inspector returned no verified identity")
            _key(value.run_id)
            _key(value.branch_id)
            _review_sha(value.review_fingerprint)
            reserved_review = _review_sha(row["review_fingerprint"])
        except Exception as exc:
            raise ManagedStorageError(
                "Run storage did not pass native identity verification"
            ) from exc
        after = _file(path, require_main=True)
        if _identity(before) != _identity(after):
            raise ManagedStorageError("Run storage changed while opening; retry")
        if reserved_review is not None and value.review_fingerprint != reserved_review:
            raise ManagedStorageError(
                "Run storage differs from its reserved creation review"
            )
        if row["state"] == "ready" and (value.run_id, value.branch_id) != (
            row["run_id"],
            row["branch_id"],
        ):
            raise ManagedStorageError(
                "Run storage does not belong to this catalogue entry"
            )
        return value, _identity(after)

    def list_runs(self) -> tuple[ManagedRun, ...]:
        """List ready descriptors only. No pending state or local paths leak."""
        with self._connection() as db:
            rows = db.execute(
                "SELECT * FROM managed_run WHERE state = 'ready' ORDER BY display_name, run_id"
            ).fetchall()
        return tuple(self._run(row) for row in rows)

    def _import_catalogue(self, resuming_command: str | None) -> tuple[tuple[ManagedRun, ...], set[str]]:
        """Read ready runs and all reserved names from the same catalogue snapshot."""
        with self._connection() as db:
            rows = db.execute(
                "SELECT state, command_id, display_name, run_id, branch_id, package_key "
                "FROM managed_run WHERE state IN ('creating', 'ready') ORDER BY display_name, run_id"
            ).fetchall()
        ready = tuple(self._run(row) for row in rows if row["state"] == "ready")
        # A retry may own an unpublished reservation from before the journal write.
        # reserve_imported_storage still checks the exact name, package and review.
        reserved = {
            row["display_name"] for row in rows
            if row["state"] == "creating" and row["command_id"] != resuming_command
        }
        return ready, reserved

    def list_pending(self) -> tuple[ManagedPending, ...]:
        """Read exact pinned creation reservations without opening any Run."""
        with self._connection() as db:
            rows = db.execute(
                "SELECT command_id, display_name, package_key, review_fingerprint "
                "FROM managed_run WHERE state = 'creating' AND review_fingerprint IS NOT NULL "
                "ORDER BY display_name, command_id"
            ).fetchall()
        records = []
        for command, name, key, fingerprint in rows:
            try:
                _key(command)
                if normalize_run_display_name(name) != name:
                    raise ValueError("Reservation name is not canonical")
                if key is not None:
                    _key(key)
                _review_sha(fingerprint)
            except ValueError as exc:
                raise ManagedStorageError(
                    "Pending creation receipt has an invalid format"
                ) from exc
            records.append(ManagedPending(command, name, key, fingerprint))
        return tuple(records)

    def open(
        self, run_id: str, branch_id: str, *, exposed: Callable[[ManagedRun], bool] | None = None,
    ) -> ManagedOpen:
        _key(run_id)
        _key(branch_id)
        with self._connection() as db:
            row = db.execute(
                "SELECT * FROM managed_run WHERE run_id = ? AND branch_id = ? AND state = 'ready'",
                (run_id, branch_id),
            ).fetchone()
        if row is None:
            raise ManagedNotFoundError("Managed Run or Branch was not found")
        run = self._run(row)
        if exposed is not None and not exposed(run):
            raise ManagedNotFoundError("Managed Run or Branch was not found")
        home = self._home(row)
        _directory(home)
        path = home / "career.sqlite"
        verified, identity = self._verified(path, row)
        return ManagedOpen(run, path, identity, sporting_run_id_override=verified.sporting_run_id)

    def _reserve(
        self,
        command_id: str,
        name: str,
        package_key: str | None,
        review_fingerprint: str | None,
    ) -> None:
        with self._transaction() as db:
            row = db.execute(
                "SELECT * FROM managed_run WHERE command_id = ?", (command_id,)
            ).fetchone()
            if row is not None:
                if (
                    row["display_name"],
                    row["package_key"],
                    row["review_fingerprint"],
                ) != (
                    name,
                    package_key,
                    review_fingerprint,
                ):
                    raise ManagedConflictError(
                        "Creation command was already used with different inputs"
                    )
                if row["state"] == "cancelled":
                    raise ManagedConflictError(
                        "Creation command was cancelled; review a new command"
                    )
                return
            storage_id = uuid4().hex
            if _stat(self._runs / storage_id) is not None:
                raise ManagedStorageError(
                    "Fresh managed storage unexpectedly already exists"
                )
            try:
                db.execute(
                    "INSERT INTO managed_run(command_id, display_name, package_key, review_fingerprint, "
                    "storage_id, state) VALUES (?, ?, ?, ?, ?, 'creating')",
                    (command_id, name, package_key, review_fingerprint, storage_id),
                )
            except sqlite3.IntegrityError as exc:
                raise ManagedConflictError(
                    "That Run name is reserved or already in use"
                ) from exc

    def _ready(
        self, db: sqlite3.Connection, row: sqlite3.Row, path: Path, *, expected_run_id: str | None = None,
    ) -> ManagedRun:
        identity, _ = self._verified(path, row)
        if expected_run_id is not None and identity.run_id != expected_run_id:
            raise ManagedConflictError("Reserved import file belongs to another Run")
        # Also performed by restart reconciliation, including a process loss
        # between the atomic rename and the original directory sync.
        _sync(path.parent, directory=True)
        _sync(self._runs, directory=True)
        try:
            db.execute(
                "UPDATE managed_run SET state = 'ready', run_id = ?, branch_id = ? WHERE command_id = ?",
                (identity.run_id, identity.branch_id, row["command_id"]),
            )
        except sqlite3.IntegrityError as exc:
            raise ManagedConflictError(
                "That native Run identity is already registered"
            ) from exc
        return ManagedRun(
            identity.run_id, identity.branch_id, row["display_name"], row["package_key"]
        )

    def create(
        self,
        *,
        command_id: str,
        name: str,
        package_key: str | None = None,
        review_fingerprint: str | None = None,
    ) -> ManagedRun:
        """Replay a reviewed exact creation idempotently; publish only validated L5."""
        command_id = _key(command_id)
        name = normalize_run_display_name(name)
        if package_key is not None:
            _key(package_key)
        self._reserve(command_id, name, package_key, _review_sha(review_fingerprint))
        # A committed reservation precedes all filesystem initialization. One
        # writer covers this application-owned atomic publication and metadata
        # transition, not gameplay traffic or any sporting history.
        with self._transaction() as db:
            row = db.execute(
                "SELECT * FROM managed_run WHERE command_id = ?", (command_id,)
            ).fetchone()
            if row["state"] == "cancelled":
                raise ManagedConflictError(
                    "Creation command was cancelled; review a new command"
                )
            home = self._home(row)
            if row["state"] == "ready":
                _directory(home)
                self._verified(home / "career.sqlite", row)
                return self._run(row)
            _mkdir_private(home)
            path = home / "career.sqlite"
            if _file(path) is None:
                self._publish(row, home, path)
            return self._ready(db, row, path)

    def _publish(self, row: sqlite3.Row, home: Path, path: Path) -> None:
        with TemporaryDirectory(prefix=".creating-", dir=home) as work:
            staging = Path(work) / "opening.sqlite"
            try:
                created = self._initialize(
                    staging, row["display_name"], row["package_key"]
                )
            except Exception as exc:
                raise ManagedStorageError(
                    "Native Run creation did not complete; retry the same command"
                ) from exc
            verified, _ = self._verified(staging, row)
            reserved_review = row["review_fingerprint"]
            if (
                not isinstance(created, ManagedIdentity)
                or (created.run_id, created.branch_id)
                != (verified.run_id, verified.branch_id)
                or (
                    reserved_review is not None
                    and created.review_fingerprint != reserved_review
                )
                or any(
                    _stat(staging.with_name(staging.name + suffix)) is not None
                    for suffix in _SUFFIXES[1:]
                )
            ):
                raise ManagedStorageError(
                    "Native creation did not produce a closed, exact Run database"
                )
            _sync(staging)
            if _file(path) is not None:
                raise ManagedStorageError(
                    "Reserved Run storage changed during creation"
                )
            # Both paths are inside the private, server-named reservation. The
            # SQLite writer lock prevents a second catalogue publisher. Rename
            # rather than linking, so interrupted native staging cannot leave
            # the final database multiply linked.
            os.replace(staging, path)

    def recover(
        self, *, reserved_commands: frozenset[str] = frozenset(), reserved_slots: frozenset[str] = frozenset(),
    ) -> tuple[ManagedRun, ...]:
        """At startup only: finish verified publication, never run new creation."""
        with self._connection() as db:
            keys = db.execute(
                "SELECT command_id, storage_id FROM managed_run WHERE state = 'creating' ORDER BY command_id"
            ).fetchall()
        ready = []
        for command_id, storage_id in keys:
            if command_id in reserved_commands or storage_id in reserved_slots:
                continue
            try:
                with self._transaction() as db:
                    row = db.execute(
                        "SELECT * FROM managed_run WHERE command_id = ? AND state = 'creating'",
                        (command_id,),
                    ).fetchone()
                    if row is None:
                        continue
                    home = self._home(row)
                    if _stat(home) is None:
                        continue
                    _directory(home)
                    path = home / "career.sqlite"
                    if _file(path) is not None:
                        record = self._ready(db, row, path)
                    else:
                        continue
                ready.append(record)
            except (ManagedConflictError, ManagedStorageError):
                # Preserve an unresolved reservation and all evidence. Other
                # independent careers may still be recovered or opened.
                continue
        return tuple(ready)

    def cancel(self, command_id: str) -> None:
        """Cancel an unpublished reservation, retaining its command tombstone."""
        command_id = _key(command_id)
        with self._transaction() as db:
            row = db.execute(
                "SELECT * FROM managed_run WHERE command_id = ?", (command_id,)
            ).fetchone()
            if row is None:
                raise ManagedNotFoundError("Pending creation command was not found")
            if row["state"] == "cancelled":
                return
            home = self._home(row)
            if row["state"] == "ready":
                raise ManagedConflictError("Cannot cancel a published Run")
            if _stat(home) is not None:
                _directory(home)
                if _file(home / "career.sqlite") is not None:
                    raise ManagedConflictError("Cannot cancel a published Run")
            db.execute(
                "UPDATE managed_run SET state = 'cancelled' WHERE command_id = ?",
                (command_id,),
            )

    def _prepare_staged_import(
        self,
        *,
        name: str,
        package_key: str | None,
        staged_path: Path,
        expected_run_id: str | None = None,
    ) -> tuple[str, Path, ManagedIdentity]:
        clean_name = normalize_run_display_name(name)
        if package_key is not None:
            _key(package_key)
        staged = Path(staged_path).absolute()
        if _file(staged, require_main=True) is None or any(
            _stat(staged.with_name(staged.name + suffix)) is not None for suffix in _SUFFIXES[1:]
        ):
            raise ManagedStorageError("Imported Run staging file must be a closed single file")
        try:
            verified = self._inspect(staged, clean_name, package_key)
            if not isinstance(verified, ManagedIdentity):
                raise TypeError("Registry inspector returned no verified identity")
            if expected_run_id is not None and verified.run_id != expected_run_id:
                raise ValueError("Replacement Run identity differs from target run_id")
            _key(verified.run_id)
            _key(verified.branch_id)
            _review_sha(verified.review_fingerprint)
        except Exception as exc:
            raise ManagedStorageError("Imported Run did not pass native identity verification") from exc
        return clean_name, staged, verified

    def reserve_imported_storage(
        self,
        *,
        command_id: str,
        name: str,
        package_key: str | None,
        review_fingerprint: str | None,
    ) -> tuple[str, Path, ManagedRun | None]:
        """Phase 1 of crash-safe import: durably reserve a storage_id before touching runs/."""
        command_id = _key(command_id)
        clean_name = normalize_run_display_name(name)
        if package_key is not None:
            _key(package_key)
        clean_review = _review_sha(review_fingerprint)
        with self._transaction() as db:
            existing = db.execute("SELECT * FROM managed_run WHERE command_id = ?", (command_id,)).fetchone()
            if existing is not None:
                if existing["state"] == "cancelled":
                    raise ManagedConflictError("Import command was cancelled; start a fresh import")
                if (existing["display_name"], existing["package_key"], existing["review_fingerprint"]) != (
                    clean_name,
                    package_key,
                    clean_review,
                ):
                    raise ManagedConflictError("Import command_id conflicts with an existing catalogue entry")
                ready = self._run(existing) if existing["state"] == "ready" else None
                return existing["storage_id"], self._home(existing), ready
            storage_id = uuid4().hex
            home = self._runs / storage_id
            if _stat(home) is not None:
                raise ManagedStorageError("Fresh managed storage unexpectedly already exists")
            try:
                db.execute(
                    "INSERT INTO managed_run(command_id, display_name, package_key, review_fingerprint, "
                    "storage_id, state) VALUES (?, ?, ?, ?, ?, 'creating')",
                    (command_id, clean_name, package_key, clean_review, storage_id),
                )
            except sqlite3.IntegrityError as exc:
                raise ManagedConflictError("Imported display name is reserved or already in use") from exc
            return storage_id, home, None

    def publish_reserved_import(
        self,
        *,
        command_id: str,
        staged_path: Path,
        expected_run_id: str,
        expected_storage_id: str | None = None,
        after_file_swap: Callable[[], None] | None = None,
    ) -> ManagedRun:
        """Phase 2+3 of crash-safe import: place staged file in reserved home and commit ready row."""
        command_id = _key(command_id)
        expected_run_id = _key(expected_run_id)
        staged = Path(staged_path).absolute()
        with self._transaction() as db:
            row = self._reserved_import_row(db, command_id, expected_storage_id)
            if row["state"] == "cancelled":
                raise ManagedConflictError("Import command was cancelled; start a fresh import")
            home = self._home(row)
            dest = home / "career.sqlite"
            if row["state"] == "ready":
                return self._open_published_import(row, dest, expected_run_id)
            self._require_unused_import_identity(db, expected_run_id)
            self._place_reserved_file(staged, dest)
            if after_file_swap is not None:
                after_file_swap()
            return self._ready(db, row, dest, expected_run_id=expected_run_id)

    @staticmethod
    def _reserved_import_row(db: sqlite3.Connection, command_id: str, expected_storage_id: str | None) -> sqlite3.Row:
        row = db.execute("SELECT * FROM managed_run WHERE command_id = ?", (command_id,)).fetchone()
        if row is None:
            raise ManagedNotFoundError("Reserved import command was not found")
        if expected_storage_id is not None and row["storage_id"] != expected_storage_id:
            raise ManagedConflictError("Import reservation differs from the journal storage slot")
        return row

    def _open_published_import(self, row: sqlite3.Row, dest: Path, run_id: str) -> ManagedRun:
        if row["run_id"] != run_id:
            raise ManagedConflictError("Reserved import belongs to another Run")
        _directory(dest.parent)
        self._verified(dest, row)
        return self._run(row)

    @staticmethod
    def _require_unused_import_identity(db: sqlite3.Connection, run_id: str) -> None:
        if db.execute("SELECT 1 FROM managed_run WHERE run_id = ? AND state = 'ready'", (run_id,)).fetchone():
            raise ManagedConflictError("Import Run identity is already registered")

    def _place_reserved_file(self, staged: Path, dest: Path) -> None:
        _mkdir_private(dest.parent)
        if _file(dest) is not None:
            _require_no_sidecars(dest)
            return
        _file(staged, require_main=True)
        _require_no_sidecars(staged)
        _sync(staged)
        os.replace(staged, dest)
        _sync(dest.parent, directory=True)
        _sync(self._runs, directory=True)

    def _ready_run_row(self, run_id: str) -> sqlite3.Row:
        run_id = _key(run_id)
        with self._connection() as db:
            row = db.execute(
                "SELECT * FROM managed_run WHERE run_id = ? AND state = 'ready'",
                (run_id,),
            ).fetchone()
        if row is None:
            raise ManagedNotFoundError("Target Run was not found")
        return row

    def get_ready_storage_info(self, run_id: str) -> dict[str, object]:
        """Return verified storage location and current catalogue metadata for one ready Run."""
        row = self._ready_run_row(run_id)
        home = self._home(row)
        _directory(home)
        dest = home / "career.sqlite"
        _file(dest, require_main=True)
        return {
            "run_id": row["run_id"],
            "branch_id": row["branch_id"],
            "display_name": row["display_name"],
            "package_key": row["package_key"],
            "review_fingerprint": row["review_fingerprint"],
            "storage_id": row["storage_id"],
            "home": home,
            "path": dest,
        }

    def reconcile_replaced_metadata(
        self,
        *,
        run_id: str,
        name: str,
        package_key: str | None,
        expected_path: Path,
    ) -> ManagedRun:
        """Startup recovery: align catalogue metadata with an already-swapped verified career.sqlite."""
        run_id = _key(run_id)
        clean_name, dest, verified = self._prepare_staged_import(
            name=name, package_key=package_key, staged_path=expected_path, expected_run_id=run_id
        )
        with self._transaction() as db:
            row = db.execute(
                "SELECT * FROM managed_run WHERE run_id = ? AND state = 'ready'",
                (run_id,),
            ).fetchone()
            if row is None:
                raise ManagedNotFoundError("Target Run for recovery reconciliation was not found")
            if self._home(row) / "career.sqlite" != dest:
                raise ManagedStorageError("Recovery path does not match registered storage directory")
            try:
                db.execute(
                    "UPDATE managed_run SET display_name = ?, package_key = ?, review_fingerprint = ?, branch_id = ? "
                    "WHERE run_id = ? AND state = 'ready'",
                    (clean_name, package_key, verified.review_fingerprint, verified.branch_id, run_id),
                )
            except sqlite3.IntegrityError as exc:
                raise ManagedConflictError("Recovered display name conflicts with another local Run") from exc
            updated = db.execute(
                "SELECT * FROM managed_run WHERE run_id = ? AND state = 'ready'",
                (run_id,),
            ).fetchone()
            self._verified(dest, updated)
            return ManagedRun(verified.run_id, verified.branch_id, clean_name, package_key)

    def audit_storage_consistency(self) -> dict[str, list[str]]:
        """Read-only audit comparing catalogue entries against runs/ directories; never deletes files."""
        with self._connection() as db:
            rows = db.execute("SELECT run_id, storage_id, state FROM managed_run").fetchall()
        known_storage = {row["storage_id"] for row in rows}
        missing_databases = sorted(
            row["run_id"]
            for row in rows
            if row["state"] == "ready" and _stat(self._runs / row["storage_id"] / "career.sqlite") is None
        )
        untracked_run_dirs = [
            child.name
            for child in sorted(self._runs.iterdir(), key=lambda p: p.name)
            if child.name not in known_storage and _stat(child / "career.sqlite") is not None
        ]
        return {
            "missing_databases": missing_databases,
            "untracked_run_dirs": untracked_run_dirs,
        }

    def register_imported(
        self,
        *,
        command_id: str,
        name: str,
        package_key: str | None,
        staged_path: Path,
        after_file_swap: Callable[[], None] | None = None,
    ) -> ManagedRun:
        """Atomically publish a pre-validated staged L5 database as a new ready Run."""
        clean_name, staged, verified = self._prepare_staged_import(
            name=name, package_key=package_key, staged_path=staged_path
        )
        _storage_id, _home, already = self.reserve_imported_storage(
            command_id=command_id,
            name=clean_name,
            package_key=package_key,
            review_fingerprint=verified.review_fingerprint,
        )
        if already is not None:
            if already.run_id != verified.run_id:
                raise ManagedConflictError("Import command_id conflicts with an existing catalogue entry")
            return already
        return self.publish_reserved_import(
            command_id=command_id,
            staged_path=staged,
            expected_run_id=verified.run_id,
            after_file_swap=after_file_swap,
        )

    def replace_imported(
        self,
        *,
        run_id: str,
        name: str,
        package_key: str | None,
        staged_path: Path,
        before_swap: Callable[[Path, str], None],
        after_file_swap: Callable[[], None] | None = None,
    ) -> ManagedRun:
        """Atomically replace an existing ready Run after caller safety-backup callback."""
        run_id = _key(run_id)
        clean_name, staged, verified = self._prepare_staged_import(
            name=name, package_key=package_key, staged_path=staged_path, expected_run_id=run_id
        )
        with self._transaction() as db:
            row = db.execute(
                "SELECT * FROM managed_run WHERE run_id = ? AND state = 'ready'",
                (run_id,),
            ).fetchone()
            if row is None:
                raise ManagedNotFoundError("Target Run for replacement was not found")
            home = self._home(row)
            _directory(home)
            dest = home / "career.sqlite"
            _file(dest, require_main=True)
            try:
                db.execute(
                    "UPDATE managed_run SET display_name = ?, package_key = ?, review_fingerprint = ?, branch_id = ? "
                    "WHERE run_id = ? AND state = 'ready'",
                    (clean_name, package_key, verified.review_fingerprint, verified.branch_id, run_id),
                )
            except sqlite3.IntegrityError as exc:
                raise ManagedConflictError("Replacement display name conflicts with another local Run") from exc
            before_swap(dest, row["display_name"])
            _sync(staged)
            _require_no_sidecars(dest)
            _sync(home, directory=True)
            os.replace(staged, dest)
            _sync(home, directory=True)
            if after_file_swap is not None:
                after_file_swap()
            updated = db.execute("SELECT * FROM managed_run WHERE run_id = ? AND state = 'ready'", (run_id,)).fetchone()
            self._verified(dest, updated)
            return ManagedRun(verified.run_id, verified.branch_id, clean_name, package_key)
