"""Real legacy Saved-head and Health authority for isolated SQLite test boundaries.

Production fences (`require_supported_legacy_sporting_calendar`, Season
Transition preflight) verify the Branch Saved head's content hash and the
predecessor Health chain. Positive fixtures must install that authority rather
than point at a missing revision; the missing-authority rejection stays live.
"""
from __future__ import annotations

import json

from beta_engine.domain.players.health import carry_health_state_forward
from beta_engine.domain.rankings.official import RankingWeek
from beta_engine.domain.run_revisions import (
    CONTENT_HASH_ALGORITHM,
    INITIAL_SAVED_REVISION_KIND,
    RUN_SAVED_REVISION_PAYLOAD_SCHEMA_VERSION,
    initial_saved_revision_payload,
    saved_revision_content_hash,
)
from beta_engine.infrastructure.db.models import BranchSavedRevisionModel
from beta_engine.infrastructure.db.player_health_state import (
    bootstrap_health_from_week_one_identity,
    put_health,
)


def _canonical_json(value) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"))


def install_legacy_saved_head(
    session,
    *,
    revision_id: str,
    sequence: int = 1,
    parent_revision_id: str | None = None,
    kind: str = INITIAL_SAVED_REVISION_KIND,
    run_id: str = "run",
    branch_id: str = "branch",
    run_display_name: str = "Run",
    run_status: str = "working",
    branch_display_name: str = "Timeline 1",
    timeline_start_season: int = 2000,
    timeline_end_season: int = 2049,
) -> BranchSavedRevisionModel:
    """Add one hash-valid legacy FAX Saved Revision (no `run_calendar`)."""

    payload = initial_saved_revision_payload(
        run_id=run_id,
        display_name=run_display_name,
        run_status=run_status,
        timeline_start_season=timeline_start_season,
        timeline_end_season=timeline_end_season,
        branch_id=branch_id,
        branch_display_name=branch_display_name,
        branch_status="active",
    )
    summary = {"kind": kind, "summary": f"Test legacy Saved head {sequence}"}
    row = BranchSavedRevisionModel(
        revision_id=revision_id,
        run_id=run_id,
        branch_id=branch_id,
        sequence=sequence,
        parent_revision_id=parent_revision_id,
        kind=kind,
        payload_schema_version=RUN_SAVED_REVISION_PAYLOAD_SCHEMA_VERSION,
        content_hash_algorithm=CONTENT_HASH_ALGORITHM,
        content_hash=saved_revision_content_hash(
            revision_id=revision_id,
            run_id=run_id,
            branch_id=branch_id,
            sequence=sequence,
            parent_revision_id=parent_revision_id,
            kind=kind,
            payload_schema_version=RUN_SAVED_REVISION_PAYLOAD_SCHEMA_VERSION,
            payload=payload,
            change_summary=summary,
        ),
        payload_json=_canonical_json(payload),
        change_summary_json=_canonical_json(summary),
    )
    session.add(row)
    return row


def install_empty_health_chain(
    session,
    *,
    through: RankingWeek,
    run_id: str = "run",
    branch_id: str = "branch",
    source_initial_world_fingerprint: str = "world",
):
    """Bootstrap empty W1 Health and carry it week by week to `through`.

    Only first-season boundaries are supported: a later season would need every
    intermediate historical week, which these isolated fixtures do not model.
    """

    if through.season_index != 0:
        raise ValueError("Empty Health chain fixture supports season 0 only")
    health = bootstrap_health_from_week_one_identity(
        session,
        run_id=run_id,
        branch_id=branch_id,
        source_initial_world_fingerprint=source_initial_world_fingerprint,
        player_ids=(),
    )
    for week_number in range(2, through.week + 1):
        health = put_health(
            session,
            carry_health_state_forward(
                health,
                target=RankingWeek(season_index=0, week=week_number),
                target_player_ids=(),
            ),
        )
    assert health.week == through
    return health
