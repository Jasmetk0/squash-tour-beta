"""EXPERIMENT — DO NOT MERGE. Paired FAX runs from one exact post-HTTP L2 source.

A and B use identical commands, sporting seeds and launch settings. A has no
season archive. B opts in on migration. Compare actual match inputs and
rally scores separately from storage, provenance and log-anchor identities.
"""

from __future__ import annotations

import json
import os
import shutil
import sqlite3

import pytest

from beta_engine.domain.run_packages import canonical_hash
from beta_engine.experiment_gen2.l2 import CP_KEY
from beta_engine.experiment_gen2.l5store import ClosedSeq, L5Store
from beta_engine.experiment_gen2.saved_rankings import SavedRankingSource
from beta_engine.experiment_gen2.season_archive import KEY


def sporting(m):
    result = m["result"]
    return {
        "seed": m["seed"], "players": [result["player_a_id"], result["player_b_id"]],
        "context": m["input_context"], "health": m["effective_health"],
        "winner": result["winner_player_id"], "sets": result["sets"],
        "scores": [event["score_after"] for event in result["rally_log"]["events"]],
        "termination": result["termination_reason"],
    }


@pytest.mark.pr_critical
def test_projection_compares_every_score_even_if_rally_count_and_winner_match():
    m = {"seed": 1, "input_context": {}, "effective_health": {}, "result": {
        "player_a_id": "a", "player_b_id": "b", "winner_player_id": "a", "sets": [],
        "rally_log": {"events": [{"score_after": {"points_a": 1}}]}, "termination_reason": "test",
    }}
    original = canonical_hash(sporting(m))
    assert canonical_hash(sporting({**m, "source_saved_head": "other"})) == original
    assert canonical_hash(sporting({**m, "seed": 2})) != original
    m["result"]["rally_log"]["events"][0]["score_after"]["points_a"] = 0
    assert canonical_hash(sporting(m)) != original


def capture(db, archived):
    store = L5Store(db)
    try:
        rid, root = store.branch_head("run", "branch")
        header = store.read_header("run", rid, root)
        summary = store.get_json(header["summary"])
        assert (KEY in summary) == archived
        cp = store.get_json(header["components"][CP_KEY])
        seq = ClosedSeq("cp.events", **summary["closed"]["cp.events"])
        records, anchors, stages = {}, {}, {}
        for digest in seq.element_digests(store) + cp["seqs"]["cp.events"]["window"]:
            slot = store.get_json(digest)
            if slot.get("schema_version") == "calendar_native_sporting_week.v1":
                advance = slot["advance"]
                n = advance["target_week"]["week"]
                if n in (13, 14):
                    assert n not in stages
                    stages[n] = advance
            if slot.get("week", {}).get("week") != 13:
                continue
            for m in slot.get("accepted", ()):
                mid = m["match_id"]
                assert mid not in records
                records[mid], anchors[mid] = sporting(m), m["log_anchor_hash"]
        assert len(records) == 86
        pin = SavedRankingSource("run", "branch", "branch", rid, root)
        w14, = pin.read(store, 13)
        ranking = [(p.player_id, p.rank, p.points) for p in w14.rows]
        assert set(stages) == {13, 14}
        return records, anchors, ranking, stages
    finally:
        store.close()


