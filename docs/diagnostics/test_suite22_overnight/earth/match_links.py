"""Verify complete MatchResult chains before comparing stock closure processes."""

from __future__ import annotations

import json
from copy import deepcopy

from scripts.profile_native_week_ab import digest, require


def record_links(index, family, rows, key):
    """Use local positions as names for authenticated, ID-dependent hashes."""
    for position, row in enumerate(rows):
        value = row[key]
        require(value not in index, "Repeated match event hash")
        index[value] = [family, position]


def rewrite(index, entry, keys):
    for key in keys:
        require(entry[key] in index, f"Unknown {key} in validated match")
        entry[key] = index[entry[key]]


def linked_result(match):
    """The anchor signs the Saved HEAD. Preserve the topology and every other field."""
    from beta_engine.domain.players.calendar_continuation_match import (
        CalendarContinuationMatch,
    )

    verified = CalendarContinuationMatch.model_validate_json(
        json.dumps(match, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
    )
    require(verified.model_dump(mode="json") == match, "Unexpected match shape")
    result = deepcopy(match["result"])
    rally = result["rally_log"]
    timeline = result["timeline_log"]
    stamina = result["stamina_log"]
    index = {match["log_anchor_hash"]: ["anchor", 0]}
    record_links(index, "rally", rally["events"], "event_hash")
    record_links(index, "timeline", timeline["events"], "event_hash")
    record_links(index, "stamina", stamina["transitions"], "transition_hash")
    for log in (rally, timeline):
        rewrite(index, log, ("input_snapshot_hash", "match_log_hash"))
        for event in log["events"]:
            rewrite(index, event, ("event_hash", "previous_event_hash"))
            if "rally_event_hash" in event:
                rewrite(index, event, ("rally_event_hash",))
    rewrite(index, stamina, ("timeline_log_hash", "match_log_hash"))
    for transition in stamina["transitions"]:
        rewrite(
            index,
            transition,
            (
                "source_timeline_event_hash",
                "transition_hash",
                "previous_transition_hash",
            ),
        )
    return {
        "rallies": len(rally["events"]),
        "timeline_events": len(timeline["events"]),
        "stamina_transitions": len(stamina["transitions"]),
        "linked_result_sha256": digest(result),
    }


def raw_result(match):
    result = match["result"]
    return {
        "match": match["match_id"],
        "command": match["command_id"],
        "saved_head": match["source_saved_head"],
        "checkpoint": match["source_checkpoint_fingerprint"],
        "request": match["request_fingerprint"],
        "anchor": match["log_anchor_hash"],
        "raw_result_sha256": digest(result),
        "raw_match_sha256": digest(match),
        "rally": result["rally_log"]["match_log_hash"],
        "timeline": result["timeline_log"]["match_log_hash"],
        "stamina": result["stamina_log"]["match_log_hash"],
    }


def invalid_matches(match):
    """Damage links only on detached dictionaries after the real test has passed."""
    from pydantic import ValidationError

    original = digest(match)
    damaged = deepcopy(match)
    result = damaged["result"]
    locations = (
        (damaged, "log_anchor_hash"),
        (result["rally_log"]["events"][0], "previous_event_hash"),
        (result["timeline_log"]["events"][0], "event_hash"),
        (result["stamina_log"]["transitions"][0], "source_timeline_event_hash"),
    )
    rejected = {}
    for row, field in locations:
        prior = row[field]
        row[field] = "0" * 64
        try:
            linked_result(damaged)
        except ValidationError as exc:
            rejected[field] = [e["loc"] for e in exc.errors(include_input=False)]
        else:
            raise ValueError(f"{field} escaped match validation")
        finally:
            row[field] = prior
    require(digest(match) == digest(damaged) == original, "Match control changed input")
    return rejected
