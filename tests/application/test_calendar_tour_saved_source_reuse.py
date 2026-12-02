from dataclasses import replace
from types import SimpleNamespace

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session

from beta_engine.application.calendar_tour_saved_source_reuse import (
    remember_saved_sources,
    reusable_saved_sources,
)
from beta_engine.infrastructure.db.repositories import (
    BranchRevisionStateRecord,
    BranchSavedRevisionRecord,
    BranchWorkingDraftRecord,
)

pytestmark = pytest.mark.pr_critical


def test_saved_source_reuse_is_bound_to_the_transaction_and_working_draft():
    checkpoint_schema = "calendar_sporting_checkpoint.v13"
    tour_schema = "calendar_tour_authority.v5"
    saved = BranchSavedRevisionRecord(
        revision_id="head",
        run_id="run",
        branch_id="branch",
        sequence=2,
        parent_revision_id="previous",
        kind="calendar_tour_authority",
        payload_schema_version="run_saved_revision_v1",
        content_hash_algorithm="sha256",
        content_hash="a" * 64,
        payload={
            "content": {
                "calendar_player_sporting_checkpoint": {
                    "state": {"schema_version": checkpoint_schema},
                    "fingerprint": "b" * 64,
                },
                "calendar_tour_authority": {
                    "state": {"schema_version": tour_schema},
                    "fingerprint": "c" * 64,
                },
            }
        },
        change_summary={},
    )
    draft = BranchWorkingDraftRecord(
        draft_id="draft",
        run_id="run",
        branch_id="branch",
        base_revision_id="head",
        status="clean",
        change_count=0,
        draft_version=4,
        draft_schema_version="run_working_draft_v1",
        changes=[],
    )
    revision = BranchRevisionStateRecord("run", "branch", "head", saved, draft)
    checkpoint = SimpleNamespace(schema_version=checkpoint_schema, run_id="run", branch_id="branch")
    tour = SimpleNamespace(
        schema_version=tour_schema,
        run_id="run",
        branch_id="branch",
        checkpoint_fingerprint="b" * 64,
    )
    decoded = (None, checkpoint, tour)
    carrier = {}
    engine = create_engine("sqlite://")
    try:
        with Session(engine) as session:
            with session.begin():
                session.execute(text("SELECT 1"))
                remember_saved_sources(carrier, session, revision, decoded)
                unchanged = replace(revision, saved_revision=replace(saved))
                assert reusable_saved_sources(carrier, session, unchanged) is decoded

                changed = replace(revision, working_draft=replace(draft, draft_version=5))
                assert reusable_saved_sources(carrier, session, changed) is None

            with session.begin():
                session.execute(text("SELECT 1"))
                assert reusable_saved_sources(carrier, session, revision) is None
    finally:
        engine.dispose()
