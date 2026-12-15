"""Restrict user-supplied paths to this checkout and its disposable work area."""

from __future__ import annotations

import json
import os
import stat
from dataclasses import dataclass
from pathlib import Path


def unique_object(pairs: list) -> dict:
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("Duplicate evidence key")
    return obj


def parse_json(raw: bytes):
    return json.loads(raw.decode("utf-8"), object_pairs_hook=unique_object)


def confined(root: Path, value: Path) -> Path:
    """The anchor is chosen by the application, never by a CLI option."""
    candidate = root / value
    if ".." in value.parts or not candidate.is_relative_to(root):
        raise ValueError(f"Path outside the allowed directory {root}")
    if candidate.resolve() != candidate:
        raise ValueError("Use direct paths without symlinks")
    return candidate


def read_regular(root: Path, value: Path) -> bytes:
    path = confined(root, value)
    expected = path.lstat()
    if not stat.S_ISREG(expected.st_mode):
        raise ValueError(f"Expected a regular file under {root}")
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
    with os.fdopen(os.open(path, flags), "rb") as stream:
        if not os.path.samestat(expected, os.fstat(stream.fileno())):
            raise ValueError("Inventory source changed before reading")
        return stream.read()


def read_json(root: Path, value: Path):
    return parse_json(read_regular(root, value))


@dataclass(frozen=True)
class Workspace:
    """Resolve relative arguments from the generator repository root."""

    repository: Path

    @property
    def committed(self) -> Path:
        return self.repository / "docs/diagnostics/test_suite22_overnight/inventory"

    @property
    def scratch(self) -> Path:
        return self.repository / "work"

    def local(self, value: Path, *, allowed: Path | None = None) -> Path:
        candidate = confined(self.repository, value)
        if candidate == allowed:
            return candidate
        if candidate == self.scratch or not candidate.is_relative_to(self.scratch):
            raise ValueError("Choose a path inside work/")
        return candidate

    def source(self, value: Path) -> Path:
        directory = self.local(value, allowed=self.repository)
        if not directory.is_dir():
            raise ValueError("A local checkout directory is required")
        return directory

    def review(self, value: Path | None) -> dict | None:
        if value is None:
            return None
        path = self.local(value, allowed=self.committed / "review.json")
        return read_json(self.repository, path)

    def timings(self, value: Path | None) -> dict | None:
        if value is None:
            return None
        return read_json(self.scratch, self.local(value))

    def destination(self, value: Path) -> Path:
        directory = self.local(value)
        if any(part.casefold() == ".git" for part in directory.relative_to(self.scratch).parts):
            raise ValueError("Keep inventory output outside Git metadata")
        if directory.exists():
            raise FileExistsError("Choose a fresh output directory under work/")
        return directory

    def save(self, value: Path, archive: bytes, summary: bytes) -> None:
        directory = self.destination(value)
        directory.mkdir(parents=True, exist_ok=False)
        directory = confined(self.scratch, directory)
        with (directory / "inventory.json.gz").open("xb") as stream:
            stream.write(archive)
        with (directory / "summary.json").open("xb") as stream:
            stream.write(summary)

    def load(self, value: Path) -> tuple[dict, bytes]:
        directory = self.local(value, allowed=self.committed)
        report = read_json(directory, Path("summary.json"))
        return report, read_regular(directory, Path("inventory.json.gz"))


LOCAL = Workspace(Path(__file__).resolve().parents[2])
