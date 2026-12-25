"""One benchmark stage in its own process, with a pinned engine tree on the path.

Stages: ``world`` (Gen I builds the common Saved world), ``migrate`` (Gen II
copies that world to L5), ``play`` (the timed leg) and ``verify`` (cold reopen
and history check of a finished leg). Results are JSON lines on ``--out``.
"""

from __future__ import annotations

import argparse
from contextlib import closing
import json
import os
from pathlib import Path
import sqlite3
import sys
import time
from time import perf_counter, process_time

PROCESS_STARTED = perf_counter()
HERE = Path(__file__).resolve().parent
# Drop the script folder: its module names must never shadow an engine module.
sys.path[:] = [p for p in sys.path if Path(p or ".").resolve() != HERE] + [str(HERE.parent)]

from paired_engine_bench import host, workload as plan  # noqa: E402
from paired_engine_bench.engines import SavedNames, opened  # noqa: E402

OPERATIONS = ("preview", "execute", "save", "inspect")


class Output:
    def __init__(self, path: Path):
        self.stream = path.open("x", encoding="utf-8")

    def write(self, kind, **fields):
        # Flush per row: a killed leg keeps every certified Save before it.
        self.stream.write(json.dumps({"kind": kind, **fields}, separators=(",", ":")) + "\n")
        self.stream.flush()


class StopRequested(Exception):
    """A clean stop with no unsaved command."""


def use_tree(tree: Path, *, tests=False):
    paths = [str(tree / "src")] + ([str(tree), str(tree / "tests" / "api")] if tests else [])
    sys.path[:0] = paths
    os.chdir(tree)
    import beta_engine
    if Path(beta_engine.__file__).resolve() != (tree / "src/beta_engine/__init__.py").resolve():
        raise RuntimeError("Imported an engine outside the pinned tree")


def head_of(database: Path) -> str:
    with closing(sqlite3.connect(database)) as db:
        rows = db.execute("SELECT saved_head_revision_id FROM run_branches").fetchall()
    if len(rows) != 1:
        raise RuntimeError("The benchmark world must have exactly one Branch")
    return rows[0][0]


def truncate_wal(database: Path):
    with closing(sqlite3.connect(database)) as db:
        if db.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchone()[0]:
            raise RuntimeError("The SQLite checkpoint is busy")


def sporting_view(view) -> dict:
    """What both generations must agree on after a week, without storage identities."""
    state = view["state"]
    return {
        "week": state["week"],
        "checkpoint": view["checkpoint_fingerprint"],
        "players": plan.digest(view["players"]),
        "ranking": plan.digest(state["rankings"][-1]["rows"]) if state["rankings"] else None,
        "player_count": len(view["players"]),
    }


