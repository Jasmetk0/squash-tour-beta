"""Measure one generated native L5 Run through real Admin HTTP on Linux."""

from __future__ import annotations

import argparse
from collections import Counter
from contextlib import closing, contextmanager
import hashlib
import json
import os
from pathlib import Path
import platform
import resource
import sqlite3
import subprocess
import sys
import tempfile
import time

from tests.api.test_calendar_tour_flow import command
from tests.api.test_gen2_admin_restore import _restore
from tests.api.test_gen2_internal import call, gen2_save, invoke
from tests.api.test_gen2_native_sporting import EVENT, _package
from tests.api.test_saved_revision_history_api import _free_port, _request

ROOT = Path(__file__).resolve().parents[2]
TICKS = os.sysconf("SC_CLK_TCK")


def require(ok, message):
    if not ok:
        raise RuntimeError(message)


def elapsed_cpu(who):
    usage = resource.getrusage(who)
    return usage.ru_utime + usage.ru_stime


def process_cpu(pid):
    # Linux process-wide utime/stime, in clock ticks; ignore the command name.
    tail = Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()
    return (int(tail[11]) + int(tail[12])) / TICKS


def peak_rss(pid):
    for line in Path(f"/proc/{pid}/status").read_text().splitlines():
        if line.startswith("VmHWM:"):
            return int(line.split()[1])
    raise RuntimeError(f"No VmHWM for server process {pid}")


def json_sha(value):
    wire = json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(wire.encode()).hexdigest()


class Measurement:
    def __init__(self, path, *, profile_ledger=False):
        self.path = path
        self.profile_ledger = profile_ledger
        self.operations = []
        self.storage = []
        self.servers = []
        self.env = {k: v for k, v in os.environ.items() if not k.startswith(("G2_", "SQUASH_"))}
        self.env.update(PYTHONHASHSEED="0", PYTHONPATH=os.pathsep.join(map(str, (ROOT / "src", ROOT))))

    def perform(self, operation, run, *, pid=None, **details):
        cpu = elapsed_cpu(resource.RUSAGE_SELF)
        children = elapsed_cpu(resource.RUSAGE_CHILDREN)
        server = process_cpu(pid) if pid else None
        started = time.perf_counter()
        result = run()
        wall = time.perf_counter() - started
        self.operations.append(dict(
            operation=operation, wall_s=round(wall, 6),
            client_cpu_s=round(elapsed_cpu(resource.RUSAGE_SELF) - cpu, 6),
            reaped_child_cpu_s=round(elapsed_cpu(resource.RUSAGE_CHILDREN) - children, 6),
            live_server_cpu_s=round(process_cpu(pid) - server, 6) if pid else None,
            **details,
        ))
        return result

    def files(self, label):
        def size(suffix):
            try:
                return self.path.with_name(self.path.name + suffix).stat().st_size
            except FileNotFoundError:
                return 0
        self.storage.append(dict(
            label=label, sqlite_file_bytes=size(""), wal_file_bytes=size("-wal"), shm_file_bytes=size("-shm"),
        ))

    def cli(self, op, *args, timeout=120):
        def run():
            reply = subprocess.run(
                invoke(*args), env=self.env, cwd=ROOT, timeout=timeout,
                capture_output=True, text=True, check=False,
            )
            require(reply.returncode == 0, f"{op} exited {reply.returncode}: {reply.stderr}")
            return json.loads(reply.stdout)
        return self.perform(op, run)

    @contextmanager
    def server(self, owner, phase, *, launch=None):
        # The existing HTTP transport and free-port helper also drive this benchmark.
        # We own the process here so resource counters can be read for the exact PID.
        port = _free_port()
        base = f"http://127.0.0.1:{port}"
        start = time.perf_counter()
        with tempfile.TemporaryFile() as logs:
            cli = (
                [sys.executable, "-m", "tools.gen2_controlled_bench.native_history_profile",
                 str(self.path), str(port), owner[1], owner[3]]
                if self.profile_ledger and phase == "restart"
                else invoke("serve", self.path, "--port", port, *owner)
            )
            if launch is not None:
                cli = launch(port)
            child = subprocess.Popen(cli, env=self.env, cwd=ROOT, stdout=logs, stderr=subprocess.STDOUT)
            try:
                until = start + 40
                while time.perf_counter() < until and child.poll() is None:
                    try:
                        status, health = _request("GET", base + "/health")
                    except OSError:
                        time.sleep(0.05)
                        continue
                    require(status == 200 and health["status"] == "ok" and health["engine"] == "gen2",
                            "Health did not identify a live native Gen II server")
                    require(child.poll() is None, "Benchmark server exited during readiness")
                    break
                else:
                    logs.seek(0)
                    raise RuntimeError(f"Native server was not ready: {logs.read().decode(errors='replace')}")
                self.operations.append(dict(
                    operation="server_ready", phase=phase, wall_s=round(time.perf_counter() - start, 6),
                    client_cpu_s=None, reaped_child_cpu_s=0.0, live_server_cpu_s=round(process_cpu(child.pid), 6),
                ))
                yield base, child.pid
            except (OSError, RuntimeError) as exc:
                # Preserve actual process termination evidence for the diagnostic.
                logs.seek(0, os.SEEK_END)
                logs.seek(max(0, logs.tell() - 4000))
                raise RuntimeError(f"{phase} server exit={child.poll()}, log tail:\n"
                                   f"{logs.read().decode(errors='replace')}") from exc
            finally:
                observation = {"phase": phase, "stop": "already-exited"}
                if child.poll() is None:
                    # Sample live before the expected benchmark-owned shutdown.
                    try:
                        observation.update(cpu_s=round(process_cpu(child.pid), 6),
                                           rss_hwm_kib=peak_rss(child.pid))
                    except (OSError, RuntimeError):
                        pass  # The process can die after poll(); its true exit still matters.
                    observation["stop"] = "requested-terminate"
                    child.terminate()
                    try:
                        child.wait(timeout=10)
                    except subprocess.TimeoutExpired:
                        observation["stop"] = "requested-kill-after-terminate-timeout"
                        child.kill()
                        child.wait()
                observation["returncode"] = child.returncode
                self.servers.append(observation)


