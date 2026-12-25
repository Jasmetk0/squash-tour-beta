"""Typed comparison of synthetic HTTP captures. No server or database writes."""

import gzip
import json
from hashlib import blake2b, sha256

EDITION_IDS = ("s2-a", "s2-b")
PLAN = [
    "s2-a:create",
    "s2-b:create",
    "s2-week-2",
    "s2-week-3",
    "s2-week-4",
    "s2-a:submit",
    "s2-a:approve",
    "s2-a:draw",
    "s2-b:submit",
    "s2-b:approve",
    "s2-b:draw",
]
PLAY = ["s2-a-slot-1", "s2-a-slot-2", "s2-a:confirm", "s2-b:confirm", "s-1-w5"]


def encoded(value):
    """Sorted object keys. Array order, numeric kind, booleans and null stay distinct."""
    return json.dumps(
        value,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    ).encode()


def digest(value):
    return sha256(encoded(value)).hexdigest()


def equal(observed, expected):
    if encoded(observed) != encoded(expected):
        raise AssertionError((digest(observed), digest(expected)))


def _unique(items):
    result = dict(items)
    if len(result) != len(items):
        raise ValueError("Duplicate JSON key")
    return result


def read_trace(work, stage, label):
    with gzip.open(work / f"{stage}-{label}.json.gz", "rt") as f:
        records = json.load(f, object_pairs_hook=_unique)
    return receipts(stage, records)


def expected_routes(stage):
    save = ["", "/save", ""]
    command = ["", "/preview", "/execute"]
    if stage == "plan":
        # Two creates, three transitions with retry and recorded visits,
        # roster read, then three commands per draw and one Save per edition.
        return (
            (command + save) * 2
            + (command + ["/execute"] + save + [""]) * 3
            + [""]
            + (command * 3 + save) * 2
            + [""]
        )
    step = ["/preview", "/execute?include_inspection=true"]
    return [""] + (step + save) * 4 + step + ["/execute"] + save


def receipts(stage, records):
    """Require real request ordering, local source identity and fresh readback."""
    assert stage in ("plan", "play")
    equal([r[1] for r in records], expected_routes(stage))
    equal(records[0][:3], ["GET", "", 200])
    start = records[0][-1]
    equal(start["saved"], True)
    head = start["saved_head_revision_id"]
    ids, commands, after, summary = [head], [], {}, []
    draft = request = preview = result = wait_for_read = inspection = None
    for method, route, status, body, reply in records:
        if wait_for_read is not None:
            equal([method, route, status], ["GET", "", 200])
        if method == "GET":
            equal([route, status, body], ["", 200, None])
            equal(reply["saved_head_revision_id"], head)
            equal(
                reply["checkpoint_fingerprint"],
                reply["state"]["checkpoint_fingerprint"],
            )
            if inspection is not None:
                equal(reply, inspection)
                inspection = None
            if wait_for_read is not None:
                equal(reply["saved"], True)
                equal(reply["sporting_saved"], True)
                equal(reply["draft_version"], wait_for_read)
                for key in (
                    "state",
                    "checkpoint_fingerprint",
                    "tour_fingerprint",
                    "edition_evidence",
                    "contributions",
                ):
                    equal(reply[key], draft[key])
                after[commands[-1]] = reply
                wait_for_read = None
            draft = reply
        elif route == "/preview":
            equal([method, status], ["POST", 200])
            equal(reply["command"], body)
            equal(body["expected_saved_head"], head)
            for key in ("tour_fingerprint", "checkpoint_fingerprint"):
                equal(body["expected_" + key], draft[key])
            commands.append(body["command_id"])
            preview, request, result = reply, None, None
        elif route in ("/execute", "/execute?include_inspection=true"):
            equal([method, status], ["POST", 201])
            equal(body["command"], preview["command"])
            equal(body["expected_preview_fingerprint"], preview["preview_fingerprint"])
            equal(body["explicit_confirmation"], True)
            value = reply["result"] if "?" in route else reply
            if "?" in route:
                inspection = reply["inspection"]
            equal(value["command_id"], commands[-1])
            equal(value["manual_save_required"], True)
            equal(value["action"], body["command"]["action"])
            if request is not None:
                assert preview["command"]["action"] == "transition"
                equal(body, request)
                equal(value, result)
            else:
                request, result = body, value
                summary.append(
                    {
                        "command": commands[-1],
                        "source": head,
                        "action": body["command"]["action"],
                        "preview_impact": digest(preview["impact"]),
                        "result": digest(result),
                    }
                )
        elif route == "/save":
            equal([method, status], ["POST", 201])
            equal(draft["saved"], False)
            equal(body["expected_draft_version"], draft["draft_version"])
            equal(body["expected_calendar_tour_fingerprint"], draft["tour_fingerprint"])
            equal(reply["schema_version"], "calendar_tour_save_receipt.v1")
            saved = reply["saved_revision"]
            equal(
                [saved["run_id"], saved["branch_id"], saved["parent_revision_id"]],
                ["run", "branch", head],
            )
            head = saved["revision_id"]
            assert (
                type(head) is str
                and head
                and head not in ids
                and "payload" not in saved
            )
            ids.append(head)
            clean = reply["working_draft"]
            equal([clean["status"], clean["base_saved_revision_id"]], ["clean", head])
            wait_for_read = clean["draft_version"]
            assert type(wait_for_read) is int
        else:
            raise AssertionError((method, route, status))
    equal(commands, PLAN if stage == "plan" else PLAY)
    equal(len(summary), len(commands))
    equal(list(after), PLAN[:5] + [PLAN[7], PLAN[10]] if stage == "plan" else PLAY)
    assert inspection is None and wait_for_read is None and len(ids) == len(after) + 1
    equal(draft, list(after.values())[-1])
    return {
        "count": len(records),
        "heads": ids,
        "commands": summary,
        "after": after,
        "start": start,
        "decoded_sha256": digest(records),
    }


