"""DIAGNOSTIC BRANCH ONLY: where does the packaged application spend its time after a season?"""
import argparse, ctypes, json, os, shutil, subprocess, sys, time
from ctypes import wintypes
from pathlib import Path

from tools.desktop import acceptance_gen2 as a
from tools.desktop.acceptance import launch
from tools.desktop.process_tree import ProcessTree

T = time.monotonic()


def say(*items):
    print(f"[{time.monotonic() - T:8.1f}]", *items, flush=True)


def dump(pid, native=False):
    out = subprocess.run(["py-spy", "dump", "--pid", str(pid), *(["--native"] if native else [])],
                         capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120)
    print((out.stdout + out.stderr)[:7000], flush=True)


def cpu(pid):
    q = f"$p=Get-Process -Id {pid}; '{{0}} s CPU, {{1}} MiB, {{2}} threads, {{3}} faults' -f [int]$p.CPU,[int]($p.WorkingSet64/1MB),$p.Threads.Count,$p.HandleCount"
    return subprocess.run(["powershell", "-NoProfile", "-Command", q], capture_output=True, text=True).stdout.strip()


def close(process, tree, label, limit=900):
    say(label, "asked to close;", cpu(process.pid))
    process.stdin.write(b"\n"); process.stdin.flush()
    begun, looks = time.monotonic(), [4, 12, 30, 60, 120, 300]
    while process.poll() is None and time.monotonic() - begun < limit:
        if looks and time.monotonic() - begun > looks[0]:
            say(label, f"still there after {looks.pop(0)} s;", cpu(process.pid)); dump(process.pid); dump(process.pid, True)
        time.sleep(0.1)
    say(label, "ENDED after", round(time.monotonic() - begun, 1), "s, code", process.returncode, tree.peak())


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="backslashreplace")
    p = argparse.ArgumentParser(); p.add_argument("--package", type=Path); p.add_argument("--evidence", type=Path)
    p.add_argument("--career", type=Path); args = p.parse_args()
    from playwright.sync_api import sync_playwright
    package, evidence, data = args.package.resolve(), args.evidence.resolve(), args.career.resolve()
    evidence.mkdir(parents=True, exist_ok=True)
    for name in [n for n in os.environ if n.startswith("SQUASH_GEN2_")]: del os.environ[name]
    played = data.exists()

    def start(label):
        process = launch(package, data, evidence, label, evidence, gen2=True, profile="fast")
        tree = ProcessTree(process); a.wait_ready(process); say(label, "ready"); return process, tree
    with sync_playwright() as play:
        page = play.chromium.launch().new_page(); page.set_default_timeout(3_600_000)
        if not played:
            process, tree = start("play"); a.create_career(page); c = a.CareerPage(page); c.settle()
            say(json.dumps(c.play(lambda _: False), ensure_ascii=False)); page.goto("about:blank")
            close(process, tree, "play")
        page.on("request", lambda r: r.resource_type == "fetch" and say("  >", r.method, r.url[-90:]))
        page.on("requestfinished", lambda r: r.resource_type == "fetch" and say("  <", r.url[-60:]))
        page.on("requestfailed", lambda r: r.resource_type == "fetch" and say("  !", r.failure, r.url[-60:]))
        kept = data.with_name("kept"); shutil.rmtree(kept, ignore_errors=True); shutil.copytree(data, kept)
        for mode in ("reopen only", "restore and fork"):
            process, tree = start(mode.replace(" ", "-")); say("open..."); c = a.reopen(page); say("open", c.position(), cpu(process.pid))
            if mode != "reopen only":
                a.restore_and_fork(c); say("forked")
            close(process, tree, mode); page.goto("about:blank")
        shutil.rmtree(data); shutil.move(kept, data)


if __name__ == "__main__":
    main()
