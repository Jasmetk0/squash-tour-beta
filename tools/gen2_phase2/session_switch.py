"""Play weeks in the managed Admin, then create a Fork, change the Branch and restore, all in ONE session.

    python tools/gen2_phase2/session_switch.py ROOT RUN BRANCH LAST_WEEK_ORDINAL LOG [PLAY_ON_TO]

ROOT is a COPY of a managed folder: this plays on, creates a Branch and restores an
older position. ``branch_switch.py`` times the same changes right after a start.
After a season in one session the simulating process holds much more memory. With
PLAY_ON_TO the first Branch is then played on to that week, still in the same session.
"""
import itertools
import json
import sys
import time
import types
import uuid
import weakref
from pathlib import Path

SNAPSHOT, PORT = "X-Gen2-Managed-Snapshot", 8123


def main():
    root, run, parent, last_week, log, *play_on = sys.argv[1:]
    from fastapi.testclient import TestClient
    from starlette.datastructures import State

    from beta_engine.api import gen2_admin
    from beta_engine.api.gen2_managed_admin import create_managed_admin_app
    from beta_engine.experiment_gen2.inspection_budget import resident_mib
    from beta_engine.experiment_gen2.internal import configure_internal_runtime
    sys.path.insert(0, str(Path(__file__).parent))  # also from a tree without this folder
    from player_season import _action

    configure_internal_runtime()
    names = itertools.count(16**8)  # not a name that the career may already hold
    gen2_admin.uuid4 = lambda: types.SimpleNamespace(hex=f"{next(names):032x}")
    current, assign = {}, State.__setattr__

    def seen(self, name, value):
        assign(self, name, value)
        if name == "gen2" and value is not None:
            current["runtime"] = weakref.ref(value)  # never keep a career that was left

    State.__setattr__ = seen
    app, position = create_managed_admin_app(Path(root), port=PORT), {}
    origin = f"http://127.0.0.1:{PORT}"
    with TestClient(app, base_url=origin) as client, open(log, "w", encoding="utf-8") as stream:
        def put(**row):
            stream.write(json.dumps({**row, "mib": resident_mib()}) + "\n")
            stream.flush()

        def call(branch, path="", body=None, *, label=None):
            headers = {SNAPSHOT: position[branch], "Origin": origin, "X-Squash-Gen2-Intent": "managed-v1"} if body else {}
            url = f"/admin/gen2/runs/{run}/branches/{branch}/calendar-tour{path}"
            started = time.perf_counter()
            answer = client.post(url, headers=headers, json=body) if body else client.get(url)
            seconds = round(time.perf_counter() - started, 3)
            if answer.status_code >= 300:
                raise SystemExit(f"{url}: {answer.status_code} {answer.text[:800]}")
            position[branch] = answer.headers.get(SNAPSHOT) or position.get(branch)
            if label:
                put(kind="switch", label=label, s=seconds)
            return answer.json(), seconds

        call(parent, "/opening-status", label="first open")
        indices = itertools.count(100_000)  # the career may already hold c0, c1, ...

        def play(view, last_week):
            for index in indices:
                runtime = current["runtime"]()
                action = _action(view, index, view["state"]["week"], runtime, int(last_week))
                if action is None:
                    break
                command = {
                    "expected_saved_head": runtime.head_id, "expected_checkpoint_fingerprint": runtime.cp_fp,
                    "expected_tour_fingerprint": runtime.tour_fingerprint,
                    "operator_label": "lab", "audit_reason": "lab", **action}
                proof, a = call(parent, "/preview", command)
                _, b = call(parent, "/execute", {
                    "command": command, "expected_preview_fingerprint": proof["preview_fingerprint"],
                    "explicit_confirmation": True})
                _, c = call(parent)
                _, d = call(parent, "/save", {
                    "expected_draft_version": runtime.draft_version,
                    "expected_calendar_tour_fingerprint": runtime.tour_fingerprint})
                view, e = call(parent)
                put(kind="step", week=runtime.signed.week.ordinal, action=action["action"],
                    stage=(action.get("data") or {}).get("stage"), t=[a, b, c, d, e],
                    root=[runtime.head_root, runtime.cp_fp, runtime.tour_fingerprint])

        play(call(parent, label="page")[0], last_week)
        listing, _ = call(parent, "/saved-revisions")
        rows = sorted(next(v for v in listing.values() if isinstance(v, list)), key=lambda row: row["sequence"])
        target = rows[-4]["revision_id"]
        command = {"command_id": f"c{uuid.uuid4().hex[:12]}", "display_name": "Measured", "target_revision_id": target}
        proof, _ = call(parent, "/fork/preview", command, label="review the Fork")
        child = call(parent, "/fork/execute", {
            "command": command, "expected_preview_fingerprint": proof["preview_fingerprint"],
            "explicit_confirmation": True}, label="create the Fork")[0]["branch_id"]
        for branch, label in ((child, "open the Fork"), (parent, "back"), (child, "the Fork again"),
                              (parent, "back again")):
            left = current["runtime"]
            call(branch, "/opening-status", label=label)
            call(branch, label="  its page")
            put(kind="left", freed=left() is None)
        review = call(parent, f"/saved-revisions/{target}/restore-preflight", label="review the Restore")[0]["review"]
        call(parent, f"/saved-revisions/{target}/restore", {**review, "explicit_confirmation": True}, label="Restore")
        view, _ = call(parent, label="  its page")
        if play_on:
            play(view, play_on[0])


if __name__ == "__main__":
    main()
