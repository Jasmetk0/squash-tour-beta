"""Evidence primitives for internal acceptance; never grants release approval."""
from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import signal
import subprocess
import sys
import time
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
SHA_PATTERN = re.compile(r"[0-9a-f]{40}\Z")


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def json_digest(value: Any) -> str:
    raw = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def write_json(path: Path, value: Any) -> None:
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(
        json.dumps(value, indent=2, sort_keys=True, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    temporary.replace(path)


def validate_sha(expected: str, actual: str, dirty: str = "") -> None:
    if not SHA_PATTERN.fullmatch(expected) or actual != expected:
        raise ValueError("Acceptance requires the exact full checkout SHA")
    if dirty.strip():
        raise ValueError("Acceptance requires clean tracked and untracked source")


def source_identity(expected: str, root: Path = ROOT) -> dict:
    actual = subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=root, text=True, timeout=30
    ).strip()
    dirty = subprocess.check_output(
        ["git", "status", "--porcelain", "--untracked-files=normal"],
        cwd=root, text=True, timeout=30,
    )
    validate_sha(expected, actual, dirty)
    return {"tested_sha": actual, "tracked_and_untracked_source_clean": True}


def prepare_output(path: Path, root: Path = ROOT) -> Path:
    output = path.resolve()
    if output.is_relative_to(root.resolve()):
        raise ValueError("Evidence must be outside the source checkout")
    output.mkdir(parents=True, exist_ok=False)
    return output


def artifact(root: Path, path: Path) -> dict:
    root = root.resolve()
    original = path if path.is_absolute() else root / path
    resolved = original.resolve()
    if not resolved.is_relative_to(root) or not resolved.is_file():
        raise ValueError("Missing or escaping evidence artifact: " + str(path))
    cursor = original
    while cursor != root:
        if cursor.is_symlink():
            raise ValueError("Symlink evidence is not accepted: " + str(path))
        if cursor.parent == cursor:
            raise ValueError("Evidence path is outside its root")
        cursor = cursor.parent
    return {
        "path": resolved.relative_to(root).as_posix(),
        "sha256": sha256_file(resolved),
        "bytes": resolved.stat().st_size,
    }


def _ram_bytes() -> int | None:
    try:
        if sys.platform == "win32":
            import ctypes
            from ctypes import wintypes

            class MemoryStatus(ctypes.Structure):
                _fields_ = [
                    ("length", wintypes.DWORD), ("load", wintypes.DWORD),
                    ("total_physical", ctypes.c_ulonglong),
                    ("available_physical", ctypes.c_ulonglong),
                    ("total_page", ctypes.c_ulonglong),
                    ("available_page", ctypes.c_ulonglong),
                    ("total_virtual", ctypes.c_ulonglong),
                    ("available_virtual", ctypes.c_ulonglong),
                    ("extended_virtual", ctypes.c_ulonglong),
                ]

            status = MemoryStatus()
            status.length = ctypes.sizeof(status)
            if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
                return int(status.total_physical)
        else:
            return int(os.sysconf("SC_PHYS_PAGES") * os.sysconf("SC_PAGE_SIZE"))
    except (AttributeError, OSError, ValueError):
        pass
    return None


def environment(note: str) -> dict:
    return {
        "system": platform.system(), "release": platform.release(),
        "version": platform.version(), "machine": platform.machine(),
        "processor": platform.processor(), "python": sys.version,
        "logical_processors": os.cpu_count(), "physical_cores": None,
        "ram_bytes": _ram_bytes(), "storage_medium": "unknown",
        "operator_note": note,
        "hosted_runner": {
            key: os.environ.get(key)
            for key in ("RUNNER_OS", "RUNNER_ARCH", "ImageOS", "ImageVersion")
        },
        "windows_reference_verified": False,
        "reference_measurement": "pending",
        "reference_required": "Windows; 4 physical CPU cores; 8 GB RAM; SSD",
        "memory_measurement": "No process peak-memory measurement in bootstrap",
    }


def stop_process_tree(process: subprocess.Popen) -> None:
    if sys.platform == "win32":
        subprocess.run(
            ["taskkill", "/PID", str(process.pid), "/T", "/F"],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            check=False, timeout=30,
        )
    else:
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
    if process.poll() is None:
        process.kill()
    process.wait(timeout=30)


def run_command(
    argv: list[str], *, cwd: Path, evidence: Path, label: str,
    timeout: float, env_overrides: dict[str, str] | None = None,
) -> dict:
    if not argv or timeout <= 0 or not re.fullmatch(r"[a-z0-9_-]+", label):
        raise ValueError("Invalid command, timeout or evidence label")
    overrides = dict(env_overrides or {})
    record = {
        "argv": list(argv), "cwd": str(cwd), "environment_overrides": overrides,
        "timeout_seconds": timeout, "started_at_utc": utc_now(),
        "status": "running", "returncode": None, "timed_out": False,
    }
    log = evidence / (label + ".log")
    started = time.perf_counter()
    group = (
        {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP}
        if sys.platform == "win32" else {"start_new_session": True}
    )
    try:
        with log.open("xb") as stream:
            process = subprocess.Popen(
                argv, cwd=cwd, env={**os.environ, **overrides},
                stdin=subprocess.DEVNULL, stdout=stream, stderr=subprocess.STDOUT,
                shell=False, **group,
            )
            try:
                record["returncode"] = process.wait(timeout=timeout)
            except subprocess.TimeoutExpired:
                record["timed_out"] = True
                record["error"] = "Command exceeded its recorded timeout"
                stop_process_tree(process)
                record["returncode"] = process.returncode
            except BaseException:
                stop_process_tree(process)
                raise
        record["status"] = (
            "passed" if record["returncode"] == 0 and not record["timed_out"]
            else "failed"
        )
    except OSError as exc:
        record["status"] = "failed"
        record["error"] = type(exc).__name__ + ": " + str(exc)
    finally:
        record["finished_at_utc"] = utc_now()
        record["elapsed_seconds"] = time.perf_counter() - started
        if log.is_file():
            record["log"] = artifact(evidence, log)
    return record


def gate_state(rows: list[dict], *, source_valid: bool = True) -> dict:
    outstanding = [row["id"] for row in rows if row["required"] and row["status"] != "passed"]
    if not rows:
        outstanding.append("missing_release_catalog")
    return {
        "evidence_status": (
            "invalid_source" if not source_valid else
            "incomplete" if outstanding else "complete"
        ),
        "outstanding_required_checks": outstanding,
        "release_approved": False,
        "owner_decision_required": True,
        "external_release_clearance": "not_assessed",
    }


def validate_success(result: dict, *, expected_sha: str, schema: str) -> None:
    if (
        not isinstance(result, dict)
        or result.get("schema_version") != schema
        or result.get("tested_sha") != expected_sha
        or result.get("status") != "passed"
    ):
        raise ValueError("Result schema, source SHA or successful completion does not match")


def validate_standalone(path: Path, expected_sha: str, required_checks: tuple[str, ...]) -> dict:
    result = json.loads(path.read_text(encoding="utf-8"))
    validate_success(
        result, expected_sha=expected_sha, schema="prealpha_standalone_evidence.v1"
    )
    checks = result.get("checks", {})
    if not required_checks or not isinstance(checks, dict) or not all(
        isinstance(checks.get(key), dict) and checks[key].get("status") == "passed"
        for key in required_checks
    ):
        raise ValueError("Standalone evidence does not prove every required stage")
    source = result.get("input", {})
    if not isinstance(source, dict) or not isinstance(source.get("path"), str):
        raise ValueError("Standalone result omits its input identity")
    input_artifact = artifact(path.parent, Path(source.get("path", "")))
    if input_artifact["sha256"] != source.get("sha256"):
        raise ValueError("Standalone input does not match its recorded bytes")
    if not result.get("configuration") or not result.get("identities"):
        raise ValueError("Standalone result omits effective configuration or identities")
    return result
