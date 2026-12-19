"""Run ASan + UBSan diagnostics against the optional Gen II C++ canonical writer.

Compiles ``src/beta_engine/experiment_gen2/canonical_writer.cpp`` into an
isolated temporary directory outside the source tree (never modifying any
in-tree ``_g2_canonical*.so``), optionally builds an uninstrumented ``-O3``
reference for wall-clock overhead comparison, optionally proves sanitizer
detection via ``--verify-detector``, runs the boundary/fuzz test suite against
the sanitized module, and emits a structured JSON report.

Why ``detect_leaks=0`` is required under CPython:
Uninstrumented CPython keeps intentional immortal objects, allocator arenas,
and interpreter state alive across process exit, so LeakSanitizer produces
unavoidable false positives unrelated to extension code. Heap/stack buffer
overflows, use-after-free, invalid frees, and all UBSan checks remain fully
enabled with ``halt_on_error=1:abort_on_error=1``.
"""

from __future__ import annotations

import argparse
import glob
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import sysconfig
from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

SAFE_FILENAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")
DETECTOR_MATCHERS: dict[str, tuple[str, str]] = {
    "asan": ("AddressSanitizer", "heap-buffer-overflow"),
    "ubsan": ("runtime error:", "signed integer overflow"),
}
DSO_SPECS: dict[str, tuple[str, tuple[str, ...], str]] = {
    "asan": (
        "libasan.so",
        (
            "libclang_rt.asan-x86_64.so",
            "libclang_rt.asan-aarch64.so",
            "libclang_rt.asan.so",
        ),
        "libclang_rt.asan*.so",
    ),
    "ubsan": (
        "libubsan.so",
        (
            "libclang_rt.ubsan_standalone-x86_64.so",
            "libclang_rt.ubsan_standalone-aarch64.so",
            "libclang_rt.ubsan_standalone.so",
        ),
        "libclang_rt.ubsan_standalone*.so",
    ),
}


@dataclass(frozen=True)
class CompileSpec:
    """Inputs for compiling a C++17 shared module or detector probe."""

    source: Path
    output: Path
    include_dir: str
    sanitized: bool = True
    extra_link_flags: tuple[str, ...] = ()


SCHEMA_VERSION = "gen2_native_sanitizer_report.v1"
REPO_ROOT = Path(__file__).resolve().parents[1]
SOURCE_CPP = REPO_ROOT / "src/beta_engine/experiment_gen2/canonical_writer.cpp"
TEST_FILE = REPO_ROOT / "tests/experiment_gen2/test_gen2_native_fuzz_and_boundaries.py"

ASAN_OPTIONS = "detect_leaks=0:halt_on_error=1:abort_on_error=1"
UBSAN_OPTIONS = "print_stacktrace=1:halt_on_error=1"
DETECT_LEAKS_NOTE = (
    "detect_leaks=0 is required when preloading ASan into uninstrumented CPython "
    "to avoid false positives from CPython arenas/immortal state; heap/stack "
    "buffer overflow, use-after-free, and all UBSan checks remain active."
)

SANITIZER_FLAGS = [
    "-std=c++17",
    "-O1",
    "-g",
    "-fno-omit-frame-pointer",
    "-fsanitize=address,undefined",
    "-fno-sanitize-recover=all",
    "-Wall",
    "-Wextra",
    "-Werror",
    "-Wno-missing-field-initializers",
    "-fPIC",
    "-fvisibility=hidden",
    "-shared",
]

O3_FLAGS = [
    "-std=c++17",
    "-O3",
    "-Wall",
    "-Wextra",
    "-Werror",
    "-Wno-missing-field-initializers",
    "-fPIC",
    "-fvisibility=hidden",
    "-shared",
]

DETECTOR_PROBE_CPP = r"""
#include <climits>
#include <cstdint>
#include <cstdlib>

extern "C" __attribute__((visibility("default"))) int trigger_asan_heap_overflow() {
    volatile char* buf = new char[16];
    for (int i = 0; i < 16; ++i) {
        buf[i] = static_cast<char>(i);
    }
    volatile char leaked = buf[32];  // intentional heap-buffer-overflow
    delete[] buf;
    return static_cast<int>(leaked);
}

extern "C" __attribute__((visibility("default"))) int trigger_ubsan_signed_overflow() {
    volatile int a = INT_MAX;
    volatile int b = 1;
    volatile int c = a + b;  // intentional signed-integer-overflow
    return c;
}
"""

