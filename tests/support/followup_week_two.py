"""Private W2 snapshots for the two real follow-up knockout scenarios."""
from contextlib import closing
from dataclasses import dataclass, field
from hashlib import file_digest, sha256
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory


@dataclass(frozen=True, slots=True)
class WeekTwoReceipt:
    """Keep the original HTTP responses independent of later repository reads."""
    opening_id: str
    week_id: str
    opening_match_json: str = field(repr=False)
    inspection_json: str = field(repr=False)

    @property
    def opening_match(self):
        return json.loads(self.opening_match_json)

    @property
    def inspection(self):
        return json.loads(self.inspection_json)


def _require_standalone(path: Path) -> None:
    for suffix in ("-wal", "-shm", "-journal"):
        sidecar = path.with_name(path.name + suffix)
        try:
            sidecar.lstat()  # a dangling symlink is also a collision
        except FileNotFoundError:
            continue
        raise FileExistsError(f"Unexpected SQLite sidecar at {sidecar}")


@dataclass(frozen=True, slots=True)
class WeekTwoSeed:
    """Only immutable bytes survive setup. A WAL can never be attached to a cached file."""
    receipt: WeekTwoReceipt
    image: bytes = field(repr=False)
    digest: bytes = field(repr=False)

    @classmethod
    def capture(cls, source: Path, receipt: WeekTwoReceipt) -> "WeekTwoSeed":
        with TemporaryDirectory(dir=source.parent) as scratch:
            backup = Path(scratch) / "backup.db"
            uri = source.resolve(strict=True).as_uri() + "?mode=ro"
            with closing(sqlite3.connect(uri, uri=True)) as src, closing(sqlite3.connect(backup)) as dst:
                src.backup(dst)  # includes committed pages in the live WAL
                if dst.execute("PRAGMA quick_check").fetchall() != [("ok",)]:
                    raise AssertionError("Invalid W2 backup")
            _require_standalone(backup)
            # Authenticate the closed file independently of the read that fills the cache.
            with backup.open("rb") as stream:
                digest = file_digest(stream, "sha256").digest()
            seed = cls(receipt, backup.read_bytes(), digest)
            _require_standalone(backup)
            seed.verify()
        return seed

    def verify(self) -> None:
        if type(self.image) is not bytes or type(self.digest) is not bytes:
            raise AssertionError("W2 seed must be immutable bytes")
        if sha256(self.image).digest() != self.digest:
            raise AssertionError("W2 seed changed")

    def clone(self, path: Path) -> WeekTwoReceipt:
        self.verify()
        _require_standalone(path)
        # Exclusive creation protects existing inputs, including symlinks.
        with path.open("xb") as target:
            target.write(self.image)
        with path.open("rb") as copy:
            if file_digest(copy, "sha256").digest() != self.digest:
                raise AssertionError("W2 clone differs from the seed")
        _require_standalone(path)
        return self.receipt
