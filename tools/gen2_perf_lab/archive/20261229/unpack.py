"""Materialize the archived measurements or isolated helper sources. No engine imports."""

import argparse
import csv
import hashlib
import re
import subprocess
import zipfile
from contextlib import ExitStack
from pathlib import Path, PurePosixPath

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]


def relative(name):
    key = PurePosixPath(name)
    if not name or key.is_absolute() or ".." in key.parts or "\\" in name or ":" in name:
        raise ValueError(f"Unexpected archive path {name!r}")
    return key


def lookup(row, index, packages):
    seen = set()
    while True:
        name = row["logical_path"]
        if name in seen:
            raise ValueError(f"Archive alias cycle for {name}")
        seen.add(name)
        kind, location = row["location"].split(":", 1)
        if kind == "same":
            row = index[location]
            continue
        if kind == "zip":
            return packages[location].read(name)
        if kind in {"tree", "local"}:
            folder = HERE if kind == "local" else REPO
            return (folder / relative(location)).read_bytes()
        if kind == "git":
            revision, filename = location.split(":", 1)
            if not re.fullmatch("[0-9a-f]{40}", revision):
                raise ValueError(f"Bad object name {revision!r}")
            relative(filename)
            return subprocess.check_output(
                ["git", "-C", str(REPO), "cat-file", "blob", location]
            )
        raise ValueError(f"Unexpected location {kind!r}")


def put(folder, name, data):
    path = folder / relative(name)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as stream:
        stream.write(data)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evidence", type=Path, help="New directory for all archived bytes")
    parser.add_argument("--helpers", type=Path, help="New sandbox for relocated helper sources only")
    args = parser.parse_args()
    if args.helpers:
        args.helpers = args.helpers.resolve()
        if not re.fullmatch(r"/[A-Za-z0-9_./-]+", str(args.helpers)):
            parser.error("--helpers needs a simple absolute POSIX path")
    for folder in (args.helpers, args.evidence):
        if folder:
            folder.mkdir(mode=0o700, parents=True, exist_ok=False)
    with (HERE / "inventory.tsv").open(encoding="utf-8", newline="") as stream:
        rows = list(csv.DictReader(stream, delimiter="\t"))
    index = {r["logical_path"]: r for r in rows}
    if len(index) != len(rows):
        raise ValueError("Duplicate archive entry")
    copied = 0
    with ExitStack() as stack:
        packages = {
            file.name: stack.enter_context(zipfile.ZipFile(file))
            for file in HERE.glob("*.zip")
        }
        for row in rows:
            name = row["logical_path"]
            data = lookup(row, index, packages)
            if len(data) != int(row["bytes"]) or hashlib.sha256(data).hexdigest() != row["archived_sha256"]:
                raise ValueError(f"Digest or length mismatch for {name}")
            if args.evidence:
                put(args.evidence, name, data)
            if not args.helpers:
                continue
            if name.endswith((".py", ".sh", ".patch", ".md")):
                # Archived hashes refer to the unrelocated copies in --evidence.
                put(args.helpers, name, data.replace(b"/workspace", bytes(args.helpers)))
                copied += 1
            if name == "outputs/mapa.html":
                template, n = re.subn(
                    rb"(?m)^const data=\{.*\};$", b"const data=REPLACE_DATA;", data
                )
                if n != 1:
                    raise ValueError("Missing embedded map data")
                put(args.helpers, "run/tools/lab_map_template.html", template)
        if args.helpers:
            for folder in ("logs", "temp", "profiles", "results", "db"):
                (args.helpers / "run" / folder).mkdir(parents=True, exist_ok=True)
    print(f"Verified {len(rows)} entries. Relocated {copied} source files.")


if __name__ == "__main__":
    main()
