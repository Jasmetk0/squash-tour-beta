"""Protect the main file and committed WAL through both W80 process restarts."""

from __future__ import annotations

from contextlib import contextmanager
from pathlib import Path

from tools.release_calendar_checks import sqlite_evidence_copy
from tools.release_evidence import artifact
from tools.release_standalone import _json_bytes, require


def _companion(root, database, suffix):
    path = database.with_name(database.name + suffix)
    require(not path.is_symlink(), "Symlink SQLite companion")
    return artifact(root, path) if path.exists() else None


def _files(root, database):
    require(_companion(root, database, "-journal") is None, "Unexpected SQLite rollback journal")
    return {
        "main": artifact(root, database),
        "wal": _companion(root, database, "-wal"),
        "shm": _companion(root, database, "-shm"),
    }


def _durable(files):
    # The WAL contains committed pages. The SHM lock/index file can change as
    # readers come and go, and is covered separately by the final manifest.
    return {"main": files["main"], "wal": files["wal"]}


def check_retention(row, expected):
    require(_json_bytes(row["sqlite"]) == _json_bytes(expected), "SQLite main file or WAL differs")


def record_retention(database: Path, component: Path, row, expected):
    row["sqlite"] = _durable(_files(component, database))
    check_retention(row, expected)


@contextmanager
def retained_copy(database: Path, component: Path, manifest):
    """Reuse the Calendar copy guard before opening any retained file via SQLite."""
    files = _files(component, database)
    actual = {ref["path"]: ref for ref in files.values() if ref is not None}
    if manifest is not None:
        for name, ref in actual.items():
            require(_json_bytes(manifest.get(name)) == _json_bytes(ref),
                    "Missing or changed SQLite file in component manifest")
    references = actual if manifest is None else manifest
    with sqlite_evidence_copy(component, files["main"], references) as private:
        # A private copy must start from exactly the sealed bytes, including
        # any WAL pages. Mode=ro SQLite may create a missing SHM there.
        copied = _files(private.parent, private)
        require(_same_copies(files, copied), "SQLite evidence copy differs")
        yield private, _durable(files)
    require(_files(component, database) == files, "SQLite evidence changed during validation")


def _same_copies(source, copied):
    def signatures(records):
        return {key: (ref["bytes"], ref["sha256"]) if ref else None for key, ref in records.items()}

    return signatures(source) == signatures(copied)