def variant(root, seed, original, archived):
    from tests.experiment_gen2.test_g2_fax_saved import run, sha

    folder = root / ("archive" if archived else "control")
    folder.mkdir()
    src, db = folder / "l2.sqlite", folder / "l5.sqlite"
    shutil.copyfile(original, src)
    assert sha(original) == sha(src)
    args = ["--archive-seasons"] if archived else []
    migration = json.loads(run(folder, "migrate", "season", "l5-migrate", src, db, *args)[-1])
    assert migration["revision_id"] == seed["revision"]
    store = L5Store(db)
    try:
        rid = seed["revision"]
        header = store.read_header("run", rid, migration["root"])
        source = store.get_json(header["components"]["initial_world"])
        state = source["state"]
        assert state["source_fingerprint"] == seed["provenance"]["pool"]
        official = SavedRankingSource("run", "branch", "branch", rid, migration["root"]).read(store, 1)[0]
        print(json.dumps({"w2": {"archive": archived, "initial_world": source["fingerprint"],
                                "bootstrap": state["bootstrap_fingerprint"],
                                "ranking": official.fingerprint, "tour": header["tour_fingerprint"],
                                "checkpoint": header["checkpoint_fingerprint"],
                                "components": header["components"]}}, sort_keys=True), flush=True)
    finally:
        store.close()
    reports = {}
    head = migration["root"]
    for phase in ("prepare", "draw", "adopt", "recover", "partial", "play", "publish", "audit"):
        line = run(folder, phase, "fax_saved", phase, db,
                   workers=phase in {"prepare", "draw", "partial", "play"})[-1]
        r = reports[phase] = json.loads(line)
        assert r["phase"] == phase and r["start"] == head
        head = r["end"]
    audit = reports["audit"]
    assert audit["sqlite"] == "ok" and audit["replay"]["anchor"] == "not-used"
    assert audit["replay"]["started_at"] == migration["revision_id"]
    assert audit["replay"]["head"] == reports["publish"]["revision"]
    assert reports["partial"]["log"] == audit["archived"]
    records, anchors, ranking, stages = capture(db, archived)
    advances = {k: [v["accepted"], v["displaced"], v["entered"]] for k, v in audit["effect"]["changes"].items()}
    assert len(advances) == 2 and sum(len(v[0]) for v in advances.values()) == 44
    assert [len(v[2]) for v in advances.values()] == [5, 5]
    status = {eid: [e["matches"], e["rallies"], e["champion"], e["points"]]
              for eid, e in reports["play"]["played"].items()}
    assert sum(v[1] for v in status.values()) == sum(len(v["scores"]) for v in records.values())
    print(json.dumps({"archived": archived, "migration": migration["root"], "replay": audit["replay"],
                      "sports": canonical_hash(records), "ranking": canonical_hash(ranking), "status": status,
                      "draws": {k: v["draw"] for k, v in reports["draw"]["draws"].items()},
                      "head": head, "admissions": canonical_hash(advances)}, sort_keys=True), flush=True)
    return reports, records, anchors, ranking, advances, stages


def development(a, b):
    """Report a separate compatibility boundary, beyond score and ranking equality.

    These are the persisted sporting stages, not inferred from match counts.
    Changing the checkpoint hash also changes the existing development RNG input.
    """
    assert a[13]["target_players"] == b[13]["target_players"]
    left, right = a[14], b[14]
    static = ("seed", "policy", "played_counts", "completed_week", "target_week", "source_lifecycle_fingerprint")
    assert all(left[key] == right[key] for key in static)
    records = {}
    for key in ("completed_players", "developed_players", "recovered_players", "target_players"):
        changed, examples, count = 0, [], 0
        assert len(left[key]) == len(right[key]) >= 1040
        for x, y in zip(left[key], right[key], strict=True):
            assert x["player_id"] == y["player_id"]
            p, q = dict(x["attributes"]), dict(y["attributes"])
            assert p.keys() == q.keys()
            changed += int(p != q)
            for name in p:
                if p[name] != q[name]:
                    count += 1
                    if len(examples) < 3:
                        examples.append([x["player_id"], name, p[name], q[name]])
        records[key] = {"total": len(left[key]), "changed_attributes": count,
                        "changed_players": changed, "examples": examples,
                        "identical_full_records": left[key] == right[key]}
    result = {"stages": records, "source_a": left["source_checkpoint_fingerprint"],
              "source_b": right["source_checkpoint_fingerprint"], "same_seed_policy_counts": True}
    print(json.dumps(result, sort_keys=True), flush=True)
    assert left["completed_players"] == right["completed_players"]
    if result["source_a"] == result["source_b"]:
        assert left["target_players"] == right["target_players"]