class Tour:
    def __init__(self, bench, url, pid):
        self.bench, self.url, self.pid = bench, url, pid
        self.view = self.request("inspect", "GET", "", 200, phase="first")

    def request(self, op, method, suffix, status, body=None, **details):
        return self.bench.perform(op, lambda: call(method, self.url + suffix, status, body),
                                  pid=self.pid, **details)

    def advance(self, action, name, *, edition_id=None, data=None):
        cmd = command(self.view, action, name=name, edition_id=edition_id, data=data)
        review = self.request("preview", "POST", "/preview", 200, cmd, command=action, label=name)
        result = self.request("execute", "POST", "/execute", 201, {
            "command": cmd, "expected_preview_fingerprint": review["preview_fingerprint"],
            "explicit_confirmation": True,
        }, command=action, label=name)
        self.view = self.request("inspect", "GET", "", 200, phase="after_execute", label=name)
        return result

    def save(self, label):
        require(not self.view["saved"], "Save was not preceded by a real draft")
        expected = self.bench.perform("save", lambda: gen2_save(self.url, self.view),
                                      pid=self.pid, label=label)
        self.view = self.request("inspect", "GET", "", 200, phase="after_save", label=label)
        require(self.view["saved"] and self.view["saved_head_revision_id"] == expected,
                "Save did not publish the exact reported head")
        self.bench.files(label)
        return self.view

    def restore(self, target):
        review = self.request("restore_review", "GET", f"/saved-revisions/{target}/restore-preflight", 200)
        result = self.bench.perform("restore", lambda: _restore(self.url, target, review), pid=self.pid)
        self.view = self.request("inspect", "GET", "", 200, phase="after_restore")
        require(self.view["saved"] and self.view["saved_head_revision_id"] == result,
                "Restore did not publish the exact reported head")
        return self.view


def checkpoint(view):
    return tuple(view[k] for k in ("checkpoint_fingerprint", "tour_fingerprint", "state",
                                   "players", "edition_evidence", "contributions"))


