"""Exercise the actual portable Windows build; never substitutes a source server."""
from __future__ import annotations

import argparse
import contextlib
import hashlib
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

if __name__ == "__main__" and __package__ is None:
    # Direct invocation by the portable Windows workflow.
    from acceptance_http import created_run_id, frontend_ready, read_json
else:
    from tools.desktop.acceptance_http import created_run_id, frontend_ready, read_json


def get_json(*segments, timeout=30, query=None):
    status, payload = read_json(*segments, query=query, timeout=timeout)
    if not 200 <= status < 300:
        raise ConnectionError(f"Portable API returned HTTP {status}")
    return payload


def config_digest(root):
    digest = hashlib.sha256()
    for path in sorted((root / "config").rglob("*")):
        if path.is_file():
            digest.update(path.relative_to(root).as_posix().encode())
            digest.update(path.read_bytes())
    return digest.hexdigest()


def child_env():
    env = os.environ.copy()
    # os.environ is case-insensitive on Windows; its plain dict copy is not.
    windows = Path(env["SYSTEMROOT"])
    env["PATH"] = os.pathsep.join([str(windows / "System32"), str(windows)])
    env.pop("PYTHONPATH", None)
    env.pop("PYTHONHOME", None)
    return env


def launch(package, data, evidence, label, cwd, *, batch=False, gen2=False, profile=None, env=None,
           measured_spawn=None):
    if batch:
        # cmd requires the extra outer quote around a quoted batch filename.
        command = ('""' + str(package / ("Spustit_Squash_Engine_Gen2.bat" if gen2 else "Spustit_Squash_Engine.bat"))
                   + '" --no-browser --data-dir "' + str(data) + '"' + (f" --profile {profile}" if profile else "") + '"')
        args = '"' + os.environ["COMSPEC"] + '" /d /s /c ' + command
    else:
        args = [str(package / "SquashEnginePreview.exe"), *(["--gen2"] if gen2 else []),
                "--no-browser", "--data-dir", str(data), *(["--profile", profile] if profile else [])]
    with (evidence / (label + ".log")).open("wb") as logfile:
        if env is None:
            env = child_env()
        if measured_spawn is not None:
            return measured_spawn(args, cwd=cwd, env=env, stdout=logfile)
        return subprocess.Popen(args, cwd=cwd, env=env, stdin=subprocess.PIPE,
                                stdout=logfile, stderr=subprocess.STDOUT)


def wait_ready(proc):
    deadline = time.monotonic() + 120
    while time.monotonic() < deadline:
        if proc.poll() is not None:
            raise AssertionError(f"Portable process exited during startup: {proc.returncode}")
        try:
            get_json("run-containers")
            if frontend_ready():
                return
        except (TimeoutError, ConnectionError):
            pass
        time.sleep(0.2)
    raise AssertionError("Actual frozen application did not become ready")


def stop(proc):
    if proc.poll() is None:
        proc.stdin.write(b"\n")
        proc.stdin.flush()
        proc.wait(timeout=60)
    assert proc.returncode == 0, f"Shutdown failed: {proc.returncode}"
    for port in (8000, 5173):
        with socket.socket() as probe:
            assert probe.connect_ex(("127.0.0.1", port)) != 0, f"Port {port} still listening"