class Season:
    """Play whole weeks through one client and record timings and sporting proof."""

    def __init__(self, client, initial_ids, out: Output | None, database: Path, stop=lambda: None):
        self.client, self.initial_ids, self.out = client, initial_ids, out
        self.database, self.stop = database, stop
        self.saves = self.commands = 0
        self.proof_seconds = 0.0
        self.unsaved = []
        self.view = None
        self.week = None

    def timed(self, operation, body=None, *, action):
        prepared = None if body is None else self.client.prepare(operation, body)
        cpu, wall = process_time(), perf_counter()
        value = self.client.call(operation, prepared)
        wall, cpu = perf_counter() - wall, process_time() - cpu
        started = perf_counter()
        value = self.client.decoded(operation, value)
        self.proof_seconds += perf_counter() - started
        if self.out:
            self.out.write("op", week=self.week, op=operation, action=action,
                           wall_s=round(wall, 6), cpu_s=round(cpu, 6))
        return value

    def inspect(self, action):
        self.view = self.timed("inspect", action=action)
        return self.view

    def run(self, action, name, *, edition_id=None, data=None):
        command = plan.command(self.view, action, name, edition_id=edition_id, data=data)
        review = self.timed("preview", command, action=action)
        result = self.timed("execute", {
            "command": command, "expected_preview_fingerprint": review["preview_fingerprint"],
            "explicit_confirmation": True}, action=action)
        started = perf_counter()
        from fastapi.encoders import jsonable_encoder
        self.commands += 1
        self.unsaved.append(plan.digest([action, name, edition_id, data, jsonable_encoder(result)]))
        self.proof_seconds += perf_counter() - started
        self.inspect(action)

    def save(self, action):
        if self.view["saved"]:
            raise RuntimeError("Expected an unsaved Working Draft")
        self.timed("save", {
            "expected_draft_version": self.view["draft_version"],
            "expected_calendar_tour_fingerprint": self.view["tour_fingerprint"]}, action=action)
        view = self.inspect(action)
        if not view["saved"]:
            raise RuntimeError("The Working Draft is still unsaved after Save")
        self.saves += 1
        if self.out:
            self.out.write("saved", week=self.week, n=self.saves, action=action,
                           commands=self.unsaved, checkpoint=view["checkpoint_fingerprint"],
                           head=view["saved_head_revision_id"], tour=view["tour_fingerprint"])
        self.unsaved = []
        reason = self.stop()
        if reason:
            raise StopRequested(reason)

    def play_week(self, week):
        self.week = week
        wall, cpu, proof = perf_counter(), process_time(), self.proof_seconds
        clock = self.view["state"]["week"]
        if (clock["season_index"], clock["week"]) != (0, week):
            raise RuntimeError(f"Expected season 0 week {week}, found {clock}")
        for edition in plan.planned_in(week):
            self.run("create-edition", edition.edition_id + ":plan", data=plan.create_payload(edition, clock))
            self.save("create-edition")
        editions = plan.played_in(week)
        fields = plan.fields_for(editions, [p["player_id"] for p in self.view["players"]], self.initial_ids)
        for edition in editions:
            eid = edition.edition_id
            self.run("submit", eid + ":submit", edition_id=eid, data={"player_ids": fields[eid]})
            for action in ("approve", "draw"):
                self.run(action, f"{eid}:{action}", edition_id=eid)
            self.save("draw")
        slots = 0
        while editions and self.view["next_slot"] is not None:
            slots += 1
            if slots > 16:
                raise RuntimeError("The week has more simulation slots than its draws allow")
            self.run("next-slot", f"load-s1-w{week}-slot-{slots}")
            self.save("next-slot")
        matches, rallies, results = 0, 0, []
        for edition in editions:
            eid = edition.edition_id
            self.run("confirm-result", eid + ":confirm", edition_id=eid)
            self.save("confirm-result")
            started = perf_counter()
            evidence = self.view["edition_evidence"][eid]
            if len(evidence["matches"]) != edition.size - 1 or len(evidence["results"]) != edition.size:
                raise RuntimeError(f"Incomplete draw evidence for {eid}")
            matches += len(evidence["matches"])
            rallies += sum(m["rally_count"] for m in evidence["matches"])
            results.append(evidence)
            self.proof_seconds += perf_counter() - started
        self.run("transition", f"load-s1-week-{week}-transition")
        self.save("transition")
        # Proof hashing and telemetry sizes stay outside the week total.
        wall = perf_counter() - wall - (self.proof_seconds - proof)
        cpu = process_time() - cpu - (self.proof_seconds - proof)
        if self.out:
            self.out.write("week", week=week, wall_s=round(wall, 6), cpu_s=round(cpu, 6), saves=self.saves,
                           commands=self.commands, matches=matches, rallies=rallies, editions=len(editions),
                           sporting=sporting_view(self.view), results=plan.digest(results),
                           **host.memory_mib(), **host.database_bytes(self.database), io=host.io_counters())


def stage_world(args, out):
    """Historical setup and prospect sources, then Gen I plays the format-raising week."""
    use_tree(args.tree, tests=True)
    from beta_engine.domain.calendar.run_calendar import RunCalendar
    from tests.api.test_calendar_tour_flow import setup
    from tests.api.test_saved_revision_history_api import ApiServer

    harness = plan.load_harness(args.harness.read_bytes())
    plan.check_schedule(harness)
    names = SavedNames()
    names.install_gen1()
    started = perf_counter()
    with ApiServer(database_url=f"sqlite:///{args.database.as_posix()}") as server:
        repository, _ = setup(server, RunCalendar(plan.WEEKS, 1, 2030, plan.HORIZON), count=args.players)
        world = repository.get_initial_world(run_id=plan.RUN, branch_id=plan.BRANCH)
        professional = (world.initial_turn_pro.professional_player_ids
                        if world.lifecycle_policy.requires_turn_pro else [p.player_id for p in world.players])
        initial = sorted(professional)
        born = harness._save_prospects(server, repository, season=0, count=args.born, horizon=plan.HORIZON)
    repository._engine.dispose()
    if len(world.players) != args.players or len(born) != args.born:
        raise RuntimeError("The historical setup produced another population")
    setup_seconds = perf_counter() - started
    with opened("gen1", "direct", args.database, names) as client:
        season = Season(client, initial, None, args.database)
        season.inspect("open")
        for week in range(season.view["state"]["week"]["week"], plan.FIRST_WEEK):
            season.play_week(week)
        view = season.view
    truncate_wal(args.database)
    out.write("world", initial_ids=initial, names_used=names.used, head=view["saved_head_revision_id"],
              sporting=sporting_view(view), setup_s=round(setup_seconds, 3),
              total_s=round(perf_counter() - started, 3), **host.database_bytes(args.database))


def stage_migrate(args, out):
    use_tree(args.tree)
    from beta_engine.experiment_gen2.internal import migrate

    started = perf_counter()
    evidence = migrate(args.source, args.database, run_id=plan.RUN, branch_id=plan.BRANCH,
                       expected_head=head_of(args.source))
    seconds = perf_counter() - started
    truncate_wal(args.database)
    out.write("migrated", wall_s=round(seconds, 3), head=evidence["revision_id"], **host.memory_mib(),
              **host.database_bytes(args.database))


def stop_condition(args, started):
    def check():
        if args.stop_file.exists():
            return "stop_requested"
        if time.monotonic() - started >= args.soft_seconds:
            return "soft_time_budget"
        available = host.available_memory_mib()
        if available is not None and available < args.memory_reserve_mib:
            return "host_memory_reserve"
        return None
    return check