def package_at(width, draw, seasons):
    package = _package()
    edition = package["entities"][0]["payload"]
    for field in ("week", "announcement_week"):
        edition[field]["calendar"]["weeks_per_year"] = width
        edition[field]["calendar"]["season_count"] = seasons
    edition["validity_weeks"] = width
    edition["main_entrant_count"] = draw
    if draw == 8:
        edition["point_table"]["quarterfinal"] = 15
    return package, edition


def stored_rows(path):
    # Only the internally created file is opened here. This untimed check does
    # not checkpoint the WAL or feed the benchmark a warmer Saved reader.
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as db:
        integrity = db.execute("PRAGMA integrity_check").fetchall()
        require(integrity == [("ok",)], "SQLite integrity check failed")
        require(not db.execute("PRAGMA foreign_key_check").fetchall(), "SQLite foreign key check failed")
        require({name for name, in db.execute("SELECT name FROM sqlite_master WHERE type='table'")} == {
            "l5_meta", "l5_blobs", "l5_revisions", "l5_branches", "l5_drafts", "l5_index",
        }, "Run was not stored in a native L5-only career")
        require(db.execute("SELECT COUNT(*) FROM l5_drafts").fetchone() == (0,),
                "Working Draft did not finish clean")
        blobs, bytes_ = db.execute("SELECT COUNT(*), COALESCE(SUM(length(body)), 0) FROM l5_blobs").fetchone()
        return dict(blobs=blobs, blob_body_bytes=bytes_,
                    revisions=db.execute("SELECT COUNT(*) FROM l5_revisions").fetchone()[0],
                    index_rows=db.execute("SELECT COUNT(*) FROM l5_index").fetchone()[0])


def prepare_saved(args, directory, bench, *, capture=None):
    """Generate one native tournament and optionally capture exact Saved positions."""
    path = bench.path
    package, edition = package_at(args.width, args.draw, args.seasons)
    source = directory / "edition.json"
    source.write_text(json.dumps(package), encoding="utf-8")
    create = (
        "create", path, "--name", "Gen II scale synthetic", "--world", "official_fax_world",
        "--players", args.players, "--seed", args.seed, "--year", "2030",
        "--weeks", args.width, "--seasons", args.seasons, "--edition-package", source,
    )
    preview = bench.cli("create_review", *create)
    require(preview["preview_only"] and not path.exists(), "Creation preview wrote the database")
    opening = bench.cli("create", *create, "--confirm", preview["preview_fingerprint"])
    require(opening == {**preview, "preview_only": False, "root": opening["root"]},
            "Creation did not publish exactly the previewed Run")
    owner = ("--run", opening["run_id"], "--branch", opening["branch_id"])
    route = f"/admin/runs/{owner[1]}/branches/{owner[3]}/calendar-tour"
    bench.files("created")
    with bench.server(owner, "play") as (base, pid):
        tour = Tour(bench, base + route, pid)
        require(len(tour.view["players"]) == args.players, "Unexpected generated roster size")
        require(tour.view["saved"] and tour.view["saved_head_revision_id"] == opening["revision_id"],
                "Unexpected parentless Saved head")
        tour.advance("create-edition", "schedule", data=edition)
        tour.save("scheduled")
        for week in (2, 3):
            tour.advance("transition", f"open-w{week}")
            tour.save(f"w{week}")
        roster = tour.view["players"]
        entrants = [p["player_id"] for p in roster if p["status"] == "active"][:args.draw]
        require(len(entrants) == args.draw, "Generated active roster cannot fill the requested draw")
        tour.advance("submit", "submit", edition_id=EVENT, data={"player_ids": entrants})
        tour.advance("approve", "approve", edition_id=EVENT)
        tour.advance("draw", "draw", edition_id=EVENT)
        drawn = tour.save("drawn")
        accepted = []
        # The supported draw sizes produce exactly two or three round slots.
        for matches in ((2, 1) if args.draw == 4 else (4, 2, 1)):
            slot = tour.advance("next-slot", f"round-{matches}")
            require(len(set(slot["match_ids"])) == matches, "Unexpected slot shape")
            accepted += slot["match_ids"]
            tour.save(f"round-{matches}")
        tour.advance("confirm-result", "confirm", edition_id=EVENT)
        tour.save("confirmed")
        tour.advance("transition", "publish")
        published = tour.save("published")

        proof = published["edition_evidence"][EVENT]["matches"]
        require({m["match_id"] for m in proof} == set(accepted) and len(accepted) == args.draw - 1
                and all(m["rally_count"] > 0 for m in proof), "Published match evidence mismatch")
        ranking = published["state"]["rankings"][-1]["rows"]
        ranked = {r["player_id"] for r in ranking}
        require(len(ranked) == len(ranking) and ranked <= {p["player_id"] for p in roster},
                "Ranking publication included duplicate or unknown players")
        require([r["points"] for r in ranking if r["points"]] == [
            100, 60, 30, 30, *([15] * (args.draw - 4)),
        ] and {r["player_id"] for r in ranking if r["points"]} == set(entrants),
                "Ranking did not reflect the played knockout")
        require(ranking[0]["player_id"] == next(
            m["winner_player_id"] for m in proof if m["match_id"] == accepted[-1]
        ), "Final winner was not the ranking leader")

        if capture:
            capture(0, published)
        for index in range(args.weeks_after):
            week = tour.view["state"]["week"]["week"]
            action = "season-transition" if week == args.width else "transition"
            label = f"history-{index + 1}"
            tour.advance(action, label)
            view = tour.save(label)
            if capture:
                capture(index + 1, view)
        last = tour.view
        actual = last["state"]["week"]
        season, week_zero = divmod(3 + args.weeks_after, args.width)
        require((actual["season_index"], actual["week"]) == (season, week_zero + 1),
                "Saved career did not reach the requested season/week")

    bench.files("after_play_shutdown")
    return opening, owner, route, drawn, proof, ranking, package, last