@contextlib.contextmanager
def explain_page(page, evidence, label):
    """On a browser failure print what the page showed and which requests it had made."""
    events = []
    page.on("request", lambda r: events.append(f"> {r.method} {r.url}"))
    page.on("response", lambda r: events.append(f"< {r.status} {r.url}"))
    page.on("requestfailed", lambda r: events.append(f"! {r.failure} {r.url}"))
    page.on("console", lambda m: events.append(f"console {m.type}: {m.text}"))
    page.on("pageerror", lambda e: events.append(f"pageerror: {e}"))
    try:
        yield
    except Exception:
        print("Browser diagnostic: " + label + " " + page.url)
        print("\n".join(events[-120:]))
        print(page.inner_text("body")[:6000])
        page.screenshot(path=str(evidence / (label + "-failure.png")), full_page=True)
        raise


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="backslashreplace")
    parser = argparse.ArgumentParser()
    parser.add_argument("--package", type=Path, required=True)
    parser.add_argument("--evidence", type=Path, required=True)
    args = parser.parse_args()
    if sys.platform != "win32":
        raise SystemExit("This acceptance must execute the actual Windows executable on Windows.")
    from playwright.sync_api import sync_playwright

    evidence = args.evidence.resolve()
    evidence.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix="Squash preview "))
    package = work / "Program český prostor"
    shutil.copytree(args.package.resolve(), package)
    data = work / "Moje data žebříček"
    before = config_digest(package)
    metadata = json.loads((package / "build-info.json").read_text(encoding="utf-8"))
    assert hashlib.sha256((package / "build-dependencies.txt").read_bytes()).hexdigest() == metadata["dependency_fingerprint"]
    lock_bytes = (package / "build-dependencies.lock.txt").read_bytes()
    assert lock_bytes == (
        Path(__file__).resolve().parents[2]
        / ".github/requirements/windows-preview-win-amd64.lock.txt"
    ).read_bytes(), "Portable package must carry the reviewed lock"
    assert hashlib.sha256(lock_bytes).hexdigest() == metadata["dependency_lock_fingerprint"]
    processes = []
    passed = False
    try:
        # First run uses the actual double-click batch entry; host tools are absent.
        first = launch(package, data, evidence, "first-start", work, batch=True)
        processes.append(first)
        wait_ready(first)
        assert get_json("world", "packages", timeout=180)["packages"], "Bundled world sources were not loaded"
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            page = browser.new_page()
            try:
                with explain_page(page, evidence, "create-run"):
                    page.goto("http://127.0.0.1:5173/admin/runs/new")
                    page.get_by_role("combobox", name="Language / Jazyk").select_option("en")
                    page.get_by_label("Unique Run name").fill("Portable Windows restart acceptance")
                    page.get_by_role("button", name="Create isolated Run", exact=True).click()
                    page.get_by_role("heading", name="World and Calendar copies", exact=True).wait_for(timeout=30000)
                    run_url = page.url
                    page.reload()
                    page.get_by_role("heading", name="World and Calendar copies", exact=True).wait_for()
                    page.screenshot(path=str(evidence / "created-run.png"), full_page=True)
            finally:
                browser.close()
        runs = get_json("run-containers")
        (evidence / "created-runs.json").write_text(json.dumps(runs, indent=2), encoding="utf-8")
        # Resolve IDs from the actual detail URL rather than relying on a mock response.
        run_id = created_run_id(run_url)
        detail = get_json("run-containers", run_id)
        branches = get_json("run-branches", query={"run_id": run_id})["run_branches"]
        assert len(branches) == 1
        branch = branches[0]
        revision_path = ("run-containers", run_id, "branches", branch["branch_id"],
                         "saved-revisions", branch["saved_head_revision_id"])
        revision = get_json(*revision_path)
        duplicate = launch(package, data, evidence, "duplicate-start", work)
        processes.append(duplicate)
        assert duplicate.wait(timeout=30) != 0, "Second engine unexpectedly started"
        assert get_json(*revision_path) == revision
        # A backup must refuse a live engine before touching its data or ZIP.
        backup_zip = work / "Portable snapshot český.zip"
        backup_cmd = [str(package / "SquashEnginePreview.exe"), "--backup",
                      "--data-dir", str(data), "--backup-output", str(backup_zip)]
        active_backup = subprocess.run(backup_cmd, cwd=work, env=child_env(),
                                       capture_output=True, timeout=30)
        assert active_backup.returncode != 0, "Backup unexpectedly bypassed the live engine lock"
        assert not backup_zip.exists(), "An unsafe live-engine backup was published"
        stop(first)
        assert (data / "beta_engine.db").stat().st_size > 0
        # True frozen Windows EXE in a nondeveloper PATH: snapshot, verify,
        # inspect the actual archived SQLite and preserve the source Run.
        completed_backup = subprocess.run(backup_cmd, cwd=work, env=child_env(),
                                          capture_output=True, timeout=180)
        assert completed_backup.returncode == 0, completed_backup.stdout.decode("utf-8", errors="replace")
        assert backup_zip.is_file()
        verified_backup = subprocess.run(
            [str(package / "SquashEnginePreview.exe"), "--verify-backup", str(backup_zip)],
            cwd=work, env=child_env(), capture_output=True, timeout=180)
        assert verified_backup.returncode == 0
        assert b"BACKUP VERIFIED" in verified_backup.stdout
        import zipfile
        with zipfile.ZipFile(backup_zip) as archived:
            owner = json.loads(archived.read("data/preview-owner.json"))
            assert owner["source_commit"] == metadata["source_commit"]
            assert "data/beta_engine.db" in archived.namelist()
            assert not any(name.endswith(("-wal", "-shm")) for name in archived.namelist())
            extracted_db = work / "Verified backup SQLite.db"
            extracted_db.write_bytes(archived.read("data/beta_engine.db"))
        import sqlite3
        with sqlite3.connect(extracted_db) as backup_db:
            assert backup_db.execute("PRAGMA quick_check").fetchone() == ("ok",)
        (evidence / "offline-backup-proof.json").write_text(json.dumps({
            "source_commit": metadata["source_commit"],
            "live_lock_rejected": True, "frozen_backup_verified": True,
            "database_integrity": "ok", "original_data_retained": True
        }, indent=2), encoding="utf-8")
        # Restart from another CWD using the EXE directly; same build, same world.
        other_cwd = work / "Other working directory"
        other_cwd.mkdir()
        second = launch(package, data, evidence, "restart", other_cwd)
        processes.append(second)
        wait_ready(second)
        assert get_json("run-containers", run_id) == detail
        assert get_json("run-branches", query={"run_id": run_id})["run_branches"] == branches
        assert get_json(*revision_path) == revision
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            page = browser.new_page()
            try:
                with explain_page(page, evidence, "restored-run"):
                    page.goto(run_url)
                    page.get_by_role("combobox", name="Language / Jazyk").select_option("en")
                    page.get_by_role("heading", name="World and Calendar copies", exact=True).wait_for()
                    page.screenshot(path=str(evidence / "restored-run.png"), full_page=True)
            finally:
                browser.close()
        stop(second)
        with socket.socket() as foreign:
            foreign.bind(("127.0.0.1", 8000))
            foreign.listen(1)
            untouched = work / "Port conflict must not create data"
            rejected = launch(package, untouched, evidence, "foreign-port", other_cwd)
            processes.append(rejected)
            assert rejected.wait(timeout=30) != 0
            assert not untouched.exists()
            assert foreign.getsockname()[1] == 8000
        # Ownership mismatch must leave a previously saved database byte-for-byte intact.
        database_before = (data / "beta_engine.db").read_bytes()
        owner = data / "preview-owner.json"
        original_owner = owner.read_bytes()
        changed = json.loads(original_owner)
        changed["source_commit"] = "f" * 40
        owner.write_text(json.dumps(changed), encoding="utf-8")
        rejected = launch(package, data, evidence, "different-build", work)
        processes.append(rejected)
        assert rejected.wait(timeout=30) != 0
        assert (data / "beta_engine.db").read_bytes() == database_before
        owner.write_bytes(original_owner)
        assert config_digest(package) == before, "Distributed config was modified"
        assert not list(package.rglob("*.db")), "Database leaked into program directory"
        report = {"status": "passed", "build": metadata, "run_id": run_id,
                  "revision_path": "/" + "/".join(revision_path), "config_sha256": before,
                  "scope": "Portable startup, actual UI/SQLite empty Run Save, restart and launcher failures"}
        (evidence / "result.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
        print(json.dumps(report, indent=2))
        passed = True
    finally:
        for proc in processes:
            if proc.poll() is None:
                # Failure cleanup kills the test process tree, never a pre-existing service.
                subprocess.run(["taskkill", "/PID", str(proc.pid), "/T", "/F"], check=False)
        if (data / "launcher.log").is_file():
            shutil.copyfile(data / "launcher.log", evidence / "backend.log")
        if not passed:
            for log in evidence.glob("*.log"):
                print("Launcher diagnostic: " + log.name)
                print(log.read_text(encoding="utf-8", errors="replace")[-12000:])
        shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    main()
