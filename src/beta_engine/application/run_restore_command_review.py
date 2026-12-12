"""Reproduce the reviewed replacement and selective return on a verified clone."""

from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy import text

from beta_engine.application.run_restore_command_profile import (
    METADATA_RESTORE_ADAPTER, RunRestoreAdapter, RunRestoreReplacement, select_run_restore_adapter,
)
from beta_engine.domain.run_branch_archive import fail
from beta_engine.domain.run_restore_command_receipt import REVIEW_SCHEMA
from beta_engine.infrastructure.db.commit_tracking import exclude_from_request_tracking
from beta_engine.infrastructure.db.engine import (
    DatabaseSettings, create_session_factory, create_sqlite_engine,
)
from beta_engine.infrastructure.db.repositories import SimulationPersistenceRepository
from beta_engine.infrastructure.db.run_branch_archive_comparison import compare_same_run
from beta_engine.infrastructure.db.run_restore_inventory import read_run_restore_inventory


@dataclass(frozen=True)
class CompiledRunRestoreReview:
    review: dict
    replacement: RunRestoreReplacement
    projection: object
    same_run_comparison: dict | None = None
    adapter: RunRestoreAdapter = METADATA_RESTORE_ADAPTER

    @property
    def run_id(self):
        return self.review["run_id"]


def plain_connection(session):
    return session.connection().connection.driver_connection


def current_inventory(session, run_id, *, check=None):
    return read_run_restore_inventory(plain_connection(session), run_id, check=check)


def _require_captured_inventory(bundle, session):
    manifest = bundle.manifest
    inventory = current_inventory(
        session, manifest["target_run_id"], check=bundle.budget.check,
    )
    if (
        not inventory.coverage_complete
        or inventory.fingerprint != manifest["target_inventory_fingerprint"]
    ):
        fail("inventory_mismatch", "The independently restored target differs from the preparation.")
    return inventory


def _compile_in_session(bundle, repository, session, reviewed_at):
    check = bundle.budget.check
    before = _require_captured_inventory(bundle, session)
    adapter = select_run_restore_adapter(bundle.archive)
    projection = adapter.read_projection(
        plain_connection(session), bundle.archive.run.run_id, check=check,
    )
    replacement = adapter.replacement_type(bundle.archive, reviewed_at)
    scope = adapter.review_replacement(repository, session, replacement, check=check)
    if not scope["can_replace"]:
        fail("unsupported_restore_profile", f"This source/target pair is outside {adapter.scope_label}: " + str(scope["blockers"]))
    comparison = compare_same_run(repository, session, bundle.archive)
    check()
    candidate = adapter.apply_replacement(repository, session, replacement, check=check)
    check()
    returned = adapter.return_projection(repository, session, projection, check=check)
    check()
    manifest = bundle.manifest
    review = {
        "schema_version": REVIEW_SCHEMA,
        "profile": adapter.profile,
        "run_id": bundle.archive.run.run_id,
        "preparation_fingerprint": bundle.preparation.fingerprint,
        "archive_digest": bundle.archive.raw_digest,
        "backup_sha256": manifest["backup"]["descriptor"]["sha256"],
        "target_fingerprint": before.fingerprint,
        "candidate_fingerprint": candidate.fingerprint,
        "return_fingerprint": returned.fingerprint,
        "reviewed_at": reviewed_at,
    }
    return CompiledRunRestoreReview(review, replacement, projection, comparison, adapter=adapter)


def compile_run_restore_review(bundle, *, reviewed_at):
    """The selected production writer runs only against the private clone.

    The caller already independently restored and verified this file. No
    bootstrap or create_all may change the captured schema before comparison.
    The original Saved storage format comes from the captured Run.
    """
    engine = create_sqlite_engine(DatabaseSettings(url=f"sqlite:///{bundle.database}"))
    exclude_from_request_tracking(engine)
    repository = SimulationPersistenceRepository(
        engine=engine, session_factory=create_session_factory(engine),
    )
    try:
        with repository._session_factory.begin() as session:
            session.execute(text("BEGIN IMMEDIATE"))
            return _compile_in_session(bundle, repository, session, reviewed_at)
    finally:
        engine.dispose()
