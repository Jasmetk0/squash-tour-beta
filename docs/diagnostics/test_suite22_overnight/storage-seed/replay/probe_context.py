"""Shared read-only checks and measurements for isolated Linux storage-fixture replays."""

import argparse
import hashlib
import json
import os
import platform
import resource
import sqlite3
import subprocess
import sys
import tempfile
from contextlib import closing
from datetime import UTC, datetime
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
STORAGE = "BETA_ENGINE_NEW_RUN_SAVED_STORAGE"
EXTERNAL = (
    STORAGE,
    "GLOBAL_SLOT_CALENDAR",
    "GLOBAL_SLOT_PREPARED_DATABASE",
    "GLOBAL_SLOT_PREPARED_V2_DATABASE",
    "PYTEST_ADDOPTS",
    "PYTEST_PLUGINS",
    "PYTEST_DISABLE_PLUGIN_AUTOLOAD",
    "PYTHONOPTIMIZE",
)
DEFAULTS = {
    "GITHUB_EVENT_NAME": "storage_fixture_pair",
    "BETA_ENGINE_MATCH_WORKERS": "0",
    "PYTHONHASHSEED": "0",
    "PYTHONPATH": "src:.",
}


def parser(modes):
    cli = argparse.ArgumentParser(description="Compare isolated W6 tests with a recorded checkout.")
    cli.add_argument("output", type=Path, help="New directory in private scratch storage outside the checkout")
    cli.add_argument("--pin", required=True, help="Full clean checkout SHA")
    cli.add_argument("--mode", choices=modes, required=True)
    return cli


def timestamp():
    return datetime.now(UTC).isoformat()


def git(*args):
    return subprocess.check_output(["git", "--no-replace-objects", *args], text=True).strip()


def clean_checkout(pin):
    assert git("rev-parse", "HEAD") == pin
    assert not git("status", "--porcelain", "--untracked-files=all", "--ignore-submodules=none")
    # Refuse sparse or assume-unchanged entries, even if status omitted a changed file.
    indexed = git("ls-files", "-v", "-z").split("\0")
    assert all(entry.startswith("H ") for entry in indexed if entry)
    assert Path(git("rev-parse", "--show-toplevel")).resolve() == Path.cwd()


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def save(path, data):
    with path.open("x", encoding="utf-8") as f:
        json.dump(data, f, indent=2)
        f.write("\n")


def check_environment():
    if not __debug__:
        raise RuntimeError("Enable Python assertions")
    if not sys.platform.startswith("linux") or sys.implementation.name != "cpython":
        raise RuntimeError("Use CPython on Linux with assertion checks enabled")
    assert all(os.environ.get(key) == value for key, value in DEFAULTS.items())
    assert not any(key in os.environ for key in EXTERNAL)


def script_digests():
    names = ("probe_context.py", "run_contracts.py", "probe_seed.py", "selection.json")
    return {name: digest(HERE / name) for name in names}


def finish(info):
    clean_checkout(info["source"])
    assert script_digests() == info["scripts"]


def start(args):
    check_environment()
    clean_checkout(args.pin)
    assert not args.output.resolve().is_relative_to(Path.cwd())
    args.output.mkdir(mode=0o700)
    tempfile.tempdir = os.environ["TMPDIR"] = str(args.output.resolve())
    if args.mode == "optin":
        os.environ[STORAGE] = "saved_v2"
    info = {
        "label": args.output.name,
        "mode": args.mode,
        "source": args.pin,
        "tree": git("rev-parse", "HEAD^{tree}"),
        "lock": digest(Path(".github/requirements/fast-ci-linux.lock.txt")),
        "python": platform.python_version(),
        "sqlite": sqlite3.sqlite_version,
        "pytest": pytest.__version__,
        "affinity": sorted(os.sched_getaffinity(0)),
        "nice": os.getpriority(os.PRIO_PROCESS, 0),
        "started_utc": timestamp(),
        "settings": {**DEFAULTS, STORAGE: os.environ.get(STORAGE)},
        "scripts": script_digests(),
    }
    save(args.output / "start.json", info)
    return info


def rss():
    rows = Path("/proc/self/status").read_text().splitlines()
    return int(next(row for row in rows if row.startswith("VmRSS:")).split()[1])


def usage():
    return [resource.getrusage(scope) for scope in (resource.RUSAGE_SELF, resource.RUSAGE_CHILDREN)]


def cost(before, after):
    return {
        "user_s": after.ru_utime - before.ru_utime,
        "system_s": after.ru_stime - before.ru_stime,
        "inblock": after.ru_inblock - before.ru_inblock,
        "oublock": after.ru_oublock - before.ru_oublock,
        "maxrss_kib": after.ru_maxrss,
    }


def connect(path):
    return closing(sqlite3.connect(path.resolve(strict=True).as_uri() + "?mode=ro", uri=True))


def describe(path):
    """Read only disposable copies. Preserve the digest of ordered identities as well as the shape."""
    with connect(path) as db:
        metadata = db.execute("SELECT metadata_json FROM runs WHERE run_id='run'").fetchone()[0]
        revisions = db.execute(
            "SELECT sequence,revision_id,parent_revision_id,kind,content_hash "
            "FROM branch_saved_revisions WHERE run_id='run' ORDER BY sequence"
        ).fetchall()
        formats = db.execute("SELECT storage_format FROM run_saved_storage_formats WHERE run_id='run'").fetchall()
        profile = {
            k: db.execute("PRAGMA " + k).fetchone()[0]
            for k in ("journal_mode", "user_version", "freelist_count", "page_count", "page_size", "quick_check")
        }
        tables = db.execute("SELECT count(*) FROM sqlite_master WHERE type='table'").fetchone()[0]
        head = db.execute(
            "SELECT saved_head_revision_id FROM run_branches WHERE run_id='run' AND branch_id='branch'"
        ).fetchone()[0]
        assert head == revisions[-1][1] and profile["freelist_count"] == 0 and profile["quick_check"] == "ok"
    return {
        "calendar": json.loads(metadata)["run_calendar"],
        "tables": tables,
        "profile": profile,
        "formats": formats,
        "revisions": len(revisions),
        "head": head,
        "bytes": path.stat().st_size,
        "sha256": digest(path),
        "ordered_kinds": [r[3] for r in revisions],
        "ordered_revisions_sha256": hashlib.sha256(
            json.dumps(revisions, separators=(",", ":")).encode()
        ).hexdigest(),
    }
