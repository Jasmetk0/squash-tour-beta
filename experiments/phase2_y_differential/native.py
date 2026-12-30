"""Build from an extracted commit. Never search other checkouts for extensions."""

import hashlib
import json
import os
import runpy
import shutil
import sys
from importlib.machinery import ExtensionFileLoader
import sysconfig
from pathlib import Path

from .compare import digest, unique

PACKAGE = Path("src/beta_engine/experiment_gen2")
BUILDER = "tools/build_gen2_canonical.py"


class NativeUnavailable(Exception):
    """The requested native measurement must not run as Python."""


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def checked_files(root, proof=None):
    """Stricter than packaged mode. Require a unique local binary AND sources."""
    package = root / PACKAGE
    suffix = sysconfig.get_config_var("EXT_SUFFIX")
    if not suffix:
        raise NativeUnavailable("missing CPython ABI")
    binary = package / ("_g2_canonical" + suffix)
    target = package / "native_target.py"
    record_path = package / "_g2_canonical.build.json"
    try:
        sources = [*package.glob("*.cpp"), *package.glob("*.hpp")]
        binaries = [
            p
            for p in package.glob("_g2_canonical*")
            if p.suffix.lower() in {".pyd", ".so"}
        ]
        if (
            binaries != [binary]
            or package / "canonical_writer.cpp" not in sources
            or any(
                p.is_symlink()
                or not p.is_file()
                or p.resolve().parent != package.absolute()
                for p in (target, record_path, binary, *sources)
            )
        ):
            raise NativeUnavailable("missing, linked or ambiguous build member")
        spec = runpy.run_path(str(target))
        record = json.loads(record_path.read_bytes(), object_pairs_hook=unique)
        sources_hash = spec["source_digest"](package)
        if (
            not spec["supported_target"]()
            or not sources_hash
            or not binary.stat().st_size
            or record != spec["build_record"](binary, sources_hash)
            or spec["file_objection"](binary)
        ):
            raise NativeUnavailable("unsupported ABI or build record mismatch")
        found = dict(record=record, sha256=sha(binary), target=sha(target), abi=suffix)
        if proof is not None and found != proof:
            raise NativeUnavailable("build changed since preflight")
        return found
    except (OSError, KeyError, ValueError, SyntaxError) as error:
        raise NativeUnavailable("invalid native files") from error


def _build_env(root):
    # No CL/_CL_/LINK flags, PYTHONPATH, game settings or personal credentials.
    names = {
        "PATH",
        "SYSTEMROOT",
        "WINDIR",
        "COMSPEC",
        "SYSTEMDRIVE",
        "PROCESSOR_ARCHITECTURE",
        "PROCESSOR_ARCHITEW6432",
        "NUMBER_OF_PROCESSORS",
        "PATHEXT",
        "PROGRAMFILES",
        "PROGRAMFILES(X86)",
        "PROGRAMDATA",
        "PROGRAMW6432",
        "INCLUDE",
        "LIB",
        "LIBPATH",
        "VCTOOLSINSTALLDIR",
        "VSINSTALLDIR",
        "WINDOWSSDKDIR",
        "WINDOWSSDKVERSION",
    }
    env = {k: v for k, v in os.environ.items() if k.upper() in names}
    env.update(TEMP=str(root), TMP=str(root), TMPDIR=str(root))
    return env


