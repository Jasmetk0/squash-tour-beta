"""Build the experiment in build/rng-v3, never in the application package."""

import argparse
import json
import os
from pathlib import Path
import runpy
import shutil
import subprocess
import sys
import sysconfig

ROOT = Path(__file__).resolve().parents[2]
SOURCE = Path(__file__).with_name("candidate.cpp").resolve()
PACKAGE = ROOT / "src/beta_engine/experiment_gen2"
INCLUDE = sysconfig.get_path("include")


def _writer(folder):
    for pattern in ("__init__.py", "native_target.py", "native_module.py", "*.hpp", "canonical_writer.cpp"):
        for path in PACKAGE.glob(pattern):
            shutil.copyfile(path, folder / path.name)
    shutil.copyfile(SOURCE, folder / SOURCE.name)
    return Path(shutil.copyfile(SOURCE.with_name("writer_test.cpp"), folder / "writer_test.cpp"))


def _msvc(source, target):
    sys.path.insert(0, str(ROOT / "tools"))
    from build_gen2_canonical import msvc_environment

    env = msvc_environment(target.parent)
    compiler = shutil.which("cl.exe", path=env["PATH"])
    if compiler is None:
        raise RuntimeError("MSVC compiler not found")
    return [
        compiler,
        "/nologo",
        "/O2",
        "/MD",
        "/std:c++17",
        "/EHsc",
        "/fp:strict",
        "/LD",
        f"/I{INCLUDE}",
        f"/I{PACKAGE}",
        str(source),
        "/link",
        f"/LIBPATH:{Path(sys.base_prefix) / 'libs'}",
        f"/OUT:{target.name}",
    ], env


def _compile(args, source, target):
    if sys.platform == "win32" and not args.zig:
        return _msvc(source, target)
    cmd = [str(args.zig.resolve(strict=True)), "c++"] if args.zig else [os.environ.get("CXX", "c++")]
    cmd += [
        "-std=c++17",
        "-O" + args.opt,
        "-fno-fast-math",
        "-ffp-contract=off",
        "-shared",
        "-Wall",
        "-Wextra",
        "-Wno-missing-field-initializers",
        f"-I{INCLUDE}",
        f"-I{PACKAGE}",
        str(source),
        "-o",
        target.name,
    ]
    if sys.platform == "win32":
        cmd.append(
            str(
                Path(sys.base_prefix) / "libs" / f"python{sys.version_info.major}{sys.version_info.minor}.lib"
            )
        )
    else:
        cmd += ["-fPIC", "-fvisibility=hidden"]
    return cmd, os.environ.copy()


def _record(target):
    rules = runpy.run_path(str(target.parent / "native_target.py"))
    record = rules["build_record"](target, rules["source_digest"](target.parent))
    (target.parent / rules["RECORD"]).write_text(json.dumps(record), encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--zig", type=Path, help="Optional Zig executable for Windows without MSVC")
    parser.add_argument("--loader", action="store_true", help="Build a disposable combined writer")
    parser.add_argument(
        "--opt", choices=["2", "3"], default="3", help="GCC/Clang optimization (MSVC always O2)"
    )
    args = parser.parse_args()
    folder = ROOT / "build/rng-v3"
    if args.loader:
        folder /= "loader/experiment_gen2"
    folder.mkdir(parents=True, exist_ok=True)
    name = "_g2_canonical" if args.loader else "_rng_v3"
    target = folder / (name + sysconfig.get_config_var("EXT_SUFFIX"))
    source = _writer(folder) if args.loader else SOURCE
    cmd, env = _compile(args, source, target)
    subprocess.run(cmd, check=True, cwd=folder, env=env)
    if args.loader:
        _record(target)
    print(target)


if __name__ == "__main__":
    main()
