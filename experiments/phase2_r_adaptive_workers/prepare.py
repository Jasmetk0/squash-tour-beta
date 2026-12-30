"""Stage immutable engine files and optionally compile an isolated lab extension."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys
import sysconfig
from zipfile import ZipFile

BASE = "ecdf78ffa25f32352c27218dd91f1fd3f3369db0"
ROOT = Path(__file__).resolve().parents[2]
LAB = Path(__file__).resolve().parent.relative_to(ROOT).as_posix()
PACKAGE = Path("src/beta_engine/experiment_gen2")
PARTS = ("src", "tests", "config", "tools", "pyproject.toml")


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT, text=True).strip()


def require(ok, message):
    if not ok:
        raise ValueError(message)


def checkout():
    head = git("rev-parse", "HEAD")
    require(git("merge-base", head, BASE) == BASE, "foreign base")
    require(
        not git("diff", "--name-only", BASE, head, "--", ".", f":(exclude){LAB}/**"),
        "foreign overlay",
    )
    require(not git("status", "--porcelain", "--untracked-files=all"), "dirty checkout")
    return head


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build(home, zig, digest):
    package = home / PACKAGE
    target = package / ("_g2_canonical" + sysconfig.get_config_var("EXT_SUFFIX"))
    native = runpy.run_path(str(package / "native_target.py"))
    require(
        native["supported_target"]() and sys.platform == "win32", "unsupported target"
    )
    require(zig.is_absolute() and zig.is_file(), "explicit compiler required")
    version = subprocess.check_output([zig, "version"], text=True).strip()
    require(version == "0.14.1", "unreviewed compiler")
    prefix = Path(sys.base_prefix)
    lib = prefix / "libs" / ("python%d%d.lib" % sys.version_info[:2])
    flags = [
        "c++",
        "-target",
        "x86_64-windows-gnu",
        "-std=c++17",
        "-O2",
        "-ffp-contract=off",
        "-shared",
    ]
    env = dict(
        os.environ,
        ZIG_GLOBAL_CACHE_DIR=str(home / "global"),
        ZIG_LOCAL_CACHE_DIR=str(home / "local"),
    )
    subprocess.run(
        [
            zig,
            *flags,
            "-I" + sysconfig.get_path("include"),
            "canonical_writer.cpp",
            lib,
            "-o",
            target.name,
        ],
        cwd=package,
        check=True,
        env=env,
        timeout=180,
    )
    require(digest == native["source_digest"](package), "changed native sources")
    builder = home / "tools/build_gen2_canonical.py"
    subprocess.run(
        [
            sys.executable,
            "-I",
            "-B",
            "-c",
            runpy.run_path(str(builder))["PROBE"],
            target,
        ],
        check=True,
    )
    record = native["build_record"](target, digest)
    (package / native["RECORD"]).write_text(json.dumps(record), encoding="utf-8")
    subprocess.run(
        [sys.executable, "-I", "-B", builder, "--check"], cwd=home, check=True
    )
    return dict(
        compiler="Zig/Clang " + version,
        compiler_sha256=sha(zig),
        flags=flags,
        record=record,
    )


def inventory(home):
    files = sorted(
        p
        for part in PARTS
        for p in (
            [home / part] if (home / part).is_file() else (home / part).rglob("*")
        )
        if p.is_file()
    )
    return {p.relative_to(home).as_posix(): sha(p) for p in files}


def stage(home, zig=None):
    require(
        home.is_absolute() and home == home.resolve() and ROOT not in home.parents,
        "use a fresh absolute scratch path",
    )
    home.mkdir(parents=True, exist_ok=False)
    archive = home / "base.zip"
    subprocess.run(
        ["git", "archive", "--format=zip", "-0", "-o", archive, BASE, *PARTS],
        cwd=ROOT,
        check=True,
    )
    with ZipFile(archive) as source:
        require(source.comment == BASE.encode(), "archive identity")
        source.extractall(home)
    native = runpy.run_path(str(home / PACKAGE / "native_target.py"))
    digest = native["source_digest"](home / PACKAGE)
    require(
        digest and not list((home / PACKAGE).glob("_g2_canonical*")), "unclean engine"
    )
    manifest = dict(
        base=BASE,
        sources=digest,
        backend="zig" if zig else "python",
        build=build(home, zig, digest) if zig else None,
    )
    (home / "pin.json").write_text(
        json.dumps(dict(manifest, files=inventory(home))), encoding="utf-8"
    )
    print(json.dumps(manifest))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("home", type=Path)
    parser.add_argument("--zig", type=Path)
    args = parser.parse_args()
    checkout()
    stage(args.home, args.zig)