def writer_evidence(client):
    """Which canonical writer Gen II really used, not which one was requested."""
    runtime = getattr(client.app.state, "gen2", None)
    stats = getattr(getattr(runtime, "store", None), "serial_encoding_stats", None)
    return {k: v for k, v in dict(stats or {}).items() if isinstance(v, (int, float, str))} if runtime else None


def stage_play(args, out):
    started = time.monotonic()
    use_tree(args.tree)
    world = json.loads(args.world.read_text(encoding="utf-8"))
    names = SavedNames(world["names_used"])
    status = "complete"
    imported = perf_counter()
    with opened(args.generation, args.transport, args.database, names) as client:
        opened_at = perf_counter()
        season = Season(client, world["initial_ids"], out, args.database, stop_condition(args, started))
        view = season.inspect("open")
        first = perf_counter() - opened_at
        if sporting_view(view) != world["sporting"] or not view["saved"]:
            raise RuntimeError("The engine opened a different world")
        out.write("open", process_to_open_s=round(imported - PROCESS_STARTED, 3),
                  open_s=round(opened_at - imported, 6), first_inspect_s=round(first, 6),
                  sporting=sporting_view(view), **host.memory_mib(), **host.database_bytes(args.database))
        try:
            for week in range(plan.FIRST_WEEK, args.until_week + 1):
                season.play_week(week)
        except StopRequested as exc:
            # The last week of the plan may finish exactly at the budget.
            done = season.view["state"]["week"]["week"] == args.until_week + 1
            status = "complete" if done else str(exc)
        out.write("end", status=status, saves=season.saves, commands=season.commands,
                  final=sporting_view(season.view), head=season.view["saved_head_revision_id"],
                  proof_s=round(season.proof_seconds, 3), writer=writer_evidence(client),
                  encoded=sorted(client.encoded), **host.memory_mib())
    truncate_wal(args.database)
    out.write("closed", **host.database_bytes(args.database), process_cpu_s=round(process_time(), 3),
              process_wall_s=round(perf_counter() - PROCESS_STARTED, 3), io=host.io_counters())


def check_gen1_history(client):
    history = client.app.state.runtime.repository.get_branch_saved_revision_history(
        run_id=plan.RUN, branch_id=plan.BRANCH, summary_only=True)
    return {"method": "authenticated Saved lineage read", "revisions": len(history.saved_revisions),
            "head": history.saved_head_revision_id}


def check_gen2_history(database):
    from beta_engine.experiment_gen2.l5audit import replay_audit
    from beta_engine.experiment_gen2.l5store import L5Store
    with closing(L5Store(database, run_id=plan.RUN)) as store:
        report = replay_audit(store, plan.RUN, plan.BRANCH, from_anchor=False)
    return {"method": "full command replay from the migration root",
            **{k: v for k, v in report.items() if isinstance(v, (int, float, str, bool))}}


def stage_verify(args, out):
    """A new process must reopen the exact final Saved state, then check history."""
    use_tree(args.tree)
    expected = json.loads(args.expected.read_text(encoding="utf-8"))
    started = perf_counter()
    history = None
    with opened(args.generation, "direct", args.database, SavedNames()) as client:
        opened_at = perf_counter()
        view = client.decoded("inspect", client.call("inspect"))
        inspected = perf_counter()
        if (sporting_view(view), view["saved_head_revision_id"], view["saved"]) != (
                expected["final"], expected["head"], True):
            raise RuntimeError("Cold reopen changed the final Saved state")
        out.write("reopened", open_s=round(opened_at - started, 6), first_inspect_s=round(inspected - opened_at, 6),
                  **host.memory_mib())
        if args.generation == "gen1" and args.history:
            started = perf_counter()
            history = check_gen1_history(client)
    if args.generation == "gen2" and args.history:
        started = perf_counter()
        history = check_gen2_history(args.database)
    if history:
        out.write("history", wall_s=round(perf_counter() - started, 3), **history, **host.memory_mib())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("world", "migrate", "play", "verify"))
    for name in ("tree", "database", "out"):
        parser.add_argument("--" + name, type=Path, required=True)
    for name in ("harness", "source", "world", "expected", "stop-file"):
        parser.add_argument("--" + name, type=Path)
    for name in ("players", "born", "until-week"):
        parser.add_argument("--" + name, type=int)
    parser.add_argument("--generation", choices=("gen1", "gen2"))
    parser.add_argument("--transport", choices=("direct", "http"), default="direct")
    parser.add_argument("--soft-seconds", type=float, default=float("inf"))
    parser.add_argument("--memory-reserve-mib", type=float, default=0)
    parser.add_argument("--history", action="store_true")
    args = parser.parse_args()
    for name in ("tree", "database", "out", "harness", "source", "world", "expected", "stop_file"):
        if getattr(args, name) is not None:
            setattr(args, name, getattr(args, name).resolve())
    out = Output(args.out)
    globals()["stage_" + args.stage](args, out)
    out.write("done", stage=args.stage)


if __name__ == "__main__":
    main()
