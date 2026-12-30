"""Private Windows lab compiler. The caller also runs the archived --check."""

import json
import os
import runpy
import subprocess
import sys
import sysconfig
from pathlib import Path

FLAGS = (
    "c++",
    "-target",
    "x86_64-windows-gnu",
    "-std=c++17",
    "-O2",
    "-ffp-contract=off",
    "-shared",
)
WORK = Path(__file__).resolve().parent / "work"


def _private(path):
    resolved = path.resolve()
    if not path.is_absolute() or resolved != path or WORK not in resolved.parents:
        raise ValueError("use an absolute, unlinked path inside lab work")
    return resolved


def build(root, zig):
    root = _private(root)
    if root != Path.cwd() or not zig.is_absolute() or not zig.is_file():
        raise ValueError("require the scratch cwd and an explicit compiler")
    for key in ("TMP", "TEMP", "TMPDIR", "ZIG_LOCAL_CACHE_DIR", "ZIG_GLOBAL_CACHE_DIR"):
        _private(Path(os.environ[key]))
    package = root / "src/beta_engine/experiment_gen2"
    source = _private(package / "canonical_writer.cpp")
    target_py = _private(package / "native_target.py")
    builder = _private(root / "tools/build_gen2_canonical.py")
    native = runpy.run_path(str(target_py))
    if sys.platform != "win32" or not native["supported_target"]():
        raise ValueError("requires supported Windows x64 CPython")
    target = package / ("_g2_canonical" + sysconfig.get_config_var("EXT_SUFFIX"))
    record = package / native["RECORD"]
    if any(os.path.lexists(p) for p in (target, record)):
        raise FileExistsError("require an unbuilt archive")
    include = Path(sysconfig.get_path("include"))
    version = f"{sys.version_info.major}{sys.version_info.minor}"
    lib = Path(sys.base_prefix) / "libs" / f"python{version}.lib"
    if not (include / "Python.h").is_file() or not lib.is_file():
        raise FileNotFoundError("missing CPython headers or import library")
    digest = native["source_digest"](package)
    args = [str(zig), *FLAGS, f"-I{include}", source.name, str(lib), "-o", target.name]
    print(json.dumps(args), flush=True)
    subprocess.run(args, cwd=package, check=True)
    if digest is None or digest != native["source_digest"](package):
        raise ValueError("changed C++ sources")
    probe = runpy.run_path(str(builder))["PROBE"]
    subprocess.run([sys.executable, "-I", "-B", "-c", probe, str(target)], check=True)
    with record.open("x", encoding="utf-8") as out:
        json.dump(native["build_record"](target, digest), out, indent=2)
        out.write("\n")


if __name__ == "__main__":
    build(Path(sys.argv[1]), Path(sys.argv[2]))