MICROBENCH_SCRIPT = r"""
import importlib.util
import json
import os
import random
import sys
import time

sys.path.insert(0, os.environ["SQUASH_BENCH_SRC"])
from beta_engine.domain.canonical_records import canonical_bytes
from beta_engine.experiment_gen2.native_encoding import LocalWriter, active_writer


def load_module(path):
    spec = importlib.util.spec_from_file_location("_g2_canonical", path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Could not create module spec for {path}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    if mod.WRITER_API != 1 or mod.PY_MINOR != sys.version_info.minor:
        raise RuntimeError("Incompatible canonical writer ABI")
    return mod


def build_payloads():
    rng = random.Random(2255)
    payloads = []
    base_keys = ["player", "rating", "week", "český", "é", "flag", "score"]
    for i in range(60):
        keys = list(base_keys)
        if i % 7 == 0:
            rng.shuffle(keys)
        elif i % 11 == 0:
            keys = keys[:-2] + [f"extra_{i}", "ž"]
        row = {
            k: [
                i,
                rng.random() * (10.0 ** rng.randint(-12, 12)),
                i % 2 == 0,
                None,
                f"val_{i}\t\"\\{k}",
            ]
            for k in keys
        }
        payloads.append({"batch": i, "rows": [row, dict(row)]})
    return payloads


def main():
    mod_path = sys.argv[1]
    iters = int(sys.argv[2])
    mod = load_module(mod_path)
    payloads = build_payloads()

    stats = {}
    with active_writer(LocalWriter(mod.encode, True, stats)):
        for payload in payloads:
            raw = canonical_bytes(payload)
            if type(raw) is not bytes:
                raise RuntimeError("Expected bytes from native writer")

    if stats.get("calls", 0) <= 0:
        raise RuntimeError(f"No native calls executed: {stats}")
    if stats.get("verified", 0) != stats.get("calls", 0):
        raise RuntimeError(f"Verification count mismatch: {stats}")
    if stats.get("fallback", 0) != 0:
        raise RuntimeError(f"Unexpected fallback on supported payloads: {stats}")
    if stats.get("bytes", 0) <= 0:
        raise RuntimeError(f"No bytes produced: {stats}")

    # Pure encode timing (no json.dumps verify inside the loop)
    encode = mod.encode
    t0 = time.perf_counter()
    total_bytes = 0
    for _ in range(iters):
        for payload in payloads:
            out = encode(payload)
            if out is None:
                raise RuntimeError("Unexpected None during native benchmark")
            total_bytes += len(out)
    elapsed = time.perf_counter() - t0
    print(json.dumps({
        "stats": stats,
        "bench_iterations": iters,
        "bench_payloads_per_iter": len(payloads),
        "bench_total_calls": iters * len(payloads),
        "bench_total_bytes": total_bytes,
        "elapsed_seconds": elapsed,
    }))


if __name__ == "__main__":
    main()
"""

PROBE_RUNNER_SCRIPT = r"""
import ctypes
import sys

lib = ctypes.CDLL(sys.argv[1])
mode = sys.argv[2]
if mode == "asan":
    lib.trigger_asan_heap_overflow()
elif mode == "ubsan":
    lib.trigger_ubsan_signed_overflow()
else:
    raise SystemExit(f"Unknown probe mode: {mode}")
"""


def _reject_bad_path_text(raw: str, label: str) -> None:
    if not raw or "\x00" in raw:
        raise ValueError(f"{label} must be a non-empty path without NUL bytes")
    if ".." in Path(raw).parts:
        raise ValueError(f"{label} must not contain '..' path segments")


def _reject_symlinks(path: Path, label: str) -> None:
    current = path
    while True:
        if os.path.islink(current):
            raise ValueError(f"{label} must not traverse or target a symlink: {current}")
        parent = current.parent
        if parent == current:
            return
        current = parent


def _resolve_safe_output_dir(raw_dir: str, *, repo_root: Path) -> Path:
    _reject_bad_path_text(raw_dir, "output directory")
    abs_path = Path(os.path.abspath(raw_dir))
    _reject_symlinks(abs_path, "output directory")
    resolved = Path(os.path.realpath(abs_path))
    repo_resolved = repo_root.resolve()
    if resolved == repo_resolved or resolved.is_relative_to(repo_resolved):
        raise ValueError("output directory must be outside the repository checkout")
    return resolved


