"""Run one disposable, read-only loopback witness for the owned synthetic W18."""

import argparse
import hashlib
import json
import os
import shutil
import socket
import sqlite3
import subprocess
import sys
import tempfile
import time
import urllib.request
from contextlib import closing
from pathlib import Path

from beta_engine.experiment_gen2.inspection_budget import _available

root = "ce025991db034ec98b59b8c2e6865bb0cde0a66cd09cf1d8517d166da4e5bea2"
head = "gen2-saved-f2cc95caa5a04f48b59956f33d57be0d"
run = "run-dd18cf34e1e004c245c66d8974c5223f"
branch = "branch-dd18cf34e1e004c245c66d8974c5223f"
digest = "59b25b9a1ad0c119b66e05d92e8624ec72363261afbe94f1de36f63618fe1c61"
phase = "d9ab4df738bb3d2c78b992aacecda64d76e8cc5cbe1298e846f82be95551d781"
tour = "add036c7821558c308e785729ec5f6cf433adf8b55fe9f78598487a2b6a09319"
mib = 1024**2


def check_source(path, expected_sha):
    if (
        path.is_symlink()
        or not path.is_file()
        or any(
            sidecar.exists() and sidecar.stat().st_size
            for sidecar in (Path(str(path) + "-wal"), Path(str(path) + "-journal"))
        )
    ):
        raise ValueError(
            "Use a regular, checkpointed generated fixture, not an active career"
        )
    with path.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != expected_sha:
            raise ValueError("Generated W18 fixture checksum does not match")


def exact_checkpoint(source, source_run, source_branch, expected_head, expected_root):
    with closing(
        sqlite3.connect(source.resolve().as_uri() + "?mode=ro&immutable=1", uri=True)
    ) as db:
        owner = db.execute("SELECT value FROM l5_meta WHERE key='run_id'").fetchone()
        rows = db.execute(
            "SELECT branch_id,head_revision_id,head_root FROM l5_branches"
        ).fetchall()
        drafts = db.execute("SELECT count(*) FROM l5_drafts").fetchone()[0]
        revisions = db.execute("SELECT count(*) FROM l5_revisions").fetchone()[0]
        if (
            owner != (source_run,)
            or rows != [(source_branch, expected_head, expected_root)]
            or drafts
        ):
            raise ValueError(
                "Generated fixture does not match the exact clean Saved position"
            )
        return revisions


def main():
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument(
        "--synthetic",
        type=Path,
        required=True,
        help="Exact owned specific generated S2 W18 fixture",
    )
    args.add_argument("--tmp-dir", type=Path, default=Path(tempfile.gettempdir()))
    options = args.parse_args()
    src = options.synthetic
    tmp_root = options.tmp_dir.resolve(strict=True)
    project = Path(__file__).resolve().parents[2]
    check_source(src, digest)
    if exact_checkpoint(src, run, branch, head, root) != 235:
        raise ValueError("Expected all 235 Saved revisions")
    memory = _available()
    st = os.statvfs(tmp_root)
    if (
        memory is None
        or memory < 4608 * mib
        or st.f_frsize * st.f_bavail < 512 * mib + src.stat().st_size
    ):
        raise RuntimeError(
            "Insufficient observable resources for one read-only Chromium probe"
        )
    # Never pass the original to the server.
    with tempfile.TemporaryDirectory(
        prefix="owned-synthetic-action-browser-", dir=tmp_root
    ) as tmp:
        copy = Path(tmp) / "only-copy.sqlite"
        shutil.copyfile(src, copy)
        check_source(copy, digest)
        if exact_checkpoint(copy, run, branch, head, root) != 235:
            raise RuntimeError("Generated copy changed its revision count")
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        origin = f"http://127.0.0.1:{port}"
        env = os.environ.copy()
        for flag in (
            "SQUASH_GEN2_READ_V2",
            "SQUASH_GEN2_COLD_ATTRIBUTE_PAIRS",
            "SQUASH_GEN1_DATABASE_URL",
            "G2_FAULT",
            "G2_CRASH",
            "SQUASH_GEN2_CPP_CANONICAL",
            "SQUASH_GEN2_SERIAL_RESULT_BYTES",
        ):
            env.pop(flag, None)
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        before = time.monotonic()
        cmd = [
            sys.executable,
            "-m",
            "beta_engine.experiment_gen2.internal",
            "serve",
            str(copy),
            "--engine",
            "gen2",
            "--run",
            run,
            "--branch",
            branch,
            "--port",
            str(port),
        ]
        proc = subprocess.Popen(cmd, env=env, cwd=project, stdout=sys.stderr)
        try:
            deadline = before + 180
            while time.monotonic() < deadline and proc.poll() is None:
                try:
                    with opener.open(origin + "/health", timeout=2) as result:
                        health = json.load(result)
                except OSError:
                    time.sleep(0.2)
                    continue
                if health["status"] != "ok":
                    raise RuntimeError("not a trusted local Gen II health response")
                break
            else:
                raise RuntimeError("local Gen II server did not reach healthy startup")
            startup = time.monotonic() - before
            browser = subprocess.run(
                [
                    "node",
                    "web/scripts/gen2-action-read-browser-abba.mjs",
                    origin,
                    run,
                    branch,
                    head,
                    phase,
                    tour,
                ],
                env=env,
                cwd=project,
                check=True,
                capture_output=True,
                text=True,
                timeout=180,
            )
            data = json.loads(browser.stdout)
        finally:
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait()
            check_source(src, digest)
            check_source(copy, digest)
            if exact_checkpoint(copy, run, branch, head, root) != 235:
                raise RuntimeError("Read-only witness changed its revision count")
        print(
            json.dumps(
                {
                    **data,
                    "startup_seconds": startup,
                    "copy_unchanged": True,
                    "revisions": 235,
                    "source_sha256": digest,
                },
                sort_keys=True,
            ),
            flush=True,
        )


if __name__ == "__main__":
    main()
