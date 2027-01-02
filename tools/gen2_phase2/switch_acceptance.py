"""One targeted acceptance of Branch, Fork, Restore and Replay in the real managed app.

    python tools/gen2_phase2/switch_acceptance.py TREE WORK [--steps 72] [--more 4]

TREE holds the exact source with its compiled module, WORK is a new folder outside it.
A FAX career is created over HTTP and played into its second season, beside it a second
Run that nobody plays. Then every leg continues its own copy in its own ``serve-managed``:

    off            no profile                      fast           the profile of the Windows app
    fast-verify    every reused result compared    fast, Python   the module is not used

A leg forks an older revision, plays on, changes the Branch there and back, plays on the
Fork, reads the other Run in between, restores, plays on, is killed and started again.
Every page must show the same career as in the other legs and every leg must store the same
records. Both Branches must survive the kill and no process may be left. At the end Replay
repeats both Branches from the root.

Every leg starts from a copy, so all four play the same commands on the same seeds. Each Save
and Restore gets a random name, which enters later fingerprints. Names and fingerprints are blanked before
legs are compared, every score, seed, date and point stays.
WORK/summary.json holds no names or folders.
"""
import argparse
import hashlib
import json
import os
import platform
import re
import shutil
import sqlite3
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from contextlib import closing
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROFILE, OTHER = "fax-reference-v03-season-v1", "Druhá kariéra"
SNAPSHOT = "X-Gen2-Managed-Snapshot"
RANDOM = re.compile(r"[0-9a-f]{64}|gen2-(?:saved|restore)-[0-9a-f]{32}")
LEGS = {"off": {}, "fast": {"SQUASH_GEN2_PROFILE": "fast"}, "fast-verify": {"SQUASH_GEN2_PROFILE": "fast-verify"},
        "fast, Python": {"SQUASH_GEN2_PROFILE": "fast", "SQUASH_GEN2_NATIVE": "0"}}


