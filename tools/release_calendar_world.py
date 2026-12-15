"""Verify the World data actually copied into each W80 restart directory."""

import hashlib
import subprocess
from io import BytesIO

from tools.release_evidence import ROOT, SHA_PATTERN
from tools.release_standalone import require

WORLD = "config/world_packages/official_fax_world"


def _git_bytes(checkout, *args, data=b""):
    try:
        return subprocess.check_output(
            ["git", "--no-replace-objects", *args], input=data, cwd=checkout,
            stderr=subprocess.PIPE, timeout=30,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        raise ValueError("Pinned World source is unavailable") from exc


def _world_entries(checkout, sha):
    require(SHA_PATTERN.fullmatch(sha), "Expected full commit SHA for World source")
    require(_git_bytes(checkout, "cat-file", "-t", sha) == b"commit\n", "World source must identify a commit")
    tree = _git_bytes(checkout, "ls-tree", "-r", "-z", sha, "--", WORLD)
    entries = {}
    for row in tree.split(b"\0"):
        if not row:
            continue
        metadata, name = row.decode("utf-8").split("\t", 1)
        mode, kind, oid = metadata.split()
        require(mode in ("100644", "100755") and kind == "blob", "Expected regular World input")
        require(name.startswith(WORLD + "/") and name not in entries, "Invalid World path")
        entries[name] = oid
    require(bool(entries), "Pinned World input is empty")
    return entries


def _blob_digest(stream, oid):
    header = stream.readline().decode("ascii").split()
    require(len(header) == 3 and header[:2] == [oid, "blob"], "Unexpected Git object")
    size = int(header[2])
    require(size >= 0, "Invalid Git object length")
    content = stream.read(size)
    require(len(content) == size and stream.read(1) == b"\n", "Incomplete Git object")
    return hashlib.sha256(content).hexdigest()


def _world_objects(checkout, sha):
    # Read exact committed blobs, even with export-ignore or export-subst.
    # Neither a worktree file nor a path from the report supplies an input.
    entries = _world_entries(checkout, sha)
    request = "".join(oid + "\n" for oid in entries.values()).encode("ascii")
    stream = BytesIO(_git_bytes(checkout, "cat-file", "--batch", data=request))
    objects = {name: _blob_digest(stream, oid) for name, oid in entries.items()}
    require(not stream.read(1), "Extra Git objects")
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
