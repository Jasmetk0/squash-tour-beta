"""End the program hard, again and again, in the middle of a played career, and compare what is left.

    PYTHONPATH=src:. PYTHONHASHSEED=0 SQUASH_GEN2_PROFILE=fast PAUSE=0.3,0.2,0.2 \\
        python tools/gen2_phase2/crash_season.py career.sqlite RUN_ID BRANCH_ID LAST_WEEK_ORDINAL \\
        reference.jsonl log.jsonl 3:any 1:save 2:execute 1:preview

It writes to the career, so use a copy. ``reference.jsonl`` is the log of one undisturbed
``player_season.py`` from the same career with the same options. Every ``SECONDS:PHASE`` is one life of
the program: it opens the career, saves what the last life had executed but not saved, plays on, and ends
itself with SIGKILL ``SECONDS`` after the opening, at a random moment (``any``) or inside the next such
request. With ``child`` the program lives on and loses one random helper process every ``SECONDS``, also
while it opens; ``LAST_STEP=60`` ends it after so many steps. Every Save has to give the fingerprints of
the reference, and no process may outlive the program. Linux only.
"""

import itertools
import json
import os
import random
import signal
import subprocess
import sys
import threading
import time
import types
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import player_season  # noqa: E402

WITHIN = {"save": 0.05, "execute": 0.3, "preview": 0.4}  # about as long as the request itself


def _processes():
    """``(pid, parent, session, command)`` of everything that still runs."""
    for name in filter(str.isdigit, os.listdir("/proc")):
        try:
            state, parent, _, session = Path(f"/proc/{name}/stat").read_text().rsplit(")", 1)[1].split()[:4]
            command = Path(f"/proc/{name}/cmdline").read_text()
        except OSError:
            continue
        if state != "Z":
            yield int(name), int(parent), int(session), command


def _hunt(seconds, chance, killed):
    while True:
        time.sleep(chance.random() * seconds)
        helpers = [pid for pid, parent, _, command in _processes()
                   if parent == os.getpid() and "resource_tracker" not in command]
        if helpers:
            try:
                os.kill(chance.choice(helpers), signal.SIGKILL)
                killed.append(1)
            except ProcessLookupError:
                pass


def live(database, run_id, branch_id, last_week, reference, log, job, number):
    """One life; returns only when the career is played to its end."""
    from fastapi.testclient import TestClient

    import beta_engine.api.gen2_admin as admin
    from beta_engine.experiment_gen2.internal import configure_internal_runtime

    configure_internal_runtime()
    seconds, phase = job.split(":")
    chance, killed, last_step = random.Random(number), [], int(os.environ.get("LAST_STEP", "1000000"))
    wanted = [row["root"] for row in map(json.loads, open(reference, encoding="utf-8")) if row["kind"] == "step"]
    stream = open(log, "a", encoding="utf-8")

    def put(**row):
        stream.write(json.dumps(row) + "\n")
        stream.flush()

    def state():
        runtime = app.state.gen2
        return [runtime.head_root, runtime.cp_fp, runtime.tour_fingerprint]

    def die():
        os.kill(os.getpid(), signal.SIGKILL)

    if phase == "child":
        threading.Thread(target=_hunt, args=(float(seconds), chance, killed), daemon=True).start()
    started = time.perf_counter()
    app = admin.create_gen2_admin_app(database, run_id, branch_id)
    with TestClient(app) as client:
        player = player_season.Player(client, app, f"/admin/runs/{run_id}/branches/{branch_id}/calendar-tour")
        view, _ = player.call("get")
        now, draft = state(), app.state.gen2.draft_version
        saved = next((i for i, row in enumerate(wanted, 1) if row[0] == now[0]), 0)
        expected = wanted[saved] if draft else wanted[saved - 1] if saved else now
        put(kind="open", s=round(time.perf_counter() - started, 1), saved=saved, draft=draft,
            killed=len(killed), ok=now[1:] == expected[1:], state=[part[:12] for part in now])
        names = itertools.count(saved + 1)  # as player_season.py names the revisions
        admin.uuid4 = lambda: types.SimpleNamespace(hex=f"{next(names):032x}")
        armed = time.perf_counter() + float(seconds)
        if phase == "any":
            threading.Timer(float(seconds) + chance.random() * 3, die).start()
        request = player.call

        def call(method, path="", **kwargs):
            if path == "/" + phase and time.perf_counter() > armed:
                threading.Timer(chance.random() * WITHIN[phase], die).start()
            return request(method, path, **kwargs)

        player.call = call
        if draft:
            player.call("post", "/save", json={
                "expected_draft_version": draft,
                "expected_calendar_tour_fingerprint": app.state.gen2.tour_fingerprint})
            view, _ = player.call("get")
            put(kind="finish", i=saved, ok=state() == wanted[saved])
            saved += 1
        for index in itertools.count(saved):
            action = player_season._action(view, index, view["state"]["week"], app.state.gen2, last_week)
            if action is None or index >= last_step:
                break
            view, times = player.step(action)
            put(kind="step", i=index, ok=state() == wanted[index], killed=len(killed), t=round(sum(times), 2))


def _left(session):
    """Seconds until the last process of a dead program ended, None when one still runs after 30."""
    started = time.monotonic()
    while any(row[2] == session for row in _processes()):
        if time.monotonic() - started > 30:
            return None
        time.sleep(0.1)
    return round(time.monotonic() - started, 1)


def main(arguments):
    log = arguments[5]
    for number, job in enumerate(arguments[6:], 1):
        child = subprocess.Popen([sys.executable, __file__, "--life", *arguments[:6], job, str(number)],
                                 start_new_session=True)
        code = child.wait()
        with open(log, "a", encoding="utf-8") as stream:
            stream.write(json.dumps({"kind": "died", "job": job, "code": code, "left_s": _left(child.pid)}) + "\n")
        if code not in (0, -signal.SIGKILL):
            raise SystemExit(f"life {number} ({job}) failed with {code}")
    rows = [json.loads(line) for line in open(log, encoding="utf-8")]
    bad = [row for row in rows if row.get("ok") is False or row.get("left_s", 0) is None]
    print(json.dumps({
        "lives": sum(row["kind"] == "died" for row in rows),
        "killed": sum(row.get("code") == -signal.SIGKILL for row in rows),
        "drafts_found": sum(row["kind"] == "open" and row["draft"] > 0 for row in rows),
        "saves": sum(row["kind"] in ("step", "finish") for row in rows), "bad": bad}))
    return bool(bad)


if __name__ == "__main__":
    if sys.argv[1] == "--life":
        database, run, branch, last, reference, log, job, number = sys.argv[2:]
        live(database, run, branch, int(last), reference, log, job, int(number))
    else:
        sys.exit(main(sys.argv[1:]))
