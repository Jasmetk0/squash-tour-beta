"""Explicit source-tree install for internal Gen II. No package hooks or downloads."""

import argparse
import hashlib
import os
import json
from pathlib import Path
import runpy
import shutil
import subprocess
import sys
import sysconfig
from tempfile import TemporaryDirectory

PACKAGE = Path(__file__).resolve().parents[1] / "src/beta_engine/experiment_gen2"
SOURCE = PACKAGE / "canonical_writer.cpp"


def msvc_environment(folder):
    """Use a developer prompt or discover the installed Visual Studio C++ tools."""
    if shutil.which("cl.exe"):
        return dict(os.environ)
    locator = Path(os.environ["ProgramFiles(x86)"]) / "Microsoft Visual Studio/Installer/vswhere.exe"
    vs = subprocess.check_output(
        [str(locator), "-latest", "-products", "*", "-requires",
         "Microsoft.VisualStudio.Component.VC.Tools.x86.x64", "-property", "installationPath"],
        text=True,
    ).strip()
    if not vs:
        raise RuntimeError("Install Visual Studio C++ x64 tools or use an x64 developer prompt")
    vcvars = Path(vs) / "VC/Auxiliary/Build/vcvars64.bat"
    script = folder / "environment.cmd"
    script.write_text('@echo off\ncall "%VC_ENV_SETUP%" >nul || exit /b 1\nset\n', encoding="ascii")
    cmd = Path(os.environ["SystemRoot"]) / "System32/cmd.exe"
    output = subprocess.check_output(
        [str(cmd), "/d", "/u", "/c", script.name], cwd=folder,
        env={**os.environ, "VC_ENV_SETUP": str(vcvars)}, encoding="utf-16le",
    )
    pairs = (line.partition("=") for line in output.splitlines())
    return {name.upper(): value for name, sep, value in pairs if sep and name}


def compile_writer(output):
    include = sysconfig.get_path("include")
    folder = output.parent
    if sys.platform == "win32":
        env = msvc_environment(folder)
        compiler = shutil.which("cl.exe", path=env["PATH"])
        args = ["/nologo", "/O2", "/MD", "/std:c++17", "/EHsc", "/utf-8", "/LD",
                f"/I{include}", str(SOURCE), "/link", "/Brepro",
                f"/LIBPATH:{Path(sys.base_prefix) / 'libs'}", f"/OUT:{output.name}"]
    else:
        env = dict(os.environ)
        compiler = shutil.which("c++")
        args = ["-std=c++17", "-O3", "-Wall", "-Wextra", "-Werror",
                "-Wno-missing-field-initializers", "-fPIC", "-fvisibility=hidden",
                "-shared", f"-I{include}", str(SOURCE), "-o", output.name]
    if not compiler:
        raise RuntimeError("No compatible C++17 compiler available")
    print("Building with", compiler, sys.version, flush=True)
    subprocess.run([compiler, *args], env=env, cwd=folder, check=True)


PROBE = """
import importlib.util
import json
import sys
spec = importlib.util.spec_from_file_location('_g2_canonical', sys.argv[1])
writer = importlib.util.module_from_spec(spec)
spec.loader.exec_module(writer)
if writer.WRITER_API != 1 or getattr(writer, 'MODEL_API', None) != 1 or writer.PY_MINOR != sys.version_info.minor:
    raise RuntimeError('Unexpected canonical writer ABI')
record = {'z': [None, False, 5e-324, 1e-7], chr(0x10ffff): -0.0, 'a': 2**63 - 1}
expected = json.dumps(record, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode()
if writer.encode(record) != expected or writer.encode(2**63) is not None:
    raise RuntimeError('Canonical writer failed conformance check')
"""


def build(native, target, *, replace):
    """Compile, probe and install the extension, then its record."""
    with TemporaryDirectory(dir=PACKAGE, prefix=".gen2-build-") as directory:
        output = Path(directory) / target.name
        sources = native["source_digest"](PACKAGE)
        compile_writer(output)
        subprocess.run([sys.executable, "-I", "-c", PROBE, str(output)], check=True)
        record = Path(directory) / native["RECORD"]
        record.write_text(json.dumps(native["build_record"](output, sources), indent=2) + "\n", encoding="utf-8")
        if replace:
            os.replace(output, target)
        else:
            os.link(output, target)
        # The extension is not used until its record is there as well.
        os.replace(record, PACKAGE / native["RECORD"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--replace", action="store_true", help="Replace a previous build for this ABI")
    parser.add_argument("--check", action="store_true", help="Check an installed build without compiling")
    args = parser.parse_args()
    native = runpy.run_path(str(PACKAGE / "native_target.py"))
    if not native["supported_target"]():
        parser.error("Use a supported 64-bit release build of CPython 3.11 or 3.12")
    target = PACKAGE / ("_g2_canonical" + sysconfig.get_config_var("EXT_SUFFIX"))
    if target.is_symlink():
        parser.error("Refusing a symbolic link as the build target")
    if args.check:
        if objection := native["file_objection"](target):
            parser.error(objection)
        subprocess.run([sys.executable, "-I", "-c", PROBE, str(target)], check=True)
    elif target.exists() and not args.replace:
        parser.error("Build already exists. Use --check or --replace")
    else:
        build(native, target, replace=args.replace)
    print("Local build", target.name, hashlib.sha256(target.read_bytes()).hexdigest())


if __name__ == "__main__":
    main()