def check_ranking(rows, matches):
    """Six-week validity expires S1 awards when S2 Week 5 opens."""
    winners = {}
    for eid in EDITION_IDS:
        semi_winners = set()
        for stage in ("sf1", "sf2", "final"):
            score = matches[f"{eid}:{stage}"]["result"]
            first, second = score["winner_player_id"], score["loser_player_id"]
            if stage == "final":
                assert {first, second} == semi_winners
                winners[first], winners[second] = (eid, 200), (eid, 120)
            else:
                semi_winners.add(first)
                winners[second] = (eid, 60)
    assert len(winners) == len(rows) == 8 and {row["player_id"] for row in rows} == set(
        winners
    )
    equal([row["points"] for row in rows], [200, 200, 120, 120, 60, 60, 60, 60])
    for rank, row in enumerate(rows, start=1):
        pid = row["player_id"]
        eid, points = winners[pid]
        equal(
            [row["rank"], row["points"], row["disciplinary_zeros"]], [rank, points, []]
        )
        (award,) = row["counted_results"]
        equal(
            [
                award["edition_id"],
                award["player_id"],
                award["main_points"],
                award["qualification_points"],
            ],
            [eid, pid, points, 0],
        )
        equal(
            [award["first_publication_week"], award["validity_weeks"]],
            [{"season_index": 1, "week": 5}, 6],
        )


def development(advance, lifecycle, groups):
    """Independent W6 S2W4 roll calculation for all eight synthetic profiles."""
    equal(advance["seed"], 231)
    equal(
        [advance["completed_week"]["season_index"], advance["completed_week"]["week"]],
        [1, 4],
    )
    equal(lifecycle["week"], advance["completed_week"])
    clock = advance["completed_week"]["calendar"]
    equal(
        [clock["weeks_per_year"], clock["season_start_year_week"], clock["start_year"]],
        [6, 1, 2030],
    )
    source = advance["source_checkpoint_fingerprint"]
    policy = advance["policy"]
    old = policy["weekly_state_policy"]
    age_shift = {
        "Early Bloomer": "early_bloomer",
        "Late Bloomer": "late_bloomer",
        "Standard": "standard",
    }
    roster = {p["player_id"]: p for p in lifecycle["players"]}
    assert len(roster) == len(advance["completed_players"]) == 8
    expected, rolls = [], {}
    for player in advance["completed_players"]:
        pid = player["player_id"]
        profile = roster[pid]
        age_weeks = 6 * (2031 - profile["birth_year"]) + 4 - profile["birth_year_week"]
        retired = age_weeks >= 6 * lifecycle["policy"]["automatic_retirement_age"]
        effective = (
            age_weeks
            - 6 * old[age_shift[player["development_timing"]] + "_shift_years"]
        )
        attributes = dict(player["attributes"])
        assert len(attributes) == len(player["attributes"]) == len(groups) == 57
        assert set(attributes) == set(groups) and all(
            type(x) is int for x in attributes.values()
        )
        grows = (
            effective <= 6 * old["growth_end_age"]
            and round(sum(attributes.values()) / 57) < player["potential_ovr"]
        )
        threshold = max(
            0,
            policy["annual_change_basis_points"]
            + policy["annual_form_influence_basis_points"]
            * (player["current_form"] - player["long_term_form_norm"]),
        )
        whole, residual = divmod(threshold, 60000)
        updated = []
        for key, base in attributes.items():
            decline = (
                "physical_decline_age"
                if groups[key] in ("Physical", "Move")
                else "other_decline_age"
            )
            direction = (
                0
                if retired
                else 1
                if grows
                else -1
                if effective >= 6 * old[decline]
                else 0
            )
            identity = "|".join([policy["policy_id"], source, "231", pid, key]).encode()
            roll = (
                int.from_bytes(blake2b(identity, digest_size=8).digest(), "big") % 60000
            )
            new = min(200, max(0, base + direction * (whole + int(roll < residual))))
            rolls[pid, key] = (base, new, direction, residual, roll)
            updated.append([key, new])
        expected.append(dict(player, attributes=updated))
    equal(advance["developed_players"], expected)
    equal(advance["target_players"], advance["recovered_players"])
    for player, recovered in zip(expected, advance["recovered_players"], strict=True):
        equal(
            [player["player_id"], player["attributes"]],
            [recovered["player_id"], recovered["attributes"]],
        )
    return rolls
