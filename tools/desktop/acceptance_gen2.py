"""Play the 76-Edition FAX reference career in the actual portable Windows build.

Everything happens through the real page: creation, reviewed commands, Save,
restart after a killed process, Restore, Fork and the public Viewer page. The
default length ends with the first confirmed tournament result; ``--full-season``
continues until the career has nothing left to play. The application chooses its
own performance profile unless ``--profile`` names one. At the end the career
goes on in the other mode, and once more without the native module. Memory is
measured for observed Job members. No helper may remain after shutdown.
Run it as a module from the repository root:
``python -m tools.desktop.acceptance_gen2``.
"""
from __future__ import annotations

import argparse
import contextlib
import json
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from tools.desktop.acceptance import child_env, explain_page, launch, stop
from tools.desktop.acceptance_http import read_json
from tools.desktop.launcher import GEN2_DEFAULT_PROFILE, GEN2_PROFILES
from tools.desktop.process_tree import ProcessTree

PROFILE = "fax-reference-v03-season-v1"
EDITIONS = 76
CATALOGUE = "http://127.0.0.1:8000/admin/runs/new"
NAME = "Referenční sezona FAX"
MEMORY_LIMIT_MIB = 8 * 1024
# The first enabled one is taken; Save follows whenever none of them is possible.
ACTIONS = ("Zpracovat|Naplánovat|Vyhodnotit|Sestavit|Určit|Rozlosovat", "Potvrdit výsledek",
           "Odehrát slot", "Převést sezónu", "Posunout týden")
POSITION = r"^S\d+ · W\d+ · (Saved|Working Draft)$"


def wait_ready(process, timeout=180, *, output=None):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if process.poll() is not None:
            raise AssertionError(f"Portable Gen II process exited during startup: {process.returncode}")
        try:
            if ((output is None or ("READY " + CATALOGUE).encode() in output.read_bytes().splitlines())
                    and read_json("health", timeout=5) == (200, {"status": "ok", "engine": "gen2-managed"})):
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


def open_revision(page, choose):
    """Select one of the newest Saved revisions; return its name and week."""
    page.get_by_role("button", name="Načíst uložené revize").click()
    revisions = page.get_by_role("button", name=re.compile("^gen2-"))
    revisions.first.wait_for()
    names = revisions.all_inner_texts()
    revision = choose(names)
    revisions.nth(names.index(revision)).click()
    status = page.get_by_role("status").filter(has_text=revision)
    status.wait_for()
    return revision, " · ".join(status.inner_text().split(" · ")[1:3])


def restore_and_fork(career):
    """Restore an earlier revision, then Fork the state from before the Restore.

    Returns what both Branches must show, also after a restart.
    """
    page, before = career.page, career.revision()
    ended = career.position()
    target, week = open_revision(page, lambda names: names[0])
    assert target != before
    page.get_by_role("button", name="Zkontrolovat obnovu").click()
    page.get_by_role("button", name="Potvrdit obnovu této větve").click()
    page.get_by_text("Obnova vytvořila novou uloženou revizi").wait_for()
    career.settle()
    restored = (career.position(), career.revision())
    assert restored[0] == week + " · Saved", restored
    assert restored[1] not in (before, target)

    assert open_revision(page, lambda names: names[names.index(before)])[0] == before
    page.get_by_role("button", name="Připravit novou větev odsud").click()
    page.get_by_role("button", name="Zkontrolovat novou větev").click()
    page.get_by_role("button", name="Potvrdit vytvoření větve").click()
    created = page.get_by_role("link", name="Otevřít novou větev")
    created.wait_for()
    address = created.evaluate("link => link.href")
    page.goto(address)
    career.settle()
    assert career.position() == ended
    return {"target": target, "restored": restored, "fork": address, "forked": (ended, career.revision())}


