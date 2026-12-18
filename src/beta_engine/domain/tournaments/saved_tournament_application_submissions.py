"""Strict Saved Revision decoder for tournament application submissions."""

from __future__ import annotations

import hashlib
import json

from beta_engine.domain.tournaments.application_submission_authority import (
    TournamentApplicationSubmissionAuthority,
)

TOURNAMENT_APPLICATION_SUBMISSION_COMPONENT_KEY = (
    "tournament_application_submissions"
)


def _component_fingerprint(
    submissions: tuple[TournamentApplicationSubmissionAuthority, ...],
) -> str:
    body = [item.model_dump(mode="json") for item in submissions]
    return hashlib.sha256(
        json.dumps(body, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


def _canonical(
    submissions: tuple[TournamentApplicationSubmissionAuthority, ...]
    | list[TournamentApplicationSubmissionAuthority],
) -> tuple[TournamentApplicationSubmissionAuthority, ...]:
    return tuple(
        sorted(
            submissions,
            key=lambda item: (
                item.submission_week.ordinal,
                item.decision_slot_ordinal,
                item.application_id,
            ),
        )
    )


def load_saved_application_submissions(
    payload: dict,
    *,
    run_id: str,
    branch_id: str,
) -> tuple[TournamentApplicationSubmissionAuthority, ...] | None:
    component = payload.get("content", {}).get(
        TOURNAMENT_APPLICATION_SUBMISSION_COMPONENT_KEY
    )
    if component is None:
        return None
    if not isinstance(component, dict) or set(component) != {
        "fingerprint",
        "submissions",
    }:
        raise ValueError("Invalid Saved Revision tournament application component")
    raw = component["submissions"]
    if not isinstance(raw, list):
        raise ValueError("Saved tournament application submissions must be a list")
    submissions = tuple(
        TournamentApplicationSubmissionAuthority.model_validate_json(json.dumps(item))
        for item in raw
    )
    if submissions != _canonical(submissions):
        raise ValueError("Saved tournament application submissions are not ordered")
    if len({item.application_id for item in submissions}) != len(submissions):
        raise ValueError("Saved tournament application submissions contain duplicate IDs")
    if any(
        (item.run_id, item.branch_id) != (run_id, branch_id) for item in submissions
    ):
        raise ValueError("Saved tournament application submission scope mismatch")
    if _component_fingerprint(submissions) != component["fingerprint"]:
        raise ValueError("Saved tournament application submission fingerprint mismatch")
    return submissions
