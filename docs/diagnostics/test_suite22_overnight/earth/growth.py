"""Read the two Saved sporting advances after pytest has completed.

This records identity-sensitive inputs and validates the two recorded player
hashes. A draw below the threshold alone does not imply eligibility for growth.
"""

from __future__ import annotations

import hashlib
import json

from scripts.profile_native_week_ab import digest, require


def checkpoint(db, revision):
    from beta_engine.infrastructure.db.calendar_sporting_checkpoint import COMPONENT_KEY

    (row,) = db.execute(
        "SELECT payload_json FROM branch_saved_revisions "
        "WHERE run_id='run' AND branch_id='branch' AND revision_id=?",
        (revision["id"],),
    )
    state = json.loads(row["payload_json"])["content"][COMPONENT_KEY]["state"]
    require(digest(state) == revision["checkpoint"], "Different Saved state")
    require(len(state["players"]) == 8, "Unexpected cohort")
    return state


def draw(event, player_id, attribute):
    width = event["completed_week"]["calendar"]["weeks_per_year"]
    parts = (
        event["policy"]["policy_id"],
        event["source_checkpoint_fingerprint"],
        event["seed"],
        player_id,
        attribute,
    )
    key = "|".join(map(str, parts)).encode()
    raw = hashlib.blake2b(key, digest_size=8).digest()
    return int.from_bytes(raw, "big") % (10000 * width)


def player_record(player, successor, event):
    policy = event["policy"]
    form = player["current_form"] - player["long_term_form_norm"]
    threshold = max(
        0,
        policy["annual_change_basis_points"]
        + form * policy["annual_form_influence_basis_points"],
    )
    pid = player["player_id"]
    require(pid == successor["player_id"], "Changed sporting roster order")
    require(len(player["attributes"]) == 57, "Unrecognized attribute catalog")
    require(
        threshold < 10000 * event["completed_week"]["calendar"]["weeks_per_year"],
        "Expected fractional change",
    )
    changes = []
    for (key, old), (name, new) in zip(
        player["attributes"], successor["attributes"], strict=True
    ):
        require(key == name, "Changed attribute order")
        if old != new:
            roll = draw(event, pid, name)
            require(abs(old - new) == 1 and roll < threshold, "Unexpected change")
            changes.append({"attribute": name, "from": old, "to": new, "draw": roll})
    return {
        "player": pid,
        "before_sha256": digest(player),
        "before_attributes_sha256": digest(player["attributes"]),
        "after_attributes_sha256": digest(successor["attributes"]),
        "threshold": threshold,
        "changes": changes,
    }


def proof(db, previous, current):
    before = checkpoint(db, previous)
    after = checkpoint(db, current)
    event = after["week_events"][-1]
    require(event["source_saved_head"] == previous["id"], "Other development source")
    require(
        event["source_checkpoint_fingerprint"] == previous["checkpoint"],
        "Other checkpoint",
    )
    require(
        event["completed_week"] == before["week"]
        and event["target_week"] == after["week"],
        "Incorrect weekly boundary",
    )
    require(event["seed"] == 431, "Different development seed")
    changes, developed = [], []
    for old, new in zip(before["players"], after["players"], strict=True):
        changes.append(player_record(old, new, event))
        developed.append(dict(old, attributes=new["attributes"]))
    require(
        digest(developed) == event["developed_players_fingerprint"],
        "Development hash mismatch",
    )
    require(
        digest(after["players"]) == event["recovered_players_fingerprint"],
        "Recovery hash mismatch",
    )
    keys = (
        "command_id",
        "seed",
        "completed_week",
        "source_saved_head",
        "source_checkpoint_fingerprint",
        "developed_players_fingerprint",
        "recovered_players_fingerprint",
    )
    return {
        **{key: event[key] for key in keys},
        "policy_id": event["policy"]["policy_id"],
        "policy_sha256": digest(event["policy"]),
        "players": changes,
    }
