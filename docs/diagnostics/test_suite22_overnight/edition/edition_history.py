"""Recompute Saved v2 and full L5 history on private post-run files. Run in a fresh interpreter."""

import argparse
import json
from contextlib import closing
from pathlib import Path

from edition_checks import (
    EDITION_IDS,
    PLAY,
    check_ranking,
    development,
    digest,
    encoded,
    equal,
    read_trace,
)

from beta_engine.domain.players.attribute_catalog import ATTRIBUTE_TO_GROUP
from beta_engine.experiment_gen2.internal import configure_internal_runtime
from tests.api.gen2_season_awards import check_rallies
from tests.api.gen2_season_pair import _complete, _v2_content
from tests.api.test_saved_v2_long_seasons import _assert_v2_storage, _lineage


def stock_history(file, expected):
    n, _ = _assert_v2_storage(file)
    chain = _lineage(file)
    equal(n, 32)
    equal(len(chain), n)
    equal([row[0] for row in chain[-len(expected) :]], expected)
    body = _v2_content(file, expected[-1])
    cp = body["calendar_player_sporting_checkpoint"]
    equal(cp["fingerprint"], digest(cp["state"]))
    return (
        cp["state"],
        body["calendar_tour_authority"]["state"],
        body["player_lifecycle"]["states"],
        body["player_health_state"]["states"],
    )


def ledger_history(file, expected):
    from beta_engine.experiment_gen2.l5audit import audit_checkpoint, lineage
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime, L5Store

    with (
        closing(L5Store(file, run_id="run")) as store,
        closing(L5Runtime.open(store, "run", "branch")) as rt,
    ):
        assert not rt.pending and rt.head_id == expected[-1]
        equal(rt.summary["closing_policy"], "g2.l5.closing.k27.v1")
        equal(
            [rid for rid, _ in lineage(store, "run", "branch")][-len(expected) :],
            expected,
        )
        report = audit_checkpoint(store, "run", rt.head_id, rt.head_root)
        cp = rt.cp.model_dump(mode="json")
        prefix = [
            store.get_json(h) for h in rt.closed["cp.events"].element_digests(store)
        ]
        cp["events"] = prefix + cp["events"]
        equal(report["fingerprint"], digest(cp))
        equal(len(cp["events"]), report["events"])
        for event in cp["events"]:
            for match in event.get("accepted", ()):
                equal(rt.match_detail(match["match_id"]).model_dump(mode="json"), match)
        state = {
            key: _complete(rt, key) for key in ("editions", "rankings", "transitions")
        }
        for index, ranking in enumerate(state["rankings"]):
            week = ranking["week"]
            ordinal = rt.clock.ordinal(week["season_index"], week["week"])
            equal(
                rt.ranking_at(ordinal).model_dump(mode="json"), state["rankings"][index]
            )
        history = [
            [s.model_dump(mode="json") for s in rt.history_at(i)] for i in range(11)
        ]
        life, health = zip(*history, strict=True)
        return cp, state, list(life), list(health)


def named(rows):
    result = {row["edition"]["edition_id"]: row for row in rows}
    equal(len(result), len(rows))
    return result


def season_two(matches, evidence):
    assert len(matches) == len({m["match_id"] for m in matches}) == 6
    check_rallies(matches, {eid: evidence[eid] for eid in EDITION_IDS})
    by_id = {}
    for match in matches:
        match_id = match["match_id"]
        eid = match_id.split(":")[0]
        equal(match["result"]["match_id"], match_id)
        expected_seed = int(
            digest(
                {
                    "schema_version": "global_match_seed.v1",
                    "root": 905,
                    "edition": eid,
                    "week": 9,
                    "match": match_id,
                }
            )[:15],
            16,
        )
        equal(match["seed"], expected_seed)
        by_id[match_id] = match
    return by_id


def scores(result):
    return {
        "winner": result["winner_player_id"],
        "loser": result["loser_player_id"],
        "sets": [
            [s["winner_player_id"], s["winner_games"], s["loser_games"]]
            for s in result["sets"]
        ],
        "rallies": len(result["rally_log"]["events"]),
    }