def peak_memory(process):
    """Largest working set of the application process so far, in MiB."""
    query = f"(Get-Process -Id {process.pid}).PeakWorkingSet64"
    answer = subprocess.run(["powershell", "-NoProfile", "-Command", query],
                            check=True, capture_output=True, text=True, timeout=60)
    return round(int(answer.stdout) / 2**20)


def closed_career(data, known):
    """Check the files of an ordinarily closed application and return its Saved heads.

    SQLite removes the write-ahead log when the last connection closes. A log
    that is still there means a connection was left open. `known` holds the
    root of every earlier head and must not change.
    """
    files = [path for path in (data / "gen2-careers").rglob("*") if path.is_file()]
    left = [path.name for path in files if path.name.endswith(("-wal", "-shm", "-journal"))]
    assert not left, f"The closed application left {left}"
    current, heads = {}, {}
    for career in sorted(path for path in files if path.name == "career.sqlite"):
        with contextlib.closing(sqlite3.connect(f"{career.as_uri()}?immutable=1", uri=True)) as db:
            [(run,)] = db.execute("SELECT value FROM l5_meta WHERE key='run_id'")
            assert run and run not in heads, f"Duplicate or empty Run in {career}"
            heads[run] = {}
            for rev, branch, root in db.execute("SELECT revision_id, branch_id, root FROM l5_revisions"):
                current[run, branch, rev] = root
            for branch, rev, root in db.execute("SELECT branch_id, head_revision_id, head_root FROM l5_branches"):
                assert current[run, branch, rev] == root, (run, branch, rev)
                heads[run][branch] = {"revision_id": rev, "root": root}
            assert heads[run], f"Missing branches of {run}"
    assert heads, "No closed career"
    for key, root in known.items():
        assert current.get(key) == root and key[1] in heads[key[0]], f"Lost or changed revision {key}"
    known.update(current)
    return heads


def native_line(data):
    """Compatibility for the separate native comparison client."""
    lines = (data / "launcher.log").read_text(encoding="utf-8").splitlines()
    return next(line.split("Gen II: ", 1)[1] for line in reversed(lines) if "Gen II: " in line)


def start_environment(legacy):
    env = child_env()
    if legacy:
        # --fast-profile historically requested a clean profile even with workflow defaults.
        env = {k: v for k, v in env.items() if not k.startswith("SQUASH_GEN2_")}
    return env


def start_record(data, offset, output, env, requested):
    """Require matching evidence from this invocation, independent of previous restarts."""
    from beta_engine.experiment_gen2 import performance_profile as policy

    expected = env.copy()
    if requested or sys.platform == "win32":
        expected[policy.PROFILE] = requested or env.get(policy.PROFILE) or GEN2_DEFAULT_PROFILE
    policy.apply(expected)
    summary = policy.summary(expected)
    switches = {name: expected[name] for name, switch in policy.SWITCHES.items()
                if switch.values and expected.get(name) in switch.values}
    writer = expected.get("SQUASH_GEN2_CPP_CANONICAL")
    switches["G2_CPP_CANONICAL"] = writer if writer in ("on", "verify") else None
    with (data / "launcher.log").open("rb") as stream:
        stream.seek(offset)
        logged = stream.read().decode("utf-8").splitlines()
    lines = output.read_text(encoding="utf-8", errors="replace").splitlines()
    assert summary in lines and any(line.endswith(summary) for line in logged), summary
    [actual] = [json.loads(line.removeprefix("Gen II switches: ")) for line in lines
                if line.startswith("Gen II switches: ")]
    assert actual == switches, (actual, switches)
    [native] = [line for line in lines if line.startswith("Gen II: ")]
    assert any(line.endswith(native) for line in logged), native
    assert "READY " + CATALOGUE in lines, "No READY from this launcher"
    baseline = policy.values(expected.get(policy.PROFILE) or "off")
    overrides = {name: value for name, value in actual.items()
                 if name not in ("G2_CPP_CANONICAL", policy.PROFILE) and baseline.get(name) != value}
    return {"settings": summary, "effective": actual, "profile_overrides": overrides,
            "native": native.removeprefix("Gen II: ")}