def _ensure_safe_dir_fd(parent_dir: Path) -> int:
    parent_dir.mkdir(parents=True, exist_ok=True)
    _reject_symlinks(parent_dir, "output directory")
    dir_flags = os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_NOFOLLOW", 0)
    return os.open(parent_dir, dir_flags)


def _write_safe_json(raw_path: str, payload: dict[str, Any], *, repo_root: Path) -> Path:
    """Write JSON strictly to a validated non-symlink file outside ``repo_root``."""
    _reject_bad_path_text(raw_path, "output JSON path")
    raw_dir, raw_name = os.path.split(raw_path)
    match = SAFE_FILENAME_RE.fullmatch(raw_name)
    if match is None:
        raise ValueError(f"Invalid output JSON filename: {raw_name!r}")
    safe_name = match.group(0)
    parent_dir = _resolve_safe_output_dir(raw_dir or ".", repo_root=repo_root)
    if os.path.islink(parent_dir / safe_name):
        raise ValueError(f"output JSON path must not target a symlink: {safe_name}")
    text = json.dumps(payload, indent=2, sort_keys=True) + "\n"
    open_flags = os.O_WRONLY | os.O_CREAT | os.O_TRUNC | getattr(os, "O_NOFOLLOW", 0)
    dir_fd = _ensure_safe_dir_fd(parent_dir)
    try:
        file_fd = os.open(safe_name, open_flags, 0o600, dir_fd=dir_fd)
    finally:
        os.close(dir_fd)
    with os.fdopen(file_fd, "w", encoding="utf-8") as handle:
        handle.write(text)
    return parent_dir / safe_name


def build_compile_args(spec: CompileSpec) -> list[str]:
    """Build C++17 compiler arguments for sanitized or -O3 reference builds."""
    flags = list(SANITIZER_FLAGS if spec.sanitized else O3_FLAGS)
    flags.extend([f"-I{spec.include_dir}", str(spec.source), "-o", str(spec.output)])
    if spec.extra_link_flags:
        flags.extend(spec.extra_link_flags)
    return flags


def _query_compiler_file(compiler_path: str, name: str) -> str | None:
    try:
        out = subprocess.check_output(
            [compiler_path, f"-print-file-name={name}"],
            text=True,
            stderr=subprocess.DEVNULL,
        ).strip()
    except (OSError, subprocess.CalledProcessError):
        return None
    if not out or out == name:
        return None
    candidate = Path(out)
    return str(candidate) if candidate.is_file() else None


def _resolve_first_existing(compiler_path: str, candidates: tuple[str, ...]) -> str | None:
    for name in candidates:
        found = _query_compiler_file(compiler_path, name)
        if found:
            return found
    return None


def _compiler_resource_dir(compiler_path: str) -> str:
    try:
        return subprocess.check_output(
            [compiler_path, "-print-resource-dir"],
            text=True,
            stderr=subprocess.DEVNULL,
        ).strip()
    except (OSError, subprocess.CalledProcessError):
        return ""


def _find_gcc_dso(compiler_path: str, kind: str) -> str | None:
    gcc_name, _, _ = DSO_SPECS[kind]
    return _query_compiler_file(compiler_path, gcc_name)


def _find_clang_dso(compiler_path: str, kind: str) -> str | None:
    _, clang_names, glob_pattern = DSO_SPECS[kind]
    direct = _resolve_first_existing(compiler_path, clang_names)
    if direct:
        return direct
    res_dir = _compiler_resource_dir(compiler_path)
    if not res_dir:
        return None
    matches = sorted(glob.glob(str(Path(res_dir) / "lib" / "linux" / glob_pattern)))
    return next((match for match in matches if Path(match).is_file()), None)


def find_sanitizer_dso(compiler_path: str, kind: str = "asan") -> str | None:
    """Locate the matching ASan or UBSan shared runtime DSO for ``compiler_path``."""
    if kind not in DSO_SPECS:
        raise ValueError(f"Unsupported sanitizer kind: {kind}")
    is_clang = "clang" in Path(compiler_path).name.lower()
    return _find_clang_dso(compiler_path, kind) if is_clang else _find_gcc_dso(compiler_path, kind)


def _probe_compiler_candidate(name: str) -> tuple[tuple[str, str, str | None] | None, str]:
    path = shutil.which(name)
    if not path:
        return None, f"{name}: not found on PATH"
    asan_dso = find_sanitizer_dso(path, "asan")
    if not asan_dso:
        return None, f"{name} ({path}): ASan runtime DSO not found"
    return (path, asan_dso, find_sanitizer_dso(path, "ubsan")), ""


