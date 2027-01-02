"""Play a career through the Admin over HTTP as a player clicks it: preview, execute, page, save, page.

    PYTHONPATH=src:. SQUASH_GEN2_PROFILE=fast python tools/gen2_phase2/player_season.py \\
        career.sqlite RUN_ID BRANCH_ID LAST_WEEK_ORDINAL log.jsonl

It writes to the career, so use a copy. The log has one row per action with its
five times and the fingerprints after Save. At the end the career is closed and
opened again. ``--compare a.jsonl b.jsonl`` prints the totals and compares every
fingerprint. Run each version alone on the machine and in both orders (ABBA).

``PAUSE=1,0.5,1`` waits so many seconds after the Preview, after the Execute and after
the Save, as somebody who reads the page. These pauses are not in the times.
``START=100000`` numbers commands and Saves from there, for a career that already holds ``c0``, ``c1`` ...
"""

import itertools
import json
import os
import sys
import time
import types

STEPS = ("preview", "execute", "page_after_execute", "save", "page_after_save")
PAUSES = [float(part) for part in os.environ.get("PAUSE", "0,0,0").split(",")]
START = int(os.environ.get("START", "0"))


def _action(view, index, week, runtime, last_week):
    """What the page offers next, or None when the last week is complete."""
    due, slot = view.get("pending_auto_entry"), view["next_slot"]
    if due:
        return {"action": "resolve-live-entry", "command_id": due["command_id"],
                "data": due["data"] if "data" in due else due["command_data"]}
    if slot and any(not match["completed"] for match in slot["matches"]):
        return {"action": "next-slot", "command_id": f"c{index}"}
    for row in view["state"]["editions"]:
        if row.get("draw") and row["edition"]["week"] == week and not row["result_confirmed"]:
            return {"action": "confirm-result", "command_id": f"k{index}",
                    "edition_id": row["edition"]["edition_id"]}
    if runtime.signed.week.ordinal >= last_week:
        return None
    season_ends = "season_transition_required" in view["transition_blockers"]
    return {"action": "season-transition" if season_ends else "transition", "command_id": f"t{index}"}


class Player:
    def __init__(self, client, app, base):
        self.client, self.app, self.base = client, app, base

    def call(self, method, path="", **kwargs):
        started = time.perf_counter()
        response = getattr(self.client, method)(self.base + path, **kwargs)
        elapsed = time.perf_counter() - started
        if response.status_code >= 300:
            raise SystemExit(f"{method} {path}: {response.status_code} {response.text[:800]}")
        return response.json(), elapsed

    def step(self, action):
        """``(next page, the five times)`` of one confirmed and saved action."""
        runtime = self.app.state.gen2
        command = {
            "expected_saved_head": runtime.head_id, "expected_checkpoint_fingerprint": runtime.cp_fp,
            "expected_tour_fingerprint": runtime.tour_fingerprint,
            "operator_label": "lab", "audit_reason": "lab", **action,
        }
        preview, t_preview = self.call("post", "/preview", json=command)
        time.sleep(PAUSES[0])
        _, t_execute = self.call("post", "/execute", json={
            "command": command, "expected_preview_fingerprint": preview["preview_fingerprint"],
            "explicit_confirmation": True})
        _, t_draft = self.call("get")
        time.sleep(PAUSES[1])
        _, t_save = self.call("post", "/save", json={
            "expected_draft_version": runtime.draft_version,
            "expected_calendar_tour_fingerprint": runtime.tour_fingerprint})
        view, t_saved = self.call("get")
        time.sleep(PAUSES[2])
        return view, [round(t, 4) for t in (t_preview, t_execute, t_draft, t_save, t_saved)]


def _session(database, run_id, branch_id, last_week, put, *, play):
    from fastapi.testclient import TestClient

    from beta_engine.api.gen2_admin import create_gen2_admin_app

    started = time.perf_counter()
    app = create_gen2_admin_app(database, run_id, branch_id)
    with TestClient(app) as client:
        player = Player(client, app, f"/admin/runs/{run_id}/branches/{branch_id}/calendar-tour")
        view, _ = player.call("get")
        put(kind="open" if play else "reopen", s=round(time.perf_counter() - started, 3))
        for index in itertools.count(START) if play else ():
            runtime = app.state.gen2
            action = _action(view, index, view["state"]["week"], runtime, last_week)
            if action is None:
                break
            view, times = player.step(action)
            put(kind="step", week=runtime.signed.week.ordinal, action=action["action"],
                stage=(action.get("data") or {}).get("stage"), t=times,
                root=[runtime.head_root, runtime.cp_fp, runtime.tour_fingerprint])


def play(database, run_id, branch_id, last_week, log):
    import beta_engine.api.gen2_admin as admin
    from beta_engine.experiment_gen2.internal import configure_internal_runtime

    configure_internal_runtime()
    # Save names every revision with a random uuid4, and that name enters all later fingerprints.
    names = itertools.count(START + 1)
    admin.uuid4 = lambda: types.SimpleNamespace(hex=f"{next(names):032x}")
    with open(log, "w", encoding="utf-8") as stream:
        def put(**row):
            stream.write(json.dumps(row) + "\n")
            stream.flush()

        for playing in (True, False):
            _session(database, run_id, branch_id, last_week, put, play=playing)


def summary(rows):
    steps = [row for row in rows if row["kind"] == "step"]
    totals = {name: round(sum(row["t"][i] for row in steps), 1) for i, name in enumerate(STEPS)}
    by_action = {}
    for row in steps:
        name = ":".join(filter(None, (row["action"], row["stage"])))
        count, commands, pages = by_action.get(name, (0, 0, 0))
        t = row["t"]
        by_action[name] = count + 1, commands + t[0] + t[1] + t[3], pages + t[2] + t[4]
    clicks = sorted(sum(row["t"]) for row in steps)
    return {
        "steps": len(steps), "all": round(sum(totals.values()), 1), **totals,
        "open": [row["s"] for row in rows if row["kind"] in ("open", "reopen")],
        "action_median": round(clicks[len(clicks) // 2], 2), "action_p90": round(clicks[int(len(clicks) * 0.9)], 2),
        "by_action": {name: [n, round(a, 1), round(b, 1)] for name, (n, a, b) in by_action.items()},
    }


def compare(*logs):
    first = None
    for log in logs:
        with open(log, encoding="utf-8") as stream:
            rows = [json.loads(line) for line in stream]
        roots = [(row["action"], row["root"]) for row in rows if row["kind"] == "step"]
        first = first or roots
        different = sum(a != b for a, b in itertools.zip_longest(first, roots))
        print(json.dumps({"log": log, "steps_different_from_first": different, **summary(rows)}))


if __name__ == "__main__":
    if sys.argv[1] == "--compare":
        compare(*sys.argv[2:])
    else:
        play(*sys.argv[1:4], int(sys.argv[4]), sys.argv[5])
