"""Play the 76-Edition FAX reference career in the actual portable Windows build.

Everything happens through the real page: creation, reviewed commands, Save,
restart after a killed process and the public Viewer page. The default length
ends with the first confirmed tournament result; ``--full-season`` continues
until the career has nothing left to play. Run it as a module from the
repository root: ``python -m tools.desktop.acceptance_gen2``.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from tools.desktop.acceptance import explain_page, launch, stop
from tools.desktop.acceptance_http import read_json

PROFILE = "fax-reference-v03-season-v1"
EDITIONS = 76
CATALOGUE = "http://127.0.0.1:8000/admin/runs/new"
NAME = "Referenční sezona FAX"
# The first enabled one is taken; Save follows whenever none of them is possible.
ACTIONS = ("Zpracovat|Naplánovat|Vyhodnotit|Sestavit|Určit|Rozlosovat", "Potvrdit výsledek",
           "Odehrát slot", "Převést sezónu", "Posunout týden")
# The proposed fast profile of docs/coordination/GEN2_JOINT_CANDIDATE_2026_12_24.md.
# Every switch is off in the application unless its environment names it.
FAST_PROFILE = {"SQUASH_GEN2_VERIFIED_HEADS": "process"} | dict.fromkeys((
    "SQUASH_GEN2_COMPLETED_RESULT_REUSE", "SQUASH_GEN2_CPP_WEEK_COMPOSITION", "SQUASH_GEN2_ENTRY_EVIDENCE_REUSE",
    "SQUASH_GEN2_PREPARED_APPLICATION_REUSE", "SQUASH_GEN2_SHARED_FIELD_SETS", "SQUASH_GEN2_TERMINAL_DIGEST_REUSE",
    "SQUASH_GEN2_WEEK_TEXT_REUSE", "SQUASH_GEN2_COMPACT_HISTORY", "SQUASH_GEN2_NATIVE_MATCH_RNG",
    "SQUASH_GEN2_STEP_GC_PAUSE", "SQUASH_GEN2_ARCHIVE_FACTS", "SQUASH_GEN2_MATCH_WORKERS",
    "SQUASH_GEN2_THREADED_DEFLATE", "SQUASH_GEN2_CONTENT_GUARD", "SQUASH_GEN2_DRAW_PLAN_REUSE",
    "SQUASH_GEN2_FINALS_AHEAD", "SQUASH_GEN2_HISTORY_ON_DEMAND", "SQUASH_GEN2_SAVED_READER"), "1")
POSITION = r"^S\d+ · W\d+ · (Saved|Working Draft)$"


def wait_ready(process, timeout=180):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if process.poll() is not None:
            raise AssertionError(f"Portable Gen II process exited during startup: {process.returncode}")
        try:
            if read_json("health", timeout=5) == (200, {"status": "ok", "engine": "gen2-managed"}):
                return
        except OSError:
            pass
        time.sleep(0.2)
    raise AssertionError("The frozen Gen II application did not become ready")


class CareerPage:
    """The operator's view: visible buttons and headings only."""

    def __init__(self, page):
        self.page = page
        self.save = page.get_by_role("button", name="Uložit turnajovou kariéru")
        self.execute = page.get_by_role("button", name="Provést turnajový příkaz")

    def settle(self):
        """Wait until the last request ended with a displayed career or an error."""
        self.page.wait_for_function("""() => {
          const buttons = [...document.querySelectorAll('button')]
          const text = label => buttons.find(item => item.textContent === label)
          return document.querySelector('[role=alert]')
            || (text('Načíst stav turnaje')?.disabled === false && text('Uložit turnajovou kariéru'))
        }""")
        alerts = self.page.get_by_role("alert").all_inner_texts()
        assert not alerts, f"The Admin refused the career: {alerts}"

    def position(self):
        return self.page.get_by_role("heading", name=re.compile(POSITION)).first.inner_text()

    def revision(self):
        return self.page.get_by_text("Uložená revize").locator("code").first.inner_text()

    def act(self):
        """One reviewed command or one Save; None when the career offers nothing more."""
        for names in ACTIONS:
            button = self.page.get_by_role("button", name=re.compile(f"^Zkontrolovat: ({names})")).first
            if button.count() and button.is_enabled():
                label = button.inner_text().removeprefix("Zkontrolovat: ")
                button.click()
                self.page.wait_for_function("""() => document.querySelector('[role=alert]')
                  || [...document.querySelectorAll('button')].some(item =>
                    item.textContent === 'Provést turnajový příkaz' && !item.disabled)""")
                if self.execute.count():
                    self.execute.click()
                self.settle()
                return label
        if self.save.is_enabled():
            self.save.click()
            self.settle()
            return "Save"
        return None

    def play(self, until, *, limit=10_000):
        counts, slowest, started = {}, (0.0, "", ""), time.monotonic()
        for _ in range(limit):
            position, before = self.position(), time.monotonic()
            label = self.act()
            if label is None:
                break
            kind = label.split(":")[0].split(" · ")[0]
            counts[kind] = counts.get(kind, 0) + 1
            slowest = max(slowest, (round(time.monotonic() - before, 1), label, position))
            if sum(counts.values()) % 100 == 0:
                print(f"{self.position()} after {sum(counts.values())} steps, "
                      f"{time.monotonic() - started:.0f} s", flush=True)
            if until(label):
                break
        else:
            raise AssertionError("The career did not reach the requested position")
        return {"position": self.position(), "steps": counts, "slowest_step": slowest,
                "seconds": round(time.monotonic() - started)}