def differences(a, b, path=""):
    if a == b:
        return
    if isinstance(a, dict) and isinstance(b, dict):
        for k in sorted(a.keys() | b.keys()):
            yield from differences(a.get(k), b.get(k), path + "." + k)
    elif isinstance(a, list) and isinstance(b, list):
        if len(a) != len(b):
            yield (path + ".length", len(a), len(b))
        for i, (left, right) in enumerate(zip(a, b)):
            yield from differences(left, right, path + "." + str(i))
    else:
        yield (path, str(a)[:96], str(b)[:96])


@pytest.mark.smoke
@pytest.mark.skipif(os.getenv("G2_CHECK_FAX_PEER") != "1", reason="Only in the pinned paired FAX checkout")
def test_1040_same_input(tmp_path):
    from tests.experiment_gen2.test_g2_fax_saved import run, sha

    ref, l2 = tmp_path / "source.sqlite", tmp_path / "l2.sqlite"
    seed = json.loads(run(tmp_path, "seed", "fax_runtime_probe", ref)[-1])
    run(tmp_path, "extract", "season", "l2-replay", ref, l2, "--start-seq", "1000",
        "--compress", "--log", tmp_path / "l2.jsonl")
    # Include any uncheckpointed WAL pages just once. The two migrations
    # then start from byte-for-byte copies of this private snapshot.
    src, dest = sqlite3.connect(l2), sqlite3.connect(tmp_path / "shared.sqlite")
    try:
        src.backup(dest)
    finally:
        dest.close()
        src.close()
    l2 = tmp_path / "shared.sqlite"
    original = sha(l2)
    print(json.dumps({"source": original, "seed": seed}), flush=True)
    a, left, anchors_a, rows_a, accepts_a, stages_a = variant(tmp_path, seed, l2, False)
    b, right, anchors_b, rows_b, accepts_b, stages_b = variant(tmp_path, seed, l2, True)
    assert sha(l2) == original and a["prepare"]["start"] != b["prepare"]["start"]
    assert left.keys() == right.keys()
    details = {}
    for mid in left:
        if left[mid] != right[mid]:
            details[mid] = {k: list(differences(left[mid][k], right[mid][k]))[:4]
                            for k in left[mid] if left[mid][k] != right[mid][k]}
    comparison = {
        "differences": {field: sum(field in keys for keys in details.values()) for field in next(iter(left.values()))},
        "changed_anchors": sum(anchors_a[mid] != anchors_b[mid] for mid in left),
        "checkpoints_equal": {p: a[p]["cp"] == b[p]["cp"] for p in a},
        "tour_equal": {p: a[p]["tour"] == b[p]["tour"] for p in a},
        "dates_equal": {w: a[p][w] == b[p][w] for p, w in (
            ("prepare", "w7"), ("draw", "w8"), ("recover", "w13"), ("publish", "w14"))},
        "ranking_rows_equal": rows_a == rows_b, "admissions_equal": accepts_a == accepts_b,
        "decisions_equal": {eid: {k: x == b["audit"]["decisions"][eid][k] for k, x in data.items()}
                            for eid, data in a["audit"]["decisions"].items()},
    }
    print(json.dumps(comparison, sort_keys=True), flush=True)
    for mid, diff in list(details.items())[:12]:
        print(json.dumps({"changed_match": mid, "details": diff}), flush=True)
    development(stages_a, stages_b)
    # The control run should be repeatable on the exact reference interpreter.
    # A new runtime is compared separately. Do not equate different HTTP worlds.
    if seed["provenance"]["python"] == "3.11.16":
        assert seed["payload"] == "7ae1a7a29730289a720b050ea65fd6fda69c113ee3aec522979f97e950c15bf0"
        assert a["prepare"]["start"] == "711961eb353f727f937cdb4480a27524813494c60e514ead5943c66996fa8ada"
        assert a["publish"]["w14"] == "bdc37a5cb27e5b4fb06be19bfc695d29b0d33e0d8c931cfe0c96d0ee8672bc74"
        assert a["publish"]["end"] == "95be0447148d7e1992202044ae3db2b803945afe3fe6d4d71aa85212c9b97834"
    assert not details, "A storage option changed sporting inputs or play"
    assert rows_a == rows_b and accepts_a == accepts_b