class Group:
    """The memory of one server and its helpers on Linux, like ``tools.desktop.process_tree.ProcessTree``."""

    def __init__(self, process):
        self._group, self._peak, self._ended = process.pid, 0, threading.Event()
        self._thread = threading.Thread(target=self._watch, daemon=True)
        self._thread.start()

    def _members(self):
        for folder in Path("/proc").iterdir():
            try:
                if folder.name.isdigit() and os.getpgid(int(folder.name)) == self._group:
                    state = (folder / "stat").read_text().rsplit(")", 1)[1].split()[0]
                    if state != "Z":
                        yield folder
            except OSError:
                pass

    def _watch(self):
        while not self._ended.wait(0.5):
            total = 0
            for folder in self._members():
                try:
                    rows = (folder / "smaps_rollup").read_text().splitlines()
                    total += next(int(row.split()[1]) for row in rows if row.startswith("Pss:"))
                except (OSError, StopIteration):
                    pass
            self._peak = max(self._peak, total // 1024)

    def finish(self, *, timeout=30):
        until = time.monotonic() + timeout
        while (left := [folder.name for folder in self._members()]) and time.monotonic() < until:
            time.sleep(0.2)
        self._ended.set()
        self._thread.join()
        if left:
            raise AssertionError(f"Processes left after the application ended: {left}")
        return {"working_sets_mib": self._peak}


def _python():
    """``python.exe`` of a venv only starts the real one; start that directly, as ``multiprocessing`` does."""
    base = getattr(sys, "_base_executable", sys.executable)
    if sys.platform != "win32" or os.path.normcase(base) == os.path.normcase(sys.executable):
        return sys.executable, {}
    return base, {"__PYVENV_LAUNCHER__": sys.executable}


class Server:
    """``serve-managed`` on its own port with every helper observed."""

    def __init__(self, tree, root, port, switches, log):
        self.origin, self.log = f"http://127.0.0.1:{port}", log
        python, launched = _python()
        kept = {name: value for name, value in os.environ.items()
                if not name.startswith(("SQUASH_GEN2_", "G2_", "PYTHON"))}
        environment = kept | launched | switches | {
            "PYTHONPATH": os.pathsep.join((str(tree / "src"), str(tree))), "PYTHONUTF8": "1"}
        command = [python, "-m", "beta_engine.experiment_gen2.internal", "serve-managed", str(root),
                   "--port", str(port), "--api-only"]
        with open(log, "ab") as output:
            if sys.platform == "win32":
                from tools.desktop.process_tree import ProcessTree

                self.process, self.tree = ProcessTree.spawn(command, cwd=tree, env=environment, stdout=output)
            else:
                self.process = subprocess.Popen(command, cwd=tree, env=environment, stdin=subprocess.PIPE, stdout=output,
                                                stderr=subprocess.STDOUT, start_new_session=True)
                self.tree = Group(self.process)
        self.opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        self.position = {}
        until = time.monotonic() + 60
        while True:
            try:
                if self._send("/health")[0].get("engine") == "gen2-managed":
                    return
            except OSError:
                pass
            if self.process.poll() is not None or time.monotonic() > until:
                raise SystemExit(f"The server did not start, see {log.name}")
            time.sleep(0.1)

    def _send(self, path, body=None, headers=()):
        request = urllib.request.Request(self.origin + path, headers=dict(headers) | {"Content-Type": "application/json"},
                                         data=None if body is None else json.dumps(body).encode())
        try:
            with self.opener.open(request, timeout=900) as answer:
                return json.loads(answer.read()), answer.headers
        except urllib.error.HTTPError as error:
            raise SystemExit(f"{path}: {error.code} {error.read()[:800].decode(errors='replace')}") from error

    def create(self, name, command_id):
        intent = {"Origin": self.origin, "X-Squash-Gen2-Intent": "managed-v1"}
        body = {"display_name": name, "profile_id": PROFILE}
        review, _ = self._send("/admin/gen2/runs/preview", body, intent)
        return self._send("/admin/gen2/runs/confirm", {**review, "command_id": command_id}, intent)[0]

    def __call__(self, place, path="", body=None):
        """Ask ``(run, branch)``; a command names the position of the page that was read last."""
        run, branch = place
        headers = {} if body is None else {
            SNAPSHOT: self.position[place], "Origin": self.origin, "X-Squash-Gen2-Intent": "managed-v1"}
        value, answered = self._send(f"/admin/gen2/runs/{run}/branches/{branch}/calendar-tour{path}", body, headers)
        self.position[place] = answered.get(SNAPSHOT) or self.position.get(place)
        return value

    def kill(self):
        """End the server the hard way; its helpers must notice alone."""
        self.process.kill()
        self.process.wait(timeout=60)
        memory = self.tree.finish()
        self.process.stdin.close()
        return memory


def _action(view, name):
    """What the page offers next, as ``player_season`` chooses it."""
    due, slot, state = view.get("pending_auto_entry"), view["next_slot"], view["state"]
    if due:
        return {"action": "resolve-live-entry", "command_id": due["command_id"],
                "data": due["data"] if "data" in due else due["command_data"]}
    if slot and any(not match["completed"] for match in slot["matches"]):
        return {"action": "next-slot", "command_id": name}
    for row in state["editions"]:
        if row.get("draw") and row["edition"]["week"] == state["week"] and not row["result_confirmed"]:
            return {"action": "confirm-result", "command_id": name, "edition_id": row["edition"]["edition_id"]}
    ends = "season_transition_required" in view["transition_blockers"]
    return {"action": "season-transition" if ends else "transition", "command_id": name}


def _tour(view):
    return [view["tour_fingerprint"], view["checkpoint_fingerprint"], view["saved_head_revision_id"]]


def _shown(view):
    """What every profile shows on the page, without random names.

    ``fast`` leaves the receipts and the earlier rankings out of the page and reads them when they are opened.
    """
    state = {**view["state"], "rankings": view["state"]["rankings"][-1:], "receipts": None}
    return hashlib.sha256(RANDOM.sub("#", json.dumps(state, sort_keys=True)).encode()).hexdigest()[:16]


def play(server, place, steps, prefix, seen):
    """STEPS reviewed, confirmed and saved actions; what the page shows after each goes to SEEN."""
    view = server(place)
    for index in range(steps):
        command = {"expected_saved_head": view["saved_head_revision_id"],
                   "expected_checkpoint_fingerprint": view["checkpoint_fingerprint"],
                   "expected_tour_fingerprint": view["tour_fingerprint"],
                   "operator_label": "lab", "audit_reason": "lab", **_action(view, f"{prefix}{index}")}
        proof = server(place, "/preview", command)
        server(place, "/execute", {"command": command, "expected_preview_fingerprint": proof["preview_fingerprint"],
                                   "explicit_confirmation": True})
        draft = server(place)
        server(place, "/save", {"expected_draft_version": draft["draft_version"],
                                "expected_calendar_tour_fingerprint": draft["tour_fingerprint"]})
        view = server(place)
        seen.append([command["action"], _week(view), _shown(view)])
    return view


def _week(view):
    week = view["state"]["week"]
    return week if isinstance(week, int) else [week.get("season_index"), week.get("week")]


def prepare(tree, work, steps, port):
    """The common career, played with the ordinary path's fastest settings into the second season."""
    root = work / "career"
    server = Server(tree, root, port, LEGS["fast"], work / "prepare.log")
    made = server.create("Referenční kariéra", "acceptance-main")
    other = server.create(OTHER, "acceptance-other")
    started, seen = time.perf_counter(), []
    place = made["run_id"], made["branch_id"]
    view = play(server, place, steps, "p", seen)
    memory = server.kill()
    print(f"prepared {steps} steps to week {_week(view)} in {time.perf_counter() - started:.0f} s", memory, flush=True)
    return root, place, (other["run_id"], other["branch_id"])


def leg(tree, work, name, place, other, more, port):
    root, log = work / "leg", work / f"{name.replace(', ', '-')}.log"
    shutil.rmtree(root, ignore_errors=True)
    shutil.copytree(work / "career", root)
    seen, seconds = [], {}
    server = Server(tree, root, port, LEGS[name], log)

    def page(where, label):
        started = time.perf_counter()
        server(where, "/opening-status")
        view = server(where)
        seconds[label] = round(time.perf_counter() - started, 2)
        seen.append([label, _week(view), _shown(view)])
        return view

    page(place, "first open")
    listing = server(place, "/saved-revisions")
    rows = sorted(next(v for v in listing.values() if isinstance(v, list)), key=lambda row: row["sequence"])
    target = rows[-5]["revision_id"]
    command = {"command_id": "acceptance-fork", "display_name": "Fork", "target_revision_id": target}
    proof = server(place, "/fork/preview", command)
    started = time.perf_counter()
    child = place[0], server(place, "/fork/execute", {
        "command": command, "expected_preview_fingerprint": proof["preview_fingerprint"],
        "explicit_confirmation": True})["branch_id"]
    seconds["create the Fork"] = round(time.perf_counter() - started, 2)
    play(server, place, more, "a", seen)
    page(child, "open the Fork")
    play(server, child, more, "b", seen)
    page(place, "back to the parent")
    page(other, "the other Run")
    page(child, "the Fork again")
    page(place, "back again")
    review = server(place, f"/saved-revisions/{target}/restore-preflight")["review"]
    started = time.perf_counter()
    server(place, f"/saved-revisions/{target}/restore", {**review, "explicit_confirmation": True})
    seconds["Restore"] = round(time.perf_counter() - started, 2)
    play(server, place, more, "r", seen)
    last = {where: _tour(page(where, label)) for where, label in ((child, "the Fork last"), (place, "the parent last"))}
    memory = [server.kill()]
    server = Server(tree, root, port, LEGS[name], log)
    for where, label in ((child, "the Fork after the kill"), (place, "the parent after the kill"),
                         (other, "the other Run after the kill")):
        view = page(where, label)
        assert where not in last or _tour(view) == last[where], f"{name}: {label} differs"
    memory.append(server.kill())
    result = {"leg": name, "seconds": seconds, "memory": memory, "stored": _stored(root, place[0]), "seen": seen}
    print(json.dumps({key: result[key] for key in ("leg", "seconds", "memory", "stored")}), flush=True)
    return result, root, child


def _database(root, run):
    for path in Path(root).glob("runs/**/career.sqlite"):
        with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)) as base:
            if base.execute("SELECT value FROM l5_meta WHERE key='run_id'").fetchone()[0] == run:
                return path
    raise AssertionError("The career file is missing")


