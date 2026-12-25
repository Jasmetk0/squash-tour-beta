"""Inspect unmodified, ordinary UUID runs. Preserve differences between valid sporting histories."""
import json
import sqlite3
import sys
from contextlib import closing
from hashlib import blake2b, sha256
from pathlib import Path


def digest(value):
    return sha256(json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode()).hexdigest()


def pick(data, *names):
    return {name: data[name] for name in names}


def match(row):
    # Log anchors include the random Saved IDs. Keep all sets and individual rally scores.
    result = row["result"]
    return {
        "seed": row["seed"],
        "result": {k: v for k, v in result.items() if k not in {"rally_log", "timeline_log", "stamina_log"}},
        "rallies": [
            pick(e, "rally_index", "rally_seed", "set_number", "winner_player_id", "score_before",
                 "score_after", "official_resolution", "elapsed_seconds", "estimated_shot_count")
            for e in result["rally_log"]["events"]
        ],
    }


def event(row):
    if "matches" not in row:
        return pick(row, "schema_version", "completed_week", "target_week", "seed", "played_counts",
                    "developed_players_fingerprint", "recovered_players_fingerprint")
    return {
        **pick(row, "schema_version", "seed", "entrant_ids", "week"),
        "matches": [match(m) for m in row["matches"]],
        "awards": [pick(a, "player_id", "reached_stage", "main_points", "source_policy_fingerprint")
                   for a in row.get("prepared_awards", [])],
    }


def roll(player, name, source, width, event):
    """Independently check the small annual change used in these development records."""
    # calendar_sporting_week.develop_and_recover and sporting._roll. Do not
    # infer eligibility from a roll. The witness below compares the same
    # opening player, policy, seed, attribute and Run clock on both sides.
    policy = event["policy"]
    modulus = 10000 * width
    threshold = max(
        0,
        policy["annual_change_basis_points"]
        + (player["current_form"] - player["long_term_form_norm"])
        * policy["annual_form_influence_basis_points"],
    )
    assert threshold < modulus
    parts = (policy["policy_id"], source, event["seed"], player["player_id"], name)
    value = "|".join(map(str, parts)).encode()
    return int.from_bytes(blake2b(value, digest_size=8).digest(), "big") % modulus, threshold


def development(previous, current, checkpoint, saved_id):
    weekly = current["week_events"][-1]
    assert weekly["source_checkpoint_fingerprint"] == checkpoint
    assert weekly["source_saved_head"] == saved_id
    assert weekly["seed"] == 431
    assert digest(current["players"]) == weekly["recovered_players_fingerprint"]
    width = weekly["completed_week"]["calendar"]["weeks_per_year"]
    changes = {}
    developed = []
    for before, after in zip(previous["players"], current["players"], strict=True):
        assert before["player_id"] == after["player_id"]
        developed.append({**before, "attributes": after["attributes"]})
        for (attr, old), (name, new) in zip(before["attributes"], after["attributes"], strict=True):
            assert attr == name
            if old != new:
                draw, threshold = roll(before, attr, checkpoint, width, weekly)
                assert abs(old - new) == 1 and draw < threshold
                changes[(before["player_id"], name)] = [old, new, draw, threshold]
    assert digest(developed) == weekly["developed_players_fingerprint"]
    return changes


def inspect(path):
    history, ids, hashes, states, checkpoints = {}, {}, {}, {}, {}
    with closing(sqlite3.connect(path.resolve(strict=True).as_uri() + "?mode=ro", uri=True)) as db:
        cursor = db.execute("SELECT sequence, revision_id, payload_json FROM branch_saved_revisions "
                            "ORDER BY sequence")
        for number, revision, payload in cursor:
            ids[number] = revision
            hashes[number] = sha256(payload.encode()).hexdigest()
            if number <= 3:
                continue
            content = json.loads(payload)["content"]
            component = content["calendar_player_sporting_checkpoint"]
            state = component["state"]
            assert state["source_saved_head"] == ids[3]
            assert digest(state) == component["fingerprint"]
            assert len(state["players"]) == 8
            checkpoints[number] = component["fingerprint"]
            states[number] = state
            history[number] = {
                **pick(state, "schema_version", "week", "phase", "players", "annual_development_applied",
                       "health_effects_applied", "source_initial_world_fingerprint"),
                "opening": event(content["calendar_standalone_match"]["state"]),
                "events": [event(e) for e in state.get("week_events", [])],
            }
    assert list(ids) == list(range(1, 10)) and len(set(ids.values())) == 9
    scored = path.name == "later-scored.db"
    width = history[5]["week"]["calendar"]["weeks_per_year"]
    tournament = history[6]["events"][-1]
    matches = tournament["matches"]
    assert len(matches) == (3 if scored else 7)
    assert states[8] == states[6 if scored else 5] and states[9] == states[7]
    assert history[8] == history[6 if scored else 5] and history[9] == history[7]
    changes = {
        n: development(states[n - 1], states[n], checkpoints[n - 1], ids[n - 1]) for n in (5, 7)
    }
    summary = {
        "projection_sha256_sequences_4_to_9": [digest(h) for h in history.values()],
        "opening_checkpoint": checkpoints[4],
        "W2_checkpoint": checkpoints[5],
        "W2_recovered_players": digest(states[5]["players"]),
        "W3_recovered_players": digest(states[7]["players"]),
        "changed_attributes_W2_W3": [len(changes[n]) for n in (5, 7)],
        "final_winner": matches[-1]["result"]["winner_player_id"],
        "followup_matches": len(matches),
        "followup_rallies": sum(len(m["rallies"]) for m in matches),
        "prepared_points": sorted(a["main_points"] for a in tournament["awards"]),
        "tournament_projection_sha256": digest(tournament),
    }
    assert summary["prepared_points"] == ([30, 30, 60, 100] if scored else [])
    return (width, scored), summary, ids, hashes, states[4], states[5]["week_events"][-1], changes[5]


