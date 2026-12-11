"""Own isolated backend/Vite processes for the manual-pair browser diagnostic."""
from __future__ import annotations

import os
import shutil
import socket
import subprocess
import sys
import time
from typing import TYPE_CHECKING
from urllib.request import urlopen

from tools.release_evidence import ROOT, CommandSpec, stop_process_tree, utc_now

if TYPE_CHECKING:
    from tools.release_manual_pair_browser import ProbeEvidence

BASE_URL = "http://127.0.0.1:5173"
API_URL = "http://127.0.0.1:8001"


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


class LocalProcesses:
    def __init__(self, evidence: ProbeEvidence):
        self.evidence = evidence
        self.children = []
        self.started = {}

    @staticmethod
    def check_ports() -> None:
        for port in (8001, 5173):
            with socket.socket() as probe:
                probe.bind(("127.0.0.1", port))

    def spawn(self, spec: CommandSpec) -> None:
        spec.validate()
        record = spec.initial_record()
        record["port"] = 8001 if spec.label == "backend" else 5173
        self.evidence.report["configuration"]["processes"].append(record)
        self.evidence.flush()
        log_path = self.evidence.output / (spec.label + ".log")
        stream = log_path.open("xb")
        options = (
            {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP}
            if sys.platform == "win32" else {"start_new_session": True}
        )
        try:
            process = subprocess.Popen(
                spec.argv, cwd=spec.cwd,
                env={**os.environ, **(spec.env_overrides or {})},
                stdin=subprocess.DEVNULL, stdout=stream, stderr=subprocess.STDOUT,
                shell=False, **options,
            )
        except BaseException:
            stream.close()
            raise
        self.children.append((process, stream, record, log_path, spec.label))
        record["pid"] = process.pid
        self.started[spec.label] = time.perf_counter()
        self.evidence.flush()

    def start(self) -> None:
        self.check_ports()
        runtime = self.evidence.output / "runtime"
        self.spawn(CommandSpec(
            argv=[sys.executable, "scripts/admin_first_tournament_smoke.py",
                  "--serve", str(runtime), "--port", "8001"],
            cwd=ROOT, label="backend", timeout=90,
            env_overrides={"PYTHONPATH": str(ROOT / "src"), "PYTHONOPTIMIZE": "0"},
        ))
        node = shutil.which("node")
        require(node is not None, "Node is not available")
        vite = ROOT / "web/node_modules/vite/bin/vite.js"
        require(vite.is_file(), "Install the reviewed frontend dependencies first")
        self.spawn(CommandSpec(
            argv=[node, str(vite), "--host", "127.0.0.1",
                  "--port", "5173", "--strictPort"],
            cwd=ROOT / "web", label="frontend", timeout=90,
            env_overrides={"VITE_API_BASE_URL": API_URL},
        ))
        self.wait_ready()

    def wait_ready(self) -> None:
        deadline = time.monotonic() + 90
        while time.monotonic() < deadline:
            require(all(p.poll() is None for p, *_ in self.children),
                    "A local server exited before readiness")
            try:
                with urlopen(API_URL + "/health", timeout=2) as api:
                    healthy = api.status == 200
                with urlopen(BASE_URL + "/admin", timeout=2) as web:
                    ready = web.status == 200
                if healthy and ready:
                    for _, _, record, _, _ in self.children:
                        record["ready_at_utc"] = utc_now()
                        record["status"] = "running"
                    self.evidence.flush()
                    return
            except OSError:
                time.sleep(0.1)
        raise TimeoutError("Isolated API/Vite did not become ready in 90 seconds")

    def stop(self) -> None:
        failures = []
        for process, stream, record, path, label in reversed(self.children):
            try:
                record["returncode_before_shutdown"] = process.poll()
                record["shutdown_started_at_utc"] = utc_now()
                if record["returncode_before_shutdown"] is not None:
                    failures.append(label + " exited before deliberate shutdown")
                    record["status"] = "failed"
                    record["shutdown_action"] = "already_exited_no_signal_sent"
                else:
                    record["shutdown_action"] = "stop_owned_process_tree"
                    stop_process_tree(process)
                    record["status"] = "stopped"
                record["shutdown_completed"] = process.poll() is not None
                record["returncode"] = process.returncode
            except Exception as error:
                record["shutdown_completed"] = False
                record["status"] = "failed"
                failures.append(str(error))
            finally:
                record["finished_at_utc"] = utc_now()
                record["elapsed_seconds"] = time.perf_counter() - self.started[label]
                stream.close()
                record["log"] = self.evidence.add(label + "_log", path)
        self.evidence.flush()
        require(not failures, "Local process cleanup failed: " + "; ".join(failures))
