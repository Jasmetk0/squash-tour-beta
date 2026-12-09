"""Cold W16 request A/B harness (diagnostic only; timings are never a pass criterion).

One cold request per fresh process on a fresh copy of the frozen W16 fixture:

    PYTHONPATH=src:.:tests/api BETA_ENGINE_MATCH_WORKERS=0 PYTHONHASHSEED=0 \
        python scripts/profile_semantic_replay_ab.py <fixture-dir> <out-dir> review|inspect \
        [--timeout 3600]

``--timeout 120`` reproduces the standard production transport bound. The input
SQLite is copied (never opened in place) and its SHA-256 is checked before and
after the copy. One JSON line is printed and appended to ``<out-dir>/result.jsonl``:
wall/CPU seconds, peak RSS, response SHA-256 and the git HEAD/tree of the
interpreter's working directory.
"""

import argparse
import hashlib
import json
import resource
import shutil
import subprocess
import sys
import time
from pathlib import Path


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _git(*argv: str) -> str:
    return subprocess.run(["git", *argv], capture_output=True, text=True).stdout.strip()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("fixture", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("mode", choices=("review", "inspect", "inspect-twice"))
    parser.add_argument("--timeout", type=float, default=3600.0)
    parser.add_argument("--label", default="")
    args = parser.parse_args()

    meta = json.loads((args.fixture / "input.json").read_text())
    source = args.fixture / "input.sqlite"
    if _sha256(source) != meta["sha256"]:
        raise SystemExit("fixture SHA-256 mismatch")
    args.output.mkdir(parents=True, exist_ok=True)
    database = args.output / "work.sqlite"
    shutil.copyfile(source, database)
    if _sha256(database) != meta["sha256"]:
        raise SystemExit("copied fixture SHA-256 mismatch")

    from urllib import request as urllib_request

    original_urlopen = urllib_request.urlopen

    def urlopen(req, *a, timeout=None, **kw):
        return original_urlopen(req, *a, timeout=args.timeout, **kw)

    urllib_request.urlopen = urlopen

    from scripts import repro_w16_draw_save as repro
    from tests.api import test_calendar_tour_flow as tour
    from tests.api import test_native_full_simulation_tasks as task

    week = meta["week"]
    repro.deterministic_ids(f"cold-ab:{week}")
    record = {"label": args.label, "mode": args.mode, "timeout": args.timeout,
              "head": _git("rev-parse", "HEAD"), "tree": _git("rev-parse", "HEAD^{tree}"),
              "dirty": bool(_git("status", "--porcelain", "--untracked-files=no")),
              "fixture_sha256": meta["sha256"], "python": sys.version.split()[0]}
    with repro.start(database) as server:
        timings = []
        wall0, cpu0 = time.perf_counter(), time.process_time()
        try:
            if args.mode == "review":
                body = task.reviewed(server, {"season_index": 0, "week": week + 1}, name=f"cold-W{week}")
                timings.append(time.perf_counter() - wall0)
            else:
                body = tour.inspect(server)
                timings.append(time.perf_counter() - wall0)
                if args.mode == "inspect-twice":
                    t = time.perf_counter()
                    body = tour.inspect(server)
                    timings.append(time.perf_counter() - t)
            record["outcome"] = "ok"
            record["response_sha256"] = hashlib.sha256(
                json.dumps(body, sort_keys=True).encode()).hexdigest()
        except Exception as exc:  # recorded, never hidden
            record["outcome"] = f"{type(exc).__name__}: {exc}"[:300]
        record["wall"] = round(time.perf_counter() - wall0, 2)
        record["requests_wall"] = [round(x, 2) for x in timings]
        record["cpu"] = round(time.process_time() - cpu0, 2)
    record["peak_rss_mib"] = round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, 1)
    line = json.dumps(record, sort_keys=True)
    print(line, flush=True)
    with (args.output / "result.jsonl").open("a") as out:
        out.write(line + "\n")
    database.unlink(missing_ok=True)
    for suffix in ("-wal", "-shm", "-journal"):
        Path(str(database) + suffix).unlink(missing_ok=True)
    return 0 if record["outcome"] == "ok" else 1


if __name__ == "__main__":
    raise SystemExit(main())
