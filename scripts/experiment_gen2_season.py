#!/usr/bin/env python
"""EXPERIMENT — DO NOT MERGE. Real multi-week / multi-season Tour workload.

  experiment_gen2_season.py ref-build OUT_DB --log LOG.jsonl [--seasons S] [--population P]
                            [--weeks W] [--editions E]

Builds a Run from scratch through the production HTTP API (the same helpers as
``tests/api``: ``ready`` = population, Health, Tour, two drawn editions) and then
plays a real season week by week with real MatchEngine matches:

  per week: submit/approve/draw every edition scheduled for this week (Save),
            next-slot until the week has no slot (Save after each),
            confirm-result for each played edition (Save after each),
            create E editions for week+2 announced in week+1 (Save after each),
            Week Transition (Save) -- or Season Transition in the last week.

Every operation is timed (wall/CPU/RSS) and every reviewed request is logged so
another engine can replay EXACTLY the same command stream and compare previews,
results and Saved content hashes. Nothing is precomputed or faked.
"""

from __future__ import annotations

import argparse
import gc
import json
import os
import resource
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent


def _trim():
    """Return freed heap pages to the OS so VmRSS tracks live memory (glibc only)."""
    try:
        import ctypes

        ctypes.CDLL("libc.so.6").malloc_trim(0)
    except OSError:
        pass


_LAST_HISTOGRAM = {}


def _histogram_delta(out, rt):
    """Diagnostic (G2_HIST=1): growth of live object types since the last call."""
    import collections

    gc.unfreeze()
    gc.collect()
    counts = collections.Counter(type(o).__name__ for o in gc.get_objects())
    if os.environ.get("G2_HIST") == "2":
        _trace_old_logs(out, rt)
    gc.freeze()
    delta = {k: v - _LAST_HISTOGRAM.get(k, 0) for k, v in counts.items()}
    _LAST_HISTOGRAM.clear()
    _LAST_HISTOGRAM.update(counts)
    top = sorted(delta.items(), key=lambda kv: -kv[1])[:12]
    out.write(json.dumps({"op": "histogram", "week": [rt.cp.week.season_index, rt.cp.week.week],
                          "tracked": sum(counts.values()), "growth": top}) + "\n")


def _trace_old_logs(out, rt):
    """Diagnostic: who still holds a rally log of a match from an earlier week?"""
    import types

    everything = gc.get_objects()
    logs = [o for o in everything if type(o).__name__ == "MatchRallyLog"]
    current = {m.match_id for e in rt.cp.events if getattr(e, "week", None) == rt.cp.week
               for m in getattr(e, "accepted", ())}
    old = [o for o in logs if o.match_id not in current]
    ignore = {id(everything), id(logs), id(old)}
    chains, targets = [], list(old)
    ignore.update((id(chains), id(targets)))
    for target in targets:
        chain, node = [], target
        seen = {id(target)}
        ignore.add(id(chain))
        for _ in range(16):
            found = gc.get_referrers(node)
            ignore.add(id(found))
            refs = [r for r in found
                    if id(r) not in ignore and id(r) not in seen and not isinstance(r, types.FrameType)
                    and type(r).__name__ != "list_iterator"]
            ignore.add(id(refs))
            if not refs:
                chain.append("<root>")
                break
            node = refs[0]
            seen.add(id(node))
            label = type(node).__name__
            if isinstance(node, dict):
                label += "{" + ",".join(sorted(map(str, list(node)[:5]))) + "}"
            elif isinstance(node, (list, tuple)):
                label += f"[{len(node)}]"
            chain.append(label[:100])
        chains.append(chain)
    del everything
    import collections

    grouped = collections.Counter(" > ".join(c[4:16]) for c in chains)
    out.write(json.dumps({"op": "trace", "week": rt.cp.week.week, "logs": len(logs), "old": len(old),
                         "chains": grouped.most_common()}) + "\n")


def _rss():
    out = {"blocks": sys.getallocatedblocks()}
    for line in Path("/proc/self/status").read_text().splitlines():
        if line.startswith(("VmRSS", "VmHWM")):
            out[line.split(":")[0]] = int(line.split()[1])
    return out