def fields(match):
    result = match["result"]
    rallies = result["rally_log"]["events"]
    return {
        "complete_match": digest(match),
        "source_HEAD": match["source_saved_head"],
        "slot_snapshot": match["source_checkpoint_fingerprint"],
        "match_id": match["match_id"],
        "seed": match["seed"],
        "command": match["command_id"],
        "anchor": match["log_anchor_hash"],
        "input_context": digest(match["input_context"]),
        "health": digest(match["effective_health"]),
        "projection": digest(match["canonical_projections"]),
        "projected_attributes": digest(
            [p["canonical_attributes"] for p in match["canonical_projections"]]
        ),
        "effects": digest(match["effects"]),
        "complete_result": digest(result),
        "rally_facts": digest(
            [
                {
                    k: v
                    for k, v in event.items()
                    if k not in ("event_hash", "previous_event_hash")
                }
                for event in rallies
            ]
        ),
        "score": scores(result),
    }


def inspect_arm(work, label, file):
    plan = read_trace(work, "plan", label) if label != "control" else None
    play = read_trace(work, "play", label)
    before = play["start"]
    final = play["after"][PLAY[-1]]
    expected = play["heads"]
    if plan:
        equal(before["saved_head_revision_id"], plan["heads"][-1])
        expected = plan["heads"][:-1] + expected
        reopened = plan["after"]["s2-b:draw"]
        equal(
            before, dict(reopened, draft_version=0) if label == "ledger" else reopened
        )
    cp, state, life, health = (stock_history if label == "stock" else ledger_history)(
        file, expected
    )
    equal(cp["schema_version"], "calendar_sporting_checkpoint.v13")
    equal(digest(cp), final["checkpoint_fingerprint"])
    equal([len(cp["events"]), len(life), len(health)], [13, 11, 11])
    equal(state["rankings"][-1], final["state"]["rankings"][-1])
    boundaries = [
        t["completed_week"]["season_index"]
        for t in state["transitions"]
        if t["public_event"]["kind"] == "season_transition_completed"
    ]
    equal(boundaries, [0])
    authorities = named(state["editions"])
    draws = named(before["state"]["editions"])
    first_head = before["saved_head_revision_id"]
    for i, eid in enumerate(EDITION_IDS):
        authority = authorities[eid]
        equal(authority["created_saved_head"], draws[eid]["created_saved_head"])
        if plan:
            equal(authority["created_saved_head"], plan["heads"][i])
        equal(authority["played_saved_head"], first_head)
        equal(authority["result_confirmed"], True)
    slot1, slot2, weekly = cp["events"][-3:]
    advance = weekly["advance"]
    equal([s["number"] for s in (slot1, slot2)], [4, 5])
    equal([len(s["accepted"]) for s in (slot1, slot2)], [4, 2])
    for slot in (slot1, slot2):
        assert all(
            m["source_saved_head"] == first_head
            for m in slot["scheduled"] + slot["accepted"]
        )
    prefixes = [digest(dict(cp, events=cp["events"][:stop])) for stop in (10, 11, 12)]
    equal(
        prefixes,
        [
            slot1["source_checkpoint_fingerprint"],
            slot2["source_checkpoint_fingerprint"],
            advance["source_checkpoint_fingerprint"],
        ],
    )
    equal(
        prefixes,
        [
            before["checkpoint_fingerprint"],
            play["after"][PLAY[0]]["checkpoint_fingerprint"],
            play["after"][PLAY[1]]["checkpoint_fingerprint"],
        ],
    )
    equal(prefixes[-1], play["after"][PLAY[3]]["checkpoint_fingerprint"])
    rolls = development(advance, life[-2], ATTRIBUTE_TO_GROUP)
    matches = season_two(
        slot1["accepted"] + slot2["accepted"], final["edition_evidence"]
    )
    rows = state["rankings"][-1]["rows"]
    check_ranking(rows, matches)
    for command, view in play["after"].items():
        equal(view["state"]["week"]["season_index"], 1)
        equal(view["state"]["week"]["week"], 5 if command == PLAY[-1] else 4)
    report = {
        "http": {
            stage: {
                k: trace[k] for k in ("count", "decoded_sha256", "heads", "commands")
            }
            for stage, trace in (("plan", plan), ("play", play))
            if trace
        },
        "persisted_completed": boundaries,
        "start_reported_completed": before["saved_completed_seasons"],
        "reported_completed": {
            key: view["saved_completed_seasons"]
            for trace in (plan, play)
            if trace
            for key, view in trace["after"].items()
        },
        "created_heads": [
            authorities[eid]["created_saved_head"] for eid in EDITION_IDS
        ],
        "first_played_head": first_head,
        "checkpoint_before_each_slot_and_week": prefixes,
        "final_checkpoint": digest(cp),
        "final_tour": final["tour_fingerprint"],
        "completed_players": digest(advance["completed_players"]),
        "developed_players": digest(advance["developed_players"]),
        "recovered_players": digest(advance["recovered_players"]),
        "target_players": digest(advance["target_players"]),
        "policy": digest(advance["policy"]),
        "played_counts": advance["played_counts"],
        "health": digest(health),
        "lifecycle": digest(life),
        "checked_attributes": len(rolls),
        "ranking": digest(state["rankings"][-1]),
        "all_rankings": digest(state["rankings"]),
        "rank_points": [[r["rank"], r["player_id"], r["points"]] for r in rows],
        "award_origins": [r["counted_results"][0]["source_fingerprint"] for r in rows],
        "matches": {mid: fields(match) for mid, match in sorted(matches.items())},
    }
    return report, rolls, draws


