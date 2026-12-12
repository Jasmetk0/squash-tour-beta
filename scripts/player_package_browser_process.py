"""Local-only probes and fresh Python processes for the Player browser test."""

from __future__ import annotations

import argparse
import http.client
import json
import multiprocessing
import os
import re
import socket
import sys
import time
from pathlib import Path
from urllib.parse import urlsplit


def local_port(value: int | str) -> int:
    if not re.fullmatch(r"[1-9][0-9]{0,4}", str(value)) or not 1024 <= int(value) <= 65535:
        raise argparse.ArgumentTypeError("Use a local test port between 1024 and 65535")
    return int(value)


def web_origin(value: str) -> str:
    error = "Use http://127.0.0.1:<port> for local Vite"
    try:
        origin = urlsplit(value)
        port = origin.port
    except ValueError as exc:
        raise argparse.ArgumentTypeError(error) from exc
    if origin.scheme != "http" or origin.hostname not in {"127.0.0.1", "localhost"} or port is None:
        raise argparse.ArgumentTypeError(error)
    # Reject credentials, control characters stripped by urlsplit and empty delimiters.
    canonical = f"{origin.scheme}://{origin.hostname}:{local_port(port)}"
    if value not in (canonical, canonical + "/"):
        raise argparse.ArgumentTypeError(error)
    return f"http://127.0.0.1:{port}"


def wait_web(origin: str) -> None:
    # Contact only the local Vite root directly. Never follow a redirect or proxy.
    port = local_port(web_origin(origin).rsplit(":", 1)[1])
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline:
        connection = http.client.HTTPConnection("127.0.0.1", port, timeout=2)
        try:
            connection.request("GET", "/")
            with connection.getresponse() as response:
                if response.status == 200:
                    return
                if 300 <= response.status < 400:
                    raise RuntimeError("The local Vite root must not redirect")
        except (OSError, http.client.HTTPException):
            pass
        finally:
            connection.close()
        time.sleep(0.1)
    raise RuntimeError(f"Vite did not become available at {origin}")


def assert_port_closed(port: int) -> None:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
        probe.settimeout(2)
        try:
            probe.connect(("127.0.0.1", local_port(port)))
        except ConnectionRefusedError:
            return
    raise AssertionError(f"API port {port} still has a listener")


def _run_child(args, log_path: Path) -> None:
    # Only the spawned interpreter redirects its file descriptors.
    with log_path.open("w", encoding="utf-8") as log:
        os.dup2(log.fileno(), sys.stdout.fileno())
        os.dup2(log.fileno(), sys.stderr.fileno())
    from scripts.player_package_browser_acceptance import _run_browser_phase

    _run_browser_phase(args)


def _execute(args, record, log_path):
    # Spawn starts a fresh interpreter. No user arguments are parsed a second
    # time or inserted into an executable command.
    config = argparse.Namespace(**vars(args), phase=record["phase"])
    child = multiprocessing.get_context("spawn").Process(target=_run_child, args=(config, log_path))
    child.start()
    record["pid"] = child.pid
    try:
        child.join(timeout=15 * 60)
        if child.is_alive():
            record["timed_out"] = True
            raise RuntimeError(f"Browser process exceeded 15 minutes. See {log_path}")
    finally:
        if child.is_alive():
            child.kill()
            child.join(timeout=30)
        record["exit_code"] = child.exitcode
        record["process_exited"] = child.exitcode is not None
        record["exited_at_unix"] = time.time()
        record["exited_monotonic"] = time.monotonic()
        child.close()


def _read_phase(args, record):
    if record["exit_code"] != 0:
        raise RuntimeError(f"Browser process {record['pid']} exited {record['exit_code']}")
    phase = json.loads((args.root / record["phase_file"]).read_text(encoding="utf-8"))
    assert phase["schema_version"] == "player_package_browser_process_phase.v1"
    assert phase["phase"] == record["phase"] and phase["passed"] is True
    assert phase["backend_pid"] == record["pid"]
    assert phase["parent_pid"] == os.getpid()
    assert phase["api_started"] is True and phase["api_thread_stopped"] is True
    assert phase["database_path"] == str(args.root / "player-packages.sqlite")
    assert phase["api_port"] == args.api_port
    return phase


def run_process_phase(args, name, process_records):
    """Wait for this actual child to exit before the caller starts another."""
    root = args.root
    log_path = root / f"process-{name}.log"
    record = {
        "phase": name,
        "pid": None,
        "started_at_unix": time.time(),
        "exited_at_unix": None,
        "started_monotonic": time.monotonic(),
        "exited_monotonic": None,
        "exit_code": None,
        "process_exited": False,
        "timed_out": False,
        "stdout_stderr_log": log_path.name,
        "phase_file": f"phase-{name}.json",
    }
    process_records.append(record)
    try:
        _execute(args, record, log_path)
        phase = _read_phase(args, record)
        print(
            f"Player browser {name} process {record['pid']} completed with exit 0",
            flush=True,
        )
        # Keep the familiar source-case results visible in the CI job log too.
        for line in log_path.read_text(encoding="utf-8", errors="replace").splitlines():
            if line.startswith("Player source browser passed:"):
                print(line, flush=True)
        return phase
    except BaseException:
        if log_path.exists():
            print(log_path.read_text(encoding="utf-8", errors="replace")[-12000:],
                  file=sys.stderr, flush=True)
        raise