def _deterministic_ids(scope):
    import itertools
    import uuid

    from beta_engine.api import deps

    counter = itertools.count()
    deps.uuid4 = lambda: uuid.uuid5(uuid.NAMESPACE_URL, f"{scope}:{next(counter)}")


def point_table(size):
    """Strictly descending points for every stage ``required_stages(size)`` names."""
    from beta_engine.domain.tournaments.calendar_tour import required_stages

    stages = required_stages(size)
    if size == 4:
        return {"champion": 100, "finalist": 60, "semifinal": 30}  # Phase 2-5 plans, unchanged
    return {stage: max(1, 100 >> i) for i, stage in enumerate(stages)}


def season_plan_edition(week, index, *, seed, size=4):
    """Edition payload for ``week`` (announced one week earlier)."""
    return {
        "schema_version": "calendar_tournament_edition.v2",
        "simulation_seed": seed,
        "edition_id": f"s{week['season_index']}w{week['week']}-{index}",
        "name": f"S{week['season_index']} W{week['week']} #{index}",
        "week": week,
        "announcement_week": {**week, "week": week["week"] - 1},
        "start_slot": 1,
        "main_entrant_count": size,
        "ranked": True,
        "validity_weeks": week["calendar"]["weeks_per_year"],
        "point_table": point_table(size),
    }


def choose_entrants(players, week, editions, size=4):
    eligible = sorted((p for p in players if p["status"] == "active" and p["age"] < 45),
                      key=lambda p: p["player_id"])
    ids = [p["player_id"] for p in eligible]
    need = size * editions
    if len(ids) < need:
        return None
    offset = (week["season_index"] * week["calendar"]["weeks_per_year"] + week["week"]) * 5 % len(ids)
    rotated = ids[offset:] + ids[:offset]
    return [rotated[i * size:(i + 1) * size] for i in range(editions)]