def confirm_and_save():
    """Stop after the Save that follows the first confirmed result."""
    seen = []

    def reached(label):
        seen.append(label)
        return label == "Save" and any(item.startswith("Potvrdit výsledek") for item in seen)

    return reached


def without_module_profile(requested):
    """Only the final Python-only restart cannot verify against a removed native writer."""
    return "fast" if requested == "fast-verify" else requested


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--package", type=Path, required=True)
    parser.add_argument("--evidence", type=Path, required=True)
    parser.add_argument("--full-season", action="store_true")
    choice = parser.add_mutually_exclusive_group()
    choice.add_argument("--fast-profile", action="store_true", help="Legacy clean fast run with off restart")
    choice.add_argument("--profile", choices=GEN2_PROFILES,
                        help="Start the application with this profile instead of its own default")
    args = parser.parse_args(argv)
    if args.fast_profile:
        args.profile = "fast"
    return args


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="backslashreplace")
    args = parse_args()
    if sys.platform != "win32":
        raise SystemExit("This acceptance must execute the actual Windows executable on Windows.")
    from playwright.sync_api import sync_playwright

    env = start_environment(args.fast_profile)
    if env.get("SQUASH_GEN2_NATIVE") == "0":
        raise SystemExit("FAX acceptance requires the native module on first start. "
                         "Use the packaged desktop tests for NATIVE=0.")
    evidence = args.evidence.resolve()
    evidence.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix="Squash Gen II "))
    package, data = work / "Program český prostor", work / "Kariéry žebříček"
    shutil.copytree(args.package.resolve(), package)
    metadata = json.loads((package / "build-info.json").read_text(encoding="utf-8"))
    expected = args.profile or env.get("SQUASH_GEN2_PROFILE") or GEN2_DEFAULT_PROFILE
    other = "off" if expected != "off" else "fast"
    processes, report = {}, {"source_commit": metadata["source_commit"], "career_profile": PROFILE,
                             "performance_profile": expected}
    [module] = package.rglob("_g2_canonical*.pyd")
    trees = {}
    report.update(starts={}, process_tree={}, closed={}, memory_acceptance="HOLD")
    known = {}

    def start(label, *, profile=args.profile, **options):
        log = data / "launcher.log"
        offset = log.stat().st_size if log.exists() else 0
        process = launch(package, data, evidence, label, work, gen2=True, profile=profile, env=env, **options)
        processes[process] = label
        trees[process] = label, ProcessTree(process)
        output = evidence / (label + ".log")
        wait_ready(process, output=output)
        record = start_record(data, offset, output, env, profile)
        report["starts"][label] = record
        native = "native module in use:" if module.exists() else "Python only."
        assert record["native"].startswith(native), record
        return process

    def continued(process, label, *, remove_module=False, **options):
        """Open the career in a new process that works differently, compare it and play on until a Save."""
        saved = career.position(), career.revision()
        close(process)
        if remove_module:
            module.unlink()  # of the copied package
        process = start(label, **options)
        started = time.monotonic()
        reopen(page)
        assert (career.position(), career.revision()) == saved
        report[label] = {"native": report["starts"][label]["native"], "reopen_seconds": round(time.monotonic() - started, 1),
                         "peak_memory_mib": peak_memory(process),
                         "continues": career.play(lambda step: step == "Save")}
        assert career.revision() != saved[1]
        return process

    def ended(process):
        """Record the memory of the ended application and check that no helper is left."""
        label, tree = trees.pop(process)
        try:
            report["process_tree"][label] = tree.finish()
        finally:
            process.stdin.close()

    def close(process):
        label = trees[process][0]
        started = time.monotonic()
        stop(process)
        seconds = round(time.monotonic() - started, 1)
        ended(process)
        report["closed"][label] = {"seconds": seconds, "heads": closed_career(data, known)}

    try:
        # Prove the .bat entry separately. A late Job assignment can miss its EXE.
        # Only the direct EXE is an unambiguous owner for the deliberate crash.
        process = start("gen2-batch", batch=True)
        stop(process)
        ended(process)
        process = start("gen2-first-start")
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
                report["native"] = report["starts"]["gen2-first-start"]["native"]
                assert "native module in use" in report["native"], report["native"]
                report["first_result"] = career.play(confirm_and_save())
                assert career.position().startswith("S2 · "), report

                # An unsaved command survives a killed process as a Working Draft.
                assert career.act() != "Save"
                draft, saved = career.position(), career.revision()
                assert draft.endswith("Working Draft")
                trees[process][1].terminate()
                process.wait(timeout=60)
                ended(process)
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
                close(process)
                process = start("gen2-restart")
                started = time.monotonic()
                career = reopen(page)
                report["reopen_seconds"] = round(time.monotonic() - started, 1)
                report["peak_memory_mib"]["reopen"] = peak_memory(process)
                assert (career.position(), career.revision()) == (position, saved)
                page.screenshot(path=str(evidence / "gen2-fax-career.png"))
                # The restored week may lie before the first published entries.
                page.goto(CATALOGUE)
                page.get_by_role("link", name=re.compile("Zveřejněné přihlášky")).click()
                page.get_by_text("FAX World Tour").first.wait_for()
                assert not page.get_by_role("alert").count()
                career = reopen(page)

                # Both Branches survive another restart and the restored one goes on.
                started = time.monotonic()
                branches = report["restore_and_fork"] = restore_and_fork(career)
                branches["seconds"] = round(time.monotonic() - started, 1)
                close(process)
                process = start("gen2-after-restore")
                page.goto(branches["fork"])
                career.settle()
                assert (career.position(), career.revision()) == branches["forked"]
                career = reopen(page)
                assert (career.position(), career.revision()) == branches["restored"]
                report["restored_continues"] = career.play(lambda label: label == "Save")
                assert career.revision() != branches["restored"][1]
                # The same career goes on in the other mode, then with Python alone.
                process = continued(process, "gen2-other-profile", profile=other)
                fallback = without_module_profile(args.profile or env.get("SQUASH_GEN2_PROFILE") or None)
                report["without_module_profile"] = fallback or GEN2_DEFAULT_PROFILE
                process = continued(process, "gen2-without-module", profile=fallback, remove_module=True)
                assert "Python only" in report["gen2-without-module"]["native"], report
                position = career.position()
            browser.close()
        close(process)
        for label, peak in report["process_tree"].items():
            assert peak["working_sets_mib"] < MEMORY_LIMIT_MIB, (label, peak)
        databases = [path.stat().st_size for path in (data / "gen2-careers").rglob("*.sqlite")]
        report.update(status="passed", position=position, database_mib=round(max(databases) / 2**20))
        (evidence / "gen2-result.json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
        print(json.dumps(report, indent=2, ensure_ascii=False))
    finally:
        for process, label in processes.items():
            if label == "gen2-batch" and process.poll() is None:
                # The EXE may have started before its cmd parent joined the Job.
                with contextlib.suppress(OSError, subprocess.TimeoutExpired):
                    process.communicate(b"\n", timeout=60)
            if process in trees:
                label, tree = trees.pop(process)
                try:
                    if process.poll() is None:
                        tree.terminate()
                finally:
                    try:
                        report["process_tree"][label] = tree.finish()
                    except (OSError, RuntimeError, AssertionError) as error:
                        report["process_tree"][label] = {"cleanup_error": str(error)}
            if process.poll() is None:
                process.terminate()
            process.wait(timeout=60)
            process.stdin.close()
        if "status" not in report:
            print(json.dumps(report, indent=2, ensure_ascii=False))
            for log in [*evidence.glob("gen2-*.log"), data / "launcher.log"]:
                if log.is_file():
                    print("Launcher diagnostic: " + log.name)
                    print(log.read_text(encoding="utf-8", errors="replace")[-12000:])
        shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    main()
