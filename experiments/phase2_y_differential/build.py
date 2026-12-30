"""Read pinned local commits without checking out or updating any refs."""

import hashlib
import importlib.metadata
import os
import platform
import re
import sqlite3
import subprocess
import sys
import sysconfig
import tarfile
from pathlib import Path

from .compare import digest

LAB = Path(__file__).resolve().parent
REPO = LAB.parents[1]
WORK = LAB / "work"
BASE = "ecdf78ffa25f32352c27218dd91f1fd3f3369db0"
SOURCES = (
    "src/beta_engine",
    "tools/build_gen2_canonical.py",
    "tests/__init__.py",
    "tests/support",
    "config/world_packages/official_fax_world",
    "config/player_generation",
    "config/balance",
    "config/points",
)
PROFILES = ("off", "fast")
DISABLE = (
    "MATCH_WORKERS",
    "STEP_GC_PAUSE",
    "DRAW_PLAN_REUSE",
    "FINALS_AHEAD",
    "CPP_CANONICAL",
    "NATIVE_MATCH_RNG",
)


def git(*args):
    return (
        subprocess.check_output(["git", *args], cwd=REPO, stderr=subprocess.PIPE)
        .decode()
        .strip()
    )


def build(sha, profile, *, disable=None, engine="python", without_pool=False):
    if without_pool and (profile != "fast" or disable == "MATCH_WORKERS"):
        raise ValueError(
            "the common no-worker control requires fast on both sides and no duplicate override"
        )
    if disable in ("CPP_CANONICAL", "NATIVE_MATCH_RNG") and engine == "python":
        raise ValueError("native component controls need a native build")
    if engine not in ("python", "msvc", "zig"):
        raise ValueError("unrecognized backend")
    if disable is not None and (profile != "fast" or disable not in DISABLE):
        raise ValueError("only one allowlisted fast setting can be disabled")
    if not re.fullmatch("[0-9a-f]{40}", sha) or profile not in PROFILES:
        raise ValueError("use a full local commit SHA and off or fast")
    if git("rev-parse", "--verify", sha + "^{commit}") != sha:
        raise ValueError("not a commit")
    return dict(
        sha=sha,
        tree=git("rev-parse", sha + "^{tree}"),
        profile=profile,
        native=engine != "python",
        engine=engine,
        without_pool=without_pool,
        disable=disable,
        slot_workers=1,
        python_hash_seed=0,
    )


def environment():
    modules = list(LAB.glob("*.py")) + [
        REPO / "tools" / f
        for f in ("desktop/process_tree.py", "measure_gen2_integration.py")
    ]
    files = {
        f.relative_to(REPO).as_posix(): hashlib.sha256(
            f.read_bytes().replace(b"\r\n", b"\n")
        ).hexdigest()
        for f in modules
    }
    return dict(
        lab_commit=git("rev-parse", "HEAD"),
        lab_code=digest(files),
        python=sys.version,
        sqlite=sqlite3.sqlite_version,
        platform=platform.platform(),
        compiler=platform.python_compiler(),
        abi=sysconfig.get_config_var("EXT_SUFFIX"),
        dependencies={
            p: importlib.metadata.version(p)
            for p in (
                "pydantic",
                "pydantic-core",
                "sqlalchemy",
                "fastapi",
                "pytest",
                "httpx",
            )
        },
        logical_cpus=os.cpu_count(),
    )


def snapshot(sha, parent):
    dest = parent / sha
    if dest.exists():
        return dest
    dest.mkdir()
    with subprocess.Popen(
        ["git", "archive", sha, "--", *SOURCES],
        cwd=REPO,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
    ) as gitproc:
        with gitproc.stdout, tarfile.open(fileobj=gitproc.stdout, mode="r|") as archive:
            for entry in archive:
                if entry.isdir():
                    continue
                path = dest / entry.name
                if (
                    not entry.isfile()
                    or not path.resolve().is_relative_to(dest)
                    or path.suffix.lower() in (".dll", ".so", ".pyd", ".pyc")
                ):
                    raise ValueError("unexpected archive member")
                path.parent.mkdir(parents=True, exist_ok=True)
                with path.open("xb") as target, archive.extractfile(entry) as source:
                    target.write(source.read())
        if gitproc.wait():
            raise ValueError("missing source or fixture in pinned build")
    return dest


def child_env(root, folder, profile):
    # -S plus explicit library roots excludes editable installs and .pth hooks.
    env = {
        k: v
        for k, v in os.environ.items()
        if k.upper()
        in {
            "SYSTEMROOT",
            "WINDIR",
            "PATH",
            "COMSPEC",
            "NUMBER_OF_PROCESSORS",
            "PROCESSOR_ARCHITECTURE",
            "PROCESSOR_ARCHITEW6432",
            "PATHEXT",
            "SYSTEMDRIVE",
        }
    }
    libraries = [sysconfig.get_path(name) for name in ("platlib", "purelib")]
    env.update(
        PYTHONPATH=os.pathsep.join(map(str, (root / "src", root, REPO, *libraries))),
        PYTHONUTF8="1",
        PYTHONHASHSEED="0",
        PYTHONDONTWRITEBYTECODE="1",
        TEMP=str(folder),
        TMP=str(folder),
        TMPDIR=str(folder),
        Y_ENGINE=str(root),
        BETA_ENGINE_MATCH_WORKERS="0",
        SQUASH_GEN2_NATIVE="0",
        SQUASH_GEN2_SLOT_WORKERS="1",
        SQUASH_GEN2_PROFILE=profile,
    )
    return env
