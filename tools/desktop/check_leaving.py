"""DIAGNOSTIC: every way the packaged launcher ends, with the new and the previous end.

python -m tools.desktop.check_leaving --package dist/SquashEnginePreview
"""
import argparse
import ctypes
import json
import os
import re
import shutil
import signal
import socket
import sqlite3
import subprocess
import sys
import tempfile
import time
import urllib.request
import zipfile
from pathlib import Path

WINDOWS = sys.platform == "win32"
problems = []


def expect(condition, text):
    print(("ok   " if condition else "FAIL ") + text, flush=True)
    if not condition:
        problems.append(text)


class Checks:
    def __init__(self, package, work, old):
        self.exe = str(package / ("SquashEnginePreview.exe" if WINDOWS else "SquashEnginePreview"))
        self.package, self.work, self.trace = package, work, work / "trace.log"
        self.name = "old" if old else "new"
        self.env = {**os.environ, "EXIT_TRACE": str(self.trace), "PYTHONIOENCODING": "utf-8"}
        self.env.pop("PYTHONPATH", None)
        if old:
            self.env["EXIT_OLD"] = "1"

    def run(self, *args, package=None, **options):
        started = time.monotonic()
        exe = self.exe.replace(str(self.package), str(package)) if package else self.exe
        done = subprocess.run([exe, *map(str, args)], env=self.env, cwd=self.work, stdin=subprocess.DEVNULL,
                              **{"capture_output": True, "timeout": 120, **options})
        done.seconds = round(time.monotonic() - started, 1)
        return done

    def ends(self, label, code, *args, shows=b"", **options):
        done = self.run(*args, **options)
        said = (done.stdout or b"") + (done.stderr or b"")
        good = done.returncode == code and shows in said and b"Traceback" not in said
        expect(good, f"{self.name}: {label}: code {done.returncode}, {done.seconds} s")
        if not good:
            print(said.decode("utf-8", "replace")[-1500:])
        return done

    def start(self, data, *args):
        process = subprocess.Popen([self.exe, "--no-browser", "--data-dir", str(data), *args], env=self.env,
                                   cwd=self.work, stdin=subprocess.PIPE, stdout=(self.work / "host.log").open("wb"),
                                   stderr=subprocess.STDOUT,
                                   creationflags=subprocess.CREATE_NEW_CONSOLE if WINDOWS else 0)
        ready(process, self.work / "host.log")
        return process

    def stop(self, label, process, how=None, code=0):
        started = time.monotonic()
        if how:
            how(process)
        else:
            process.stdin.write(b"\n")
            process.stdin.flush()
        found = process.wait(timeout=60)
        text = (self.work / "host.log").read_bytes()
        expect(found == code and b"STOPPED / UKONCENO" in text and b"Traceback" not in text,
               f"{self.name}: {label}: code {found}, {time.monotonic() - started:.1f} s")
        return text


def ready(process, log):
    deadline = time.monotonic() + 90
    while b"READY " not in log.read_bytes():
        assert process.poll() is None and time.monotonic() < deadline, log.read_bytes()[-2000:]
        time.sleep(0.1)


def simple_ends(checks):
    work = checks.work
    checks.ends("--version", 0, "--version", shows=b'"source_commit"')
    checks.ends("--help", 0, "--help", shows=b"--verify-backup")
    checks.ends("unknown option", 2, "--nonsense", shows=b"unrecognized")
    checks.ends("--profile without --gen2", 1, "--profile", "fast", shows=b"requires --gen2")
    checks.ends("data inside the program", 1, "--data-dir", checks.package / "data", shows=b"outside")
    checks.ends("backup without data", 1, "--backup", "--data-dir", work / "none", "--backup-output",
                work / "none.zip", shows=b"No existing preview data")
    checks.ends("verification of a missing file", 1, "--verify-backup", work / "none.zip", shows=b"ERROR")
    with socket.socket() as foreign:
        if not WINDOWS:  # connections of the previous round may still be closing
            foreign.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        foreign.bind(("127.0.0.1", 8000))
        foreign.listen(1)
        for mode in ([], ["--gen2"]):
            checks.ends(f"port in use {mode}", 1, "--no-browser", "--data-dir", work / "port", *mode, shows=b"Port 8000")
    checks.ends("wrong Gen II setting", 1, "--gen2", "--no-browser", "--data-dir", work / "wrong",
                shows=b"ERROR") if checks.env.update(SQUASH_GEN2_PROFILE="nonsense") is None else None
    del checks.env["SQUASH_GEN2_PROFILE"]


def outputs(checks):
    """An output that nobody reads or that cannot be written."""
    reading, writing = os.pipe()
    os.close(reading)
    done = checks.run("--version", stdout=writing, stderr=subprocess.PIPE, capture_output=False)
    os.close(writing)
    print(f"     {checks.name}: --version into a closed pipe: code {done.returncode}, {done.seconds} s, {done.stderr[-300:]}")
    result = {"closed pipe": done.returncode}
    with (checks.work / "redirected.txt").open("wb") as target:
        done = checks.run("--version", stdout=target, capture_output=False)
    expect(done.returncode == 0 and json.loads((checks.work / "redirected.txt").read_bytes())["source_commit"],
           f"{checks.name}: --version into a file is complete")
    done = checks.run("--version", stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, capture_output=False)
    expect(done.returncode == 0, f"{checks.name}: --version into nothing")
    if not WINDOWS:
        done = checks.run("--version", stdout=open("/dev/full", "wb"), stderr=subprocess.PIPE, capture_output=False)
        result["full disk"] = done.returncode
        closed = subprocess.run(["sh", "-c", 'exec "$0" --version >&- 2>&-', checks.exe], env=checks.env, timeout=60)
        result["closed descriptors"] = closed.returncode
    return result