def prepare(root, config, limits):
    """One fresh build per (commit, compiler), outside the timed legs."""
    from .supervisor import run_process
    from .build import WORK

    package = root / PACKAGE
    engine = config["engine"]
    if sys.platform != "win32":
        raise NativeUnavailable("Windows measurement only")
    target_py = package / "native_target.py"
    if not target_py.is_file() or not (root / BUILDER).is_file():
        raise NativeUnavailable("missing pinned build tools")
    target_hash = sha(target_py)
    target = runpy.run_path(str(target_py))
    if not all(
        callable(target.get(key))
        for key in (
            "source_digest",
            "supported_target",
            "build_record",
            "file_objection",
        )
    ):
        raise NativeUnavailable("unsupported build interface")
    native = config["artifact"] = dict(
        builder_sha256=sha(root / BUILDER),
        compiler=engine,
        source_sha256=target["source_digest"](package),
        abi=sysconfig.get_config_var("EXT_SUFFIX"),
        checks=[],
    )
    if (
        sys.platform != "win32"
        or not target["supported_target"]()
        or not native["source_sha256"]
        or any(package.glob("_g2_canonical*"))
    ):
        raise NativeUnavailable("need a pristine Windows x64 CPython source archive")
    env = _build_env(root)
    official = [sys.executable, "-I", "-B", BUILDER]

    def invoke(phase, argv):
        # Cold C++ runtimes can take longer than a measured leg. Compilation
        # is a separate preflight and never extends a worker's time budget.
        budget = dict(timeout=180, disk_limit=256 << 20) if phase == "build" else limits
        run = run_process(argv, cwd=root, env=env, **budget)
        native["checks"].append(
            dict(phase=phase, reason=run["reason"], exit_code=run["exit_code"])
        )
        if run["reason"] == "cancel":
            raise KeyboardInterrupt
        if run["reason"] != "exit":
            raise ValueError(f"{engine} {phase}: {run['reason']}")
        if run["exit_code"] != 0:
            if (
                phase == "build"
                and engine == "msvc"
                and not native["on_path"]
                and not native["vswhere"]
            ):
                raise NativeUnavailable("MSVC unavailable: no cl.exe or vswhere.exe")
            if phase == "build":
                raise ValueError(f"{engine} failed to build: {run['excerpt'][-400:]}")
            raise NativeUnavailable(f"{engine} {phase} rejected")
        return run["excerpt"]

    if engine == "msvc":
        locator = (
            Path(os.environ.get("ProgramFiles(x86)", "C:/Program Files (x86)"))
            / "Microsoft Visual Studio/Installer/vswhere.exe"
        )
        native.update(on_path=bool(shutil.which("cl.exe")), vswhere=locator.is_file())
        log = invoke("build", official)
        lines = [s for s in log.splitlines() if s.startswith("Building with ")]
        if len(lines) != 1:
            raise NativeUnavailable("cannot identify compiler used by official build")
        compiler = Path(
            lines[0]
            .removeprefix("Building with ")
            .split(" " + sys.version.split()[0] + " ")[0]
        )
        if compiler.name.lower() != "cl.exe" or not compiler.is_absolute():
            raise NativeUnavailable("unexpected MSVC compiler")
        native["compiler_sha256"] = sha(compiler)
    elif engine == "zig":
        compiler = Path(os.environ.get("Y_ZIG", ""))
        if (
            not compiler.is_absolute()
            or compiler.name.lower() != "zig.exe"
            or not compiler.is_file()
        ):
            raise NativeUnavailable(
                "set Y_ZIG to the absolute path of an existing zig.exe"
            )
        wrapper = Path(__file__).with_name("zig_build.py")
        # Zig's content-addressed runtime libraries are reusable. Every
        # extension, object output and local build directory is fresh.
        env.update(
            ZIG_LOCAL_CACHE_DIR=str(root / "local-cache"),
            ZIG_GLOBAL_CACHE_DIR=str(WORK / "z" / "g"),
        )
        native.update(
            compiler_sha256=sha(compiler),
            adapter_sha256=sha(wrapper),
            version=invoke("version", [str(compiler), "version"]).strip(),
        )
        invoke(
            "build",
            [sys.executable, "-I", "-B", str(wrapper), str(root), str(compiler)],
        )
    else:
        raise NativeUnavailable("unknown compiler")
    if (
        sha(target_py) != target_hash
        or sha(root / BUILDER) != native["builder_sha256"]
        or sha(compiler) != native["compiler_sha256"]
        or (engine == "zig" and sha(wrapper) != native["adapter_sha256"])
    ):
        raise NativeUnavailable("compiler or pinned build tools changed")
    proof = checked_files(root)
    if proof["record"]["sources"] != native["source_sha256"]:
        raise NativeUnavailable("source tree changed during compilation")
    log = invoke("--check", [*official, "--check"])
    if not log.strip().endswith(proof["sha256"]):
        raise NativeUnavailable("builder checked another binary")
    native["files"] = checked_files(root, proof)
    native["fingerprint"] = digest([config["sha"], config["tree"], native])
    return native


def activate(root, proof):
    """Run inside each fresh child, before fixtures or the runtime can choose a writer."""
    from beta_engine import experiment_gen2

    name = "beta_engine.experiment_gen2._g2_canonical"
    if name in sys.modules or hasattr(experiment_gen2, "_g2_canonical"):
        raise NativeUnavailable("extension was already loaded")
    if os.environ.get("SQUASH_GEN2_NATIVE") != ("1" if proof is not None else "0"):
        raise NativeUnavailable("native selection mismatch")
    if proof is None:
        return None
    checked_files(root, proof)
    from beta_engine.experiment_gen2.native_module import native_module

    try:
        module = native_module()
    except (ImportError, OSError) as exc:
        raise NativeUnavailable("real native import refused") from exc
    expected = root / PACKAGE / proof["record"]["module"]
    if (
        sys.modules.get(name) is not module
        or not isinstance(module.__loader__, ExtensionFileLoader)
        or Path(module.__file__).resolve() != expected
        or Path(module.__spec__.origin).resolve() != expected
        or module.WRITER_API != 1
        or getattr(module, "MODEL_API", None) != 1
        or module.PY_MINOR != sys.version_info.minor
        or module.encode({"y": 2}) != b'{"y":2}'
    ):
        raise NativeUnavailable("wrong native import or probe")
    return checked_files(root, proof)["sha256"]


def verify_profile(build):
    from beta_engine.experiment_gen2.performance_profile import values

    expected = values(build["profile"])
    if build.get("without_pool"):
        if expected.get("SQUASH_GEN2_MATCH_WORKERS") != "1":
            raise NativeUnavailable("fast does not support worker control")
        expected["SQUASH_GEN2_MATCH_WORKERS"] = "0"
    if disabled := build["disable"]:
        key = "SQUASH_GEN2_" + disabled
        if expected.get(key) != ("on" if disabled == "CPP_CANONICAL" else "1"):
            raise NativeUnavailable("switch not enabled by fast in this ref")
        expected[key] = "0"
    if (
        os.environ.get("SQUASH_GEN2_PROFILE") != build["profile"]
        or os.environ.get("G2_CPP_CANONICAL")
        != ("on" if expected.get("SQUASH_GEN2_CPP_CANONICAL") == "on" else None)
        or any(os.environ.get(k) != expected.get(k) for k in values("fast"))
    ):
        raise NativeUnavailable("selected profile not effective")
    return expected
