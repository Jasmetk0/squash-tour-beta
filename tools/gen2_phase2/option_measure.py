"""Measure the two switched-off options on a user's own computer, also on Windows.

    python tools/gen2_phase2/option_measure.py TREE WORK [--limit-gib 5] [--weeks 3] [--only open|game] [--zig]

TREE is the composed engine (``compose_all.sh TREE held ahead``) with its compiled
module, WORK a new or an earlier working folder outside the repository. The first
run creates a FAX career there and plays it to the middle of its second season,
later runs use it again. Every measured run works on its own copy, which is deleted.

* ``open``  first open, first page, first Fork, change of Branch and Restore,
  without and with ``SQUASH_GEN2_HELD_WEEKS``
* ``game``  three weeks clicked with pauses of 1 s before a Preview and 2 s before
  its confirmation, without and with ``SQUASH_GEN2_PREVIEW_AHEAD`` (both with held weeks)

Each in the order A B B A with the profile ``fast``. ``--limit-gib`` tells the engine
that it has only that much memory for all its processes, as on a computer with 8 GiB.
It does not stop a process that takes more: the measured peak tells.

The summary (WORK/summary.json) holds no names or folders and may be published.
Nothing else should run meanwhile. Takes about 40 minutes the first time.
"""
import argparse
import hashlib
import json
import os
import platform
import shutil
import sqlite3
import subprocess
import sys
import threading
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROFILE, WEEK = "fax-reference-v03-season-v1", 78  # 17 weeks into the second season
HELD, AHEAD = "SQUASH_GEN2_HELD_WEEKS", "SQUASH_GEN2_PREVIEW_AHEAD"
PAUSES = (1.0, 2.0)  # before a Preview and before its confirmation
CASES = {"open": ({}, {HELD: "1"}), "game": ({HELD: "1"}, {HELD: "1", AHEAD: "1"})}


# ---------------------------------------------------------------- inside the engine's process
def _limited(gib):
    from beta_engine.experiment_gen2 import inspection_budget as budget

    free, limit = budget._available, int(gib * 2**30)

    def available():
        used = ((budget.resident_mib() or 0) + budget.held_mib()) * 2**20
        known = free()
        return max(0, limit - used if known is None else min(known, limit - used))

    budget._available = available


def _client(root, port):
    from fastapi.testclient import TestClient

    from beta_engine.api.gen2_managed_admin import create_managed_admin_app
    from beta_engine.experiment_gen2.internal import configure_internal_runtime

    configure_internal_runtime()
    return TestClient(create_managed_admin_app(Path(root), port=port), base_url=f"http://127.0.0.1:{port}")


def create(root):
    """A new career, created as the page does it."""
    with _client(root, 8123) as client:
        headers = {"Origin": "http://127.0.0.1:8123", "X-Squash-Gen2-Intent": "managed-v1"}

        def call(path, body):
            answer = client.post("/admin/gen2/runs/" + path, json=body, headers=headers)
            if answer.status_code >= 300:
                raise SystemExit(f"{path}: {answer.status_code} {answer.text[:500]}")
            return answer.json()

        body = {"display_name": "Measured", "profile_id": PROFILE}
        review = call("preview", body)
        made = call("confirm", {**body, "command_id": "measured-career",
                                "preview_fingerprint": review["preview_fingerprint"]})
    print(json.dumps(made))


def child(job, root, *values):
    """``session_switch.py`` with the pauses of a user and with less memory."""
    import runpy

    if limit := float(os.environ.get("MEASURE_LIMIT_GIB") or 0):
        _limited(limit)
    if job == "create":
        return create(root)
    if job == "play":  # root is the database itself
        sys.path.insert(0, str(HERE))
        from player_season import play

        run, branch, week, log = values
        return play(root, run, branch, int(week), log)
    if job == "game":
        from fastapi.testclient import TestClient

        post = TestClient.post

        def slow(self, url, **options):
            if "/calendar-tour/" in url and "fork" not in url and "saved-revisions" not in url:
                time.sleep(PAUSES[0] if url.endswith("/preview") else PAUSES[1] if url.endswith("/execute") else 0)
            return post(self, url, **options)

        TestClient.post = slow
    sys.argv = [str(HERE / "session_switch.py"), root, *values]
    runpy.run_path(sys.argv[0], run_name="__main__")