def backup(checks):
    work, data, archive = checks.work, checks.work / "Data žebříček", checks.work / "Záloha.zip"
    process = checks.start(data)
    with urllib.request.urlopen("http://127.0.0.1:8000/health", timeout=20) as answer:
        assert answer.status == 200
    checks.ends("backup while the engine runs", 1, "--backup", "--data-dir", data, "--backup-output", archive,
                shows=b"already in use")
    expect(not archive.exists(), f"{checks.name}: no archive after the refused backup")
    checks.stop("ordinary mode, Enter", process)
    left = sorted(path.relative_to(data).as_posix() for path in data.rglob("*")
                  if path.name.endswith(("-wal", "-shm", "-journal")))
    checks.ends("backup", 0, "--backup", "--data-dir", data, "--backup-output", archive, shows=b"BACKUP COMPLETE")
    with zipfile.ZipFile(archive) as opened:
        names = opened.namelist()
        expect(opened.testzip() is None and "data/beta_engine.db" in names, f"{checks.name}: archive complete, {len(names)} files")
        (work / "copy.db").write_bytes(opened.read("data/beta_engine.db"))
    database = sqlite3.connect(work / "copy.db")
    expect(database.execute("PRAGMA integrity_check").fetchone() == ("ok",), f"{checks.name}: archived database is sound")
    database.close()
    checks.ends("verification of the backup", 0, "--verify-backup", archive, shows=b"BACKUP VERIFIED")
    checks.ends("backup over an existing file", 1, "--backup", "--data-dir", data, "--backup-output", archive,
                shows=b"already exists")
    content = archive.read_bytes()
    (work / "half.zip").write_bytes(content[:len(content) // 2])
    checks.ends("verification of half an archive", 1, "--verify-backup", work / "half.zip", shows=b"ERROR")
    remains = [path.name for path in work.iterdir() if path.name.endswith(".part")]
    expect(not remains, f"{checks.name}: no unfinished archive {remains}")
    with (work / "backup.txt").open("wb") as target:
        done = checks.run("--backup", "--data-dir", data, "--backup-output", work / "second.zip", stdout=target,
                          capture_output=False)
    expect(done.returncode == 0 and b"Do not email" in (work / "backup.txt").read_bytes(),
           f"{checks.name}: the whole backup report reaches a file")
    return {"left beside the database": left}


PRESS = """
import ctypes, sys
console = ctypes.windll.kernel32
console.FreeConsole()
assert console.AttachConsole(int(sys.argv[1])), "no console"
console.SetConsoleCtrlHandler(None, True)
assert console.GenerateConsoleCtrlEvent(0, 0)
"""


def press_ctrl_c(process):
    if WINDOWS:
        subprocess.run([sys.executable, "-c", PRESS, str(process.pid)], check=True, timeout=30)
    else:
        process.send_signal(signal.SIGINT)


def interruptions(checks):
    for mode in ([], ["--gen2"]):
        process = checks.start(checks.work / f"interrupted{len(mode)}", *mode)
        checks.stop(f"Ctrl+C {mode}", process, press_ctrl_c)
    if not WINDOWS:
        process = checks.start(checks.work / "terminated", "--gen2")
        checks.stop("SIGTERM", process, lambda child: child.terminate())


def handlers(checks):
    """The handlers of each process that ran, and what was still open when the new end came."""
    lines = checks.trace.read_text(encoding="utf-8").splitlines()
    seen = {re.sub(r"^\d+ [\d.]+ ", "", line) for line in lines if " registered " in line}
    print(f"--- {checks.name}: handlers registered in {len({line.split()[0] for line in lines})} processes")
    print("\n".join(sorted(seen)))
    print("--- state when leave_at_once ran")
    print("\n".join(sorted({line.split("leave_at_once ", 1)[1] for line in lines if " runs " in line and "leave_at_once " in line})))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--package", type=Path, required=True)
    package = parser.parse_args().package.resolve()
    sys.stdout.reconfigure(encoding="utf-8", errors="backslashreplace")
    if WINDOWS:  # the runner may have switched Ctrl+C off for its children
        ctypes.windll.kernel32.SetConsoleCtrlHandler(None, False)
    results = {}
    for old in (False, True):
        work = Path(tempfile.mkdtemp(prefix="leaving "))
        checks = Checks(package, work, old)
        try:
            simple_ends(checks)
            results[checks.name] = {**outputs(checks), **backup(checks)}
            interruptions(checks)
        finally:
            if checks.trace.exists():
                handlers(checks)
        shutil.rmtree(work, ignore_errors=True)
    print(json.dumps(results, indent=2))
    expect(results["new"] == results["old"], "both ends give the same codes and leave the same files")
    if problems:
        raise SystemExit("\n".join(problems))


if __name__ == "__main__":
    main()