def _stored(root, run):
    """Counts and one digest of every stored record, each checked against its own digest."""
    from beta_engine.experiment_gen2.l5_storage_health_blobs import inflate_blob

    with closing(sqlite3.connect(_database(root, run).resolve().as_uri() + "?mode=ro", uri=True)) as base:
        assert base.execute("PRAGMA integrity_check").fetchone() == ("ok",)
        records = []
        for digest, body in base.execute("SELECT digest, body FROM l5_blobs"):
            _, text, problem = inflate_blob(digest, body)
            assert problem is None, problem
            records.append(hashlib.sha256(RANDOM.sub("#", text).encode()).digest())
        return {"revisions": base.execute("SELECT COUNT(*) FROM l5_revisions").fetchone()[0], "records": len(records),
                "content": hashlib.sha256(b"".join(sorted(records))).hexdigest()[:16]}


def audit(tree, root, place, switches):
    """Replay one Branch from the root revision with the command line of the engine."""
    environment = {name: value for name, value in os.environ.items() if not name.startswith(("SQUASH_GEN2_", "G2_"))}
    started = time.perf_counter()
    done = subprocess.run(
        [sys.executable, "-m", "beta_engine.experiment_gen2.internal", "audit", str(_database(root, place[0])),
         "--run", place[0], "--branch", place[1]], cwd=tree, check=False, capture_output=True, text=True, encoding="utf-8",
        env=environment | switches | {"PYTHONUTF8": "1", "PYTHONPATH": os.pathsep.join((str(tree / "src"), str(tree)))})
    if done.returncode:
        raise SystemExit(f"Replay failed: {done.stderr[-1500:]}")
    answer = json.loads(done.stdout)
    return {"seconds": round(time.perf_counter() - started, 1),
            **{key: value for key, value in answer.items() if isinstance(value, (int, bool)) or key == "status"}}


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("tree", type=lambda text: Path(text).resolve())
    parser.add_argument("work", type=lambda text: Path(text).resolve())
    parser.add_argument("--steps", type=int, default=72)
    parser.add_argument("--more", type=int, default=4)
    parser.add_argument("--port", type=int, default=8140)
    args = parser.parse_args()
    if args.work.exists():
        parser.error("WORK must not exist")
    args.work.mkdir(parents=True)
    sys.path[:0] = [str(args.tree / "src"), str(args.tree)]
    root, place, other = prepare(args.tree, args.work, args.steps, args.port)
    results, replays = [], {}
    for name in LEGS:
        result, folder, child = leg(args.tree, args.work, name, place, other, args.more, args.port)
        results.append(result)
        if name == "fast":  # the career that the profile of the Windows app played, replayed without any profile
            replays = {label: audit(args.tree, folder, where, {}) for label, where in (("parent", place), ("fork", child))}
            print(json.dumps({"replay": replays}), flush=True)
    for result in results[1:]:
        for first, second in zip(results[0]["seen"], result["seen"], strict=True):
            assert first == second, f"{result['leg']} differs from off at {first[:2]}"
        assert result["stored"] == results[0]["stored"], f"{result['leg']} stored other records than off"
    steps = results[0].pop("seen")
    for result in results[1:]:
        result.pop("seen")
    summary = {"system": f"{platform.system()} {platform.release()}", "python": platform.python_version(),
               "processors": os.cpu_count(), "compared_positions": len(steps),
               "shown": hashlib.sha256(json.dumps(steps).encode()).hexdigest()[:16], "replay": replays, "legs": results}
    (args.work / "summary.json").write_text(json.dumps(summary, indent=1), encoding="utf-8")
    for folder in ("career", "leg"):
        shutil.rmtree(args.work / folder)
    print(f"PASS: {len(steps)} equal positions in {len(results)} legs, {summary['shown']}")


if __name__ == "__main__":
    main()
