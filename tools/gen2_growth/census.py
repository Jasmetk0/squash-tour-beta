"""Count what a closed career stores, by season and by kind of text.

    python -m tools.gen2_growth.census CAREER.sqlite --output census.json [--processes 4]

Works read-only on a closed copy. Every stored text is inflated once and only its
length and its kind are kept. A text belongs to the revision whose Save wrote it:
Save appends its texts and ends with the step of its own command, so the row
number of that step closes the revision. Counts and sizes only, never contents.
"""

import argparse
import json
import multiprocessing
import sqlite3
import zlib
from collections import Counter, defaultdict
from contextlib import closing
from pathlib import Path

WEEKS = 61
# The first member of a canonical text names its kind. Texts of the same first
# member are told apart by their own schema_version.
KINDS = {
    "accepted": "match slot", "advance": "sporting week", "closed": "summary of closed history",
    "command_id": "command receipt", "command": "command", "elements": "segment", "bloom": "segment page",
    "frame": "manifest", "kind": "manifest", "calendar": "closed ranking results", "admin_edits": "health state",
    "ages": "week transition", "created_command_id": "edition authority",
}
SECOND = {"players": "lifecycle state", "input_fingerprint": "official ranking"}


def kind_of(raw):
    first = raw[2:raw.find(b'"', 2)].decode()
    if first == "branch_id":
        start = raw.find(b',"', 0, 400) + 2
        second = raw[start:raw.find(b'"', start)].decode()
        return SECOND.get(second, f"{first}, {second}")
    return KINDS.get(first, first)


def _open(path):
    return sqlite3.connect(f"file:{path}?mode=ro&immutable=1", uri=True)


def _part(job):
    path, first, last = job
    rows = []
    with closing(_open(path)) as db:
        for row, body in db.execute("SELECT rowid, body FROM l5_blobs WHERE rowid BETWEEN ? AND ? ORDER BY rowid",
                                    (first, last)):
            if body[:1] != b"\x78":
                raise ValueError("Only ordinary zlib bodies are counted here")
            raw = zlib.decompress(body)
            kind = kind_of(raw)
            slot = (0, 0, 0, 0)
            if kind == "match slot":
                roster = _roster(raw)
                slot = raw.count(MATCH), raw.count(RALLY), len(roster), len(zlib.compress(roster, 6))
            rows.append((row, kind, len(raw), len(body), *slot))
    return rows


def _roster(raw):
    """The list of all players that every slot repeats."""
    start = raw.rfind(b',"players":[')
    end = raw.find(b'],"run_id":', start)
    if start < 0 or end < 0:
        raise ValueError("A match slot has another layout")
    return raw[start + 11:end + 1]


# One authoritative match and one authoritative rally each carry exactly one of these.
MATCH, RALLY = b'"log_anchor_hash":', b'"rally_seed":'


def revisions(path):
    """(last row, week ordinal, action, header bytes) of every Saved revision in order."""
    out = []
    with closing(_open(path)) as db:
        row_of = dict(db.execute("SELECT digest, rowid FROM l5_blobs"))
        ordinal = 0
        for header_bytes, header in db.execute("SELECT length(header), header FROM l5_revisions ORDER BY sequence"):
            header = json.loads(header)
            action = "creation"
            last = max(row_of[digest] for digest in (header["summary"], *header["components"].values(), *header["steps"]))
            if header["steps"]:
                body = db.execute("SELECT body FROM l5_blobs WHERE digest=?", (header["steps"][-1],)).fetchone()[0]
                command = json.loads(zlib.decompress(body))["command"]
                action = command["action"]
                if action == "resolve-live-entry":
                    action += "/" + command["data"]["stage"]
            out.append((last, ordinal, action, header_bytes))
            if action in ("transition", "season-transition"):
                ordinal += 1
    if [row[0] for row in out] != sorted(row[0] for row in out):
        raise ValueError("The texts of this career are not in Save order")
    return out


def census(path, processes):
    revs = revisions(path)
    top = revs[-1][0]
    step = max(1, top // (processes * 16))
    jobs = [(path, first, min(top, first + step - 1)) for first in range(1, top + 1, step)]
    with multiprocessing.Pool(processes) as pool:
        rows = [row for part in pool.imap(_part, jobs) for row in part]
    seasons = defaultdict(lambda: {"revisions": 0, "header_bytes": 0, "actions": Counter(), "matches": 0, "rallies": 0,
                                   "slot_rosters": [0, 0],
                                   "kinds": defaultdict(lambda: [0, 0, 0])})
    largest = defaultdict(int)
    position = 0
    for _, ordinal, action, header_bytes in revs:
        season = seasons[ordinal // WEEKS]
        season["revisions"] += 1
        season["header_bytes"] += header_bytes
        season["actions"][action] += 1
    for row, kind, raw, body, matches, rallies, roster, packed_roster in rows:
        while revs[position][0] < row:
            position += 1
        season = seasons[revs[position][1] // WEEKS]
        entry = season["kinds"][kind]
        entry[0] += 1
        entry[1] += raw
        entry[2] += body
        season["matches"] += matches
        season["rallies"] += rallies
        season["slot_rosters"][0] += roster
        season["slot_rosters"][1] += packed_roster
        largest[kind] = max(largest[kind], raw)
    return {"schema": "gen2.growth.census.v1", "database_bytes": path.stat().st_size, "blobs": len(rows),
            "largest_text": dict(largest), "columns": ["texts", "text bytes", "stored bytes"],
            "slot_rosters": ["text bytes", "bytes when compressed alone"],
            "seasons": {str(key): {**value, "actions": dict(value["actions"]), "kinds": dict(value["kinds"])}
                        for key, value in sorted(seasons.items())}}


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("career", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--processes", type=int, default=4)
    options = parser.parse_args()
    result = census(options.career.resolve(), options.processes)
    options.output.write_text(json.dumps(result, indent=1, sort_keys=True), encoding="utf-8")


if __name__ == "__main__":
    main()
