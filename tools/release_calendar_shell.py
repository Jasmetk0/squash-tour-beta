"""Production Shell services for one disposable 1,000-player Chromium attempt."""
from __future__ import annotations

from contextlib import contextmanager, ExitStack
import os
from pathlib import Path, PurePath
import shutil
import signal
import socket
import subprocess
import sys
from tempfile import TemporaryDirectory
import time
from urllib.request import urlopen

from tools.release_evidence import ROOT, stop_process_tree, write_json

SHELL_ID = "shell-1000-browser"
DRIVER = "web/acceptance/prealpha_shell_browser_smoke.py"
API_DRIVER = "scripts/admin_first_tournament_smoke.py"
API = "http://127.0.0.1:8001"
WEB = "http://127.0.0.1:5173"
CLOCK = {"schema_version": "run_calendar.v1", "weeks_per_year": 52,
         "season_start_year_week": 35, "start_year": 2030, "season_count": 3}
SHELL_PLAN = {
    "row_id": "shell_1000", "kind": "browser", "selectors": (),
    "restart_kind": None, "timeout_seconds": 1200,
    "configuration": {
        "players": 1000, "calendar": CLOCK, "driver": DRIVER, "api": API, "web": WEB,
        "scope": "Real Admin Shell on disposable SQLite, W52 population, Health, "
                 "history, extension, match, knockout, Signed points and W2 continuation",
    },
    "source_paths": (
        DRIVER, API_DRIVER, "web/acceptance/calendar_standalone_match_browser_check.py",
        "web/acceptance/calendar_opening_knockout_browser_check.py",
        "web/package.json", "web/package-lock.json", "pyproject.toml",
        ".github/requirements/saved-branch-browser.lock.txt",
        "src/beta_engine/infrastructure/db/saved_v2_store.py",
        "tools/release_calendar_shell.py", "tools/release_calendar_shell_checks.py",
        "tools/release_calendar_shell_state.py",
    ),
}


def shell_argv(python: str, output: PurePath) -> list[str]:
    return [python, DRIVER, "--population-size", "1000", "--base-url", WEB,
            "--api-url", API, "--artifacts", str(output / "browser")]


def service_argv(python: str, directory: str) -> dict:
    return {
        "api": [python, API_DRIVER, "--serve", directory, "--port", "8001"],
        "web": ["npm", "--prefix", "web", "run", "dev", "--", "--host",
                "127.0.0.1", "--port", "5173", "--strictPort"],
    }


def _stop(process: subprocess.Popen) -> None:
    try:
        os.killpg(process.pid, signal.SIGTERM)
        process.wait(timeout=10)
    except (ProcessLookupError, subprocess.TimeoutExpired):
        stop_process_tree(process)


def _require_running(processes: dict) -> None:
    for name, process in processes.items():
        if process.poll() is not None:
            raise RuntimeError(f"Shell {name} service exited early, see {name}.log")


def _wait_ready(processes: dict) -> None:
    deadline = time.monotonic() + 90
    while time.monotonic() < deadline:
        _require_running(processes)
        try:
            for endpoint in (API + "/health", WEB + "/"):
                with urlopen(endpoint, timeout=2) as response:
                    if response.status != 200 or response.url != endpoint:
                        raise RuntimeError("Unexpected Shell readiness response")
            return
        except OSError:
            time.sleep(1)
    raise TimeoutError("Shell API and Vite did not become ready in 90 seconds")


def _start_services(stack: ExitStack, directory: Path, commands: dict) -> dict:
    for port in (8001, 5173):
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", port))
    processes = {}
    for name, argv in commands.items():
        log = stack.enter_context((directory / (name + ".log")).open("xb"))
        env = dict(os.environ, PYTHONPATH=os.pathsep.join((str(ROOT / "src"), str(ROOT))),
                   VITE_API_BASE_URL=API, PYTHONOPTIMIZE="0")
        process = subprocess.Popen(
            argv, cwd=ROOT, env=env, stdin=subprocess.DEVNULL, stdout=log,
            stderr=subprocess.STDOUT, start_new_session=True,
        )
        stack.callback(_stop, process)
        processes[name] = process
    _wait_ready(processes)
    return processes


@contextmanager
def shell_services(output: Path):
    browser = output / "browser"
    browser.mkdir(exist_ok=False)
    with TemporaryDirectory(prefix="shell-", dir=output) as temp:
        commands = service_argv(sys.executable, temp)
        try:
            with ExitStack() as stack:
                processes = _start_services(stack, browser, commands)
                yield
                _require_running(processes)
                write_json(browser / "services.json", {
                    "argv": commands, "directory": temp, "VITE_API_BASE_URL": API,
                    "pids": {name: p.pid for name, p in processes.items()},
                })
        finally:
            # Preserve the physical database after both servers stop, including on failure.
            for name in ("browser.sqlite", "browser.sqlite-wal", "browser.sqlite-shm"):
                source = Path(temp) / name
                if source.is_symlink():
                    raise ValueError("Linked Shell database")
                if source.is_file():
                    shutil.copyfile(source, browser / name)