def compare_start(width, left, right, shared):
    a, ids, hashes, opening, event, changes = left
    b, others, other_hashes, previous, weekly, more = right
    assert a["projection_sha256_sequences_4_to_9"][0] == b["projection_sha256_sequences_4_to_9"][0]
    for n in (3, 4, 5):
        assert (ids[n] == others[n]) == shared
    for n in (4, 5):
        assert (hashes[n] == other_hashes[n]) == shared
    assert {ids[n] for n in range(6, 10)}.isdisjoint(others.values())
    assert {others[n] for n in range(6, 10)}.isdisjoint(ids.values())
    skip = ("source_saved_head", "source_knockout_fingerprint")
    assert {k: v for k, v in opening.items() if k not in skip} == {
        k: v for k, v in previous.items() if k not in skip
    }
    assert event["policy"] == weekly["policy"] and event["seed"] == weekly["seed"]
    assert (a["opening_checkpoint"] == b["opening_checkpoint"]) == shared
    assert (a["W2_checkpoint"] == b["W2_checkpoint"]) == shared
    witnesses = []
    for player_id, name in sorted(set(changes) ^ set(more)):
        player, = [p for p in opening["players"] if p["player_id"] == player_id]
        old = dict(player["attributes"])[name]
        change = {"player": player_id, "attribute": name, "before": old}
        rolls = []
        for label, item, result in (("unscored", a, changes), ("scored", b, more)):
            draw, threshold = roll(player, name, item["opening_checkpoint"], width, event)
            rolls.append(draw)
            value = result.get((player_id, name), (old, old))[1]
            assert (draw < threshold) == (value != old)
            change[label] = {"after": value, "draw": draw}
        assert min(rolls) < threshold <= max(rolls)
        witnesses.append({**change, "modulus": 10000 * width, "threshold": threshold})
    assert (a["W2_recovered_players"] == b["W2_recovered_players"]) == (not witnesses)
    return {
        "different_setup_revision_ids": sum(ids[n] != others[n] for n in (3, 4, 5)),
        "different_saved_opening_and_W2_payloads": sum(hashes[n] != other_hashes[n] for n in (4, 5)),
        "independent_later_ids": True,
        "different_W2_attributes": witnesses,
    }


def inspect_run(folder, shared_pin):
    cases = {}
    machine = json.loads((folder / "machine.json").read_text())
    metrics = json.loads((folder / "metrics.json").read_text())
    assert metrics["exit_code"] == 0 and metrics["clean_checkout"]
    pins = json.loads(Path(__file__).with_name("contracts.json").read_text())["pins"]
    assert machine["commit"] == (shared_pin or pins["control"])
    for path in (folder / "tmp").rglob("*.db"):
        if path.name not in {"eight-players.db", "later-scored.db"}:
            continue
        key, *result = inspect(path)
        assert key not in cases
        cases[key] = result
    assert len(cases) == 4
    comparisons = {
        f"W{w}": compare_start(w, cases[w, False], cases[w, True], bool(shared_pin)) for w in (52, 80)
    }
    return {
        "commit": machine["commit"],
        "cases": {f"W{width}-{'scored' if scored else 'unscored'}": value[0]
                  for (width, scored), value in sorted(cases.items())},
        "within_width": comparisons,
    }


if __name__ == "__main__":
    folders = list(map(Path, sys.argv[1:]))
    assert len(folders) in (3, 4) and len({p.name for p in folders}) == len(folders)
    pins = json.loads(Path(__file__).with_name("contracts.json").read_text())["pins"]
    pin = json.loads((folders[1] / "machine.json").read_text())["commit"]
    assert pin in (pins["guarded"], pins["final"])
    runs = {p.name: inspect_run(p, pin if i in (1, 2) else None) for i, p in enumerate(folders)}
    outcomes = {}
    for case in next(iter(runs.values()))["cases"]:
        rows = [r["cases"][case] for r in runs.values()]
        assert len({r["projection_sha256_sequences_4_to_9"][0] for r in rows}) == 1
        outcomes[case] = {
            field: len({r[field] for r in rows}) for field in
            ("opening_checkpoint", "W2_checkpoint", "W2_recovered_players", "W3_recovered_players",
             "final_winner", "followup_rallies", "tournament_projection_sha256")
        }
    print(json.dumps({
        "method": "Keep ordinary UUID histories separate. W2 and W3 draws use the predecessor "
                  "checkpoint fingerprint. No cross-run equality is assumed after the initial projection.",
        "order": [p.name for p in folders], "runs": runs, "distinct_values": outcomes,
    }, indent=2))