def create_career(page):
    page.goto(CATALOGUE)
    page.get_by_label("Název Runu").fill(NAME)
    page.get_by_label("Konfigurace kariéry").select_option(PROFILE)
    page.get_by_role("button", name="Zkontrolovat vytvoření kariéry").click()
    page.get_by_role("button", name="Potvrdit vytvoření kariéry").click()
    created = page.get_by_role("link", name="Otevřít právě vytvořenou kariéru")
    refused = page.get_by_role("alert")
    created.or_(refused).first.wait_for()
    assert not refused.count(), f"Creation failed: {refused.all_inner_texts()}"
    created.click()


def reopen(page):
    page.goto(CATALOGUE)
    page.get_by_role("link", name="Otevřít " + NAME).click()
    career = CareerPage(page)
    career.settle()
    return career


def peak_memory(process):
    """Largest working set of the application process so far, in MiB."""
    query = f"(Get-Process -Id {process.pid}).PeakWorkingSet64"
    answer = subprocess.run(["powershell", "-NoProfile", "-Command", query],
                            check=True, capture_output=True, text=True, timeout=60)
    return round(int(answer.stdout) / 2**20)


def native_line(data):
    """What the engine wrote about its native module at its last start."""
    lines = [line for line in (data / "launcher.log").read_text(encoding="utf-8").splitlines() if "Gen II: " in line]
    return lines[-1].split("Gen II: ", 1)[1]


