"""Play a COPY of a managed career with real clicks in Chromium and report how long the user waits.

    browser_play.py TREE MANAGED_ROOT RUN BRANCH [--steps 12] [--before 1] [--reading 2] [--deciding 0]

TREE needs its built Admin in web/dist. The profile and options come from the environment. The server and the
browser are real processes, so the times hold the network on this computer, the page and its painting.
"""
import argparse
import json
import os
import shutil
import socket
import statistics
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path


def main():
    parser = argparse.ArgumentParser()
    for name in ("tree", "root", "run", "branch"):
        parser.add_argument(name)
    parser.add_argument("--steps", type=int, default=12)
    parser.add_argument("--before", type=float, default=1)
    parser.add_argument("--reading", type=float, default=2)
    parser.add_argument("--deciding", type=float, default=0, help="seconds between an executed step and its Save")
    parser.add_argument("--script", default="browser_play.mjs", help="another script of this folder, its rows are only printed")
    parser.add_argument("--profile", help="write a CPU profile of the page during each Save to this path prefix")
    args = parser.parse_args()
    tree = Path(args.tree).resolve()
    with socket.socket() as free:
        free.bind(("127.0.0.1", 0))
        port = free.getsockname()[1]
    with tempfile.TemporaryDirectory(dir=Path(args.root).resolve().parent) as folder:
        root = Path(folder) / "managed"
        shutil.copytree(args.root, root)
        root.chmod(0o700)
        log = open(Path(folder) / "server.log", "w+", encoding="utf-8")
        env = {**os.environ, "PYTHONPATH": os.pathsep.join((str(tree / "src"), str(tree))), "PYTHONHASHSEED": "0"}
        server = subprocess.Popen([sys.executable, "-W", "ignore", "-m", "beta_engine.experiment_gen2.internal", "serve-managed",
                                   str(root), "--port", str(port)], cwd=tree, env=env, stdout=log, stderr=log)
        try:
            base = f"http://127.0.0.1:{port}"
            direct = urllib.request.build_opener(urllib.request.ProxyHandler({}))
            for _ in range(200):
                try:
                    direct.open(base + "/health", timeout=5)
                    break
                except OSError:
                    if server.poll() is not None:
                        log.seek(0)
                        raise SystemExit(log.read()[-2000:])
                    time.sleep(.2)
            clicks = subprocess.Popen(
                ["node", str(Path(__file__).with_name(args.script)), f"{base}/admin/gen2/{args.run}/{args.branch}",
                 str(args.steps), str(int(args.before * 1000)), str(int(args.reading * 1000)), str(int(args.deciding * 1000)),
                 *([args.profile] if args.profile else [])],
                stdout=subprocess.PIPE, text=True)
            steps = []
            for line in clicks.stdout:
                print(line, end="", flush=True)
                row = json.loads(line)
                if row["kind"] == "step":
                    steps.append(row)
            if clicks.wait():
                raise SystemExit("The browser run failed")
        finally:
            server.terminate()
            server.wait(30)
        if not steps:
            return
        parts = list(zip(*(row["ms"] for row in steps)))
        print(json.dumps({"kind": "total", "steps": len(steps), "waited_s": round(sum(map(sum, parts)) / 1000, 2),
                          **{name: {"sum_s": round(sum(part) / 1000, 2), "median_ms": statistics.median(part), "max_ms": max(part)}
                             for name, part in zip(("review", "execute", "save"), parts)}, "shown": steps[-1]["shown"] if steps else None}))


if __name__ == "__main__":
    main()