def benchmark(args, directory):
    path = directory / "synthetic.sqlite"
    bench = Measurement(path, profile_ledger=args.profile_ledger)
    opening, owner, route, drawn, proof, ranking, package, last = prepare_saved(args, directory, bench)
    drawn_head = drawn["saved_head_revision_id"]
    with bench.server(owner, "restart") as (base, pid):
        tour = Tour(bench, base + route, pid)
        require(tour.view == {**last, "draft_version": 0}, "Fresh server did not reproduce last Saved state")
        warm = tour.request("inspect", "GET", "", 200, phase="warm")
        require(warm == tour.view, "Warm Saved inspection changed the cold projection")
        # The three-season cap keeps the complete lineage below the API's
        # 200-row maximum, but not necessarily below its default 50-row page.
        history = tour.request("saved_history", "GET", "/saved-revisions?limit=200", 200)
        require(history["native_root_revision_id"] == opening["revision_id"]
                and "migration_base_revision_id" not in history
                and history["next_before_revision_id"] is None
                and history["total_count"] == len(history["saved_revisions"])
                and history["saved_revisions"][0]["revision_id"] == opening["revision_id"]
                and history["saved_revisions"][-1]["revision_id"] == last["saved_head_revision_id"],
                "Unexpected native Saved history")
        restored = tour.restore(drawn_head)
        require(checkpoint(restored) == checkpoint(drawn), "Restore did not reproduce the original Draw state")
        require(restored["saved_head_revision_id"] not in (drawn_head, last["saved_head_revision_id"]),
                "Restore reused a prior signed revision")
        old_head = tour.request("old_head_retained", "GET", f"/saved-revisions/{last['saved_head_revision_id']}", 200)
        require(old_head["revision_id"] == last["saved_head_revision_id"], "Restore lost the prior authenticated head")
        bench.files("restored_live")

    bench.files("after_restore_shutdown")
    profile = None
    if args.profile_ledger:
        profile = [json.loads(line) for line in (directory / "ledger-profile.jsonl").read_text(
            encoding="utf-8",
        ).splitlines()]
        require([entry["operation"] for entry in profile] == [
            "server_startup", "inspect", "inspect", "saved_history", "restore_review",
            "restore", "inspect", "old_head_retained",
        ], "Incomplete or out-of-order ledger profile")
        require(all(value >= 0 for entry in profile for value in entry["counters"].values()),
                "Non-monotonic ledger counters")
    audit = bench.cli("anchor_free_replay", "audit", path, *owner)
    require(audit == dict(
        started_at=opening["revision_id"], head=restored["saved_head_revision_id"], anchor="not-used",
        steps=sum(o["operation"] == "execute" for o in bench.operations),
        revisions=len(history["saved_revisions"]),
    ), "Independent replay missed a journal command, Saved revision, or the Restore")
    storage = stored_rows(path)
    bench.files("after_audit")
    require(storage["revisions"] == audit["revisions"] + 1, "SQLite revision count differed from replay")
    return dict(
        operations=bench.operations, operation_counts=Counter(o["operation"] for o in bench.operations),
        server_processes=bench.servers, file_sizes=bench.storage, stored_rows=storage,
        runner_rss_hwm_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        largest_reaped_child_rss_hwm_kib=resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss,
        case=dict(players=args.players, draw=args.draw, width=args.width, weeks_after_publish=args.weeks_after,
                  seed=args.seed, seasons_configured=args.seasons, editions=1, played_matches=len(proof), rallies=sum(m["rally_count"] for m in proof),
                  played_to=[last["state"]["week"]["season_index"], last["state"]["week"]["week"]],
                  replay_steps=audit["steps"], replay_revisions=audit["revisions"]),
        edition_package_sha256=json_sha(package),
        published_match_summaries_sha256=json_sha(proof),
        published_ranking_points_sha256=json_sha(sorted((r["player_id"], r["points"]) for r in ranking)),
        ledger_profile=profile,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--players", type=int, default=8)
    parser.add_argument("--draw", type=int, choices=(4, 8), default=4)
    parser.add_argument("--width", type=int, default=8, help="weeks in one synthetic season")
    parser.add_argument("--seasons", type=int, choices=(2, 3), default=2,
                        help="scheduled synthetic career horizon")
    parser.add_argument("--weeks-after", type=int, default=0, help="Saved weekly transitions after the single Cup")
    parser.add_argument("--seed", type=int, default=802, help="population seed")
    parser.add_argument("--profile-ledger", action="store_true",
                        help="report diagnostic ledger counters for the restart process")
    args = parser.parse_args()
    if sys.platform != "linux" or not __debug__:
        parser.error("Use Linux /proc process accounting and a non-optimized Python interpreter")
    if not args.draw <= args.players <= 1040:
        parser.error("--players must fit the draw and be at most 1040")
    if not 4 <= args.width <= 61 or not 0 <= args.weeks_after <= args.seasons * args.width - 4:
        parser.error("Use 4–61 weeks and keep --weeks-after within the selected season horizon")
    if not 0 <= args.seed <= 2**32 - 1:
        parser.error("--seed must be an unsigned 32-bit integer")

    def git(*args):
        return subprocess.check_output(["git", *args], cwd=ROOT, text=True).strip()

    started = time.perf_counter()
    totals = (elapsed_cpu(resource.RUSAGE_SELF), elapsed_cpu(resource.RUSAGE_CHILDREN))
    with tempfile.TemporaryDirectory(prefix="gen2-native-scale-") as directory:
        report = benchmark(args, Path(directory))
    wall = time.perf_counter() - started
    cpu = elapsed_cpu(resource.RUSAGE_SELF) - totals[0] + elapsed_cpu(resource.RUSAGE_CHILDREN) - totals[1]
    report.update(
        schema="gen2.native-scale.v1",
        source_commit=git("rev-parse", "HEAD"), tracked_changes=bool(git("status", "--short", "-uno")),
        harness_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        environment=dict(python=platform.python_version(), sqlite=sqlite3.sqlite_version,
                         machine=platform.machine(), kernel=platform.release(), cpu_affinity=len(os.sched_getaffinity(0))),
        total_wall_s=round(wall, 6), total_cpu_s=round(cpu, 6),
    )
    print(json.dumps(report, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