def confirm_and_save():
    """Stop after the Save that follows the first confirmed result."""
    seen = []

    def reached(label):
        seen.append(label)
        return label == "Save" and any(item.startswith("Potvrdit výsledek") for item in seen)

    return reached


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="backslashreplace")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--package", type=Path, required=True)
    parser.add_argument("--evidence", type=Path, required=True)
    parser.add_argument("--full-season", action="store_true")
    parser.add_argument("--fast-profile", action="store_true",
                        help="Play with the proposed switches, then open the career without any")
    args = parser.parse_args()
    if sys.platform != "win32":
        raise SystemExit("This acceptance must execute the actual Windows executable on Windows.")
    from playwright.sync_api import sync_playwright

    evidence = args.evidence.resolve()
    evidence.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix="Squash Gen II "))
    package, data = work / "Program český prostor", work / "Kariéry žebříček"
    shutil.copytree(args.package.resolve(), package)
    metadata = json.loads((package / "build-info.json").read_text(encoding="utf-8"))
    processes, report = [], {"source_commit": metadata["source_commit"], "profile": PROFILE,
                             "fast_profile": args.fast_profile}
    if args.fast_profile:
        native = [path.name for path in package.rglob("_g2_canonical*.pyd")]
        assert native, "This package was built without the native module"
        os.environ.update(FAST_PROFILE)

    def start(label, **options):
        process = launch(package, data, evidence, label, work, gen2=True, **options)
        processes.append(process)
        wait_ready(process)
        return process

    try:
        process = start("gen2-first-start", batch=True)
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            page = browser.new_page(viewport={"width": 1280, "height": 900})
            # With the default switches a restart reads the complete history first.
            page.set_default_timeout(3_600_000 if args.full_season else 600_000)
            with explain_page(page, evidence, "gen2-fax-career"):
                create_career(page)
                career = CareerPage(page)
                career.settle()
                editions = page.get_by_label("Vybraný turnaj").locator("option")
                assert editions.count() == EDITIONS, f"The page offers {editions.count()} Editions"
                assert career.position() == "S1 · W1 · Saved"
                report["native"] = native_line(data)
                assert "native module in use" in report["native"], report["native"]
                report["first_result"] = career.play(confirm_and_save())
                assert career.position().startswith("S2 · "), report

                # An unsaved command survives a killed process as a Working Draft.
                assert career.act() != "Save"
                draft, saved = career.position(), career.revision()
                assert draft.endswith("Working Draft")
                subprocess.run(["taskkill", "/PID", str(process.pid), "/T", "/F"], check=True, capture_output=True)
                process.wait(timeout=60)
                process = start("gen2-after-kill")
                career = reopen(page)
                assert (career.position(), career.revision()) == (draft, saved)
                page.get_by_text("Po restartu se obnovila pracovní verze").wait_for()
                career.save.click()
                career.settle()

                if args.full_season:
                    report["full_season"] = career.play(lambda _: False)
                    assert "S2 · W61 · Saved" == career.position(), report
                    print(json.dumps(report, indent=2, ensure_ascii=False), flush=True)
                position, saved = career.position(), career.revision()
                report["peak_memory_mib"] = {"play": peak_memory(process)}

                # An ordinary stop and start opens the same Saved revision.
                stop(process)
                process = start("gen2-restart")
                started = time.monotonic()
                career = reopen(page)
                report["reopen_seconds"] = round(time.monotonic() - started, 1)
                report["peak_memory_mib"]["reopen"] = peak_memory(process)
                assert (career.position(), career.revision()) == (position, saved)
                if args.fast_profile:
                    # Without the switches the first page reads the whole history in helper processes.
                    stop(process)
                    for name in FAST_PROFILE:
                        del os.environ[name]
                    process = start("gen2-restart-default")
                    started = time.monotonic()
                    career = reopen(page)
                    report["reopen_default_seconds"] = round(time.monotonic() - started, 1)
                    report["peak_memory_mib"]["reopen_default"] = peak_memory(process)
                    assert (career.position(), career.revision()) == (position, saved)
                page.screenshot(path=str(evidence / "gen2-fax-career.png"))
                page.goto(CATALOGUE)
                page.get_by_role("link", name=re.compile("Zveřejněné přihlášky")).click()
                page.get_by_text("FAX World Tour").first.wait_for()
                assert not page.get_by_role("alert").count()
            browser.close()
        stop(process)
        databases = [path.stat().st_size for path in (data / "gen2-careers").rglob("*.sqlite")]
        report.update(status="passed", position=position, database_mib=round(max(databases) / 2**20))
        (evidence / "gen2-result.json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
        print(json.dumps(report, indent=2, ensure_ascii=False))
    finally:
        for process in processes:
            if process.poll() is None:
                subprocess.run(["taskkill", "/PID", str(process.pid), "/T", "/F"], check=False)
        if "status" not in report:
            print(json.dumps(report, indent=2, ensure_ascii=False))
            for log in [*evidence.glob("gen2-*.log"), data / "launcher.log"]:
                if log.is_file():
                    print("Launcher diagnostic: " + log.name)
                    print(log.read_text(encoding="utf-8", errors="replace")[-12000:])
        shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    main()
