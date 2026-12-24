"""Play the same FAX career with and without the native module, in one package on one computer.

One career is created and played to its first result. Each leg continues a copy of
it with the same Run, seeds and switches, so both must reach the same Saved sport.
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

from beta_engine.experiment_gen2.l5_storage_health_blobs import inflate_blob
from tools.desktop.acceptance import launch
from tools.desktop.acceptance_gen2 import (
    CATALOGUE,
    FAST_PROFILE,
    CareerPage,
    confirm_and_save,
    create_career,
    reopen,
    wait_ready,
)

LEGS = {
    "native": {},
    "python": {"SQUASH_GEN2_NATIVE": "0"},
    "native without the writer": {"SQUASH_GEN2_CPP_CANONICAL": "off"},
}


# The page names its commands at random and the names enter the fingerprint of the
# career, so both legs get the same names. The counter outlives a page load.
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


def saved_sport(data):
    """Fingerprints of everything in the last Saved revision that does not name a Save.

    Every Save gets a random name, and the receipts of later commands repeat it.
    Hence the receipts are only counted and all other parts are compared whole.
    """
    [career] = (data / "gen2-careers/runs").glob("*/career.sqlite")
    with contextlib.closing(sqlite3.connect(career)) as base:
        head = json.loads(base.execute(
            "SELECT header FROM l5_revisions ORDER BY sequence DESC LIMIT 1").fetchone()[0])
        parts = dict(head["components"])
        tour = parts.pop("calendar_tour_authority")
        body = base.execute("SELECT body FROM l5_blobs WHERE digest = ?", (tour,)).fetchone()[0]
        _, text, problem = inflate_blob(tour, body)
        assert problem is None, problem
        manifest = json.loads(text)
        stored = base.execute("SELECT COUNT(*) FROM l5_blobs").fetchone()[0]
    receipts = manifest["seqs"].pop("tour.receipts")
    sport = json.dumps({**parts, "tour": manifest}, sort_keys=True)
    return {"revision": head["sequence"], "receipts": receipts["count"], "blobs": stored,
            "sport": hashlib.sha256(sport.encode()).hexdigest()}


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="backslashreplace")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--package", type=Path)
    parser.add_argument("--evidence", type=Path, required=True)
    parser.add_argument("--steps", default="all", help="Commands and Saves of each leg, or all")
    parser.add_argument("--legs", default="native,python,python,native")
    args = parser.parse_args()
    legs = args.legs.split(",")
    limit = 10_000 if args.steps == "all" else int(args.steps)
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
            for number, leg in enumerate(legs, 1):
                data = work / f"leg-{number}"
                shutil.copytree(work / "start", data)
                kept = dict(os.environ)
                os.environ.update(LEGS[leg])
                try:
                    engine.start(data, f"pair-{number}")
                finally:
                    os.environ.clear()
                    os.environ.update(kept)
                page.goto(CATALOGUE)
                page.evaluate("names => localStorage.setItem('pair-command', names)", names)
                started = time.monotonic()
                career = reopen(page)
                opened = round(time.monotonic() - started, 1)
                count = iter(range(1, limit + 1))
                played = career.play(lambda _, count=count: next(count) == limit)
                if career.save.is_enabled():
                    career.save.click()
                    career.settle()
                cpu, memory = engine.used()
                row = {"leg": leg, "open_seconds": opened, "play_seconds": played["seconds"], "cpu_seconds": cpu,
                       "peak_mib": memory, "position": career.position(), "slowest_step": played["slowest_step"]}
                page.goto(CATALOGUE)
                engine.stop()
                row.update(saved_sport(data))
                report["legs"].append(row)
                print(json.dumps(row, ensure_ascii=False), flush=True)
                shutil.rmtree(data, ignore_errors=True)
            browser.close()
        assert len({(row["position"], row["revision"], row["receipts"], row["sport"]) for row in report["legs"]}) == 1, \
            "The legs reached different careers"
        report["status"] = "equal"
    finally:
        engine.stop()
        (evidence / "gen2-native-pair.json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
        shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    main()