def ref_build(args):
    if Path(args.output).exists():
        raise SystemExit("output exists; never overwritten")
    sys.path[:0] = [str(ROOT / "src"), str(ROOT), str(ROOT / "tests" / "api")]
    os.environ.setdefault("BETA_ENGINE_NEW_RUN_SAVED_STORAGE", "saved_v2")
    os.environ.setdefault("BETA_ENGINE_MATCH_WORKERS", "0")
    _deterministic_ids("experiment-gen2-season")
    from test_calendar_global_slots import ready
    from test_calendar_tour_flow import command, execute, inspect, save_tour
    from test_saved_revision_history_api import ApiServer

    log = open(args.log, "a", buffering=1)
    seq = [0]

    def timed(kind, fn, **meta):
        wall, cpu = time.perf_counter(), time.process_time()
        value = fn()
        rec = {"i": seq[0], "op": kind, **meta, "wall": round(time.perf_counter() - wall, 4),
               "cpu": round(time.process_time() - cpu, 4), **_rss()}
        seq[0] += 1
        return value, rec

    def run(view_cmd, server, action, **kw):
        cmd, rec_i = timed("inspect", lambda: command(inspect(server), action, **kw), action=action)
        (result, request), rec_e = timed("execute", lambda: execute(server, cmd), action=action,
                                         name=cmd["command_id"])
        saved, rec_s = timed("save", lambda: save_tour(server), action=action, name=cmd["command_id"])
        week = inspect(server)["state"]["week"]
        for rec in (rec_i, rec_e, rec_s):
            log.write(json.dumps({**rec, "week": week}) + "\n")
        log.write(json.dumps({"op": "request", "action": action, "request": request, "result": result,
                              "saved_revision_id": saved["revision_id"],
                              "content_hash": saved.get("content_hash")}) + "\n")
        return result

    started = time.perf_counter()
    with ApiServer(database_url=f"sqlite:///{args.output}") as server:
        _, rec = timed("ready", lambda: ready(server, args.width, seasons=args.seasons, population=args.population))
        log.write(json.dumps(rec) + "\n")
        weeks_done = 0
        while args.weeks is None or weeks_done < args.weeks:
            view = inspect(server)
            week = view["state"]["week"]
            due = [a for a in view["state"]["editions"]
                   if a["edition"]["week"] == week and not a.get("draw")]
            if due:
                groups = choose_entrants(view["players"], week, len(due))
                for authority, ids in zip(due, groups or []):
                    eid = authority["edition"]["edition_id"]
                    execute(server, command(inspect(server), "submit", name=eid + ":submit",
                                            edition_id=eid, data={"player_ids": ids}))
                    for action in ("approve", "draw"):
                        execute(server, command(inspect(server), action, name=eid + ":" + action,
                                                edition_id=eid))
                    _, rec = timed("save", lambda: save_tour(server), action="entry", name=eid)
                    log.write(json.dumps({**rec, "week": week}) + "\n")
            for number in range(1, 60):
                if inspect(server)["next_slot"] is None:
                    break
                run(None, server, "next-slot",
                    name=f"s{week['season_index']}w{week['week']}-slot-{number}")
            view = inspect(server)
            for authority in view["state"]["editions"]:
                if (authority["edition"]["week"] == week and authority.get("tournament_fingerprint")
                        and not authority.get("result_confirmed")):
                    eid = authority["edition"]["edition_id"]
                    run(None, server, "confirm-result", name=eid + ":confirm", edition_id=eid)
            target = {**week, "week": week["week"] + 2}
            if target["week"] <= week["calendar"]["weeks_per_year"]:
                for index in range(args.editions):
                    data = season_plan_edition(target, index, seed=1000 + week["week"] * 10 + index)
                    run(None, server, "create-edition", name=data["edition_id"] + ":create", data=data)
            view = inspect(server)
            if week["week"] == week["calendar"]["weeks_per_year"]:
                if view["season_transition_blockers"]:
                    log.write(json.dumps({"op": "stop", "reason": view["season_transition_blockers"]}) + "\n")
                    break
                run(None, server, "season-transition",
                    name=f"s{week['season_index']}-season-transition")
            else:
                if view["transition_blockers"]:
                    log.write(json.dumps({"op": "stop", "reason": view["transition_blockers"]}) + "\n")
                    break
                run(None, server, "transition", name=f"s{week['season_index']}w{week['week'] + 1}")
            weeks_done += 1
    log.write(json.dumps({"op": "done", "weeks": weeks_done, "wall": round(time.perf_counter() - started, 3),
                          "cpu": round(time.process_time(), 3), **_rss(),
                          "maxrss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}) + "\n")


def _ref_revisions(src, after_sequence, until_sequence=None):
    """(revision_id, sequence, kind, content_hash, change_summary, payload) of the reference branch."""
    import sqlite3

    from beta_engine.experiment_gen2.migrate import _production_payload_text

    conn = sqlite3.connect(f"file:{src}?mode=ro", uri=True)
    rows = conn.execute(
        "SELECT revision_id, sequence, kind, content_hash, change_summary_json, payload_json "
        "FROM branch_saved_revisions WHERE run_id='run' AND branch_id='branch' AND sequence>? ORDER BY sequence",
        (after_sequence,)).fetchall()
    for rid, seq, kind, content_hash, summary, payload_json in rows:
        if until_sequence is not None and seq > until_sequence:
            break
        yield rid, seq, kind, content_hash, json.loads(summary), json.loads(
            _production_payload_text(conn, "run", payload_json))


def l2_replay(args):
    """Replay the reference's exact reviewed requests through Gen II-L2."""
    sys.path[:0] = [str(ROOT / "src")]
    from beta_engine.experiment_gen2.l2 import L2Store, import_run_l2
    from beta_engine.experiment_gen2.runtime_l4 import runtime_class

    Runtime = runtime_class()  # G2_L4=1 selects Gen II-L4

    out = open(args.log, "a", buffering=1)
    if not Path(args.store).exists():
        store = L2Store(args.store, create=True, compress=args.compress)
        stats = import_run_l2(args.src, store, max_sequence=args.start_seq)
        out.write(json.dumps({"op": "import", **{k: v for k, v in stats.items() if k != "heads"}}) + "\n")
        store.close()
    store = L2Store(args.store)
    t = time.perf_counter()
    rt = Runtime.open(store, "run", "branch", semantic=not args.no_semantic)
    out.write(json.dumps({"op": "open", "wall": round(time.perf_counter() - t, 4), "head": rt.head_id,
                          "counters": store.counters.as_dict(), **_rss()}) + "\n")
    start_seq = rt.header["sequence"]
    for rid, seq, kind, content_hash, summary, payload in _ref_revisions(args.src, start_seq, args.until_seq):
        receipts = payload["content"]["calendar_tour_authority"]["state"]["receipts"]
        todo = receipts[len(rt.state.receipts):]
        if kind != "calendar_tour_authority" or not todo:
            out.write(json.dumps({"op": "stop", "reason": f"unsupported reference revision {seq} kind={kind}"}) + "\n")
            break
        rt.timers.clear()
        rec = {"op": "revision", "sequence": seq, "actions": [r["request"]["command"]["action"] for r in todo],
               "week": rt.cp.week.model_dump(mode="json")}
        wall, cpu = time.perf_counter(), time.process_time()
        for receipt in todo:
            result = rt.execute(receipt["request"])
            if json.loads(json.dumps(result)) != receipt["result"]:
                rec["result_mismatch"] = receipt["command_id"]
        rec["execute"] = round(time.perf_counter() - wall, 4)
        rec["execute_cpu"] = round(time.process_time() - cpu, 4)
        wall = time.perf_counter()
        saved = rt.save(rid)
        rec["save"] = round(time.perf_counter() - wall, 4)
        rec["summary_equal"] = saved["change_summary"] == summary
        if args.audit_every and (seq % args.audit_every == 0 or args.until_seq == seq):
            wall = time.perf_counter()
            rec["content_hash_equal"] = rt.compat_content_hash() == content_hash
            rec["audit"] = round(time.perf_counter() - wall, 4)
        rec["timers"] = {k: round(v, 4) for k, v in rt.timers.items()}
        rec.update(_rss())
        out.write(json.dumps(rec) + "\n")
        if rec.get("result_mismatch") or not rec["summary_equal"] or rec.get("content_hash_equal") is False:
            out.write(json.dumps({"op": "stop", "reason": "equivalence failure", "sequence": seq}) + "\n")
            raise SystemExit(2)
    out.write(json.dumps({"op": "done", "head": rt.head_id, **_rss(),
                          "store_bytes": Path(args.store).stat().st_size}) + "\n")


def _strip(value):
    """Sporting projection: every fingerprint/digest-like binding removed (K-21/K-22 differ by design)."""
    if isinstance(value, dict):
        return {k: _strip(v) for k, v in value.items()
                if "fingerprint" not in k and k not in ("root", "previous", "input")}
    if isinstance(value, list | tuple):
        return [_strip(v) for v in value]
    return value


def sporting_digest(rt, result, new_events, action):
    """Digest of what a step changed sportingly (results, new events, ranking, lifecycle)."""
    import hashlib

    body = {"result": _strip(result)}
    if new_events:
        body["events"] = [_strip(e.model_dump(mode="json")) for e in rt.cp.events[-new_events:]]
    if action in ("transition", "season-transition"):
        body["ranking"] = _strip(rt.state.rankings[-1].model_dump(mode="json"))
        life = rt.lifecycle.get(rt.cp.week.ordinal)
        body["life"] = _strip(life.model_dump(mode="json")) if life is not None else None
        body["health"] = _strip(rt.health.model_dump(mode="json")) if rt.health is not None else None
    text = json.dumps(body, sort_keys=True, separators=(",", ":"))
    digest = hashlib.sha256(text.encode()).hexdigest()[:16]
    if os.environ.get("G2_SPORT_DUMP"):  # equivalence debugging: keep the compared projection
        with open(f"{os.environ['G2_SPORT_DUMP']}-{action}-{digest}.json", "w") as out:
            out.write(json.dumps(body, sort_keys=True, indent=1))
    return digest


class _Driver:
    """One self-driven season plan over a Gen II runtime (``l2-drive``)."""

    def __init__(self, args, out):
        from beta_engine.experiment_gen2 import runtime_l5
        from beta_engine.experiment_gen2.l2 import L2Store
        from beta_engine.experiment_gen2.parallel_slots import install_from_env
        from beta_engine.experiment_gen2.runtime_l4 import runtime_class

        self.args, self.out = args, out
        self.l5 = runtime_l5.enabled()  # G2_L5=1 selects Gen II-L5 (own store format)
        self.runtime = runtime_l5.L5Runtime if self.l5 else runtime_class()  # G2_L4=1 selects Gen II-L4
        self.pool = install_from_env()  # G2_PARALLEL=N: slot matches in N worker processes
        self.store = runtime_l5.L5Store(args.store) if self.l5 else L2Store(args.store)
        self.store.slot_pool = self.pool
        t = time.perf_counter()
        self.rt = self.runtime.open(self.store, "run", "branch", semantic=True)
        self.write({"op": "open", "wall": round(time.perf_counter() - t, 4), **_rss(),
                    "counters": self.store.counters.as_dict()})
        if os.environ.get("G2_AS_HEADROOM_MB"):  # resilience test: run out of memory mid-week
            import resource

            with open("/proc/self/status") as status:
                vm = next(int(line.split()[1]) for line in status if line.startswith("VmSize:")) * 1024
            limit = vm + int(os.environ["G2_AS_HEADROOM_MB"]) * 1024 * 1024
            resource.setrlimit(resource.RLIMIT_AS, (limit, limit))
        # Continue numbering after revisions already in the store (resumed drives).
        self.counter = (self.store.revision_numbering() if self.l5 else
                        self.store.db.execute("SELECT count(*) FROM g2_revisions").fetchone()[0])
        self.sport = os.environ.get("G2_SPORT") == "1"

    def write(self, record):
        self.out.write(json.dumps(record) + "\n")

    def step(self, action, name, *, edition_id=None, data=None):
        from beta_engine.application.calendar_tour_service import CalendarTourCommand

        rt = self.rt
        view = rt.tour_view()
        cmd = CalendarTourCommand.model_validate({
            "action": action, "command_id": name, "edition_id": edition_id,
            "expected_saved_head": view["saved_head_revision_id"],
            "expected_checkpoint_fingerprint": view["checkpoint_fingerprint"],
            "expected_tour_fingerprint": view["tour_fingerprint"], "seed": 231, "operator_label": "Admin",
            "audit_reason": "Reviewed actual configured native Tour operation", "data": data or {}})
        rt.timers.clear()
        before = self._events_total()
        wall, cpu = time.perf_counter(), time.process_time()
        preview = rt.preview(cmd)[0]
        result = rt.execute({"command": cmd.model_dump(mode="json"),
                             "expected_preview_fingerprint": preview["preview_fingerprint"],
                             "explicit_confirmation": True})
        rec = {"action": action, "name": name, "execute": round(time.perf_counter() - wall, 4),
               "execute_cpu": round(time.process_time() - cpu, 4)}
        if self.sport:
            rec["sport"] = sporting_digest(rt, result, self._events_total() - before, action)
            # The production checkpoint fingerprint (L5: K-24 byte-exact) binds every event.
            rec["cp"] = getattr(rt, "cp_fp", None)
        return rec

    def _events_total(self):
        rt = self.rt
        return rt.events_total() if hasattr(rt, "events_total") else len(rt.cp.events)

    def save(self, rec):
        rt = self.rt
        self.counter += 1
        wall = time.perf_counter()
        rt.save(f"g2-drive-{self.counter:06d}")
        rec.update(save=round(time.perf_counter() - wall, 4), timers={k: round(v, 4) for k, v in rt.timers.items()},
                   week=[rt.cp.week.season_index, rt.cp.week.week], events=self._events_total(),
                   receipts=rt.receipts_total() if hasattr(rt, "receipts_total") else len(rt.state.receipts),
                   window=[len(rt.cp.events), len(rt.state.receipts), len(rt.state.editions)],
                   evicted=getattr(rt, "evicted_matches", 0), **_rss())
        self.write(rec)

    def enter_due_editions(self, week):
        rt = self.rt
        # The grouping is a function of ALL of this week's editions: a week resumed after an
        # interruption must hand out the same entrants as the uninterrupted run, so editions
        # already drawn still count when choosing groups (they are skipped below).
        week_editions = [a for a in rt.state.editions if a.edition.week == rt.cp.week]
        if not any(a.draw is None for a in week_editions):
            return
        life = rt.lifecycle[rt.cp.week.ordinal]
        players = [{"player_id": p.player_id, "age": p.age, "status": p.status} for p in life.players]
        groups = choose_entrants(players, week, len(week_editions), self.args.size) or []
        done = getattr(rt, "receipt_ids", {})  # a resumed (interrupted) week: skip steps already receipted
        for authority, ids in zip(week_editions, groups):
            if authority.draw is not None:
                continue
            eid = authority.edition.edition_id
            rec, executed = {"name": eid + ":submit"}, False
            for action in ("submit", "approve", "draw"):
                if eid + ":" + action in done:
                    continue
                data = {"player_ids": ids} if action == "submit" else None
                result = self.step(action, eid + ":" + action, edition_id=eid, data=data)
                executed = True
                if action == "submit":
                    rec.update(result)
                else:
                    rec[action] = result["execute"]
            if executed:
                rec["action"] = "entry"
                self.save(rec)

    def play_slots(self, week):
        from beta_engine.application.calendar_global_slot_service import slot_inspection

        done = getattr(self.rt, "receipt_ids", {})  # a resumed week continues the slot numbering
        for number in range(1, 60):
            name = f"s{week['season_index']}w{week['week']}-slot-{number}"
            if name in done:
                continue
            if slot_inspection(self.rt.state, self.rt.cp) is None:
                break
            self.save(self.step("next-slot", name))

    def confirm_results(self):
        rt = self.rt
        for authority in rt.state.editions:
            if authority.edition.week == rt.cp.week and authority.tournament_fingerprint and not authority.result_confirmed:
                eid = authority.edition.edition_id
                self.save(self.step("confirm-result", eid + ":confirm", edition_id=eid))

    def create_editions(self, week):
        target = {**week, "week": week["week"] + 2}
        if target["week"] > week["calendar"]["weeks_per_year"]:
            return
        existing = {a.edition.edition_id for a in self.rt.state.editions}  # a resumed (interrupted) week
        for index in range(self.args.editions):
            data = season_plan_edition(target, index, seed=1000 + week["week"] * 10 + index, size=self.args.size)
            if data["edition_id"] in existing:
                continue
            self.save(self.step("create-edition", data["edition_id"] + ":create", data=data))

    def transition(self, week):
        """Week or Season Transition; False when the production blockers refuse it."""
        season = week["week"] == week["calendar"]["weeks_per_year"]
        blockers = self.rt.transition_blockers(season=season)
        if blockers:
            self.write({"op": "stop", "reason": blockers})
            return False
        if season:
            self.save(self.step("season-transition", f"s{week['season_index']}-season-transition"))
        else:
            self.save(self.step("transition", f"s{week['season_index']}w{week['week'] + 1}"))
        return True

    def play_week(self):
        week = self.rt.cp.week.model_dump(mode="json")
        self.enter_due_editions(week)
        self.play_slots(week)
        self.confirm_results()
        self.create_editions(week)
        return week if self.transition(week) else None

    def reopen(self, week):
        self.rt.close()
        self.rt = None
        gc.collect()
        self.store.counters.__init__()
        wall = time.perf_counter()
        self.rt = self.runtime.open(self.store, "run", "branch", semantic=True)
        if self.args.trim:
            _trim()
        rt = self.rt
        self.write({"op": "reopen", "wall": round(time.perf_counter() - wall, 4),
                    "counters": self.store.counters.as_dict(), "week": week,
                    "timers": {k: round(v, 3) for k, v in rt.timers.items()},
                    "levels": getattr(rt, "levels", None), **_rss()})

    def run(self):
        args, started = self.args, time.perf_counter()
        for week_no in range(args.weeks):
            week = self.play_week()
            if week is None:
                break
            if args.trim:
                _trim()
            if os.environ.get("G2_HIST"):
                _histogram_delta(self.out, self.rt)
            if args.reopen_every and (week_no + 1) % args.reopen_every == 0:
                self.reopen(week)
        pool = self.pool
        self.write({"op": "done", "wall": round(time.perf_counter() - started, 3),
                    "head": self.rt.head_id, "root": self.rt.head_root,
                    "parallel": {**pool.stats, "workers": pool.workers} if pool else None,
                    "store_bytes": Path(args.store).stat().st_size, **_rss()})
        if pool is not None:
            pool.close()


def l5_migrate(args):
    """Start a Gen II-L5 store at the HEAD of an L2/L3/L4 store (migration boundary)."""
    from beta_engine.experiment_gen2.runtime_l5 import migrate_from_l2

    started = time.perf_counter()
    out = migrate_from_l2(args.src, args.dst, semantic=not args.no_semantic, archive_seasons=args.archive_seasons)
    print(json.dumps({"op": "migrate", "wall": round(time.perf_counter() - started, 3), **out, **_rss(),
                      "store_bytes": Path(args.dst).stat().st_size}))


def l2_drive(args):
    """Gen II-L2 plays the same season plan by itself (no reference engine).

    Self-validation: every step's checkpoint fingerprint is recomputed from
    its bytes and must equal the domain's; with --reopen-every the store is
    re-opened cold in a new runtime with the complete production sporting
    fold of HEAD (and timed as a cold open).
    """
    sys.path[:0] = [str(ROOT / "src")]
    out = open(args.log, "a", buffering=1)
    driver = _Driver(args, out)
    profiler = None
    if os.environ.get("G2_PROFILE"):
        import cProfile
        profiler = cProfile.Profile()
        profiler.enable()
    driver.run()
    if profiler is not None:
        profiler.disable()
        profiler.dump_stats(os.environ["G2_PROFILE"])


def main():
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(required=True)
    p = sub.add_parser("ref-build")
    p.add_argument("output")
    p.add_argument("--log", required=True)
    p.add_argument("--seasons", type=int, default=2)
    p.add_argument("--population", type=int, default=32)
    p.add_argument("--width", type=int, default=52, help="weeks per season (calendar width)")
    p.add_argument("--weeks", type=int)
    p.add_argument("--editions", type=int, default=2)
    p.set_defaults(fn=ref_build)
    p = sub.add_parser("l2-replay")
    p.add_argument("src")
    p.add_argument("store")
    p.add_argument("--log", required=True)
    p.add_argument("--start-seq", type=int, required=True)
    p.add_argument("--until-seq", type=int)
    p.add_argument("--audit-every", type=int, default=1)
    p.add_argument("--no-semantic", action="store_true")
    p.add_argument("--compress", action="store_true", help="create the store in the opt-in l2z (zlib) format")
    p.set_defaults(fn=l2_replay)
    p = sub.add_parser("l5-migrate")
    p.add_argument("src")
    p.add_argument("dst")
    p.add_argument("--no-semantic", action="store_true")
    p.add_argument("--archive-seasons", action="store_true", help="opt in to ordinary Season Closing archives")
    p.set_defaults(fn=l5_migrate)
    p = sub.add_parser("l2-drive")
    p.add_argument("store")
    p.add_argument("--log", required=True)
    p.add_argument("--weeks", type=int, default=52)
    p.add_argument("--editions", type=int, default=2)
    p.add_argument("--reopen-every", type=int, default=0)
    p.add_argument("--trim", action="store_true", help="malloc_trim after every week and reopen")
    p.add_argument("--size", type=int, default=4, help="main draw size of every edition (4, 8, 16, ...)")
    p.set_defaults(fn=l2_drive)
    args = parser.parse_args()
    args.fn(args)


if __name__ == "__main__":
    main()
