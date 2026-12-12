"""Evidence primitives for internal acceptance; never grants release approval."""
from __future__ import annotations

from dataclasses import dataclass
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


def _reject_linked_artifact(root: Path, original: Path, supplied: Path) -> None:
    cursor = original
    while cursor != root:
        if cursor.is_symlink():
            raise ValueError("Symlink evidence is not accepted: " + str(supplied))
        if cursor.parent == cursor:
            raise ValueError("Evidence path is outside its root")
        cursor = cursor.parent


def artifact(root: Path, path: Path) -> dict:
    root = root.resolve()
    original = path if path.is_absolute() else root / path
    resolved = original.resolve()
    if not resolved.is_relative_to(root) or not resolved.is_file():
        raise ValueError("Missing or escaping evidence artifact: " + str(path))
    _reject_linked_artifact(root, original, path)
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


@dataclass(frozen=True)
class CommandSpec:
    argv: list[str]
    cwd: Path
    label: str
    timeout: float
    env_overrides: dict[str, str] | None = None

    def validate(self) -> None:
        message = "Invalid command, timeout or evidence label"
        if not self.argv:
            raise ValueError(message)
        if self.timeout <= 0:
            raise ValueError(message)
        if not re.fullmatch(r"[a-z0-9_-]+", self.label):
            raise ValueError(message)

    def initial_record(self) -> dict:
        return {
            "argv": list(self.argv), "cwd": str(self.cwd),
            "environment_overrides": dict(self.env_overrides or {}),
            "timeout_seconds": self.timeout, "started_at_utc": utc_now(),
            "status": "running", "returncode": None, "timed_out": False,
        }


def _process_group_options() -> dict:
    if sys.platform == "win32":
        return {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP}
    return {"start_new_session": True}


def _launch_command(spec: CommandSpec, stream: Any, overrides: dict) -> subprocess.Popen:
    return subprocess.Popen(
        spec.argv, cwd=spec.cwd, env={**os.environ, **overrides},
        stdin=subprocess.DEVNULL, stdout=stream, stderr=subprocess.STDOUT,
        shell=False, **_process_group_options(),
    )


def _wait_command(process: subprocess.Popen, timeout: float, record: dict) -> None:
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


def _command_status(record: dict) -> str:
    if record["timed_out"]:
        return "failed"
    return "passed" if record["returncode"] == 0 else "failed"


def _finish_command(record: dict, log: Path, started: float, evidence: Path) -> None:
    record["finished_at_utc"] = utc_now()
    record["elapsed_seconds"] = time.perf_counter() - started
    if log.is_file():
        record["log"] = artifact(evidence, log)


def run_command(spec: CommandSpec, *, evidence: Path) -> dict:
    spec.validate()
    record = spec.initial_record()
    log = evidence / (spec.label + ".log")
    started = time.perf_counter()
    try:
        with log.open("xb") as stream:
            process = _launch_command(spec, stream, record["environment_overrides"])
            _wait_command(process, spec.timeout, record)
        record["status"] = _command_status(record)
    except OSError as exc:
        record["status"] = "failed"
        record["error"] = type(exc).__name__ + ": " + str(exc)
    finally:
        _finish_command(record, log, started, evidence)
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
    message = "Result schema, source SHA or successful completion does not match"
    if not isinstance(result, dict):
        raise ValueError(message)
    expected = {"schema_version": schema, "tested_sha": expected_sha, "status": "passed"}
    for key, value in expected.items():
        if result.get(key) != value:
            raise ValueError(message)


def _check_passed(check: Any) -> bool:
    return isinstance(check, dict) and check.get("status") == "passed"


def _validate_standalone_checks(checks: Any, required_checks: tuple[str, ...]) -> None:
    message = "Standalone evidence does not prove every required stage"
    if not required_checks:
        raise ValueError(message)
    if not isinstance(checks, dict):
        raise ValueError(message)
    if not all(_check_passed(checks.get(key)) for key in required_checks):
        raise ValueError(message)


def _validate_standalone_input(source: Any, root: Path) -> None:
    message = "Standalone result omits its input identity"
    if not isinstance(source, dict):
        raise ValueError(message)
    if not isinstance(source.get("path"), str):
        raise ValueError(message)
    input_artifact = artifact(root, Path(source["path"]))
    if input_artifact["sha256"] != source.get("sha256"):
        raise ValueError("Standalone input does not match its recorded bytes")


def validate_standalone(path: Path, expected_sha: str, required_checks: tuple[str, ...]) -> dict:
    result = json.loads(path.read_text(encoding="utf-8"))
    validate_success(
        result, expected_sha=expected_sha, schema="prealpha_standalone_evidence.v1"
    )
    _validate_standalone_checks(result.get("checks", {}), required_checks)
    _validate_standalone_input(result.get("input", {}), path.parent)
    if not result.get("configuration") or not result.get("identities"):
        raise ValueError("Standalone result omits effective configuration or identities")
    return result
