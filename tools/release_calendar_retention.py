"""Protect the main file and committed WAL through both W80 process restarts."""

from __future__ import annotations

import hashlib
import subprocess
import tarfile
from contextlib import contextmanager
from io import BytesIO
from pathlib import Path

from tools.release_calendar_checks import seconds, sqlite_evidence_copy, timestamp
from tools.release_evidence import ROOT, SHA_PATTERN, artifact
from tools.release_standalone import _json_bytes, require

WORLD = "config/world_packages/official_fax_world"


def _private_database_file(root, path):
    ref = artifact(root, path)
    require(path.stat().st_nlink == 1, "Nonprivate retained SQLite file")
    return ref


def _companion(root, database, suffix):
    path = database.with_name(database.name + suffix)
    require(not path.is_symlink(), "Symlink SQLite companion")
    return _private_database_file(root, path) if path.exists() else None


def _files(root, database):
    require(_companion(root, database, "-journal") is None, "Unexpected SQLite rollback journal")
    return {
        "main": _private_database_file(root, database),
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


def check_execution(report, command, execution_root):
    # Compare recorded paths, so the complete evidence tree can be relocated.
    expected = execution_root / report["database_source"]["path"]
    require(report["database_path_at_execution"] == str(expected), "Restart database execution root differs")
    before = timestamp(command["started_at_utc"])
    after = timestamp(command["finished_at_utc"])
    start = timestamp(report.get("started_at_utc"))
    finish = timestamp(report.get("finished_at_utc"))
    require(before <= start < finish <= after, "Restart is outside command interval")
    duration = seconds(command.get("elapsed_seconds"), "Invalid restart command duration")
    require(abs((after - before).total_seconds() - duration) <= 1, "Restart command clocks disagree")
    elapsed = seconds(report.get("elapsed_seconds"), "Invalid restart elapsed time")
    require(0 < elapsed <= duration + 1, "Restart duration exceeds its command")
    require(abs((finish - start).total_seconds() - elapsed) <= 1, "Restart clocks disagree")
    for process in report["processes"]:
        require(process["platform"] == "linux", "Unexpected process platform in Linux component")
        opened = timestamp(process["started_at_utc"])
        stopped = timestamp(process["stopped_at_utc"])
        require(start <= opened < stopped <= finish, "Restart process outside probe interval")


def check_manifest(root, files):
    # CalendarEvidence.artifacts() already checks each listed hash. Ensure a
    # fresh inventory cannot silently omit a capture, process log or input.
    for path in (root / "restart").rglob("*"):
        require(not path.is_symlink(), "Linked process evidence")
        if path.is_file():
            require(path.relative_to(root).as_posix() in files, "Unmanifested restart artifact")


def _ordered_captures(index, row, roles):
    for number, role in enumerate(roles, 1):
        path = row["http"][role]["path"]
        require(path == f"process-{index}/http-{number:04d}.json", "Wrong HTTP evidence phase or order")
        yield path


def check_inventory(root, processes, sources, roles):
    """The GET-only probe creates two disjoint process trees and three JSON files."""
    expected = {"result.json"}
    for index, row in enumerate(processes, 1):
        expected.add(row["source_files"]["path"])
        expected.add(row["log"]["path"])
        expected.update(_ordered_captures(index, row, roles))
        expected.update(f"process-{index}/" + source["path"] for source in sources["files"])
    observed = set()
    for path in root.rglob("*"):
        require(not path.is_symlink(), "Linked process evidence")
        if not path.is_dir():
            require(path.is_file() and path.stat().st_nlink == 1, "Nonprivate restart artifact")
            observed.add(path.relative_to(root).as_posix())
    require(observed == expected, "Unexpected restart file inventory")


def _world_objects(checkout, sha):
    # Read the small tracked package as bytes. Never extract files, use a
    # mutable worktree copy as the oracle or accept a path from the report.
    require(SHA_PATTERN.fullmatch(sha), "Expected full commit SHA for World source")
    command = ["git", "--no-replace-objects", "archive", "--format=tar", sha, "--", WORLD]
    try:
        data = subprocess.check_output(command, cwd=checkout, stderr=subprocess.PIPE, timeout=30)
    except (OSError, subprocess.SubprocessError) as exc:
        raise ValueError("Pinned World source is unavailable") from exc
    objects = {}
    with tarfile.open(fileobj=BytesIO(data), mode="r:") as archive:
        for member in archive:
            if member.isdir():
                continue
            require(member.isfile() and member.name not in objects, "Unexpected World object")
            with archive.extractfile(member) as content:
                objects[member.name] = hashlib.file_digest(content, "sha256").hexdigest()
    require(bool(objects), "Pinned World input is empty")
    return objects


def check_pinned_world(files, sha, *, checkout=ROOT):
    # CalendarEvidence.artifacts() verified the bytes of each entry. The
    # standalone report only establishes that both copies agree with each other.
    expected = _world_objects(checkout, sha)
    for index in (1, 2):
        prefix = f"restart/process-{index}/"
        actual = {name.removeprefix(prefix): ref["sha256"] for name, ref in files.items()
                  if name.startswith(prefix + WORLD + "/")}
        require(expected == actual, "World source copies differ from the tested commit")
