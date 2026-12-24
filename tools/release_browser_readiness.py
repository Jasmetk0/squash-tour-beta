"""Recognize exact read-only prerequisites emitted while inspecting an empty Run.

These responses remain recorded diagnostic observations. Recognizing one never
grants scenario acceptance. The contracts bind the production router bodies and
statuses to the actual Run/Branch inspected by the browser.
"""
from __future__ import annotations

from urllib.parse import quote

STOCK_CAPABILITY_PATH = "/admin/gen2/capabilities"
# Exact stock diagnostic Vite origin, never an arbitrary API host.
STOCK_CAPABILITY_URL = "http://127.0.0.1:5173" + STOCK_CAPABILITY_PATH

MISSING_POPULATION = "Calendar match requires a fully Saved v2 initial population"
MISSING_WEEK = "authoritative sporting week state is missing"

# The legacy week-schedule endpoint returns a plain detail string. Its preflight,
# lock, position and policy-gate wrappers use structured detail instead.
_SIMULATION_DETAILS = {
    "calendar-standalone-match": {
        "code": "calendar_match_state_conflict", "message": MISSING_POPULATION,
    },
    "calendar-opening-knockout": {
        "code": "calendar_knockout_state_conflict", "message": MISSING_POPULATION,
    },
    "week-schedule": MISSING_WEEK,
    "week-schedule/preflight": {
        "code": "week_schedule_preflight_conflict", "message": MISSING_WEEK,
    },
    "week-tournament-lock": {
        "code": "week_tournament_lock_inspection_conflict", "message": MISSING_WEEK,
    },
    "pre-alpha/fax-entry-validation-policy-gate": {
        "code": "pre_alpha_fax_entry_validation_policy_gate_conflict",
        "message": MISSING_WEEK,
    },
    "position": {
        "code": "authoritative_simulation_conflict", "message": MISSING_WEEK,
    },
}


def _expected_responses(run: str, branch: str) -> dict:
    run, branch = quote(run, safe=""), quote(branch, safe="")
    prefix = f"/admin/runs/{run}/branches/{branch}/authoritative-simulation/"
    responses = {prefix + suffix: (409, detail) for suffix, detail in _SIMULATION_DETAILS.items()}
    responses[f"/viewer/runs/{run}/rankings/current"] = (
        409, {"code": "viewer_official_ranking_unavailable",
              "message": "Viewer Saved Revision has no ranking component"},
    )
    # This is absent InitialWorld data, not a missing route or foreign scope.
    # The production router exposes str(KeyError(...)), including single quotes.
    responses[f"/admin/players/runs/{run}/branches/{branch}/initial-world"] = (
        404, "'Initial world not found'",
    )
    return responses


def _browser_get_response(record: object) -> bool:
    if not isinstance(record, dict):
        return False
    return (
        (record.get("source"), record.get("method")) == ("browser", "GET")
        and type(record.get("status")) is int
        and not {"failure", "body_read_error"}.intersection(record)
        and record.get("request_body") is None
    )


def _scope(identities: object) -> tuple[str, str] | None:
    if not isinstance(identities, dict):
        return None
    run, branch = identities.get("run_id"), identities.get("branch_id")
    if not all(isinstance(value, str) and value.strip() for value in (run, branch)):
        return None
    return run, branch


def known_prerequisite_error(record: dict, identities: dict) -> bool:
    """Match one real browser GET response, including its scope and exact body.

    Do not substitute this classification for the separate UI, authored-player,
    Saved lineage and native-blocker evidence. Unknown errors always fail.
    """
    if not _browser_get_response(record):
        return False
    scope = _scope(identities)
    if scope is None:
        return False
    path = record.get("path")
    if not isinstance(path, str):
        return False
    expected = _expected_responses(*scope).get(path)
    if expected is None:
        return False
    status, detail = expected
    return record["status"] == status and record.get("response_body") == {"detail": detail}


def known_stock_capability_absence(record: object) -> bool:
    """The stock Vite origin has no opt-in managed Gen II API.

    This is not a Run prerequisite or permission to ignore arbitrary 404s.
    Capture the real same-origin GET and its exact empty Vite response.
    """
    if not _browser_get_response(record):
        return False
    return (
        record.get("url") == STOCK_CAPABILITY_URL
        and record.get("path") == STOCK_CAPABILITY_PATH
        and record["status"] == 404
        and "request_body" in record
        and record.get("response_text") == ""
        and "response_body" not in record
    )


def known_stock_capability_navigation_abort(record: object) -> bool:
    """A cancelled GET is not the absence response and cannot replace one."""
    return isinstance(record, dict) and (
        (record.get("source"), record.get("method")) == ("browser", "GET")
        and record.get("url") == STOCK_CAPABILITY_URL
        and record.get("path") == STOCK_CAPABILITY_PATH
        and record.get("status") is None
        and record.get("failure") == "net::ERR_ABORTED"
        and record.get("request_body") is None
        and not {"response_text", "response_body", "body_read_error"}.intersection(record)
    )


def known_stock_capability_console(message: dict, network: list) -> bool:
    """Only recognize this console error if the actual response was captured."""
    if not isinstance(message, dict) or not isinstance(message.get("location"), dict):
        return False
    return (
        message.get("type") == "error"
        and message["location"].get("url") == STOCK_CAPABILITY_URL
        and message.get("text") == (
            "Failed to load resource: the server responded with a status of 404 (Not Found)"
        )
        and any(known_stock_capability_absence(record) for record in network)
    )