# ---------------------------------------------------------------- the observer
class _LinuxTree:
    """Like ``tools.desktop.process_tree.ProcessTree``: the memory of a process and all its helpers."""

    def __init__(self, process):
        self._group, self._peak, self._ended = process.pid, 0, threading.Event()
        self._thread = threading.Thread(target=self._watch, daemon=True)
        self._thread.start()

    def _watch(self):
        while not self._ended.wait(0.5):
            total = 0
            for folder in Path("/proc").iterdir():
                try:
                    if folder.name.isdigit() and os.getpgid(int(folder.name)) == self._group:
                        rows = (folder / "smaps_rollup").read_text().splitlines()
                        total += next(int(row.split()[1]) for row in rows if row.startswith("Pss:"))
                except (OSError, StopIteration):
                    pass
            self._peak = max(self._peak, total // 1024)

    def finish(self):
        self._ended.set()
        self._thread.join()
        return {"working_sets_mib": self._peak}


def _tree(process):
    if sys.platform != "win32":
        return _LinuxTree(process)
    sys.path.insert(0, str(HERE.parents[1]))
    from tools.desktop.process_tree import ProcessTree

    return ProcessTree(process)


def _python():
    """``(program, environment)`` that start this Python itself.

    On Windows ``python.exe`` of a venv is a launcher that starts the real one. The observer could then join after
    that start and see the launcher alone. ``multiprocessing`` starts its helpers in this same way.
    """
    base = getattr(sys, "_base_executable", sys.executable)
    if sys.platform != "win32" or os.path.normcase(base) == os.path.normcase(sys.executable):
        return sys.executable, {}
    return base, {"__PYVENV_LAUNCHER__": sys.executable}


def _run(args, job, *values, **options):
    """``(seconds, memory)`` of one process of the engine."""
    environment = {name: value for name, value in os.environ.items()
                   if not name.startswith(("SQUASH_GEN2_", "G2_", "PYTHON"))}
    python, launched = _python()
    environment |= launched | {
                    "PYTHONPATH": os.pathsep.join((str(args.tree / "src"), str(args.tree))), "PYTHONHASHSEED": "0",
                    "PYTHONUTF8": "1", "SQUASH_GEN2_PROFILE": "fast",
                    "MEASURE_LIMIT_GIB": str(args.limit_gib), **options}
    with open(args.work / "last-run.log", "w", encoding="utf-8") as log:
        started = time.perf_counter()
        process = subprocess.Popen([python, "-W", "ignore", str(Path(__file__).resolve()), "--child", job,
                                    *map(str, values)], cwd=args.tree, env=environment, stdout=log,
                                   stderr=subprocess.STDOUT, start_new_session=sys.platform != "win32")
        tree = _tree(process)
        code = process.wait(3600)
        seconds = time.perf_counter() - started
        memory = tree.finish()
    if code:
        raise SystemExit(f"{job} failed, see {args.work / 'last-run.log'}")
    return round(seconds, 1), memory


def _career(root):
    """``(run, branch, database)`` of the only career in ROOT."""
    database, = Path(root).glob("runs/**/career.sqlite")
    connection = sqlite3.connect(database.resolve().as_uri() + "?mode=ro", uri=True)
    try:
        branch, header = connection.execute(
            "SELECT branch_id, header FROM l5_revisions ORDER BY sequence LIMIT 1").fetchone()
        return json.loads(header)["run_id"], branch, database
    finally:
        connection.close()


def _content(database):
    """One digest of every Saved revision and the number of stored texts."""
    connection = sqlite3.connect(database.resolve().as_uri() + "?mode=ro", uri=True)
    try:
        columns = [row[1] for row in connection.execute("PRAGMA table_info(l5_revisions)")]
        wanted = [name for name in ("branch_id", "sequence", "revision_id", "content_hash", "root") if name in columns]
        rows = connection.execute(f"SELECT {', '.join(wanted)} FROM l5_revisions ORDER BY {', '.join(wanted)}").fetchall()
        texts = sorted(row[0] for row in connection.execute("SELECT digest FROM l5_blobs"))
        return {"revisions": len(rows), "texts": len(texts),
                "digest": hashlib.sha256(repr((rows, texts)).encode()).hexdigest()[:16]}
    finally:
        connection.close()


def build_module(tree):
    """Compile the C++ module of TREE with the Python package ``ziglang``, where Visual Studio is missing."""
    import importlib.util
    import sysconfig

    spec = importlib.util.spec_from_file_location("gen2_build", tree / "tools/build_gen2_canonical.py")
    spec.loader.exec_module(tool := importlib.util.module_from_spec(spec))

    def compile_writer(output):
        windows = sys.platform == "win32"
        library = Path(sys.base_prefix) / "libs" / f"python{sys.version_info.major}{sys.version_info.minor}.lib"
        subprocess.run([sys.executable, "-m", "ziglang", "c++", *(("-target", "x86_64-windows-gnu") if windows else ("-fPIC",)),
                        "-std=c++17", "-O2", "-ffp-contract=off", "-shared", "-I" + sysconfig.get_path("include"),
                        str(tool.SOURCE), *((str(library),) if windows else ()), "-o", output.name],
                       cwd=output.parent, check=True)

    tool.compile_writer = compile_writer
    sys.argv = ["build", "--replace"]
    tool.main()


def _machine(args):
    code = ("import json,os,platform;from beta_engine.experiment_gen2 import inspection_budget as b;"
            "from beta_engine.experiment_gen2.native_module import native_module\n"
            "try: native_module(); native=True\nexcept ImportError: native=False\n"
            "print(json.dumps({'native_module':native,'free_gib':round((b._available() or 0)/2**30,1)}))")
    known = json.loads(subprocess.run([sys.executable, "-c", code], cwd=args.tree, check=True, capture_output=True,
                                      text=True, env={**os.environ, "PYTHONPATH": str(args.tree / "src")}).stdout)
    return {"system": f"{platform.system()} {platform.release()} {platform.version()}", "processor": platform.processor(),
            "processors": os.cpu_count(), "python": platform.python_version(), **known, "limit_gib": args.limit_gib}


def prepare(args):
    base = args.work / "career"
    if (args.work / "career.ready").exists():
        return base
    shutil.rmtree(base, ignore_errors=True)
    print("Creating the career and playing its first 77 weeks, about 10 minutes", flush=True)
    _run(args, "create", base)
    run, branch, database = _career(base)
    seconds, memory = _run(args, "play", database, run, branch, WEEK, args.work / "play.jsonl", **{HELD: "1", AHEAD: "1"})
    (args.work / "career.ready").write_text(json.dumps({"seconds": seconds, **memory}), encoding="utf-8")
    return base


def measure(args, base):
    run, branch, _ = _career(base)
    results = []
    for case in (args.only,) if args.only else CASES:
        for number, variant in enumerate((0, 1, 1, 0)):
            copy, log = args.work / "copy", args.work / f"{case}-{number}.jsonl"
            shutil.rmtree(copy, ignore_errors=True)
            shutil.copytree(base, copy)
            last = WEEK if case == "open" else WEEK + args.weeks
            try:
                seconds, memory = _run(args, case, copy, run, branch, last, log, **CASES[case][variant])
                content = _content(_career(copy)[2])
            finally:
                shutil.rmtree(copy, ignore_errors=True)
            rows = [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()]
            steps = [row["t"] for row in rows if row["kind"] == "step"]
            waits = [sum(t) - sum(PAUSES) for t in steps]
            results.append({
                "case": case, "option": bool(variant), "seconds": seconds, **memory, "content": content,
                "switches": {row["label"].strip(): row["s"] for row in rows if row["kind"] == "switch"},
                **({"steps": len(steps), "waited": round(sum(waits), 2), "longest": round(max(waits), 2)} if steps else {})})
            print(json.dumps(results[-1]), flush=True)
    return results


def report(summary):
    for case in CASES:
        rows = [row for row in summary["runs"] if row["case"] == case]
        if not rows:
            continue
        equal = len({row["content"]["digest"] for row in rows}) == 1
        print(f"\n{case}: stored content {'equal' if equal else 'DIFFERENT'} in all {len(rows)} runs")
        labels = [label for label in rows[0]["switches"]] + [name for name in ("waited", "longest") if name in rows[0]]
        for label in (*labels, "working_sets_mib", "committed_mib"):
            values = [[row["switches"].get(label, row.get(label)) for row in rows if row["option"] is option]
                      for option in (False, True)]
            if None not in values[0] + values[1]:
                print(f"  {label:<22} off {' / '.join(map(str, values[0])):<20} on {' / '.join(map(str, values[1]))}")


def main():
    if sys.argv[1:2] == ["--child"]:
        return child(*sys.argv[2:])
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("tree", type=lambda text: Path(text).resolve())
    parser.add_argument("work", type=lambda text: Path(text).resolve())
    parser.add_argument("--limit-gib", type=float, default=0)
    parser.add_argument("--weeks", type=int, default=3)
    parser.add_argument("--zig", action="store_true", help="first build the C++ module of TREE with the package ziglang")
    parser.add_argument("--only", choices=tuple(CASES))
    args = parser.parse_args()
    if args.zig:
        build_module(args.tree)
    args.work.mkdir(parents=True, exist_ok=True)
    summary = {"machine": _machine(args)}
    print(json.dumps(summary["machine"]), flush=True)
    base = prepare(args)
    summary |= {"career": json.loads((args.work / "career.ready").read_text(encoding="utf-8")), "runs": measure(args, base)}
    (args.work / "summary.json").write_text(json.dumps(summary, indent=1), encoding="utf-8")
    report(summary)


if __name__ == "__main__":
    main()