def differences(left, right):
    return sorted(
        k
        for k in left.keys() | right.keys()
        if k not in left or k not in right or encoded(left[k]) != encoded(right[k])
    )


def compare(left, right):
    a, b = left[0], right[0]
    equal(sorted(left[1]), sorted(right[1]))
    equal(sorted(a["matches"]), sorted(b["matches"]))
    changes = []
    for player, key in sorted(left[1]):
        x, y = left[1][player, key], right[1][player, key]
        if x[1] != y[1]:
            changes.append([player, key, list(x), list(y)])
    return {
        "draw_fields_differing": {
            eid: differences(left[2][eid], right[2][eid]) for eid in EDITION_IDS
        },
        "match_fields_differing": {
            mid: differences(a["matches"][mid], b["matches"][mid])
            for mid in a["matches"]
        },
        "arm_fields_differing": differences(a, b),
        "development_differences": changes,
    }


def analyze(work):
    data = json.loads((work / "capture.json").read_bytes())
    arms = {
        label: inspect_arm(work, label, work / file)
        for label, file in data["databases"].items()
    }
    report = {
        "scope": "S2W4 to S2W5 on three-season W6, two fresh four-player editions and six real matches.",
        "control": "An independent migration of the stock S2W4 Saved HEAD just before the first slot.",
        "development_columns": ["player", "attribute", "stock", "other"],
        "development_tuple": [
            "before",
            "after",
            "direction",
            "threshold_mod_60000",
            "blake2b_roll_mod_60000",
        ],
        "source_and_replay": data,
        "arms": {label: arm[0] for label, arm in arms.items()},
        "versus_stock": {
            label: compare(arms["stock"], arms[label])
            for label in arms
            if label != "stock"
        },
    }
    # The remigration uses the same saved draws, IDs and scores. A difference
    # in the persisted checkpoint here would invalidate the control.
    if "control" in arms:
        for key in (
            "checkpoint_before_each_slot_and_week",
            "final_checkpoint",
            "matches",
            "rank_points",
            "health",
            "lifecycle",
            "target_players",
        ):
            equal(arms["control"][0][key], arms["stock"][0][key])
    report["mismatch"] = (
        "control" not in arms
        or any(
            encoded(view) != b"[0]"
            for arm in report["arms"].values()
            for view in arm["reported_completed"].values()
        )
        or any(
            key in report["versus_stock"]["ledger"]["arm_fields_differing"]
            for key in (
                "rank_points",
                "target_players",
                "final_checkpoint",
                "matches",
                "lifecycle",
                "health",
            )
        )
    )
    return report


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Run with assertions enabled")
    configure_internal_runtime()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("capture", type=Path)
    parser.add_argument("report", type=Path)
    args = parser.parse_args()
    proof = analyze(args.capture)
    with args.report.open("x", encoding="utf-8") as f:
        json.dump(proof, f, indent=2, allow_nan=False)
        f.write("\n")
    print("EDITION_PARITY", digest(proof), "mismatch", proof["mismatch"])
    raise SystemExit(int(proof["mismatch"]))
