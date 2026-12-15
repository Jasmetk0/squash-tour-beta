"""Check source citations against the audited Git tree without running collected code."""

from __future__ import annotations

import os
import re
import subprocess
from collections import defaultdict
from hashlib import sha256
from io import BytesIO
from pathlib import Path

SOURCE = "642e209574408af660c8c44713e6e6133812aad9"


def require_evidence(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def _git(root: Path, *args: str, data: bytes = b"") -> bytes:
    result = subprocess.run(
        ["git", "--no-replace-objects", *args],
        cwd=root,
        env={**os.environ, "GIT_NO_LAZY_FETCH": "1"},
        input=data,
        capture_output=True,
        check=False,
    )
    if result.returncode:
        raise ValueError(f"Local Git source {SOURCE} is required to verify citations")
    return result.stdout


def _index(root: Path) -> dict[str, str]:
    result = {}
    raw = _git(root, "ls-tree", "-r", "-z", "--full-tree", SOURCE)
    require_evidence(raw.endswith(b"\0"), "Unterminated Git tree")
    for entry in raw[:-1].split(b"\0"):
        header, name = entry.split(b"\t", 1)
        mode, kind, oid = header.split()
        if mode not in (b"100644", b"100755"):
            continue
        path = os.fsdecode(name)
        require_evidence(bool(path) and path not in result, "Invalid or repeated Git path")
        require_evidence(kind == b"blob", "Expected a regular Git blob")
        require_evidence(bool(re.fullmatch(b"[0-9a-f]{40}", oid)), "Invalid Git object ID")
        result[path] = oid.decode("ascii")
    return result


def _read_blob(stream: BytesIO, oid: str) -> bytes:
    name, kind, size = stream.readline().decode("ascii").split()
    require_evidence((name, kind) == (oid, "blob"), "Incorrect Git batch response")
    require_evidence(size.isdecimal(), "Invalid Git object size")
    require_evidence(int(size) <= len(stream.getbuffer()), "Inconsistent Git object size")
    raw = stream.read(int(size))
    require_evidence(stream.read(1) == b"\n", "Incomplete Git object")
    return raw


def _batch(root: Path, objects: list[str]):
    require_evidence(len(set(objects)) == len(objects), "Duplicate Git object request")
    request = "".join(oid + "\n" for oid in objects).encode("ascii")
    stream = BytesIO(_git(root, "cat-file", "--batch", data=request))
    for oid in objects:
        yield oid, _read_blob(stream, oid)
    require_evidence(not stream.read(1), "Unexpected trailing Git objects")


def _citations(reviews: dict) -> list:
    return [
        row[field]
        for group in ("records", "nodes")
        for row in reviews[group].values()
        for field in ("evidence", "component")
    ]


def _check_lines(content: bytes, sites: list[dict]) -> None:
    # GitHub and Python AST use physical lines. U+2028 inside a string is data.
    lines = content.split(b"\n")
    for site in sites:
        number = site["line"]
        require_evidence(type(number) is int and 1 <= number <= len(lines), "Invalid source line")
        raw = lines[number - 1].removesuffix(b"\r")
        require_evidence(bool(raw.strip()), "Empty source line")
        require_evidence(
            sha256(raw).hexdigest() == site["line_sha256"],
            f"Source line differs in {site['path']} at {number}",
        )


def _group(sites: list[dict], index: dict[str, str]) -> dict[str, list[dict]]:
    by_object = defaultdict(list)
    for site in sites:
        oid = index.get(site["path"])
        require_evidence(bool(oid) and oid == site["blob"], f"Source object differs for {site['path']}")
        by_object[oid].append(site)
    return by_object


def verify_sources(root: Path, review: dict) -> dict:
    if review["revision"]["sha"] != SOURCE:
        raise ValueError("Citations belong to a different revision")
    sites = _citations(review)
    by_object = _group(sites, _index(root))
    for oid, raw in _batch(root, sorted(by_object)):
        _check_lines(raw, by_object[oid])
    return {"citations": len(sites), "files": len({s["path"] for s in sites}), "blobs": len(by_object)}