def resolve_compiler(requested: str) -> tuple[str, str, str | None]:
    """Resolve ``(compiler_path, asan_dso, ubsan_dso)`` for ``auto|g++|clang++|c++``."""
    order = ("g++", "clang++", "c++") if requested == "auto" else (requested,)
    diagnostics: list[str] = []
    for name in order:
        found, error = _probe_compiler_candidate(name)
        if found is not None:
            return found
        diagnostics.append(error)
    raise RuntimeError(
        f"No compiler with ASan runtime DSO available for --compiler={requested!r}: "
        + "; ".join(diagnostics)
    )


def _append_pythonpath(env: dict[str, str]) -> None:
    py_parts = [str(REPO_ROOT / "src"), str(REPO_ROOT)]
    existing_py = env.get("PYTHONPATH", "")
    if existing_py:
        py_parts.append(existing_py)
    env["PYTHONPATH"] = os.pathsep.join(py_parts)


def build_sanitizer_env(
    asan_dso: str,
    *,
    ubsan_dso: str | None = None,
    base_env: dict[str, str] | None = None,
    sanitized_module_path: str | None = None,
) -> dict[str, str]:
    """Construct child-process environment with LD_PRELOAD and sanitizer options."""
    env = dict(os.environ if base_env is None else base_env)
    preload_parts = [asan_dso]
    if ubsan_dso and ubsan_dso != asan_dso:
        preload_parts.append(ubsan_dso)
    existing_preload = env.get("LD_PRELOAD", "").strip()
    if existing_preload:
        preload_parts.append(existing_preload)
    env["LD_PRELOAD"] = ":".join(preload_parts)
    env["ASAN_OPTIONS"] = ASAN_OPTIONS
    env["UBSAN_OPTIONS"] = UBSAN_OPTIONS
    env["SQUASH_BENCH_SRC"] = str(REPO_ROOT / "src")
    _append_pythonpath(env)
    if sanitized_module_path is not None:
        env["SQUASH_GEN2_SANITIZED_MODULE_PATH"] = sanitized_module_path
    return env


def parse_detector_result(
    mode: str,
    returncode: int,
    stdout: str,
    stderr: str,
) -> dict[str, Any]:
    """Evaluate a negative-control sanitizer probe execution."""
    if mode not in DETECTOR_MATCHERS:
        raise ValueError(f"Unknown detector mode: {mode}")
    first, second = DETECTOR_MATCHERS[mode]
    combined = f"{stdout}\n{stderr}"
    matched = first in combined and second in combined
    return {
        "mode": mode,
        "returncode": returncode,
        "aborted": returncode != 0,
        "diagnostic_matched": matched,
        "passed": returncode != 0 and matched,
        "stderr_excerpt": stderr.strip()[:1200],
    }


def validate_report_schema(report: dict[str, Any]) -> None:
    """Validate required fields of a ``gen2_native_sanitizer_report.v1`` report."""
    required = {
        "schema_version",
        "compiler",
        "compiler_version",
        "python_version",
        "platform",
        "sanitizer_flags",
        "asan_dso",
        "asan_options",
        "ubsan_options",
        "detect_leaks_note",
        "detector_verification",
        "pytest",
        "microbenchmark",
        "overhead",
        "passed",
    }
    missing = required - set(report)
    if missing:
        raise ValueError(f"Sanitizer report missing keys: {sorted(missing)}")
    if report["schema_version"] != SCHEMA_VERSION:
        raise ValueError(f"Unexpected schema_version: {report['schema_version']!r}")


def _compiler_version(compiler_path: str) -> str:
    try:
        out = subprocess.check_output(
            [compiler_path, "--version"], text=True, stderr=subprocess.STDOUT
        )
        return out.splitlines()[0].strip() if out else "unknown"
    except (OSError, subprocess.CalledProcessError):
        return "unknown"


def _compile(compiler_path: str, spec: CompileSpec) -> list[str]:
    args = build_compile_args(spec)
    cmd = [compiler_path, *args]
    proc = subprocess.run(cmd, check=False, capture_output=True, text=True)
    if proc.returncode != 0:
        label = "sanitized" if spec.sanitized else "o3"
        raise RuntimeError(
            f"Compilation failed ({label}):\n"
            f"cmd: {' '.join(cmd)}\nstdout:\n{proc.stdout}\nstderr:\n{proc.stderr}"
        )
    return args


