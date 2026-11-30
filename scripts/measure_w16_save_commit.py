"""Timing launcher: #1945 repro (timing mode) + the actual SQLAlchemy commit instant.

Adds only an ``after_commit`` listener that appends (perf_counter, thread) and
then runs repro_w16_draw_save.py in this same fresh process. After the run it
writes commits.json and a summary next to the repro's result.json: time to
response (client), time to the Save transaction's commit (server), service
CPU, request peak RSS. ``REPRO_SCRIPT`` = the #1945 reproduction script.
Diagnostic only; never part of pytest or CI; timings are never a pass criterion.
Use a fresh output directory inside the working directory.
See docs/NATIVE_DRAW_SAVE_W16_PROOF_REUSE_V1.md.
"""
from __future__ import annotations

import json
import os
import runpy
import sys
import threading
import time
from pathlib import Path

REPRO = Path(os.environ["REPRO_SCRIPT"]).resolve()
COMMITS: list[dict] = []


def install():
    from sqlalchemy import event
    from sqlalchemy.orm import Session

    @event.listens_for(Session, "after_commit")
    def _after_commit(session):  # noqa: ARG001
        COMMITS.append({"at": time.perf_counter(), "thread": threading.current_thread().name})


def summarize(out: Path) -> dict:
    result = json.loads((out / "result.json").read_text())
    saves = [r for r in result["requests"] if r["endpoint"].endswith("/save") and r["method"] == "POST"]
    first = saves[0]
    sent = first["at"] - first["wall_s"]
    server = result["save"].get("server", {})
    window_end = sent + server.get("completed_after_send_s", first["wall_s"]) + 0.001
    commits = [c for c in COMMITS if sent <= c["at"] <= window_end]
    summary = {
        "tree": result["environment"]["tree"], "case": result["case"],
        "http_status": result["save"]["http_status"], "error": result["save"]["error"],
        "response_s": first["wall_s"] if result["save"]["http_status"] else None,
        "client_gave_up_s": first["wall_s"] if result["save"]["http_status"] is None else None,
        "commit_after_send_s": (commits[-1]["at"] - sent) if commits else None,
        "service_wall_s": server.get("service_wall_s"),
        "service_thread_cpu_s": server.get("service_thread_cpu_s"),
        "client_process_cpu_s": result["save"]["process_cpu_s"],
        "request_peak_rss_gib": result["save"]["peak_rss_kib"] / 2**20,
        "pre_save_inspect_s": result["save"]["pre_save_inspect_wall_s"],
        "draw_s": result.get("draw_wall_s"),
        "retry": result.get("retry"),
        "history": {k: result["history"][k] for k in ("saved_head_revision_id", "revision_count", "head_content_hash",
                                                     "history_sha256", "audit_sha256", "nodes_sha256", "working_drafts")},
    }
    with (out / "summary.json").open("x", encoding="utf-8") as stream:
        stream.write(json.dumps(summary, indent=2) + "\n")
    return summary


def _output_directory(value: str) -> Path:
    workspace = Path.cwd().resolve()
    candidate = workspace / value
    if candidate.is_symlink():
        raise SystemExit(f"refusing to overwrite {candidate}")
    path = candidate.resolve()
    if path == workspace or not path.is_relative_to(workspace):
        raise SystemExit("--out must be a fresh directory inside the working directory")
    if path.exists():
        raise SystemExit(f"refusing to overwrite {path}")
    return path


def main():
    args = sys.argv[1:]
    if args.count("--out") != 1 or any(arg.startswith("--out=") for arg in args):
        raise SystemExit("supply one --out directory")
    output_index = args.index("--out") + 1
    if output_index == len(args):
        raise SystemExit("supply a path after --out")
    out = _output_directory(args[output_index])
    args[output_index] = str(out)
    install()
    sys.argv = [str(REPRO), *args]
    try:
        runpy.run_path(str(REPRO), run_name="__main__")
    finally:
        if out.is_dir() and not out.is_symlink():
            with (out / "commits.json").open("x", encoding="utf-8") as stream:
                stream.write(json.dumps(COMMITS) + "\n")
    print("SUMMARY", json.dumps(summarize(out)), flush=True)


if __name__ == "__main__":
    main()
