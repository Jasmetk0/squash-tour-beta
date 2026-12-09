#!/usr/bin/env python3
"""EXPERIMENT Gen II-L3: native Full Simulation task + a scripted operator.

    experiment_gen2_fullsim.py run STORE.l2 --log L.jsonl --task T --weeks N
        [--editions 2] [--size 4] [--seed 7] [--pause-after K] [--trim]

The TASK (``beta_engine.experiment_gen2.fullsim``) decides and executes only
ordinary sporting children with the production decision function. The
OPERATOR in this script is the benchmark's stand-in for the human in Run
Admin: it creates the planned editions, submits/approves/draws Entry,
confirms results, approves the exact Season Transition review and performs
every explicit Save the task asks for. Both are logged separately.

Re-running the same command after a crash (``G2_CRASH=<point>``,
``G2_CRASH_SKIP=n``) re-opens the store (recovering the authenticated draft
journal) and continues the SAME task id; ``--target`` is frozen in the task.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts")]

from experiment_gen2_season import _rss, _trim, choose_entrants, season_plan_edition  # noqa: E402


def run(args):
    from beta_engine.application.calendar_tour_service import CalendarTourCommand
    from beta_engine.experiment_gen2.fullsim import G2FullSimulation, command_for
    from beta_engine.experiment_gen2.l2 import L2Store
    from beta_engine.experiment_gen2.runtime_l4 import runtime_class

    Runtime = runtime_class()  # G2_L4=1 selects Gen II-L4

    out = open(args.log, "a", buffering=1)
    store = L2Store(args.store)
    wall = time.perf_counter()
    rt = Runtime.open(store, "run", "branch", semantic=True, pointer=args.pointer)
    out.write(json.dumps({"op": "open", "wall": round(time.perf_counter() - wall, 4),
                          "recovery": rt.recovery, **_rss()}) + "\n")
    # Revision ids are per Branch pointer, so equal work on equal pointers is comparable.
    counter = [store.db.execute("SELECT count(*) FROM g2_revisions WHERE run_id='run' AND branch_id=?",
                                (rt.pointer_id,)).fetchone()[0]]
    try:
        task = G2FullSimulation.load(rt, args.task)
        out.write(json.dumps({"op": "resume", "task": args.task, "children": len(task.payload["children"]),
                              "pending_child": task.payload["pending_child"] is not None}) + "\n")
    except KeyError:
        week = rt.cp.week
        clock = rt.clock
        target = clock.position_at_ordinal(week.ordinal + args.weeks)
        target_week = {"season_index": target.season_index, "week": target.season_week}
        task = G2FullSimulation.start(rt, command_for(rt, command_id=args.task, seed=args.seed,
                                                      target_week=target_week))
        out.write(json.dumps({"op": "start", "task": args.task, "target_week": target_week}) + "\n")

    def operator(action, name, *, edition_id=None, data=None):
        view = rt.tour_view()
        cmd = CalendarTourCommand.model_validate({
            "action": action, "command_id": name, "edition_id": edition_id,
            "expected_saved_head": view["saved_head_revision_id"],
            "expected_checkpoint_fingerprint": view["checkpoint_fingerprint"],
            "expected_tour_fingerprint": view["tour_fingerprint"], "seed": 231, "operator_label": "Admin",
            "audit_reason": "Reviewed actual configured native Tour operation", "data": data or {}})
        preview = rt.preview(cmd)[0]
        rt.execute({"command": cmd.model_dump(mode="json"),
                    "expected_preview_fingerprint": preview["preview_fingerprint"], "explicit_confirmation": True})

    def save(kind, started, **extra):
        counter[0] += 1
        t = time.perf_counter()
        rt.save(f"{rt.pointer_id}-fs-{counter[0]:06d}")
        rec = {"actor": "operator", "kind": kind, "work": round(t - started, 4),
               "save": round(time.perf_counter() - t, 4), "week": [rt.cp.week.season_index, rt.cp.week.week],
               "events": len(rt.cp.events), "evicted": getattr(rt, "evicted_matches", 0), **extra, **_rss()}
        out.write(json.dumps(rec) + "\n")

    started = time.perf_counter()
    children, paused_once = 0, False
    last_week = None
    while True:
        week = rt.cp.week.model_dump(mode="json")
        if task.payload["pending_child"] is None and week != last_week:
            last_week = week
            target = {**week, "week": week["week"] + 2}
            existing = {a.edition.edition_id for a in rt.state.editions}
            if target["week"] <= week["calendar"]["weeks_per_year"]:
                t = time.perf_counter()
                made = 0
                for index in range(args.editions):
                    data = season_plan_edition(target, index, seed=1000 + week["week"] * 10 + index, size=args.size)
                    if data["edition_id"] not in existing:
                        operator("create-edition", data["edition_id"] + ":create", data=data)
                        made += 1
                if made:
                    save("create-editions", t, editions=made)
            if args.trim:
                _trim()
        t = time.perf_counter()
        progress = task.step()
        state = progress["checkpoint"]
        if state == "native_manual_save_required" and rt.pending and task.payload["children"]:
            last = task.payload["children"][-1]["request"]["command"]
            children += 1
            save("save-after-child", t, child=last["action"], child_index=len(task.payload["children"]) - 1)
            if args.pause_after and children == args.pause_after and not paused_once:
                paused_once = True
                out.write(json.dumps({"op": "control", **task.control("pause", "pause-1")}) + "\n")
                out.write(json.dumps({"op": "step-while-paused", "checkpoint": task.step()["checkpoint"]}) + "\n")
                out.write(json.dumps({"op": "control", **task.control("resume", "resume-1")}) + "\n")
            continue
        if state == "native_manual_save_required":
            save("save", t)
            continue
        if state == "native_entry_review_required":
            # The task names the first blocking edition; the operator reviews the
            # whole week's Entry at once (disjoint fields, as in l2-drive).
            blocked = [b.split(":", 1)[1] for b in progress["blockers"] if b.startswith("entry_draw_required:")]
            due = [a.edition.edition_id for a in rt.state.editions
                   if a.edition.week == rt.cp.week and a.draw is None]
            if not blocked or not set(blocked) <= set(due):
                out.write(json.dumps({"op": "stop", "progress": progress}) + "\n")
                break
            life = rt.lifecycle[rt.cp.week.ordinal]
            players = [{"player_id": p.player_id, "age": p.age, "status": p.status} for p in life.players]
            groups = choose_entrants(players, week, len(due), args.size)
            if groups is None:
                out.write(json.dumps({"op": "stop", "reason": "not enough eligible players"}) + "\n")
                break
            for eid, ids in zip(due, groups):
                operator("submit", eid + ":submit", edition_id=eid, data={"player_ids": ids})
                operator("approve", eid + ":approve", edition_id=eid)
                operator("draw", eid + ":draw", edition_id=eid)
            save("entry", t, editions=len(due))
            continue
        if state == "native_result_review_required":
            for blocker in progress["blockers"]:
                eid = blocker.split(":", 1)[1]
                operator("confirm-result", eid + ":confirm", edition_id=eid)
            save("confirm", t)
            continue
        if state == "native_season_transition_review_required":
            review = task.season_review()
            task.approve_season_transition({"review_fingerprint": review["review_fingerprint"],
                                            "explicit_confirmation": True, "operator_label": "Admin",
                                            "audit_reason": "Reviewed exact Season Transition"})
            out.write(json.dumps({"actor": "operator", "kind": "approve-season-transition",
                                  "work": round(time.perf_counter() - t, 4)}) + "\n")
            continue
        out.write(json.dumps({"op": "end", "checkpoint": state, "progress": {k: progress[k] for k in ("current_week", "blockers")},
                              "children": len(task.payload["children"]), "status": task.status,
                              "wall": round(time.perf_counter() - started, 3)}) + "\n")
        break
    final = {"op": "final", "checkpoint_fingerprint": rt.cp_fp, "tour_fingerprint": rt.tour_fingerprint,
             "head": rt.head_id, "head_root": rt.head_root, "week": rt.cp.week.model_dump(mode="json")}
    if args.content_hash:
        final["content_hash"] = rt.compat_content_hash()
    out.write(json.dumps({**final, "store_bytes": Path(args.store).stat().st_size, **_rss()}) + "\n")
    rt.close()
    store.close()


def main():
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(required=True)
    p = sub.add_parser("run")
    p.add_argument("store")
    p.add_argument("--log", required=True)
    p.add_argument("--task", required=True)
    p.add_argument("--weeks", type=int, default=4)
    p.add_argument("--editions", type=int, default=2)
    p.add_argument("--size", type=int, default=4)
    p.add_argument("--seed", type=int, default=7)
    p.add_argument("--pause-after", type=int, default=0)
    p.add_argument("--content-hash", action="store_true")
    p.add_argument("--trim", action="store_true")
    p.add_argument("--pointer", default=None, help="ledger Branch pointer (a Gen II fork); default: the Branch")
    p.set_defaults(fn=run)
    args = parser.parse_args()
    args.fn(args)


if __name__ == "__main__":
    main()