def _compile_probe(compiler_path: str, spec: CompileSpec, sanitizer_flag: str) -> None:
    cmd = [
        compiler_path,
        "-std=c++17",
        "-O1",
        "-g",
        "-fno-omit-frame-pointer",
        sanitizer_flag,
        "-fno-sanitize-recover=all",
        "-fPIC",
        "-fvisibility=hidden",
        "-shared",
        f"-I{spec.include_dir}",
        str(spec.source),
        "-o",
        str(spec.output),
    ]
    proc = subprocess.run(cmd, check=False, capture_output=True, text=True)
    if proc.returncode != 0:
        raise RuntimeError(
            f"Probe compilation failed ({sanitizer_flag}):\n"
            f"cmd: {' '.join(cmd)}\nstdout:\n{proc.stdout}\nstderr:\n{proc.stderr}"
        )


def _run_probe(probe_so: Path, mode: str, env: dict[str, str]) -> dict[str, Any]:
    proc = subprocess.run(
        [sys.executable, "-c", PROBE_RUNNER_SCRIPT, str(probe_so), mode],
        check=False,
        env=env,
        capture_output=True,
        text=True,
    )
    return parse_detector_result(mode, proc.returncode, proc.stdout, proc.stderr)


def _run_detector_verification(
    compiler_path: str,
    include_dir: str,
    temp_dir: Path,
    env: dict[str, str],
) -> dict[str, Any]:
    probe_cpp = temp_dir / "detector_probe.cpp"
    asan_probe_so = temp_dir / "asan_probe.so"
    ubsan_probe_so = temp_dir / "ubsan_probe.so"
    probe_cpp.write_text(DETECTOR_PROBE_CPP, encoding="utf-8")
    _compile_probe(
        compiler_path, CompileSpec(probe_cpp, asan_probe_so, include_dir), "-fsanitize=address"
    )
    _compile_probe(
        compiler_path, CompileSpec(probe_cpp, ubsan_probe_so, include_dir), "-fsanitize=undefined"
    )
    asan_res = _run_probe(asan_probe_so, "asan", env)
    ubsan_res = _run_probe(ubsan_probe_so, "ubsan", env)
    return {
        "requested": True,
        "asan": asan_res,
        "ubsan": ubsan_res,
        "passed": asan_res["passed"] and ubsan_res["passed"],
    }


def _run_pytest_suite(env: dict[str, str]) -> dict[str, Any]:
    cmd = [sys.executable, "-m", "pytest", str(TEST_FILE), "-v"]
    proc = subprocess.run(cmd, check=False, cwd=REPO_ROOT, env=env, capture_output=True, text=True)
    return {
        "command": cmd,
        "returncode": proc.returncode,
        "passed": proc.returncode == 0,
        "stdout_tail": "\n".join(proc.stdout.splitlines()[-40:]),
        "stderr_tail": "\n".join(proc.stderr.splitlines()[-20:]),
    }


def _run_microbenchmark(
    module_path: Path,
    iterations: int,
    env: dict[str, str],
) -> dict[str, Any]:
    cmd = [sys.executable, "-c", MICROBENCH_SCRIPT, str(module_path), str(iterations)]
    proc = subprocess.run(cmd, check=False, cwd=REPO_ROOT, env=env, capture_output=True, text=True)
    if proc.returncode != 0:
        raise RuntimeError(
            f"Microbenchmark failed for {module_path} (exit {proc.returncode}):\n"
            f"stdout:\n{proc.stdout}\nstderr:\n{proc.stderr}"
        )
    return json.loads(proc.stdout.strip().splitlines()[-1])


def _clean_env_for_o3() -> dict[str, str]:
    env = dict(os.environ)
    env["SQUASH_BENCH_SRC"] = str(REPO_ROOT / "src")
    _append_pythonpath(env)
    return env


def _measure_overhead(
    compiler_path: str,
    o3_spec: CompileSpec,
    bench_iterations: int,
    san_seconds: float,
) -> dict[str, Any]:
    _compile(compiler_path, o3_spec)
    o3_bench = _run_microbenchmark(o3_spec.output, bench_iterations, _clean_env_for_o3())
    o3_seconds = o3_bench["elapsed_seconds"]
    ratio = san_seconds / o3_seconds if o3_seconds > 0 else None
    return {
        "measured": True,
        "sanitized_seconds": round(san_seconds, 6),
        "o3_seconds": round(o3_seconds, 6),
        "overhead_ratio_vs_o3": round(ratio, 3) if ratio is not None else None,
    }


