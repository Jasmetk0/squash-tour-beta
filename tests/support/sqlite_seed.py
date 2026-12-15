"""A closed SQLite backup for tests which require independent writable databases."""

import json
import sqlite3
from contextlib import closing
from dataclasses import dataclass, field
from hashlib import file_digest, sha256
from pathlib import Path
from tempfile import TemporaryDirectory


def _require_standalone(path: Path) -> None:
    for suffix in ("-wal", "-shm", "-journal"):
        sidecar = path.with_name(path.name + suffix)
        try:
            sidecar.lstat()
        except FileNotFoundError:
            continue
        raise FileExistsError(f"Unexpected SQLite sidecar at {sidecar}")


def finish_seed_server(server) -> None:
    """Do not capture an interrupted or still-running HTTP fixture."""
    if server.thread.is_alive():
        server.server.should_exit = True
        server.thread.join(timeout=10)
    if server.thread.is_alive():
        raise RuntimeError("Seed API server did not stop")
    runtime = getattr(server.app.state, "runtime", None)
    if runtime is not None:
        runtime.repository._engine.dispose()


def _require_calendar(clock, expected):
    # JSON equality here distinguishes e.g. a Boolean offset from the integer 1.
    if json.dumps(clock, sort_keys=True, allow_nan=False) != json.dumps(expected, sort_keys=True):
        raise AssertionError("Unexpected calendar in the shared input")


def _w52_clock(view):
    if view["saved"] is not True or (view["run_id"], view["branch_id"]) != ("run", "branch"):
        raise AssertionError("W52 needs a clean Saved Run and Branch")
    expected = {
        "schema_version": "run_calendar.v1", "weeks_per_year": 52,
        "season_start_year_week": 1, "start_year": 2030, "season_count": 2,
    }
    _require_calendar(view["run_calendar"], expected)
    _require_position(view["state"]["week"], expected)
    _require_players(view["players"])
    return expected


def _require_position(position, expected):
    _require_calendar(position["calendar"], expected)
    clock = position["season_index"], position["week"]
    if clock != (0, 4) or any(type(value) is not int for value in clock):
        raise AssertionError("Expected season index zero and week four")


def _player_id(player):
    value = player["player_id"]
    if not isinstance(value, str) or not value.strip():
        raise AssertionError("Expected non-empty player identifiers")
    return value


def _require_players(players):
    ids = [_player_id(player) for player in players]
    if (len(ids), len(set(ids))) != (8, 8):
        raise AssertionError("Expected eight distinct players")


def _require_backup_head(dst, expected_head):
    rows = dst.execute(
        "SELECT s.revision_id FROM run_branches b JOIN branch_saved_revisions s "
        "ON b.run_id=s.run_id AND b.branch_id=s.branch_id AND b.saved_head_revision_id=s.revision_id "
        "WHERE b.run_id='run' AND b.branch_id='branch'"
    ).fetchall()
    if rows != [(expected_head,)]:
        raise AssertionError("SQLite backup differs from the inspected Saved HEAD")


def _validate_backup(dst, expected_head, expected_calendar):
    if dst.execute("PRAGMA quick_check").fetchall() != [("ok",)]:
        raise AssertionError("Invalid SQLite backup")
    _require_backup_head(dst, expected_head)
    if expected_calendar is not None:
        (metadata,), = dst.execute("SELECT metadata_json FROM runs WHERE run_id='run'").fetchall()
        _require_calendar(json.loads(metadata)["run_calendar"], expected_calendar)


def _digest(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").digest()


@dataclass(frozen=True, slots=True)
class SQLiteSeed:
    """Keep immutable bytes only. No path is shared between test writers."""

    image: bytes = field(repr=False)
    digest: bytes = field(repr=False)

    @classmethod
    def capture_w52(cls, source: Path, view: dict) -> "SQLiteSeed":
        """Bind the actual live view and the closed database to the W52 fixture."""
        return cls.capture(
            source, expected_head=view["saved_head_revision_id"], expected_calendar=_w52_clock(view),
        )

    @classmethod
    def capture(cls, source: Path, *, expected_head: str, expected_calendar: dict | None = None) -> "SQLiteSeed":
        if not isinstance(expected_head, str) or not expected_head:
            raise ValueError("A Saved HEAD is required")
        uri = source.resolve(strict=True).as_uri() + "?mode=ro"
        with TemporaryDirectory(dir=source.parent) as scratch:
            backup = Path(scratch) / "backup.db"
            # Use SQLite's snapshot, including committed pages in the live WAL.
            with closing(sqlite3.connect(uri, uri=True)) as src, closing(sqlite3.connect(backup)) as dst:
                src.backup(dst)
                _validate_backup(dst, expected_head, expected_calendar)
            _require_standalone(backup)
            # Hash the closed file separately. A short read must never become
            # its own expected digest merely because quick_check ran earlier.
            digest = _digest(backup)
            seed = cls(backup.read_bytes(), digest)
            _require_standalone(backup)
            seed.verify()
        return seed

    def verify(self) -> None:
        if type(self.image) is not bytes or type(self.digest) is not bytes:
            raise AssertionError("Shared SQLite seed changed to a mutable representation")
        if sha256(self.image).digest() != self.digest:
            raise AssertionError("Shared SQLite seed changed")

    def clone(self, path: Path) -> None:
        self.verify()
        path = Path(path)
        _require_standalone(path)
        # A failed write must never authorize reuse of a partial database.
        # The next attempt needs a fresh target in its own temporary directory.
        with path.open("xb") as target:
            target.write(self.image)
        if _digest(path) != self.digest:
            raise AssertionError("SQLite clone differs from the seed")
        _require_standalone(path)
