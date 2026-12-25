"""Play the same FAX career with and without the native module, in one package on one computer.

One career is created and played to its first result. Each leg continues a copy of
it with the same Run, seeds and switches, so all must reach the same career.
``python -m tools.desktop.compare_native_gen2 --package dist/SquashEnginePreview --steps 200``.
Without ``--package`` the legs run from this source tree, also on Linux.
"""
from __future__ import annotations

import argparse
import contextlib
import hashlib
import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import NamedTuple

from beta_engine.experiment_gen2.l5_storage_health_blobs import inflate_blob
from tools.desktop.acceptance import launch
from tools.desktop.acceptance_gen2 import (
    CATALOGUE,
    FAST_PROFILE,
    CareerPage,
    confirm_and_save,
    create_career,
    native_line,
    reopen,
    wait_ready,
)

LEGS = {
    "native": {},
    "python": {"SQUASH_GEN2_NATIVE": "0"},
    "native without the writer": {"SQUASH_GEN2_CPP_CANONICAL": "off"},
}
# These legs run in a copy of the package whose module cannot be used.
BROKEN = {
    "damaged": lambda module: module.write_bytes(module.read_bytes()[:module.stat().st_size // 2]),
    "missing": Path.unlink,
}


def broken_package(package, folder, damage):
    shutil.copytree(package, folder)
    [module] = (folder / "_internal/beta_engine/experiment_gen2").glob("_g2_canonical*.pyd")
    damage(module)
    return folder


RANDOM_NAMES = re.compile(r"[0-9a-f]{64}|gen2-saved-[0-9a-f]{32}")
# The page names its commands at random too, so every leg gets the same names. The counter outlives a page load.
COMMAND_NAMES = """crypto.randomUUID = () => {
  const next = Number(localStorage.getItem('pair-command') || '0') + 1
  localStorage.setItem('pair-command', String(next))
  return '00000000-0000-4000-8000-' + String(next).padStart(12, '0')
}"""


class Engine:
    def __init__(self, package, evidence, work):
        self.package, self.evidence, self.work, self.process = package, evidence, work, None

    def start(self, data, label):
        if self.package is not None:
            self.process = launch(self.package, data, self.evidence, label, self.work, gen2=True)
        else:
            (data / "gen2-careers").mkdir(mode=0o700, parents=True, exist_ok=True)
            with (self.evidence / (label + ".log")).open("wb") as log:
                self.process = subprocess.Popen(
                    [sys.executable, "-m", "beta_engine.experiment_gen2.internal", "serve-managed",
                     str(data / "gen2-careers"), "--port", "8000"], stdout=log, stderr=log)
        wait_ready(self.process)

    def used(self):
        """CPU seconds and the peak memory in MiB of the main process."""
        if os.name == "nt":
            query = f"$p = Get-Process -Id {self.process.pid}; '{{0}} {{1}}' -f [int]$p.CPU, $p.PeakWorkingSet64"
            cpu, memory = subprocess.run(["powershell", "-NoProfile", "-Command", query], check=True,
                                         capture_output=True, text=True, timeout=60).stdout.split()
            return int(cpu), round(int(memory) / 2**20)
        folder = Path(f"/proc/{self.process.pid}")
        times = (folder / "stat").read_text().rsplit(")", 1)[1].split()
        peak = re.search(r"VmHWM:\s+(\d+)", (folder / "status").read_text())
        return round((int(times[11]) + int(times[12])) / os.sysconf("SC_CLK_TCK")), round(int(peak[1]) / 1024)

    def stop(self):
        if self.process is not None and self.process.poll() is None:
            if os.name == "nt":
                subprocess.run(["taskkill", "/PID", str(self.process.pid), "/T", "/F"], check=False, capture_output=True)
            else:
                self.process.terminate()
            self.process.wait(timeout=120)


def saved_career(data):
    """Counts and one fingerprint of every record in the career, without its random names.

    Each Save gets a random name. Later commands and results repeat it and it
    enters their fingerprints, so names and fingerprints are blanked before the
    records are compared. Every score, seed, date and point stays.
    """
    [career] = (data / "gen2-careers/runs").glob("*/career.sqlite")
    records = []
    with contextlib.closing(sqlite3.connect(career)) as base:
        for digest, body in base.execute("SELECT digest, body FROM l5_blobs"):
            _, text, problem = inflate_blob(digest, body)
            assert problem is None, problem
            records.append(hashlib.sha256(RANDOM_NAMES.sub("#", text).encode()).digest())
        saves = base.execute("SELECT COUNT(*) FROM l5_revisions").fetchone()[0]
    return {"saves": saves, "records": len(records), "content": hashlib.sha256(b"".join(sorted(records))).hexdigest()}


class Course(NamedTuple):
    """What every leg shares: the page, its last command name and the number of steps."""

    page: object
    names: str
    steps: int


def start_leg(engine, data, number, leg):
    """Start the career of one leg; its switches and its package end with the start."""
    kept, package = dict(os.environ), engine.package
    os.environ.update(LEGS.get(leg, {}))
    if leg in BROKEN:
        engine.package = broken_package(package, engine.work / f"package-{number}", BROKEN[leg])
    try:
        engine.start(data, f"pair-{number}")
    finally:
        os.environ.clear()
        os.environ.update(kept)
        engine.package = package


def play_leg(engine, course, number, leg):
    page, steps = course.page, course.steps
    data = engine.work / f"leg-{number}"
    shutil.copytree(engine.work / "start", data)
    start_leg(engine, data, number, leg)
    page.goto(CATALOGUE)
    page.evaluate("names => localStorage.setItem('pair-command', names)", course.names)
    started = time.monotonic()
    career = reopen(page)
    opened = round(time.monotonic() - started, 1)
    count = iter(range(1, steps + 1))
    played = career.play(lambda _: next(count) == steps)
    if career.save.is_enabled():
        career.save.click()
        career.settle()
    cpu, memory = engine.used()
    row = {"leg": leg, "open_seconds": opened, "play_seconds": played["seconds"], "cpu_seconds": cpu,
           "peak_mib": memory, "position": career.position(), "slowest_step": played["slowest_step"]}
    page.goto(CATALOGUE)
    engine.stop()
    row.update(saved_career(data))
    if engine.package is not None:
        row["module"] = native_line(data)
        assert ("module in use" in row["module"]) == (leg != "python" and leg not in BROKEN), row
    shutil.rmtree(data, ignore_errors=True)
    return row


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="backslashreplace")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--package", type=Path)
    parser.add_argument("--evidence", type=Path, required=True)
    parser.add_argument("--steps", type=int, required=True, help="Commands and Saves of each leg")
    parser.add_argument("--legs", default="native,python,python,native")
    args = parser.parse_args()
    legs = args.legs.split(",")
    if unknown := set(legs) - {*LEGS, *(BROKEN if args.package else ())}:
        parser.error("Unknown legs: " + ", ".join(sorted(unknown)))
    from playwright.sync_api import sync_playwright

    evidence = args.evidence.resolve()
    evidence.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix="squash-pair-"))
    engine = Engine(args.package and args.package.resolve(), evidence, work)
    os.environ.update(FAST_PROFILE, SQUASH_GEN2_CPP_CANONICAL="on")
    report = {"steps": args.steps, "legs": []}
    try:
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            page = browser.new_page()
            page.set_default_timeout(3_600_000)
            page.add_init_script(COMMAND_NAMES)
            engine.start(work / "start", "pair-start")
            create_career(page)
            career = CareerPage(page)
            career.settle()
            career.play(confirm_and_save())
            names = page.evaluate("() => localStorage.getItem('pair-command')")
            assert names, "The page did not take the given command names"
            engine.stop()
            course = Course(page, names, args.steps)
            for number, leg in enumerate(legs, 1):
                row = play_leg(engine, course, number, leg)
                report["legs"].append(row)
                print(json.dumps(row, ensure_ascii=False), flush=True)
            browser.close()
        assert len({(row["position"], row["saves"], row["records"], row["content"]) for row in report["legs"]}) == 1, \
            "The legs reached different careers"
        report["status"] = "equal"
    finally:
        engine.stop()
        (evidence / "gen2-native-pair.json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
        shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    main()