def _run_in_temp_dirs(
    compiler_path: str,
    asan_dso: str,
    ubsan_dso: str | None,
    options: dict[str, Any],
) -> tuple[list[str], dict[str, Any], dict[str, Any], dict[str, Any], dict[str, Any]]:
    include_dir = sysconfig.get_path("include")
    ext_suffix = sysconfig.get_config_var("EXT_SUFFIX") or ".so"
    with (
        TemporaryDirectory(prefix="gen2-san-") as san_dir_str,
        TemporaryDirectory(prefix="gen2-o3-") as o3_dir_str,
    ):
        san_dir = Path(san_dir_str)
        san_spec = CompileSpec(SOURCE_CPP, san_dir / f"_g2_canonical{ext_suffix}", include_dir)
        san_flags = _compile(compiler_path, san_spec)
        child_env = build_sanitizer_env(
            asan_dso, ubsan_dso=ubsan_dso, sanitized_module_path=str(san_spec.output)
        )
        detector_result: dict[str, Any] = {"requested": False, "passed": None}
        if options["verify_detector"]:
            detector_result = _run_detector_verification(
                compiler_path, include_dir, san_dir, child_env
            )
        pytest_result = _run_pytest_suite(child_env)
        san_bench = _run_microbenchmark(san_spec.output, options["bench_iterations"], child_env)
        overhead: dict[str, Any] = {"measured": False}
        if not options["skip_overhead"]:
            o3_spec = CompileSpec(
                SOURCE_CPP, Path(o3_dir_str) / f"_g2_canonical{ext_suffix}", include_dir, False
            )
            overhead = _measure_overhead(
                compiler_path, o3_spec, options["bench_iterations"], san_bench["elapsed_seconds"]
            )
    return san_flags, detector_result, pytest_result, san_bench, overhead


def run_diagnostics(
    *,
    compiler: str = "auto",
    verify_detector: bool = False,
    skip_overhead: bool = False,
    bench_iterations: int = 20,
) -> dict[str, Any]:
    compiler_path, asan_dso, ubsan_dso = resolve_compiler(compiler)
    options = {
        "verify_detector": verify_detector,
        "skip_overhead": skip_overhead,
        "bench_iterations": bench_iterations,
    }
    san_flags, detector_result, pytest_result, san_bench, overhead = _run_in_temp_dirs(
        compiler_path, asan_dso, ubsan_dso, options
    )
    passed = pytest_result["passed"] and (
        not verify_detector or bool(detector_result.get("passed"))
    )
    report: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "compiler": compiler_path,
        "compiler_version": _compiler_version(compiler_path),
        "python_version": platform.python_version(),
        "platform": platform.platform(),
        "sanitizer_flags": san_flags,
        "asan_dso": asan_dso,
        "ubsan_dso": ubsan_dso,
        "asan_options": ASAN_OPTIONS,
        "ubsan_options": UBSAN_OPTIONS,
        "detect_leaks_note": DETECT_LEAKS_NOTE,
        "detector_verification": detector_result,
        "pytest": pytest_result,
        "microbenchmark": san_bench,
        "overhead": overhead,
        "passed": passed,
    }
    validate_report_schema(report)
    return report


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--compiler",
        choices=("auto", "g++", "clang++", "c++"),
        default="auto",
        help="C++17 compiler to use (default: auto).",
    )
    parser.add_argument(
        "--verify-detector",
        action="store_true",
        help="Compile and run temporary negative-control ASan/UBSan probes.",
    )
    parser.add_argument(
        "--skip-overhead",
        action="store_true",
        help="Skip building and timing the uninstrumented -O3 reference.",
    )
    parser.add_argument(
        "--bench-iterations",
        type=int,
        default=20,
        help="Number of iterations over the microbenchmark corpus (default: 20).",
    )
    parser.add_argument(
        "--output-json",
        type=str,
        default=None,
        help="Optional external path to write the JSON diagnostic report.",
    )
    args = parser.parse_args(argv)
    if args.bench_iterations <= 0:
        parser.error("--bench-iterations must be positive")
    return args


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    report = run_diagnostics(
        compiler=args.compiler,
        verify_detector=args.verify_detector,
        skip_overhead=args.skip_overhead,
        bench_iterations=args.bench_iterations,
    )
    if args.output_json is not None:
        _write_safe_json(args.output_json, report, repo_root=REPO_ROOT)
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())

