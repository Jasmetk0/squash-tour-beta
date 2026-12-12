"""Extract only published evidence from a completed isolated L5 test store (read only)."""

import argparse
import csv
import hashlib
import json
import sqlite3
import zlib
from collections import Counter
from pathlib import Path
from statistics import median


def extract(folder, label, dest):
    db = sqlite3.connect((folder / "l5.sqlite").resolve().as_uri() + "?mode=ro", uri=True)
    reports = json.loads((folder / "reports.json").read_text())
    effect = reports["audit"]["effect"]
    ids = set(effect["points"])
    traces, snapshots, participants = [], {}, {}
    previous_root = None

    def blob(digest):
        (body,) = db.execute("SELECT body FROM l5_blobs WHERE digest=?", (digest,)).fetchone()
        payload = zlib.decompress(body)
        assert hashlib.sha256(payload).hexdigest() == digest
        return json.loads(payload)

    for rid, root, raw in db.execute("SELECT revision_id, root, header FROM l5_revisions ORDER BY sequence"):
        assert hashlib.sha256(raw).hexdigest() == root
        header = json.loads(raw)
        assert header["revision_id"] == rid and header["parent_root"] == previous_root
        previous_root = root
        steps = [blob(h)["command"] for h in header["steps"]]
        components = header["components"]
        tour = blob(components["calendar_tour_authority"])
        week = tour["frame"]["week"]["week"]
        seq = tour["seqs"]
        ranking = seq["tour.rankings"]["window"][-1]
        if week in (7, 13, 14):
            assert ranking == snapshots.setdefault(week, ranking)
        slot = components.get("simulation_slot_match_state")
        assert slot or week <= 8
        rows = blob(slot) if slot else {}
        draws = sorted(row["event_id"] for row in rows.get("draw_authorities", []))
        assert not draws or week >= 12
        if steps and not any(
            s["action"].startswith("fax-")
            or s["action"] in ("transition", "adopt-saved-draw", "confirm-result", "next-match")
            for s in steps
        ):
            continue
        if week < 13 and any(s["action"] == "confirm-result" for s in steps):
            continue
        notice = []
        if any(s["action"] == "transition" for s in steps):
            transition = blob(seq["tour.transitions"]["window"][-1])
            notice = [
                eid for eid in transition["public_event"]["announced_edition_ids"] if eid.startswith("FAX-")
            ]
            assert not notice or week in (5, 12)
        if rid == reports["draw"]["revision"]:
            assert root == reports["draw"]["end"] and set(draws) == ids
            for row in rows["draw_inputs"]:
                inputs = json.loads(row["payload_json"])
                assert inputs["ranking_snapshot_fingerprint"] == snapshots[7]
                for field, role in (
                    ("direct_main_player_ids", "Direct"),
                    ("wild_card_player_ids", "WC"),
                    ("qualification_player_ids", "Q"),
                ):
                    for pid in inputs[field]:
                        assert pid not in participants
                        participants[pid] = (row["event_id"], role)
        traces.append(
            {
                "revision": rid,
                "root": root,
                "week": week,
                "commands": [s["command_id"] for s in steps],
                "announcement": notice,
                "fields": [r["event_id"] for r in rows.get("entry_fields", [])],
                "draws": draws,
                "draw_component": slot,
                "ranking": ranking,
                "checkpoint": header["checkpoint_fingerprint"],
                "submissions": components["tournament_application_submissions"],
                "tour": header["tour_fingerprint"],
            }
        )
    assert previous_root == reports["audit"]["end"] and snapshots[14] == effect["published"]
    assert snapshots[7] == reports["prepare"]["w7"]
    (dest / (label + "-history.jsonl")).write_text(
        "".join(json.dumps(t, sort_keys=True, separators=(",", ":")) + "\n" for t in traces)
    )
    rank = {w: {r["player_id"]: r for r in blob(d)["rows"]} for w, d in snapshots.items()}
    all_apps = blob(components["tournament_application_submissions"])["submissions"]
    apps = {s["player_id"]: s["event_id"] for s in all_apps if s["event_id"] in ids}
    assert len(apps) == 64 * len(ids)
    sums = Counter()
    changes = Counter()
    with (dest / (label + "-players.csv")).open("w", newline="") as out:
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(
            [
                "player_id",
                "edition",
                "entry",
                "rank_W7",
                "rank_W13",
                "rank_W14",
                "Q_points",
                "Main_points",
                "next_edition",
                "direct_without_W13",
                "direct_W14",
                "change",
            ]
        )
        for pid, row in rank[14].items():
            if pid not in apps:
                continue
            eid, role = participants.get(pid, (apps[pid], "below_cut"))
            results = [r for r in row["counted_results"] if r["edition_id"] == eid]
            assert len(results) == int(pid in participants)
            q, main = (results[0]["qualification_points"], results[0]["main_points"]) if results else (0, 0)
            assert row["points"] - rank[13][pid]["points"] == q + main
            sums[eid] += q + main
            next_id = "FAX-ACCEPT-WT-027" if eid.endswith("017") else "FAX-ACCEPT-WT-026"
            cut = effect["changes"][next_id]
            before, after = int(pid in cut["without"]), int(pid in cut["accepted"])
            changes[next_id] += max(0, after - before)
            writer.writerow(
                [
                    pid,
                    eid,
                    role,
                    rank[7][pid]["rank"],
                    rank[13][pid]["rank"],
                    row["rank"],
                    q,
                    main,
                    next_id,
                    before,
                    after,
                    after - before,
                ]
            )
    assert sums == effect["points"] and len(participants) == effect["scored"]
    assert changes == {k: len(v["entered"]) for k, v in effect["changes"].items()}
    print(label, len(traces), len(participants), sums, changes)
    db.close()


