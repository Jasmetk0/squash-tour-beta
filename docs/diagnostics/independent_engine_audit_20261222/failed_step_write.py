"""Does a tour career stay exact when the database refuses to store one step?

    failed_step_write.py              the engine as it is
    failed_step_write.py --with-fix   a temporary copy with the proposed two-part fix

Another connection holds the write lock while the Admin submits four applications to a
ranked tournament. The user then repeats the command, or submits four other players.

Seen on 84ddcd2d7: both later commands and Save succeed, but the Saved revision holds
0 applications instead of 4, or 8 instead of 4. The full audit rejects both careers.
With the proposed fix every case stores 4 applications and passes the audit.
"""

import json
import os
import sqlite3
import subprocess
import sys
import tempfile
import zlib
from contextlib import closing
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import ProxyHandler, Request, build_opener

from common import changed_engine
from tests.support.gen2_native import NativeScenario, RankedMain

PARTS = {"tournament_application_submissions": "submissions", "player_tour_entry_triggers": "triggers"}
SCENARIO = NativeScenario(main=RankedMain())
EDITION = SCENARIO.main.edition_id
FIX = {
    # Remember a part as seen only when it already equals the accepted text.
    "beta_engine/experiment_gen2/runtime_l5.py": [(
        '                    change[name] = {"text": text}\n                self._mirror_seen[name] = value\n',
        ('                    change[name] = {"text": text}\n'
         "                else:\n                    self._mirror_seen[name] = value\n"),
    )],
    # Forget the rows of a step that was never stored.
    "beta_engine/experiment_gen2/runtime_l2.py": [(
        ('            with self._timed("journal"):\n'
         '                self._journal(request.model_dump(mode="json"), change)\n'),
        ('            with self._timed("journal"):\n'
         "                try:\n"
         '                    self._journal(request.model_dump(mode="json"), change)\n'
         "                except BaseException:\n"
         "                    self.mirror.session.rollback()\n"
         "                    raise\n"),
    )],
}


def post(url, body):
    """Return the HTTP status only; the shared test helper would raise on 500."""
    headers = {"Content-Type": "application/json", "Origin": "/".join(url.split("/")[:3])}
    request = Request(url, method="POST", data=json.dumps(body).encode(), headers=headers)
    try:
        with build_opener(ProxyHandler({})).open(request, timeout=100) as response:
            return response.status
    except HTTPError as error:
        return error.code


def saved_rows(database):
    """Count the rows of both parts as the newest Saved revision sees them."""
    with closing(sqlite3.connect(f"file:{database}?mode=ro", uri=True)) as db:
        headers = sorted((json.loads(text) for (text,) in db.execute("SELECT header FROM l5_revisions")),
                         key=lambda header: header["sequence"])
        counts = {}
        for part, field in PARTS.items():
            digest = [h["components"][part] for h in headers if part in h["components"]][-1]
            (body,) = db.execute("SELECT body FROM l5_blobs WHERE digest = ?", (digest,)).fetchone()
            counts[field] = len(json.loads(zlib.decompress(body))[field])
    return counts


def play(folder, case, *, refuse, other_players=False):
    career = SCENARIO.create(Path(folder) / f"{case.replace(' ', '-')}.sqlite")
    with career.serve() as tour:
        tour.step("create-edition", "schedule", data=SCENARIO.main.document(SCENARIO.calendar)["entities"][0]["payload"])
        tour.save()
        for week in (2, 3):
            tour.step("transition", f"week-{week}")
            tour.save()
        players = [player["player_id"] for player in tour.view()["players"]]
        first = tour.review("submit", "submit", edition_id=EDITION, data={"player_ids": players[:4]})
        statuses = []
        if refuse:
            with closing(sqlite3.connect(career.database, isolation_level=None)) as other:
                other.execute("BEGIN IMMEDIATE")
                statuses.append(post(tour.url + "/execute", first))
                other.execute("ROLLBACK")
        if other_players:
            first = tour.review("submit", "submit-others", edition_id=EDITION, data={"player_ids": players[4:8]})
        statuses.append(post(tour.url + "/execute", first))
        tour.save()
    audit = subprocess.run([sys.executable, "-m", "beta_engine.experiment_gen2.internal", "audit",
                            str(career.database), *career.owner()], check=False, capture_output=True, text=True)
    reason = "passed" if audit.returncode == 0 else "failed: " + audit.stderr.strip().splitlines()[-1].split(" differs: ")[-1]
    print(f"{case}: HTTP {statuses}, Save accepted, stored {saved_rows(career.database)}, full audit {reason}")


def main():
    with tempfile.TemporaryDirectory() as folder:
        if "--with-fix" in sys.argv:
            os.environ["PYTHONPATH"] = os.pathsep.join([str(changed_engine(folder, FIX)), "."])
        play(folder, "control", refuse=False)
        play(folder, "refused, then the same command", refuse=True)
        play(folder, "refused, then other players", refuse=True, other_players=True)


if __name__ == "__main__":
    main()
