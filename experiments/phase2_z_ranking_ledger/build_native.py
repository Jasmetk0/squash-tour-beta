"""Explicit private build for Windows CPython and an existing Zig compiler."""
from __future__ import annotations

import argparse
from contextlib import contextmanager, suppress
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import sysconfig

ROOT = Path(__file__).resolve().parent
SOURCE = ROOT / "native.cpp"
LOCAL = ROOT / ".local"
FLAGS = ("c++", "-target", "x86_64-windows-gnu", "-std=c++17", "-O2",
         "-fno-exceptions", "-fno-rtti", "-nostdlib++", "-nostdinc++", "-shared")
SMOKE = """
import importlib.util
import sys
spec = importlib.util.spec_from_file_location('_zproof', sys.argv[1])
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)
if (m.ABI, m.PY_MINOR, m.CHUNK, m.CAPACITY) != (1, sys.version_info.minor, 512, 1<<20):
    raise RuntimeError("incompatible laboratory extension")
if m.encode((), False, object, object) != b'' or m.encode([], False, object, object) is not None:
    raise RuntimeError("unexpected chunk result")
"""


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


@contextmanager
def _stage():
    # TemporaryDirectory uses 0700 on Windows. Files moved from there
    # can retain a private ACL even when .local itself is readable.
    path = LOCAL / f"stage-{os.getpid()}"
    path.mkdir()
    try:
        yield str(path)
    finally:
        # Leave compiler diagnostics in .local if a build did not finish.
        with suppress(OSError):
            path.rmdir()


def build(zig):
    if (sys.platform != "win32" or sys.implementation.name != "cpython"
            or sys.version_info[:2] not in {(3, 11), (3, 12)}
            or sysconfig.get_platform() != "win-amd64" or hasattr(sys, "gettotalrefcount")):
        raise RuntimeError("requires release CPython 3.11/12 on Windows x64")
    if not zig.is_absolute() or not zig.is_file():
        raise ValueError("--zig requires an absolute path to the existing compiler")
    include = Path(sysconfig.get_path("include"))
    lib = Path(sys.base_prefix) / "libs" / f"python3{sys.version_info.minor}.lib"
    if not (include / "Python.h").is_file() or not lib.is_file():
        raise FileNotFoundError("missing CPython headers or import library")
    LOCAL.mkdir(exist_ok=True)
    for path in (LOCAL, LOCAL / "global", LOCAL / "local", LOCAL / "build.json"):
        if path.resolve() != path:
            raise ValueError("use a private unlinked .local directory")
    name = "_zproof" + sysconfig.get_config_var("EXT_SUFFIX")
    source_hash = sha(SOURCE)
    with _stage() as folder:
        env = dict(os.environ, TMP=folder, TEMP=folder, TMPDIR=folder,
                   ZIG_GLOBAL_CACHE_DIR=str(LOCAL / "global"),
                   ZIG_LOCAL_CACHE_DIR=str(LOCAL / "local"))
        version = subprocess.check_output([zig, "version"], env=env, text=True).strip()
        artifact = Path(folder) / name
        subprocess.run([zig, *FLAGS, f"-I{include}", SOURCE, lib, "-o", name],
                       cwd=folder, check=True, env=env)
        subprocess.run([sys.executable, "-I", "-B", "-c", SMOKE, artifact],
                       cwd=folder, check=True, env=env)
        if source_hash != sha(SOURCE):
            raise RuntimeError("source changed during build")
        info = dict(abi=1, python=sys.version.split()[0], zig=version, flags=FLAGS,
                    source=source_hash, artifact=sha(artifact))
        receipt = Path(folder) / "build.json"
        receipt.write_text(json.dumps(info, indent=2) + "\n", encoding="utf-8")
        artifact.replace(LOCAL / name)
        receipt.replace(LOCAL / "build.json")
        print(json.dumps(info))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--zig", type=Path, required=True)
    build(parser.parse_args().zig)