def rows(p):
    return [json.loads(x) for x in p.read_text().splitlines() if x.strip()]


def archive(folder, name, out, measured_sha):
    reports = json.loads((folder / "reports.json").read_text())
    processes = rows(folder / "processes.jsonl")
    fixtures = json.loads((folder / "fixture.json").read_text())
    step_rows = []
    for phase in ["l2", *[item["phase"] for item in processes[3:]]]:
        for row in rows(folder / (phase + ".jsonl")):
            step_rows.append({"phase": phase, **row})
    (out / (name + "-steps.jsonl")).write_text(
        "".join(json.dumps(row, sort_keys=True, separators=(",", ":")) + "\n" for row in step_rows)
    )

    def timings(seq):
        return {
            "wall_s": round(sum(x["wall"] for x in seq), 6),
            "cpu_s": round(sum(x["user"] + x["system"] for x in seq), 6),
            "maxrss_kib": max(x["maxrss_kib"] for x in seq),
        }

    saved = [s["save"] for s in step_rows if "save" in s]
    slots = [s for s in step_rows if s["phase"] == "play" and s.get("action") == "next-slot"]
    summary = {
        "all_processes": timings(processes),
        "through_w14_without_negative_and_audit": timings(
            [x for x in processes if x["phase"] not in ("audit", "reject")]
        ),
        "L5_without_negative_and_audit": timings(
            [x for x in processes[3:] if x["phase"] not in ("audit", "reject")]
        ),
        "w13_partial_and_completion": timings(processes[8:10]),
        "saves": len(saved),
        "save_total_s": round(sum(saved), 4),
        "save_median_s": round(median(saved), 4),
        "w13_next_slot_calls": len(slots),
        "w13_next_slot_sum_s": round(sum(s["execute"] for s in slots), 4),
        "sqlite_bytes": processes[-1]["bytes"],
        "sqlite_sha256": hashlib.sha256((folder / "l5.sqlite").read_bytes()).hexdigest(),
    }
    assert summary["saves"] == reports["audit"]["replay"]["revisions"]
    assert [x["phase"] for x in processes[8:10]] == ["partial", "play"]
    proof = {
        "base": "b03fff5f7b832fc2912e567f84282003a0337d81",
        "sha": measured_sha,
        "fixture": fixtures,
        "reports": reports,
        "processes": processes,
        "summary": summary,
    }
    (out / (name + ".json")).write_text(
        json.dumps(proof, indent=2, sort_keys=True, ensure_ascii=False) + "\n"
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="Completed FAX_V4_EVIDENCE folder")
    parser.add_argument("output", type=Path, help="New output directory")
    parser.add_argument("--measured-sha", required=True, help="Commit used for the measurement")
    args = parser.parse_args()
    if not __debug__:
        parser.error("Evidence verification requires assertions")
    if len(args.measured_sha) != 40 or any(c not in "0123456789abcdef" for c in args.measured_sha):
        parser.error("Use a full lower-case commit SHA")
    args.output.mkdir(exist_ok=False)
    report = json.loads((args.source / "reports.json").read_text())
    label = "pair-1040" if report["prepare"]["population"] == 1040 else "gold-144"
    extract(args.source, label, args.output)
    archive(args.source, label, args.output, args.measured_sha)


if __name__ == "__main__":
    main()
