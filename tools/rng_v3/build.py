"""Build the standalone RNG experiment into a test-only directory, never the app."""

import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys
import sysconfig

ROOT = Path(__file__).resolve().parents[2]
SOURCE = Path(__file__).with_name("candidate.cpp").resolve()
PACKAGE = ROOT / "src/beta_engine/experiment_gen2"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--zig", type=Path, help="Optional Zig executable for Windows without MSVC")
    args = parser.parse_args()
    folder = ROOT / "build/rng-v3"
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / ("_rng_v3" + sysconfig.get_config_var("EXT_SUFFIX"))
    include = sysconfig.get_path("include")
    env = os.environ.copy()
    if sys.platform == "win32" and not args.zig:
        sys.path.insert(0, str(ROOT / "tools"))
        from build_gen2_canonical import msvc_environment

        env = msvc_environment(folder)
        compiler = shutil.which("cl.exe", path=env["PATH"])
        if compiler is None:
            parser.error("MSVC compiler not found")
        cmd = [
            compiler,
            "/nologo",
            "/O2",
            "/MD",
            "/std:c++17",
            "/EHsc",
            "/fp:strict",
            "/LD",
            f"/I{include}",
            f"/I{PACKAGE}",
            str(SOURCE),
            "/link",
            f"/LIBPATH:{Path(sys.base_prefix) / 'libs'}",
            f"/OUT:{target.name}",
        ]
    else:
        cmd = [str(args.zig.resolve(strict=True)), "c++"] if args.zig else ["c++"]
        cmd += [
            "-std=c++17",
            "-O3",
            "-fno-fast-math",
            "-ffp-contract=off",
            "-shared",
            "-Wall",
            "-Wextra",
            "-Wno-missing-field-initializers",
            f"-I{include}",
            f"-I{PACKAGE}",
            str(SOURCE),
            "-o",
            target.name,
        ]
        if sys.platform == "win32":
            cmd += [
                str(
                    Path(sys.base_prefix)
                    / "libs"
                    / f"python{sys.version_info.major}{sys.version_info.minor}.lib"
                )
            ]
        else:
            cmd += ["-fPIC", "-fvisibility=hidden"]
    subprocess.run(cmd, check=True, cwd=folder, env=env)
    print(target)


if __name__ == "__main__":
    main()
