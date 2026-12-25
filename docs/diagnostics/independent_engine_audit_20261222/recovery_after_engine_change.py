"""What happens to unsaved steps when the engine changes between two starts?

    recovery_after_engine_change.py 1          one unsaved slot, changed engine
    recovery_after_engine_change.py 2          two unsaved slots, changed engine
    recovery_after_engine_change.py 1 --same   control: the same engine starts again

A real managed server is killed with unsaved slots and started again from a copy of src
with one changed match constant. Seen on 84ddcd2d7: one changed slot is reported as
verified and can be saved although its fingerprint differs. With two slots every Tour
route answers 409, Save and Restore included.
"""

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

from common import changed_engine
from tests.api.test_gen2_managed_profiles import _operate, _save
from tests.support.gen2_managed import call, create, route, serve_managed
from tests.support.gen2_native_qmain import published_professionals

CHANGE = {"beta_engine/domain/matches/match_engine.py": [(
    "adjusted_probability += consistency_delta * 0.06",
    "adjusted_probability += consistency_delta * 0.09 + 0.01",
)]}
SHOW_RECOVERY = "import sys; from common import opened\nwith opened(sys.argv[1]) as (_, rt): print(rt.recovery)"


def play(root, slots):
    """Create a small ranked tournament and leave `slots` played slots unsaved."""
    with serve_managed(root) as (client, _, server):
        profiles = call(client, "GET", "/admin/gen2/capabilities", 200).json()["profiles"]
        profile = next(p for p in profiles if p["id"] == "synthetic-w52-two-round-q-v1")
        url = route(create(client, "Recovery probe", profile["id"], "recovery-probe"), "calendar-tour")
        _operate(client, url, "w2", "transition")
        entrants = published_professionals(_save(client, url))[:profile["entry_count"]]
        _operate(client, url, "edition", "create-edition", data={
            "schema_version": profile["adoption_schema"], "edition_id": profile["edition_id"], "player_ids": entrants,
        })
        _save(client, url)
        for week in (3, 4):
            _operate(client, url, f"w{week}", "transition")
            _save(client, url)
        for slot in range(1, slots + 1):
            _operate(client, url, f"slot-{slot}", "next-slot")
        view = call(client, "GET", url, 200).json()
        server.kill()
        server.wait(timeout=10)
    return url, view


def main():
    slots, same = int(sys.argv[1]), "--same" in sys.argv
    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder) / "careers"
        url, before = play(root, slots)
        print("before the kill:", before["tour_fingerprint"][:16], "| unsaved slots:", slots)
        if not same:
            os.environ["PYTHONPATH"] = os.pathsep.join([str(changed_engine(folder, CHANGE)), "."])
        database = next(root.glob("runs/*/career.sqlite"))
        with serve_managed(root) as (client, _, _server):
            answer = client.get(url)
            if answer.status_code == 200:
                view = answer.json()
                print("after the start:", view["tour_fingerprint"][:16], "|", json.dumps(view["draft_recovery"]["status"]))
                print("Save accepted:", _save(client, url)["saved"])
                return
            head = before["saved_head_revision_id"]
            for method, suffix in (("GET", ""), ("GET", "/saved-revisions"), ("GET", "/opening-status"),
                                   ("GET", f"/saved-revisions/{head}/ranking"), ("POST", "/save"), ("POST", "/preview"),
                                   ("POST", f"/saved-revisions/{head}/restore")):
                reply = client.request(method, url + suffix, json_data={} if method == "POST" else None, headers={
                    "Accept": "application/json", "Origin": client.base_url, "X-Squash-Gen2-Intent": "managed-v1"})
                print(f"{method:4} {suffix.replace(head, '<head>') or '/':34} {reply.status_code}")
        path = os.pathsep.join([str(Path(__file__).parent), os.environ["PYTHONPATH"]])
        shown = subprocess.run([sys.executable, "-c", SHOW_RECOVERY, str(database)], check=False, text=True,
                               capture_output=True, env={**os.environ, "PYTHONPATH": path})
        print("runtime reason:", shown.stdout.strip() or shown.stderr.strip()[-300:])


if __name__ == "__main__":
    main()
