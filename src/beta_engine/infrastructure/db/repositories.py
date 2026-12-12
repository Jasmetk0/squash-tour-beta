"""Persistence adapters for season state, snapshots, and tournament history."""

from __future__ import annotations

import hashlib
import json
from contextlib import nullcontext
from contextvars import ContextVar
from dataclasses import dataclass, replace
from threading import Lock
from types import SimpleNamespace
from typing import Callable, Literal

from sqlalchemy import Engine, Select, func, select, text, update
from sqlalchemy.exc import IntegrityError, OperationalError
from sqlalchemy.orm import Session, sessionmaker

from beta_engine.infrastructure.db.native_fork_saved_root import (
    PAYLOAD_SCHEMA as NATIVE_FORK_PAYLOAD_SCHEMA,
    PENDING_STATUS as NATIVE_FORK_PENDING_STATUS,
    load_native_fork_saved_root,
    verify_native_fork_saved_root,
)

from beta_engine.infrastructure.db.saved_revision_branch_review import (
    request_fingerprint as branch_creation_request_fingerprint,
    review_in_session as review_branch_creation_in_session,
    unsupported_fork_content,
)

from beta_engine.application.season_models import (
    RaceSnapshot,
    RankingSnapshot,
    SeasonState,
    TournamentSimulationResult,
)
from beta_engine.application.finals_models import FinalsSimulationResult
from beta_engine.domain.careers import NextSeasonPlayerState, PlayerSeasonTransition
from beta_engine.domain.finals import FinalsQualificationResult, FinalsResult
from beta_engine.domain.rankings import CompletedTournamentPointsInput
from beta_engine.domain.run_revisions import (
    ARCHIVE_COPY_SAVED_REVISION_KIND,
    ARCHIVE_COPY_SAVED_REVISION_PAYLOAD_SCHEMA_VERSION,
    BRANCH_FORK_MATERIALIZED_AUDIT_EVENT_KIND,
    BRANCH_FORK_MATERIALIZED_SAVED_REVISION_KIND,
    branch_fork_materialized_audit_event_id,
    branch_fork_materialized_audit_payload,
    branch_fork_materialized_change_summary,
    BRANCH_RESTORE_AUDIT_EVENT_KIND,
    BRANCH_RESTORE_SAVED_REVISION_KIND,
    CLEAN_WORKING_DRAFT_STATUS,
    CONTENT_HASH_ALGORITHM,
    DIRTY_WORKING_DRAFT_STATUS,
    INITIAL_SAVED_REVISION_KIND,
    INITIAL_SAVED_REVISION_PAYLOAD_SCHEMA_VERSION,
    INITIAL_SAVED_REVISION_SEQUENCE,
    PRE_RESTORE_CHECKPOINT_KIND,
    RUN_SAVED_REVISION_PAYLOAD_SCHEMA_VERSION,
    RUN_WORKING_DRAFT_SCHEMA_VERSION,
    SAVED_REVISION_AUDIT_EVENT_KIND,
    SAVED_REVISION_FORK_WORKING_DRAFT_SCHEMA_VERSION,
    SEASON_TRANSITION_SAVED_REVISION_KIND,
    VIEWER_BRANCH_SELECTION_SAVED_REVISION_KIND,
    WORKING_DRAFT_SCHEMA_VERSION,
    branch_restore_saved_revision_change_summary,
    canonical_json,
    initial_saved_revision_change_summary,
    initial_saved_revision_payload,
    saved_revision_checkpoint_content_hash,
    saved_viewer_branch_id,
    saved_revision_content_hash,
    saved_revision_hash_envelope,
    _saved_revision_content_hash_from_new_canonical_parts,
    viewer_branch_id_from_changes,
    viewer_branch_saved_revision_change_summary,
    viewer_branch_saved_revision_payload,
    viewer_branch_selection_change,
)
from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.run_branches import (
    first_available_timeline_name,
    normalize_branch_display_name,
)

from beta_engine.world_packages import OFFICIAL_FAX_WORLD_ID
from beta_engine.infrastructure.db.models import (
    AdminActionModel,
    BranchForkCommandModel,
    BranchRevisionAuditEventModel,
    BranchSavedRevisionCheckpointModel,
    BranchSavedRevisionModel,
    BranchSimulationCommandModel,
    OfficialBranchSelectionCommandModel,
    OfficialRankingCandidateModel,
    OfficialRankingCommandModel,
    OfficialRankingResultVersionModel,
    OfficialRankingZeroVersionModel,
    OwnedTournamentRankingSourceModel,
    RankingTransitionAuthorityModel,
    TournamentRankingSnapshotAuthorityModel,
    AuthoritativeWorldStateModel,
    PublishedOfficialRankingModel,
    AuthoritativeWeekTransitionReceiptModel,
    AuthoritativeWorldEventModel,
    BranchCheckpointModel,
    BranchStateModel,
    BranchWorkingDraftModel,
    Base,
    CompletedEventMetadataModel,
    FinalsQualificationModel,
    FinalsResultModel,
    NextSeasonPlayerModel,
    PlayerSeasonTransitionModel,
    SeasonRolloverModel,
    CompletedEventModel,
    CompletedTournamentInputModel,
    LegacySimulationRunMappingModel,
    InitialWorldStateModel,
    PlayerHealthWeekStateModel,
    PlayerLifecycleWeekStateModel,
    PlayerTourEntryTriggerModel,
    TournamentApplicationSubmissionAuthorityModel,
    RunEntryDecisionSlotAuthorityModel,
    ResolvedApplicationValidationSlotModel,
    DefinitiveWildCardAssignmentAuthorityModel,
    PlayerSportingWeekStateModel,
    CompletedWeekSportingContextModel,
    RaceSnapshotModel,
    RankingSnapshotModel,
    RunGeneratedPlayerProvenanceModel,
    RunContainerModel,
    SavedRevisionBranchCommandModel,
    RunBranchModel,
    RunProspectModel,
    RunTalentCountryAllocationModel,
    RunTalentPlanModel,
    SeasonStateModel,
    SimulationRunModel,
    SimulationSlotModel,
    SimulationEventGroupModel,
    AuthoritativeSimulationCommandModel,
    AdoptedTournamentAuthorityModel,
    WeekSimulationScheduleModel,
    TournamentEntryFieldVersionModel,
    TournamentWildCardAuthorityModel,
    TournamentDrawInputAuthorityModel,
    TournamentDrawAuthorityModel,
    TournamentDrawRevisionModel,
    TournamentDrawProcessAuthorityModel,
)
from beta_engine.infrastructure.db.saved_revision_rankings import (
    RANKING_COMPONENT_KEY,
    capture_saved_ranking_component,
    load_saved_ranking_component,
    restore_saved_ranking_component,
)
from beta_engine.infrastructure.db.player_state_fork_proof import (
    PlayerStateForkProofError,
    verify_fork_player_state_maps,
)
from beta_engine.domain.rankings.revision_state import (
    ranking_revision_states_equivalent,
)
from beta_engine.infrastructure.db.week_transition_fork_audit import (
    WeekTransitionForkAuditUnsupportedError,
)
from beta_engine.infrastructure.db.week_transition_fork_bundle import (
    bind_event_free_transition_audit_to_ranking_fork,
)
from beta_engine.infrastructure.db.week_transition_fork_install import (
    install_remapped_week_transition_audit,
)
from beta_engine.infrastructure.db.ranking_fork_remap import (
    RankingForkRemapUnsupportedError,
    remap_source_free_ranking_state_for_branch,
)
from beta_engine.infrastructure.db.ranking_revision_state import (
    install_ranking_revision_state,
)
from beta_engine.infrastructure.db.saved_revision_season_closure import (
    SEASON_CLOSURE_COMPONENT_KEY,
    load_saved_revision_season_closure,
    rebind_saved_revision_season_closure,
    rebind_cross_branch_season_closure,
)
from beta_engine.infrastructure.db.season_closing_fork_install import (
    install_verified_fork_season_closings,
)
from beta_engine.infrastructure.db.season_transition_fork_event import (
    SeasonTransitionForkEventError,
    rebind_verified_season_transition_event,
)
from beta_engine.infrastructure.db.initial_world_state import (
    INITIAL_WORLD_COMPONENT_KEY,
    capture_saved_initial_world,
    get_initial_world,
    load_saved_initial_world,
    put_initial_world,
    remap_saved_initial_world_for_branch,
    restore_saved_initial_world,
)
from beta_engine.infrastructure.db.run_package_state import (
    RUN_PACKAGE_COMPONENT_KEY,
    capture_saved_run_package_state,
    load_saved_run_package_state,
    put_run_package_state,
    remap_saved_run_package_state,
    restore_saved_run_package_state,
)
from beta_engine.infrastructure.db.run_tournament_lab_draft_state import (
    RUN_TOURNAMENT_LAB_DRAFT_COMPONENT_KEY,
    capture_saved_run_tournament_lab_drafts,
    load_saved_run_tournament_lab_drafts,
    put_run_tournament_lab_draft,
    remap_saved_run_tournament_lab_drafts,
    restore_saved_run_tournament_lab_drafts,
    saved_run_tournament_lab_draft_component,
)
from beta_engine.infrastructure.db.player_health_state import (
    PLAYER_HEALTH_COMPONENT_KEY,
    bootstrap_health,
    capture_saved_health,
    load_saved_health,
    put_health,
    remap_saved_health_component,
    restore_saved_health,
)
from beta_engine.infrastructure.db.player_lifecycle_state import (
    PLAYER_LIFECYCLE_COMPONENT_KEY,
    bootstrap_lifecycle,
    capture_saved_lifecycle,
    load_saved_lifecycle,
    put_lifecycle,
    remap_saved_lifecycle_component,
    restore_saved_lifecycle,
)
from beta_engine.infrastructure.db.player_tour_entry_triggers import (
    PLAYER_TOUR_ENTRY_COMPONENT_KEY,
    capture_saved_tour_entry_triggers,
    load_saved_tour_entry_triggers,
    remap_saved_tour_entry_triggers_component,
    restore_saved_tour_entry_triggers,
)
from beta_engine.infrastructure.db.run_entry_decision_slots import (
    RUN_ENTRY_DECISION_SLOT_COMPONENT_KEY,
    capture_saved_run_entry_decision_slots,
    load_saved_run_entry_decision_slots,
    remap_saved_run_entry_decision_slots_component,
    restore_saved_run_entry_decision_slots,
    validate_saved_entry_match_slot_collisions,
)
from beta_engine.infrastructure.db.application_validation_slots import (
    APPLICATION_VALIDATION_SLOT_COMPONENT_KEY,
    capture_saved_application_validation_slots,
    load_saved_application_validation_slots,
    remap_saved_application_validation_slots_component,
    restore_saved_application_validation_slots,
)
from beta_engine.infrastructure.db.tournament_application_submissions import (
    TOURNAMENT_APPLICATION_SUBMISSION_COMPONENT_KEY,
    capture_saved_application_submissions,
    load_saved_application_submissions,
    remap_saved_application_submissions_component,
    restore_saved_application_submissions,
)
from beta_engine.infrastructure.db.definitive_wild_card_assignments import (
    DEFINITIVE_WILD_CARD_ASSIGNMENT_COMPONENT_KEY,
    capture_saved_definitive_wild_card_assignments,
    load_saved_definitive_wild_card_assignments,
    remap_saved_definitive_wild_card_assignments_component,
    restore_saved_definitive_wild_card_assignments,
)
from beta_engine.infrastructure.db.player_sporting_state import (
    PLAYER_SPORTING_COMPONENT_KEY,
    bootstrap_sporting,
    capture_saved_sporting,
    load_saved_sporting_bundle,
    put_completed_context,
    put_sporting,
    remap_saved_sporting_component,
    restore_saved_sporting,
)
from beta_engine.infrastructure.db.calendar_standalone_match_state import (
    COMPONENT_KEY as CALENDAR_MATCH_COMPONENT_KEY,
    capture_saved_calendar_match,
    load_saved_calendar_match,
    load_saved_calendar_sources,
    restore_saved_calendar_match,
)
from beta_engine.infrastructure.db.simulation_slot_state import (
    COMPONENT_KEY as SIMULATION_SLOT_COMPONENT_KEY,
    capture_saved_simulation_slots,
    load_saved_simulation_slot_component,
    restore_saved_simulation_slots,
)
from beta_engine.infrastructure.db.player_slot_fork_remap import (
    remap_coupled_player_slot_history,
)
from beta_engine.infrastructure.db.simulation_slot_fork_remap import (
    SimulationSlotForkRemapUnsupportedError,
)
from beta_engine.infrastructure.db.saved_revision_restore_coverage import (
    SUPPORTED_CONTENT_KEYS,
    active_transient_restore_blockers,
    missing_component_coverage,
    missing_run_scoped_reference_coverage,
)
from beta_engine.infrastructure.db.run_prospect_source_state import (
    RUN_PROSPECT_SOURCE_COMPONENT_KEY,
    capture_run_prospect_source_snapshot,
    capture_saved_run_prospect_source,
    load_saved_run_prospect_source,
    validate_live_run_prospect_source_against_saved,
)
from beta_engine.infrastructure.db.checkpoint_boundaries import (
    BRANCH_CHECKPOINT_COMMAND_KIND_CAPTURE_COMPLETED_EVENT_LEGACY_STATE,
    BRANCH_CHECKPOINT_COMMAND_KIND_CAPTURE_COMPLETED_WEEK_LEGACY_STATE,
    BRANCH_CHECKPOINT_COMMAND_KIND_CAPTURE_CURRENT_LEGACY_STATE,
    BRANCH_CHECKPOINT_COMMAND_KIND_CAPTURE_ADMIN_ACTION_LEGACY_STATE,
    BRANCH_CHECKPOINT_COMMAND_KIND_CAPTURE_INITIAL,
    BRANCH_CHECKPOINT_COMMAND_KIND_CAPTURE_SEASON_ROLLOVER_LEGACY_STATE,
    BRANCH_CHECKPOINT_COMMAND_KIND_CAPTURE_BOOTSTRAP_START_LEGACY_STATE,
    BRANCH_CHECKPOINT_COMMAND_KIND_FORK_BRANCH,
    BRANCH_CHECKPOINT_COMMAND_KIND_SIMULATE_NEXT_MATCH_BRANCH,
    BRANCH_CHECKPOINT_COMMAND_KIND_SIMULATE_NEXT_ROUND_BRANCH,
    BRANCH_CHECKPOINT_COMMAND_KIND_SIMULATE_NEXT_WEEK_BRANCH,
    BRANCH_CHECKPOINT_COMMAND_KIND_SIMULATE_NEXT_TOURNAMENT_BRANCH,
    BRANCH_CHECKPOINT_COMMAND_KIND_SIMULATE_FULL_SEASON_BRANCH,
    BRANCH_CHECKPOINT_COMMAND_KIND_SIMULATE_WORLD_TOUR_FINALS_BRANCH,
    BRANCH_CHECKPOINT_COMMAND_BOUNDARY_AFTER_ATOMIC_FORK_MATERIALIZATION,
    BRANCH_CHECKPOINT_COMMAND_BOUNDARY_AFTER_BRANCH_NEXT_MATCH_PERSISTED,
    BRANCH_CHECKPOINT_COMMAND_BOUNDARY_AFTER_BRANCH_NEXT_ROUND_PERSISTED,
    BRANCH_CHECKPOINT_COMMAND_BOUNDARY_AFTER_BRANCH_NEXT_WEEK_PERSISTED,
    BRANCH_CHECKPOINT_COMMAND_BOUNDARY_AFTER_BRANCH_NEXT_TOURNAMENT_PERSISTED,
    BRANCH_CHECKPOINT_COMMAND_BOUNDARY_AFTER_BRANCH_FULL_SEASON_PERSISTED,
    BRANCH_CHECKPOINT_COMMAND_BOUNDARY_AFTER_BRANCH_WORLD_TOUR_FINALS_PERSISTED,
    BRANCH_CHECKPOINT_KIND_BRANCH_FORK_START,
    BRANCH_CHECKPOINT_KIND_CURRENT_STATE_CAPTURE,
    BRANCH_CHECKPOINT_KIND_ADMIN_ACTION_APPLIED,
    BRANCH_CHECKPOINT_KIND_EVENT_COMPLETED,
    BRANCH_CHECKPOINT_KIND_INITIAL,
    BRANCH_CHECKPOINT_KIND_SEASON_ROLLOVER,
    BRANCH_CHECKPOINT_KIND_BOOTSTRAP_START,
    BRANCH_CHECKPOINT_KIND_WEEK_COMPLETED,
)

_active_saved_revision_proofs: ContextVar[frozenset[tuple[int, str]]] = ContextVar(
    "active_saved_revision_proofs", default=frozenset()
)

SnapshotKind = Literal["tournament", "week"]


def _to_json(payload: object) -> str:
    return json.dumps(payload, sort_keys=True, separators=(",", ":"))


def _working_proof_and_saved_json(saved_head_revision_id, payload):
    """Match the Working proof hash and retain an equivalent Saved encoding."""
    text = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    proof = (saved_head_revision_id, hashlib.sha256(text.encode("utf-8")).hexdigest())
    # Both JSON encoders escape the C0 controls. The ASCII writer also
    # escapes DEL (0x7F), so isascii() alone does not establish exact bytes.
    return proof, text if text.isascii() and "\x7f" not in text else None


def _from_json(payload: str) -> object:
    return json.loads(payload)


@dataclass(frozen=True)
class SimulationRunInfo:
    run_id: str
    season: int
    seed: int
    config_version: str | None = None
    config_fingerprint: str | None = None
    world_id: str = OFFICIAL_FAX_WORLD_ID
    world_generation_fingerprint: str | None = None
    parent_run_id: str | None = None
    source_type: str = "fresh_seed"
    source_rollover_run_id: str | None = None
    source_rollover_from_season: int | None = None
    source_rollover_to_season: int | None = None


@dataclass(frozen=True)
class RunLineageRecord:
    run_id: str
    parent_run_id: str | None
    source_type: str
    source_rollover_run_id: str | None
    source_rollover_from_season: int | None
    source_rollover_to_season: int | None
    world_id: str = OFFICIAL_FAX_WORLD_ID


@dataclass(frozen=True)
class RunContainerRecord:
    run_id: str
    display_name: str | None
    storage_kind: str
    read_only: bool
    world_id: str | None
    world_package_fingerprint: str | None
    config_version: str | None
    config_fingerprint: str | None
    global_seed: int | None
    timeline_start_season: int
    timeline_end_season: int
    official_branch_id: str | None
    status: str
    metadata: dict[str, object]
    mapped_simulation_run_count: int = 0

    @property
    def viewer_branch_id(self) -> str | None:
        """Canonical product name for the legacy persistence pointer."""

        return self.official_branch_id


@dataclass(frozen=True)
class RunBranchRecord:
    branch_id: str
    run_id: str
    display_name: str
    status: str
    read_only: bool
    branch_seed: int | None
    forked_from_branch_id: str | None
    forked_from_checkpoint_id: str | None
    head_checkpoint_id: str | None
    legacy_simulation_run_id: str | None
    metadata: dict[str, object]
    saved_head_revision_id: str | None = None
    forked_from_saved_revision_id: str | None = None
    is_official: bool = False

    @property
    def is_viewer_branch(self) -> bool:
        """Canonical product name for the legacy compatibility flag."""

        return self.is_official


@dataclass(frozen=True)
class BranchSavedRevisionRecord:
    revision_id: str
    run_id: str
    branch_id: str
    sequence: int
    parent_revision_id: str | None
    kind: str
    payload_schema_version: str
    content_hash_algorithm: str
    content_hash: str
    payload: dict[str, object]
    change_summary: dict[str, object]
    created_at: str | None = None


# Saved Revision kind of an explicit all-Branch Run horizon extension (its Run
# calendar differs from every earlier revision's).
_HORIZON_EXTENSION_KIND = "run_calendar_horizon_extension"

# Metadata-only proofs (payload/change summary are empty), keyed by complete
# physical signatures. The bound must exceed the longest lineage a read walks;
# see docs/NATIVE_LONG_RUN_SAVED_READ_PERFORMANCE.md.
MAX_VALIDATED_REVISION_PROOFS = 4096


@dataclass(frozen=True)
class BranchSavedRevisionHistoryRecord:
    """Validated oldest-to-newest Saved Revision lineage for one Branch."""

    run_id: str
    branch_id: str
    saved_head_revision_id: str
    saved_revisions: tuple[BranchSavedRevisionRecord, ...]


def _saved_revision_record_content_hash(
    revision: BranchSavedRevisionRecord,
) -> str:
    return saved_revision_content_hash(
        revision_id=revision.revision_id,
        run_id=revision.run_id,
        branch_id=revision.branch_id,
        sequence=revision.sequence,
        parent_revision_id=revision.parent_revision_id,
        kind=revision.kind,
        payload_schema_version=revision.payload_schema_version,
        payload=revision.payload,
        change_summary=revision.change_summary,
    )


def _saved_revision_model_content_hash(
    model: BranchSavedRevisionModel, revision: BranchSavedRevisionRecord,
) -> str:
    """The SAME content hash, computed over the actual stored payload bytes.

    ``revision`` must be the record just decoded from exactly
    ``model.payload_json``. The hash is defined over
    ``canonical_json(json.loads(payload_json))``. When those exact stored
    characters are PROVEN to already be that canonical encoding (byte-identical
    proven segments are compared, every other segment is decoded and re-encoded,
    see canonical_text.py), hashing them is hashing the defined input. Any other
    text takes the ordinary full re-encoding. No declared hash is trusted.
    """
    from beta_engine.infrastructure.db.canonical_text import PROOFS
    from beta_engine.infrastructure.db.exact_text_digest import known_framed_sha256
    from beta_engine.infrastructure.db.text_regions import sha256_update_text

    if (revision.revision_id, revision.run_id, revision.branch_id, revision.sequence,
            revision.parent_revision_id, revision.kind, revision.payload_schema_version) != (
            model.revision_id, model.run_id, model.branch_id, model.sequence,
            model.parent_revision_id, model.kind, model.payload_schema_version):
        return _saved_revision_record_content_hash(revision)
    proof = PROOFS.prove(model.payload_json, scope=model.run_id)
    if proof is None:
        return _saved_revision_record_content_hash(revision)
    prefix, suffix = _content_hash_frame(revision)
    # The same digest of the same bytes, when this cold walk already hashed
    # exactly these characters (by their bound SHA-256) in this frame.
    known = known_framed_sha256(proof.sha256, len(proof.text), prefix, suffix)
    if known is not None:
        return known
    digest = hashlib.sha256(prefix)
    # proof.text.encode("utf-8"), hashed piecewise without a full copy.
    sha256_update_text(digest, proof.text, 0, len(proof.text))
    digest.update(suffix)
    return digest.hexdigest()


def _declared_content_hash_frame(model: BranchSavedRevisionModel):
    """The content hash frame built from a row's own columns, or None.

    Only a candidate: a framed digest computed with it is reused solely where
    validation derives the SAME frame bytes from the decoded record.
    """
    try:
        change_summary = _from_json(model.change_summary_json)
        return _content_hash_frame(SimpleNamespace(
            revision_id=model.revision_id, run_id=model.run_id, branch_id=model.branch_id,
            sequence=model.sequence, parent_revision_id=model.parent_revision_id, kind=model.kind,
            payload_schema_version=model.payload_schema_version, change_summary=change_summary,
        ))
    except (TypeError, ValueError, RecursionError):
        return None


def _content_hash_frame(revision) -> tuple[bytes, bytes]:
    """The canonical envelope bytes before and after the payload's encoding.

    ``canonical_json(envelope)`` is ``prefix + canonical_json(payload) + suffix``
    (sorted keys, no whitespace), so the content hash is
    ``sha256(prefix + payload_text + suffix)`` for a proven-canonical payload text.
    """
    envelope = saved_revision_hash_envelope(
        revision_id=revision.revision_id, run_id=revision.run_id,
        branch_id=revision.branch_id, sequence=revision.sequence,
        parent_revision_id=revision.parent_revision_id, kind=revision.kind,
        payload_schema_version=revision.payload_schema_version,
        payload=None, change_summary=revision.change_summary,
    )
    parts = [b"{"]
    frame = None
    for index, key in enumerate(sorted(envelope)):
        if index:
            parts.append(b",")
        parts.append(canonical_json(key).encode("utf-8") + b":")
        if key == "payload":
            frame = b"".join(parts)
            parts = []
        else:
            parts.append(canonical_json(envelope[key]).encode("utf-8"))
    parts.append(b"}")
    return frame, b"".join(parts)


def _declared_global_identity(model: BranchSavedRevisionModel):
    """Declared (checkpoint, Tour) fingerprints from proven text; selection only."""
    from beta_engine.infrastructure.db.canonical_text import PROOFS, span

    if not isinstance(model.payload_json, str):
        return None
    proof = PROOFS.prove(model.payload_json, scope=model.run_id)
    if proof is None:
        return None
    identity = []
    for key in ('calendar_player_sporting_checkpoint', 'calendar_tour_authority'):
        text = span(proof, ('content', key, 'fingerprint'))
        value = json.loads(text) if text is not None else None
        if type(value) is not str:
            return None
        identity.append(value)
    return tuple(identity)


def _saved_revision_validation_signature(model: BranchSavedRevisionModel) -> tuple:
    """Bind a metadata-only proof to the complete physical revision bytes."""
    from beta_engine.infrastructure.db.exact_text_digest import row_text_sha256

    return (
        model.revision_id, model.run_id, model.branch_id, model.sequence,
        model.parent_revision_id, model.kind, model.payload_schema_version,
        model.content_hash_algorithm, model.content_hash, model.created_at,
        row_text_sha256(model, "payload_json"),
        row_text_sha256(model, "change_summary_json"),
    )


@dataclass(frozen=True)
class BranchWorkingDraftRecord:
    draft_id: str
    run_id: str
    branch_id: str
    base_revision_id: str
    status: str
    change_count: int
    draft_version: int
    draft_schema_version: str
    changes: list[object]
    updated_at: str | None = None

    @property
    def has_changes(self) -> bool:
        return self.status == DIRTY_WORKING_DRAFT_STATUS or self.change_count > 0


@dataclass(frozen=True)
class BranchRevisionStateRecord:
    run_id: str
    branch_id: str
    saved_head_revision_id: str
    saved_revision: BranchSavedRevisionRecord
    working_draft: BranchWorkingDraftRecord


@dataclass(frozen=True)
class ViewerBranchWorkingDraftRecord:
    run_id: str
    branch_id: str
    draft_id: str
    base_saved_revision_id: str
    saved_viewer_branch_id: str
    proposed_viewer_branch_id: str
    current_viewer_branch_id: str
    status: str
    change_count: int
    draft_version: int

    @property
    def can_save(self) -> bool:
        return self.status == DIRTY_WORKING_DRAFT_STATUS and self.change_count > 0


@dataclass(frozen=True)
class BranchRevisionAuditEventRecord:
    audit_event_id: str
    run_id: str
    branch_id: str
    saved_revision_id: str
    event_kind: str
    payload: dict[str, object]
    created_at: str | None = None


@dataclass(frozen=True)
class ViewerBranchSaveResult:
    run_id: str
    branch_id: str
    previous_viewer_branch_id: str
    viewer_branch_id: str
    saved_revision: BranchSavedRevisionRecord
    working_draft: ViewerBranchWorkingDraftRecord
    audit_event: BranchRevisionAuditEventRecord


@dataclass(frozen=True)
class BranchSavedRevisionCheckpointRecord:
    checkpoint_id: str
    run_id: str
    branch_id: str
    saved_revision_id: str
    target_saved_revision_id: str
    restore_saved_revision_id: str
    kind: str
    draft_id: str
    draft_version: int
    viewer_branch_id: str
    content_hash_algorithm: str
    content_hash: str
    created_at: str | None = None


@dataclass(frozen=True)
class BranchSavedRevisionRestoreResult:
    run_id: str
    branch_id: str
    previous_saved_head_revision_id: str
    target_saved_revision_id: str
    previous_viewer_branch_id: str
    viewer_branch_id: str
    safety_checkpoint: BranchSavedRevisionCheckpointRecord
    saved_revision: BranchSavedRevisionRecord
    working_draft: ViewerBranchWorkingDraftRecord
    audit_event: BranchRevisionAuditEventRecord


@dataclass(frozen=True)
class SavedRevisionRestorePreflightBlocker:
    code: str
    message: str


@dataclass(frozen=True)
class BranchSavedRevisionRestorePreflight:
    run_id: str
    branch_id: str
    target_saved_revision_id: str
    saved_head_revision_id: str
    draft_version: int
    current_viewer_branch_id: str
    target_viewer_branch_id: str | None
    can_restore: bool
    blockers: tuple[SavedRevisionRestorePreflightBlocker, ...]


class BranchRevisionStateError(ValueError):
    """Base error for a Branch whose Saved Revision/Draft boundary is unusable."""


class BranchRevisionStateNotFoundError(BranchRevisionStateError):
    """Raised when the requested Branch does not exist."""


class BranchRevisionStateConflictError(BranchRevisionStateError):
    """Raised when persisted revision and draft pointers are incoherent."""


class SavedRevisionHistoryError(ValueError):
    """Base error for the validated Saved Revision history read model."""


class SavedRevisionHistoryNotFoundError(SavedRevisionHistoryError):
    """Raised when the requested Run, Branch, or reachable Revision is absent."""


class SavedRevisionHistoryConflictError(SavedRevisionHistoryError):
    """Raised when persisted Saved Revision lineage is incoherent or corrupt."""


class WorkingDraftSaveError(ValueError):
    """Base error for staging or saving product-level Working Draft changes."""


class WorkingDraftNotFoundError(WorkingDraftSaveError):
    """Raised when a Run, editing Branch, or target Branch does not exist."""


class WorkingDraftConflictError(WorkingDraftSaveError):
    """Raised when the draft cannot be staged or saved coherently."""


class WorkingDraftVersionConflictError(WorkingDraftConflictError):
    """Raised when a caller attempts to mutate a stale draft version."""


class WorkingDraftIdentityConflictError(WorkingDraftConflictError):
    """Raised when a generated Saved Revision or audit identity collides."""


class SavedRevisionRestoreError(ValueError):
    """Base error for restoring the current Branch from its Saved Revision."""


class SavedRevisionRestoreNotFoundError(SavedRevisionRestoreError):
    """Raised when the Run, Branch, or reachable target revision is absent."""


class SavedRevisionRestoreConflictError(SavedRevisionRestoreError):
    """Raised when restore would violate history or current-state safety."""


class SavedRevisionRestoreVersionConflictError(SavedRevisionRestoreConflictError):
    """Raised when a restore request is based on stale mutable pointers."""


class SavedRevisionRestoreIdentityConflictError(SavedRevisionRestoreConflictError):
    """Raised when any generated restore identity is already in use."""


class SavedRevisionRestoreUnsupportedError(SavedRevisionRestoreConflictError):
    """Raised when current persistence cannot restore the whole captured state."""


class RunContainerCreationConflictError(ValueError):
    """Base error for an atomic product Run creation conflict."""


class RunDisplayNameConflictError(RunContainerCreationConflictError):
    """Raised when an active or archived Run already reserves the name."""


class RunIdentityConflictError(RunContainerCreationConflictError):
    """Raised when a generated Run or Branch identity is already in use."""


class SavedRevisionBranchForkError(ValueError):
    """Base error for creating a Branch from an immutable Saved Revision."""


class SavedRevisionBranchForkNotFoundError(SavedRevisionBranchForkError):
    """Raised when the Run or source Saved Revision does not exist."""


class SavedRevisionBranchForkConflictError(SavedRevisionBranchForkError):
    """Raised when the requested fork cannot preserve Run history integrity."""


class BranchDisplayNameConflictError(SavedRevisionBranchForkConflictError):
    """Raised when a Branch name is already reserved inside its Run."""


class BranchCreationIdentityConflictError(SavedRevisionBranchForkConflictError):
    """Raised when a generated Branch or Working Draft id is already in use."""


@dataclass(frozen=True)
class BranchExecutionTarget:
    """Read-only legacy execution namespace bound to an executable Branch.

    This compatibility target deliberately contains no mutable simulation state.
    Future branch commands can resolve a Branch first, then pass only
    ``legacy_simulation_run_id`` to the unchanged legacy simulation services.
    """

    branch_id: str
    product_run_id: str
    legacy_simulation_run_id: str
    branch_status: str
    branch_read_only: bool
    is_official: bool
    display_name: str
    branch_seed: int | None
    head_checkpoint_id: str | None


class ViewerOfficialRunContextNotFoundError(ValueError):
    """Raised when a requested Product Run does not exist."""


class ViewerOfficialRunContextConflictError(ValueError):
    """Raised when a Product Run cannot yield a coherent official Viewer context."""


@dataclass(frozen=True)
class ViewerOfficialRunContext:
    product_run_id: str
    product_run_display_name: str
    product_run_status: str
    product_run_storage_kind: str
    product_run_read_only: bool
    official_branch_id: str
    official_branch_display_name: str
    official_branch_status: str
    official_branch_read_only: bool
    official_branch_seed: int | None
    saved_head_revision_id: str
    legacy_simulation_run_id: str | None
    head_checkpoint_id: str | None
    head_checkpoint_kind: str | None
    current_season: int | None
    current_week: int | None
    current_event_id: str | None
    current_event_sequence: int | None
    resolution_version: str = "viewer_saved_revision_v2"


@dataclass(frozen=True)
class ViewerSavedRevisionSnapshot:
    """Verified immutable public boundary shared by Viewer read models."""

    context: ViewerOfficialRunContext
    revision: BranchSavedRevisionRecord
    ranking: object | None
    simulation_slot_component: dict[str, object] | None
    definitive_wild_cards: tuple[object, ...] | None
    run_package_state: object | None = None
    calendar_tour: object | None = None


class BranchExecutionTargetResolutionError(ValueError):
    """Raised when a Branch cannot safely target legacy simulation execution."""


class BranchExecutionTargetNotFoundError(BranchExecutionTargetResolutionError):
    """The selected Branch points at a missing legacy execution namespace."""


class BranchExecutionTargetConflictError(BranchExecutionTargetResolutionError):
    """The selected Branch is present but not executable in its current state."""


@dataclass(frozen=True)
class LegacyRunCloneInventorySection:
    """Deterministic, bounded inventory of one legacy-run persistence section."""

    name: str
    count: int
    content_hash: str
    copy_policy: str = "copy"


@dataclass(frozen=True)
class LegacyRunCloneInventory:
    """Read-only persistence inventory required by a future legacy-run clone."""

    source_legacy_simulation_run_id: str
    source_product_run_id: str | None
    source_branch_id: str | None
    source_checkpoint_id: str | None
    source_checkpoint_kind: str | None
    season: int | None
    week: int | None
    next_event_index: int | None
    sections: tuple[LegacyRunCloneInventorySection, ...]
    inventory_hash: str


@dataclass(frozen=True)
class LegacyRunClonePreflightResult:
    """Fail-closed readiness result; this does not create, fork, or restore anything."""

    inventory: LegacyRunCloneInventory
    clone_safe: bool
    unsupported_reasons: tuple[str, ...]


class LegacyRunClonePreflightError(ValueError):
    """Raised when the source legacy simulation run cannot be inspected."""


class UnsupportedCloneSourceError(LegacyRunClonePreflightError):
    """Raised when an explicit clone source does not exist."""


class LegacyRunCloneError(ValueError):
    """Raised when a legacy namespace clone cannot be completed safely."""


class UnsafeLegacyRunCloneSourceError(LegacyRunCloneError):
    """Raised when clone preflight or checkpoint validation fails closed."""


class LegacyRunCloneTargetExistsError(LegacyRunCloneError):
    """Raised when a target legacy simulation-run namespace already exists."""


class BranchForkError(ValueError):
    """Raised when an internal atomic Branch fork cannot complete."""


class BranchForkValidationError(BranchForkError):
    """Raised when a fork command violates a fail-closed invariant."""


class BranchForkTargetExistsError(BranchForkError):
    """Raised when a requested Branch or legacy namespace target already exists."""


class BranchForkIdempotencyConflictError(BranchForkError):
    """Raised when a command id is reused with different content."""


class BranchForkSourceStateMismatchError(BranchForkValidationError):
    """Raised when persisted source state cannot prove the requested fork boundary."""


class BranchSimulationError(ValueError):
    """Base error for atomic Branch simulation commands."""


class BranchSimulationValidationError(BranchSimulationError):
    pass


class BranchSimulationConflictError(BranchSimulationError):
    pass


class BranchSimulationIdempotencyConflictError(BranchSimulationConflictError):
    pass


@dataclass(frozen=True)
class BranchSimulateNextMatchCommand:
    product_run_id: str
    branch_id: str
    expected_head_checkpoint_id: str
    command_id: str
    audit_reason: str
    explicit_confirmation: bool


@dataclass(frozen=True)
class BranchSimulateNextMatchResult:
    product_run_id: str
    branch_id: str
    legacy_simulation_run_id: str
    command_id: str
    request_fingerprint: str
    idempotent_replay: bool
    previous_head_checkpoint_id: str
    new_head_checkpoint_id: str
    previous_season: int
    previous_week: int | None
    previous_event_id: str | None
    previous_event_sequence: int | None
    current_season: int
    current_week: int | None
    current_event_id: str | None
    current_event_sequence: int | None
    official_branch_changed: bool
    simulation_result: dict[str, object]


@dataclass(frozen=True)
class BranchSimulateNextRoundCommand:
    product_run_id: str
    branch_id: str
    expected_head_checkpoint_id: str
    command_id: str
    audit_reason: str
    explicit_confirmation: bool


@dataclass(frozen=True)
class BranchSimulateNextRoundResult:
    product_run_id: str
    branch_id: str
    legacy_simulation_run_id: str
    command_id: str
    request_fingerprint: str
    idempotent_replay: bool
    previous_head_checkpoint_id: str
    new_head_checkpoint_id: str
    previous_season: int
    previous_week: int | None
    previous_event_id: str | None
    previous_event_sequence: int | None
    current_season: int
    current_week: int | None
    current_event_id: str | None
    current_event_sequence: int | None
    official_branch_changed: bool
    simulation_result: dict[str, object]


@dataclass(frozen=True)
class BranchSimulateNextWeekCommand:
    product_run_id: str
    branch_id: str
    expected_head_checkpoint_id: str
    command_id: str
    audit_reason: str
    explicit_confirmation: bool


@dataclass(frozen=True)
class BranchSimulateNextWeekResult:
    product_run_id: str
    branch_id: str
    legacy_simulation_run_id: str
    command_id: str
    request_fingerprint: str
    idempotent_replay: bool
    previous_head_checkpoint_id: str
    new_head_checkpoint_id: str
    previous_season: int
    previous_week: int | None
    previous_event_id: str | None
    previous_event_sequence: int | None
    current_season: int
    current_week: int | None
    current_event_id: str | None
    current_event_sequence: int | None
    official_branch_changed: bool
    simulation_result: dict[str, object]


@dataclass(frozen=True)
class BranchSimulateNextTournamentCommand:
    product_run_id: str
    branch_id: str
    expected_head_checkpoint_id: str
    command_id: str
    audit_reason: str
    explicit_confirmation: bool


@dataclass(frozen=True)
class BranchSimulateNextTournamentResult:
    product_run_id: str
    branch_id: str
    legacy_simulation_run_id: str
    command_id: str
    request_fingerprint: str
    idempotent_replay: bool
    previous_head_checkpoint_id: str
    new_head_checkpoint_id: str
    previous_season: int
    previous_week: int | None
    previous_event_id: str | None
    previous_event_sequence: int | None
    current_season: int
    current_week: int | None
    current_event_id: str | None
    current_event_sequence: int | None
    official_branch_changed: bool
    simulation_result: dict[str, object]


@dataclass(frozen=True)
class BranchSimulateFullSeasonCommand:
    product_run_id: str
    branch_id: str
    expected_head_checkpoint_id: str
    command_id: str
    audit_reason: str
    explicit_confirmation: bool


@dataclass(frozen=True)
class BranchSimulateFullSeasonResult:
    product_run_id: str
    branch_id: str
    legacy_simulation_run_id: str
    command_id: str
    request_fingerprint: str
    idempotent_replay: bool
    previous_head_checkpoint_id: str
    new_head_checkpoint_id: str
    previous_season: int
    previous_week: int | None
    previous_event_id: str | None
    previous_event_sequence: int | None
    current_season: int
    current_week: int | None
    current_event_id: str | None
    current_event_sequence: int | None
    official_branch_changed: bool
    simulation_result: dict[str, object]


@dataclass(frozen=True)
class BranchSimulateWorldTourFinalsCommand:
    product_run_id: str
    branch_id: str
    expected_head_checkpoint_id: str
    command_id: str
    audit_reason: str
    explicit_confirmation: bool


@dataclass(frozen=True)
class BranchSimulateWorldTourFinalsResult:
    product_run_id: str
    branch_id: str
    legacy_simulation_run_id: str
    command_id: str
    request_fingerprint: str
    idempotent_replay: bool
    previous_head_checkpoint_id: str
    new_head_checkpoint_id: str
    previous_season: int
    previous_week: int | None
    previous_event_id: str | None
    previous_event_sequence: int | None
    current_season: int
    current_week: int | None
    current_event_id: str | None
    current_event_sequence: int | None
    official_branch_changed: bool
    finals: FinalsSimulationResult


@dataclass(frozen=True)
class ReviewedFinalsPhaseDescriptor:
    qualification_exists: bool
    qualification_hash: str | None
    result_exists: bool
    result_hash: str | None


@dataclass(frozen=True)
class _BranchSimulationActionSpec:
    action_kind: str
    checkpoint_command_kind: str
    checkpoint_command_boundary: str
    label: str
    result_type: (
        type[BranchSimulateNextMatchResult]
        | type[BranchSimulateNextRoundResult]
        | type[BranchSimulateNextWeekResult]
        | type[BranchSimulateNextTournamentResult]
        | type[BranchSimulateFullSeasonResult]
    )
    summary_builder: Callable[[object], dict[str, object]]


def _branch_step_summary(mode: str, step: object) -> dict[str, object]:
    active = (
        step.season_state.active_tournament.event
        if step.season_state.active_tournament
        else None
    )
    return {
        "mode": mode,
        "active_tournament": active.event_id if active else None,
        "completed_event_count": len(step.season_state.completed_event_ids),
        "next_event_index": step.season_state.next_event_index,
    }


_NEXT_MATCH_ACTION = _BranchSimulationActionSpec(
    "simulate_next_match",
    BRANCH_CHECKPOINT_COMMAND_KIND_SIMULATE_NEXT_MATCH_BRANCH,
    BRANCH_CHECKPOINT_COMMAND_BOUNDARY_AFTER_BRANCH_NEXT_MATCH_PERSISTED,
    "Branch Next Match",
    BranchSimulateNextMatchResult,
    lambda step: _branch_step_summary("simulate_next_match", step),
)
_NEXT_ROUND_ACTION = _BranchSimulationActionSpec(
    "simulate_next_round",
    BRANCH_CHECKPOINT_COMMAND_KIND_SIMULATE_NEXT_ROUND_BRANCH,
    BRANCH_CHECKPOINT_COMMAND_BOUNDARY_AFTER_BRANCH_NEXT_ROUND_PERSISTED,
    "Branch Next Round",
    BranchSimulateNextRoundResult,
    lambda step: _branch_step_summary("simulate_next_round", step),
)
_NEXT_WEEK_ACTION = _BranchSimulationActionSpec(
    "simulate_next_week",
    BRANCH_CHECKPOINT_COMMAND_KIND_SIMULATE_NEXT_WEEK_BRANCH,
    BRANCH_CHECKPOINT_COMMAND_BOUNDARY_AFTER_BRANCH_NEXT_WEEK_PERSISTED,
    "Branch Next Week",
    BranchSimulateNextWeekResult,
    lambda step: _branch_step_summary("simulate_next_week", step),
)
_NEXT_TOURNAMENT_ACTION = _BranchSimulationActionSpec(
    "simulate_next_tournament",
    BRANCH_CHECKPOINT_COMMAND_KIND_SIMULATE_NEXT_TOURNAMENT_BRANCH,
    BRANCH_CHECKPOINT_COMMAND_BOUNDARY_AFTER_BRANCH_NEXT_TOURNAMENT_PERSISTED,
    "Branch Next Tournament",
    BranchSimulateNextTournamentResult,
    lambda step: _branch_step_summary("simulate_next_tournament", step),
)


def _full_season_summary(step: object) -> dict[str, object]:
    summary = _branch_step_summary("simulate_full_season", step)
    summary.update(
        completed_in_command_count=0,
        completed_week_group_count=len(step.season_result.weekly_results),
        season_complete=step.season_state.active_tournament is None
        and step.season_state.next_event_index == len(step.season_state.ordered_events),
    )
    return summary


_FULL_SEASON_ACTION = _BranchSimulationActionSpec(
    "simulate_full_season",
    BRANCH_CHECKPOINT_COMMAND_KIND_SIMULATE_FULL_SEASON_BRANCH,
    BRANCH_CHECKPOINT_COMMAND_BOUNDARY_AFTER_BRANCH_FULL_SEASON_PERSISTED,
    "Branch Full Season",
    BranchSimulateFullSeasonResult,
    _full_season_summary,
)


@dataclass(frozen=True)
class LegacyRunCloneSectionResult:
    name: str
    count: int


@dataclass(frozen=True)
class LegacyRunCloneResult:
    source_legacy_simulation_run_id: str
    target_legacy_simulation_run_id: str
    source_branch_id: str | None
    source_checkpoint_id: str | None
    source_checkpoint_kind: str | None
    source_inventory_hash: str
    target_inventory_hash: str
    cloned_section_counts: tuple[LegacyRunCloneSectionResult, ...]
    normalized_clone_equivalence_hash: str
    source_product_run_id: str | None
    target_product_run_id: str | None
    created_mapping: bool = False
    created_branch: bool = False


@dataclass(frozen=True)
class ForkRunBranchCommand:
    product_run_id: str
    source_branch_id: str
    source_checkpoint_id: str
    target_branch_id: str
    target_branch_display_name: str
    target_legacy_simulation_run_id: str
    target_branch_seed: int
    command_id: str


@dataclass(frozen=True)
class ForkRunBranchResult:
    product_run_id: str
    source_branch_id: str
    source_checkpoint_id: str
    target_branch_id: str
    target_legacy_simulation_run_id: str
    target_checkpoint_id: str
    target_branch_seed: int
    source_inventory_hash: str
    normalized_clone_equivalence_hash: str
    request_fingerprint: str
    idempotent_replay: bool
    created_mapping: bool = False
    official_branch_changed: bool = False


class OfficialBranchSelectionError(ValueError):
    """Raised when an official Branch selection cannot complete."""


class OfficialBranchSelectionValidationError(OfficialBranchSelectionError):
    """Raised when the request or selected state violates an invariant."""


class OfficialBranchSelectionConflictError(OfficialBranchSelectionError):
    """Raised when optimistic concurrency fails."""


class OfficialBranchSelectionIdempotencyConflictError(
    OfficialBranchSelectionConflictError
):
    """Raised when a command id is reused with different content."""


class OfficialBranchSelectionStateMismatchError(OfficialBranchSelectionConflictError):
    """Raised when an otherwise valid replay no longer matches current state."""


@dataclass(frozen=True)
class SetOfficialRunBranchCommand:
    product_run_id: str
    target_branch_id: str
    expected_current_official_branch_id: str | None
    command_id: str
    audit_reason: str
    explicit_confirmation: bool


@dataclass(frozen=True)
class SetOfficialRunBranchResult:
    product_run_id: str
    previous_official_branch_id: str | None
    official_branch_id: str | None
    target_branch_id: str
    changed: bool
    idempotent_replay: bool
    request_fingerprint: str


@dataclass(frozen=True)
class BranchCheckpointRecord:
    checkpoint_id: str
    run_id: str
    branch_id: str
    parent_checkpoint_id: str | None
    sequence: int
    kind: str
    season: int
    week: int | None
    event_id: str | None
    event_sequence: int | None
    command_id: str
    command_kind: str
    command_boundary: str
    config_version: str | None
    config_fingerprint: str | None
    world_id: str
    world_fingerprint: str | None
    global_seed: int | None
    branch_seed: int | None
    seed_namespace: dict[str, object]
    payload_schema_version: str
    content_hash_algorithm: str
    content_hash: str
    payload: dict[str, object]


@dataclass(frozen=True)
class HistoricalBranchSeasonStateRecord:
    product_run_id: str
    branch_id: str
    checkpoint_id: str
    checkpoint_sequence: int
    checkpoint_kind: str
    checkpoint_content_hash: str
    payload_schema_version: str
    checkpoint_season: int
    checkpoint_week: int | None
    checkpoint_event_id: str | None
    checkpoint_event_sequence: int | None
    season_state: SeasonState


class HistoricalSeasonStateUnavailableError(ValueError):
    """The checkpoint exists, but cannot safely provide canonical historical SeasonState."""


@dataclass(frozen=True)
class RunBranchStateRecord:
    branch_id: str
    run_id: str
    head_checkpoint_id: str | None
    current_season: int | None
    current_week: int | None
    current_event_id: str | None
    current_event_sequence: int | None
    state_schema_version: str
    status: str
    metadata: dict[str, object]


@dataclass(frozen=True)
class PersistedSnapshotRecord:
    snapshot_sequence: int
    snapshot_kind: str
    source_event_id: str | None
    as_of_season: int
    as_of_week: int


@dataclass(frozen=True)
class PersistedCompletedEventRecord:
    event_sequence: int
    event_id: str
    season: int | None = None
    week: int | None = None
    template_id: str | None = None
    tournament_result: dict[str, object] | None = None


@dataclass(frozen=True)
class PersistedFinalsQualificationRecord:
    run_id: str
    season: int
    source_as_of_season: int
    source_as_of_week: int
    qualification: FinalsQualificationResult


@dataclass(frozen=True)
class PersistedFinalsResultRecord:
    run_id: str
    season: int
    event_id: str
    source_as_of_season: int
    source_as_of_week: int
    result: FinalsResult


@dataclass(frozen=True)
class PersistedSeasonRolloverRecord:
    run_id: str
    from_season: int
    to_season: int
    transitioned_players: int
    metadata: dict[str, object]


@dataclass(frozen=True)
class PersistedPlayerTransitionRecord:
    run_id: str
    from_season: int
    to_season: int
    player_id: str
    transition: PlayerSeasonTransition


@dataclass(frozen=True)
class NextSeasonPlayerRecord:
    run_id: str
    from_season: int
    to_season: int
    player_id: str
    state: NextSeasonPlayerState


@dataclass(frozen=True)
class PersistedAdminActionRecord:
    run_id: str
    event_id: str
    action_sequence: int
    action_kind: str
    payload: dict[str, object]


@dataclass(frozen=True)
class PersistedRunTalentPlanRecord:
    run_id: str
    season: int
    seed: int
    total_talents: int
    dataset_status: str | None
    config_version: str | None
    config_fingerprint: str | None


@dataclass(frozen=True)
class PersistedRunTalentCountryAllocationRecord:
    run_id: str
    season: int
    country_code: str
    planned_count: int
    quality_weights: dict[str, float]
    actual_band_counts: dict[str, int]
    bias_profile: dict[str, float]
    dampener: dict[str, object]


@dataclass(frozen=True)
class RunProspectRecord:
    prospect_id: str
    run_id: str
    world_id: str
    season_start_year: int
    season_label: str
    season_week: int
    calendar_year: int
    year_week: int
    birth_year: int
    birth_year_week: int
    age: int
    country_code: str
    country_name: str | None
    status: str
    source_type: str
    cohort_policy_version: str
    profile_version: str
    first_name: str | None
    last_name: str | None
    display_name: str
    short_name: str | None
    identity_seed: str
    profile_seed: str
    development_seed: str
    potential_seed: str
    trait_seed: str
    profile_json: dict[str, object]
    development_json: dict[str, object]
    potential_json: dict[str, object]
    trait_json: dict[str, object]


def deterministic_prospect_id(
    *,
    run_id: str,
    world_id: str,
    season_start_year: int,
    season_week: int,
    country_code: str,
    local_sequence: int,
    profile_version: str,
    cohort_policy_version: str,
) -> str:
    payload = "|".join(
        [
            run_id,
            world_id,
            str(season_start_year),
            str(season_week),
            country_code.upper(),
            str(local_sequence),
            profile_version,
            cohort_policy_version,
        ]
    )
    digest = hashlib.sha256(payload.encode("utf-8")).hexdigest()[:20].upper()
    return f"PR-{season_start_year}-W{season_week:02d}-{country_code.upper()}-{local_sequence:04d}-{digest}"


@dataclass(frozen=True)
class PersistedGeneratedPlayerProvenanceRecord:
    run_id: str
    season: int
    player_id: str
    country_code: str
    talent_sequence: int | None
    talent_seed_value: int | None
    quality_band: str | None
    is_top_band: bool
    source_type: str
    override_id: str | None
    origin_source_type: str | None
    origin_quality_band: str | None
    origin_override_id: str | None
    origin_season: int | None


class SimulationPersistenceRepository:
    """SQLAlchemy repository for deterministic simulation persistence."""

    def __init__(
        self, *, engine: Engine, session_factory: sessionmaker[Session]
    ) -> None:
        self._engine = engine
        self._session_factory = session_factory
        # Cache only proof of validation, never mutable payloads or ORM rows.
        # Every lookup rehashes the exact stored bytes and metadata; tampering,
        # including a rewritten content hash, invalidates the proof.
        self._revision_validation_cache: dict[tuple, BranchSavedRevisionRecord] = {}
        self._revision_run_projection_cache: dict[tuple, str] = {}
        self._revision_validation_no_closure: set[tuple] = set()
        self._revision_validation_lock = Lock()
        # Bounded single-flight locks prevent concurrent cold Admin reads from
        # replaying the same exact immutable revision at the same time. Proofs
        # still contain metadata only and are keyed by every stored byte.
        self._revision_validation_work_locks = tuple(Lock() for _ in range(32))

    def prepare_official_ranking(
        self,
        *,
        run_id: str,
        branch_id: str,
        command,
        preview: bool = False,
        expected_snapshot_fingerprint: str | None = None,
        awards=None,
    ):
        from beta_engine.application.ranking_bootstrap_command import (
            RankingBootstrapCommand,
        )
        from beta_engine.infrastructure.db.ranking_week_command import (
            RankingWeekCommandRunner,
        )

        context = (
            command if isinstance(command, RankingBootstrapCommand) else command.context
        )
        if (context.run_id, context.branch_id) != (run_id, branch_id):
            raise ValueError("Ranking request scope mismatch")
        if command.audit is None:
            raise ValueError("Admin preparation requires an audit label and reason")
        runner = RankingWeekCommandRunner(self._session_factory, awards)
        if preview:
            return runner.preview(command)
        return runner.execute(
            command, expected_snapshot_fingerprint=expected_snapshot_fingerprint
        )

    def get_initial_world(self, *, run_id: str, branch_id: str):
        with self._session_factory() as session:
            session.execute(text("BEGIN"))
            return get_initial_world(session, run_id=run_id, branch_id=branch_id)

    def ensure_initial_world_lifecycle(self, state, *, policy):
        with self._session_factory.begin() as session:
            session.execute(text("BEGIN IMMEDIATE"))
            stored = get_initial_world(
                session, run_id=state.run_id, branch_id=state.branch_id
            )
            if stored is None or stored.fingerprint != state.fingerprint:
                raise ValueError(
                    "Stored InitialWorldState changed during lifecycle backfill"
                )
            lifecycle = bootstrap_lifecycle(session, stored, policy)
            bootstrap_sporting(session, stored)
            bootstrap_health(session, stored)
            return lifecycle

    def adopt_initial_world(self, state, lifecycle_policy=None):
        with self._session_factory.begin() as session:
            session.execute(text("BEGIN IMMEDIATE"))
            run = session.get(RunContainerModel, state.run_id)
            branch = session.get(RunBranchModel, state.branch_id)
            if run is None or branch is None or branch.run_id != state.run_id:
                raise ValueError("Initial-world Run/Branch scope not found")
            if run.read_only or branch.read_only or branch.status != "active":
                raise ValueError(
                    "Initial-world adoption requires a writable active Run/Branch"
                )
            # Materializing a verified historical fork is not new adoption.
            # Gate this command boundary, preserving exact existing retries.
            current = get_initial_world(session, run_id=state.run_id, branch_id=state.branch_id)
            if current is None:
                from beta_engine.application.run_calendar_read_authority import guard_versioned_sporting_write

                guard_versioned_sporting_write(
                    session, run_id=state.run_id, branch_id=state.branch_id,
                    operation="Initial world adoption",
                )
            installed = put_initial_world(session, state)
            bootstrap_lifecycle(session, installed, lifecycle_policy)
            bootstrap_sporting(session, installed)
            bootstrap_health(session, installed)
            return installed

    def append_selected_initial_world(
        self, *, appended, expected_initial_world_fingerprint: str,
        expected_saved_head: str, expected_draft_version: int,
        expected_package_fingerprint: str,
    ):
        """Atomic, no-overwrite subset append before any ranking/sporting progress."""
        from beta_engine.infrastructure.db.run_package_state import get_run_package_state
        from beta_engine.infrastructure.db.selected_initial_world_append import (
            replace_pristine_initial_world_for_selected_append,
        )
        run_id, branch_id = appended.run_id, appended.branch_id
        with self._session_factory.begin() as session:
            session.execute(text("BEGIN IMMEDIATE"))
            run = session.get(RunContainerModel, run_id)
            branch = session.get(RunBranchModel, branch_id)
            if (
                run is None or branch is None or branch.run_id != run_id or
                run.storage_kind != "custom_local" or run.read_only or
                branch.read_only or branch.status != "active"
            ):
                raise ValueError("Selected append requires a writable custom Run/Branch")
            state = self._validated_branch_revision_state_in_session(
                session=session, branch=branch
            )
            draft = state.working_draft
            if (branch.saved_head_revision_id != expected_saved_head or
                state.saved_revision.revision_id != expected_saved_head or
                state.saved_revision.run_id != run_id or
                state.saved_revision.branch_id != branch_id or
                draft.base_revision_id != expected_saved_head or
                draft.draft_version != expected_draft_version or
                draft.status != CLEAN_WORKING_DRAFT_STATUS):
                raise ValueError("Selected append HEAD/Draft changed since preview")
            current_packages = get_run_package_state(
                session, run_id=run_id, branch_id=branch_id
            )
            saved_packages = load_saved_run_package_state(
                state.saved_revision.payload, run_id=run_id, branch_id=branch_id
            )
            if (current_packages is None or saved_packages is None or
                current_packages.fingerprint != expected_package_fingerprint or
                saved_packages.fingerprint != expected_package_fingerprint):
                raise ValueError("Selected append World Package changed since preview")
            original = get_initial_world(
                session, run_id=run_id, branch_id=branch_id
            )
            saved = load_saved_initial_world(
                state.saved_revision.payload, run_id=run_id, branch_id=branch_id
            )
            if (original is None or saved is None or
                original.fingerprint != expected_initial_world_fingerprint or
                saved.fingerprint != expected_initial_world_fingerprint):
                raise ValueError("Selected append requires an exactly saved InitialWorld")
            if (len(appended.selected_appends) != len(original.selected_appends)+1 or
                appended.selected_appends[:-1] != original.selected_appends):
                raise ValueError("Selected append lineage changed since preview")
            return replace_pristine_initial_world_for_selected_append(
                session, previous=original, appended=appended
            )

    def preview_derived_ranking_transition_authority(
        self,
        *,
        run_id: str,
        branch_id: str,
        command_id: str,
        audit,
    ):
        from beta_engine.infrastructure.db.ranking_transition_authority import (
            derive_ranking_transition_authority,
        )

        with self._session_factory() as session:
            session.execute(text("BEGIN"))
            return derive_ranking_transition_authority(
                session,
                run_id=run_id,
                branch_id=branch_id,
                command_id=command_id,
                audit=audit,
            )

    def adopt_derived_ranking_transition_authority(
        self,
        *,
        run_id: str,
        branch_id: str,
        command_id: str,
        audit,
        expected_fingerprint: str,
    ):
        from beta_engine.infrastructure.db.ranking_transition_authority import (
            RankingTransitionAuthorityStore,
            derive_ranking_transition_authority,
        )

        with self._session_factory.begin() as session:
            session.execute(text("BEGIN IMMEDIATE"))
            authority = derive_ranking_transition_authority(
                session,
                run_id=run_id,
                branch_id=branch_id,
                command_id=command_id,
                audit=audit,
            )
            if authority.fingerprint != expected_fingerprint:
                raise ValueError("Ranking transition authority changed since preview")
            return RankingTransitionAuthorityStore(session).append(authority)

    def adopt_ranking_transition_authority(self, authority):
        from beta_engine.infrastructure.db.ranking_transition_authority import (
            RankingTransitionAuthorityStore,
        )

        with self._session_factory.begin() as session:
            session.execute(text("BEGIN IMMEDIATE"))
            run = session.get(RunContainerModel, authority.run_id)
            branch = session.get(RunBranchModel, authority.branch_id)
            draft = session.scalar(
                select(BranchWorkingDraftModel).where(
                    BranchWorkingDraftModel.branch_id == authority.branch_id
                )
            )
            if (
                run is None
                or branch is None
                or branch.run_id != authority.run_id
                or draft is None
            ):
                raise ValueError("Ranking authority Run/Branch scope not found")
            if run.read_only or branch.read_only or branch.status != "active":
                raise ValueError(
                    "Ranking authority requires a writable active Run/Branch"
                )
            if (
                authority.base_revision_id != draft.base_revision_id
                or branch.saved_head_revision_id != draft.base_revision_id
            ):
                raise ValueError("Ranking authority base revision is stale")
            return RankingTransitionAuthorityStore(session).append(authority)

    def resolve_ranking_transition_authority(
        self, *, run_id: str, branch_id: str, target_ordinal: int
    ):
        from beta_engine.infrastructure.db.ranking_transition_authority import (
            RankingTransitionAuthorityStore,
            authority_carried_to_saved_head,
        )

        with self._session_factory() as session:
            session.execute(text("BEGIN"))
            value = RankingTransitionAuthorityStore(session).get(
                run_id=run_id, branch_id=branch_id, target_ordinal=target_ordinal
            )
            if value is None:
                raise ValueError("Authoritative ranking transition inputs are missing")
            draft = session.scalar(
                select(BranchWorkingDraftModel).where(
                    BranchWorkingDraftModel.branch_id == branch_id
                )
            )
            branch = session.get(RunBranchModel, branch_id)
            if (
                draft is None
                or branch is None
                or branch.run_id != run_id
                or not authority_carried_to_saved_head(session, value, branch, draft)
            ):
                raise ValueError(
                    "Authoritative ranking transition source revision is stale"
                )
            return value

    def derive_lifecycle_ranking_roster(
        self, *, run_id: str, branch_id: str, completed_week, target_week
    ):
        from beta_engine.infrastructure.db.player_lifecycle_state import get_lifecycle
        from beta_engine.domain.players.lifecycle import advance_lifecycle

        with self._session_factory() as session:
            session.execute(text("BEGIN"))
            predecessor = get_lifecycle(
                session, run_id=run_id, branch_id=branch_id, week=completed_week
            )
            if predecessor is None:
                raise ValueError(
                    "Authoritative predecessor player lifecycle snapshot is missing"
                )
            return advance_lifecycle(predecessor, target_week).ranking_roster()

    def inspect_official_ranking_history(self, *, run_id: str, branch_id: str):
        from beta_engine.infrastructure.db.ranking_inspection import (
            inspect_ranking_history,
        )

        with self._session_factory() as session:
            session.execute(text("BEGIN"))
            return inspect_ranking_history(session, run_id=run_id, branch_id=branch_id)

    def inspect_official_ranking_sources(self, *, run_id: str, branch_id: str, week):
        from beta_engine.infrastructure.db.ranking_inspection import (
            inspect_ranking_sources,
        )

        with self._session_factory() as session:
            session.execute(text("BEGIN"))
            return inspect_ranking_sources(
                session, run_id=run_id, branch_id=branch_id, week=week
            )

    def inspect_official_ranking_inputs(self, *, run_id: str, branch_id: str, week):
        from beta_engine.infrastructure.db.ranking_inspection import (
            inspect_ranking_inputs,
        )

        with self._session_factory() as session:
            session.execute(text("BEGIN"))
            return inspect_ranking_inputs(
                session, run_id=run_id, branch_id=branch_id, week=week
            )

    def bootstrap_schema(self) -> None:
        try:
            Base.metadata.create_all(self._engine)
        except OperationalError as exc:
            if "already exists" not in str(exc).lower():
                raise
        self._ensure_schema_compatibility()
        self.backfill_default_branches_for_existing_run_containers()
        self.backfill_branch_states_for_existing_branches()

    def _ensure_schema_compatibility(self) -> None:
        with self._engine.begin() as connection:
            self._ensure_column(
                connection=connection,
                table_name="official_ranking_commands",
                column_name="request_payload_json",
                column_type="TEXT",
            )
            self._ensure_column(
                connection=connection,
                table_name="official_ranking_commands",
                column_name="input_manifest_version",
                column_type="INTEGER",
            )
            self._ensure_column(
                connection=connection,
                table_name="official_ranking_commands",
                column_name="input_manifest_json",
                column_type="TEXT",
            )
            self._ensure_runs_world_id_nullable(connection=connection)
            self._ensure_run_display_name_unique_index(connection=connection)
            self._ensure_column(
                connection=connection,
                table_name="run_branches",
                column_name="saved_head_revision_id",
                column_type="VARCHAR(128)",
            )
            self._ensure_column(
                connection=connection,
                table_name="run_branches",
                column_name="forked_from_saved_revision_id",
                column_type="VARCHAR(128)",
            )
            connection.execute(
                text(
                    "CREATE INDEX IF NOT EXISTS ix_run_branches_saved_head_revision_id "
                    "ON run_branches (saved_head_revision_id)"
                )
            )
            connection.execute(
                text(
                    "CREATE INDEX IF NOT EXISTS "
                    "ix_run_branches_forked_from_saved_revision_id "
                    "ON run_branches (forked_from_saved_revision_id)"
                )
            )
            self._ensure_run_branch_display_name_unique_index(connection=connection)
            self._ensure_branch_checkpoint_boundary_indexes(connection=connection)
            self._ensure_column(
                connection=connection,
                table_name="season_state",
                column_name="active_tournament_json",
                column_type="TEXT",
            )
            self._ensure_column(
                connection=connection,
                table_name="run_generated_player_provenance",
                column_name="source_type",
                column_type="TEXT",
            )
            self._ensure_column(
                connection=connection,
                table_name="run_generated_player_provenance",
                column_name="override_id",
                column_type="TEXT",
            )
            self._ensure_column(
                connection=connection,
                table_name="run_generated_player_provenance",
                column_name="origin_source_type",
                column_type="TEXT",
            )
            self._ensure_column(
                connection=connection,
                table_name="run_generated_player_provenance",
                column_name="origin_quality_band",
                column_type="TEXT",
            )
            self._ensure_column(
                connection=connection,
                table_name="run_generated_player_provenance",
                column_name="origin_override_id",
                column_type="TEXT",
            )
            self._ensure_column(
                connection=connection,
                table_name="run_generated_player_provenance",
                column_name="origin_season",
                column_type="INTEGER",
            )
            self._ensure_column(
                connection=connection,
                table_name="run_talent_country_allocations",
                column_name="dampener_json",
                column_type="TEXT",
            )
            self._ensure_column(
                connection=connection,
                table_name="simulation_runs",
                column_name="world_id",
                column_type="TEXT",
            )
            self._ensure_column(
                connection=connection,
                table_name="simulation_runs",
                column_name="world_generation_fingerprint",
                column_type="TEXT",
            )

    @staticmethod
    def _ensure_runs_world_id_nullable(*, connection) -> None:
        """Migrate pre-empty-Run SQLite schemas without losing Run identity.

        SQLite cannot remove a ``NOT NULL`` constraint in place. The repository
        therefore rebuilds only the small product-Run metadata table, copying
        every shared column in one transaction. No sporting/history table is
        rewritten.
        """

        table_info = list(connection.execute(text("PRAGMA table_info(runs)")))
        if not table_info:
            return
        world_column = next((row for row in table_info if row[1] == "world_id"), None)
        if world_column is None or int(world_column[3]) == 0:
            return

        legacy_table = "runs__world_id_required_legacy"
        if list(connection.execute(text(f"PRAGMA table_info({legacy_table})"))):
            raise RuntimeError(
                f"unfinished Run schema migration table {legacy_table} already exists"
            )

        # The index may exist in a partially upgraded database and its global
        # SQLite name would otherwise collide while the replacement is built.
        connection.execute(text("DROP INDEX IF EXISTS uq_runs_display_name"))
        connection.execute(text(f"ALTER TABLE runs RENAME TO {legacy_table}"))
        RunContainerModel.__table__.create(bind=connection, checkfirst=False)

        old_columns = {
            row[1]
            for row in connection.execute(text(f"PRAGMA table_info({legacy_table})"))
        }
        new_columns = [column.name for column in RunContainerModel.__table__.columns]
        shared_columns = [column for column in new_columns if column in old_columns]
        column_list = ", ".join(shared_columns)
        try:
            connection.execute(
                text(
                    f"INSERT INTO runs ({column_list}) "
                    f"SELECT {column_list} FROM {legacy_table}"
                )
            )
        except IntegrityError as exc:
            raise RuntimeError(
                "Run schema migration found duplicate non-null display names; "
                "resolve them before enabling canonical empty Run creation"
            ) from exc
        connection.execute(text(f"DROP TABLE {legacy_table}"))

    @staticmethod
    def _ensure_run_display_name_unique_index(*, connection) -> None:
        try:
            connection.execute(
                text(
                    "CREATE UNIQUE INDEX IF NOT EXISTS uq_runs_display_name "
                    "ON runs (display_name) WHERE display_name IS NOT NULL"
                )
            )
        except IntegrityError as exc:
            raise RuntimeError(
                "Run display names must be unique across active and archived Runs"
            ) from exc

    @staticmethod
    def _ensure_branch_checkpoint_boundary_indexes(*, connection) -> None:
        """Add partial checkpoint-boundary indexes to pre-R3G SQLite databases.

        ``CREATE INDEX IF NOT EXISTS`` keeps normal bootstrap idempotent. A
        pre-existing duplicate boundary prevents SQLite from adding its unique
        index; preserve that data rather than rewriting historical records.
        """
        indexes = (
            (
                "uq_branch_checkpoints_one_initial_per_branch",
                "branch_id",
                BRANCH_CHECKPOINT_KIND_INITIAL,
            ),
            (
                "uq_branch_checkpoints_one_event_completed_per_branch_event_sequence",
                "branch_id, event_sequence",
                BRANCH_CHECKPOINT_KIND_EVENT_COMPLETED,
            ),
            (
                "uq_branch_checkpoints_one_week_completed_per_branch_season_week",
                "branch_id, season, week",
                BRANCH_CHECKPOINT_KIND_WEEK_COMPLETED,
            ),
        )
        for name, columns, kind in indexes:
            try:
                connection.execute(
                    text(
                        f"CREATE UNIQUE INDEX IF NOT EXISTS {name} ON branch_checkpoints ({columns}) WHERE kind = '{kind}'"
                    )
                )
            except IntegrityError:
                # Repository validation reports a clear conflict on later use.
                continue

    @staticmethod
    def _ensure_run_branch_display_name_unique_index(*, connection) -> None:
        """Enforce unique Branch names without rewriting incompatible legacy data.

        New and already coherent databases get the database-level invariant.
        An old database containing duplicate legacy names is preserved; all new
        canonical branch creation still performs an explicit transactional
        uniqueness check and reports a product conflict.
        """

        try:
            connection.execute(
                text(
                    "CREATE UNIQUE INDEX IF NOT EXISTS "
                    "uq_run_branches_run_display_name "
                    "ON run_branches (run_id, display_name)"
                )
            )
        except IntegrityError:
            return

    @staticmethod
    def _ensure_column(
        *, connection, table_name: str, column_name: str, column_type: str
    ) -> None:
        result = connection.execute(text(f"PRAGMA table_info({table_name})"))
        existing_columns = {row[1] for row in result}
        if column_name in existing_columns:
            return
        connection.execute(
            text(f"ALTER TABLE {table_name} ADD COLUMN {column_name} {column_type}")
        )

    def upsert_simulation_run(self, run: SimulationRunInfo) -> None:
        with self._session_factory.begin() as session:
            model = session.get(SimulationRunModel, run.run_id)
            if model is None:
                model = SimulationRunModel(
                    run_id=run.run_id,
                    season=run.season,
                    seed=run.seed,
                    config_version=run.config_version,
                    config_fingerprint=run.config_fingerprint,
                    world_id=run.world_id,
                    world_generation_fingerprint=run.world_generation_fingerprint,
                    parent_run_id=run.parent_run_id,
                    source_type=run.source_type,
                    source_rollover_run_id=run.source_rollover_run_id,
                    source_rollover_from_season=run.source_rollover_from_season,
                    source_rollover_to_season=run.source_rollover_to_season,
                )
                session.add(model)
            else:
                model.season = run.season
                model.seed = run.seed
                model.config_version = run.config_version
                model.config_fingerprint = run.config_fingerprint
                # world_id is an immutable run creation lock; preserve existing values on metadata updates.
                if model.world_id is None:
                    model.world_id = run.world_id
                model.world_generation_fingerprint = run.world_generation_fingerprint
                model.parent_run_id = run.parent_run_id
                model.source_type = run.source_type
                model.source_rollover_run_id = run.source_rollover_run_id
                model.source_rollover_from_season = run.source_rollover_from_season
                model.source_rollover_to_season = run.source_rollover_to_season
        self.ensure_run_container_for_simulation_run(simulation_run_id=run.run_id)

    @staticmethod
    def _to_run_container(
        model: RunContainerModel, mapped_simulation_run_count: int = 0
    ) -> RunContainerRecord:
        return RunContainerRecord(
            run_id=model.run_id,
            display_name=model.display_name,
            storage_kind=model.storage_kind,
            read_only=bool(model.read_only),
            world_id=model.world_id,
            world_package_fingerprint=model.world_package_fingerprint,
            config_version=model.config_version,
            config_fingerprint=model.config_fingerprint,
            global_seed=model.global_seed,
            timeline_start_season=model.timeline_start_season,
            timeline_end_season=model.timeline_end_season,
            official_branch_id=model.official_branch_id,
            status=model.status,
            metadata=_from_json(model.metadata_json),
            mapped_simulation_run_count=mapped_simulation_run_count,
        )

    def create_run_container(self, record: RunContainerRecord) -> RunContainerRecord:
        if record.storage_kind not in {"built_in", "custom_local"}:
            raise ValueError("storage_kind must be 'built_in' or 'custom_local'")
        with self._session_factory.begin() as session:
            model = session.get(RunContainerModel, record.run_id)
            if model is None:
                session.add(
                    RunContainerModel(
                        run_id=record.run_id,
                        display_name=record.display_name,
                        storage_kind=record.storage_kind,
                        read_only=int(record.read_only),
                        world_id=record.world_id,
                        world_package_fingerprint=record.world_package_fingerprint,
                        config_version=record.config_version,
                        config_fingerprint=record.config_fingerprint,
                        global_seed=record.global_seed,
                        timeline_start_season=record.timeline_start_season,
                        timeline_end_season=record.timeline_end_season,
                        official_branch_id=record.official_branch_id,
                        status=record.status,
                        metadata_json=_to_json(record.metadata),
                    )
                )
            # Containers are immutable in R1; return the persisted creation lock unchanged.
        return self.get_run_container(run_id=record.run_id)  # type: ignore[return-value]

    def create_empty_run_container_atomically(
        self,
        *,
        run: RunContainerRecord,
        branch: RunBranchRecord,
        revision: BranchSavedRevisionRecord,
        working_draft: BranchWorkingDraftRecord,
    ) -> RunContainerRecord:
        """Persist the complete canonical empty Run aggregate in one transaction."""

        if run.storage_kind != "custom_local" or run.read_only:
            raise ValueError(
                "an empty user-created Run must be editable custom_local storage"
            )
        if run.display_name is None or not run.display_name.strip():
            raise ValueError(
                "an empty user-created Run requires a non-blank display name"
            )
        if run.display_name != run.display_name.strip():
            raise ValueError("Run display name must already be normalized")
        if branch.run_id != run.run_id:
            raise ValueError("initial Branch must belong to the created Run")
        if run.official_branch_id != branch.branch_id:
            raise ValueError("the initial Branch must be selected as the Viewer Branch")
        if (
            branch.head_checkpoint_id is not None
            or branch.legacy_simulation_run_id is not None
        ):
            raise ValueError(
                "an empty Run's initial Branch cannot have simulation state"
            )
        if branch.saved_head_revision_id != revision.revision_id:
            raise ValueError(
                "the initial Branch must point at its first Saved Revision"
            )
        if revision.run_id != run.run_id or revision.branch_id != branch.branch_id:
            raise ValueError(
                "the initial Saved Revision must belong to the created Run and Branch"
            )
        if (
            revision.sequence != INITIAL_SAVED_REVISION_SEQUENCE
            or revision.parent_revision_id is not None
            or revision.kind != INITIAL_SAVED_REVISION_KIND
            or revision.payload_schema_version
            != INITIAL_SAVED_REVISION_PAYLOAD_SCHEMA_VERSION
        ):
            raise ValueError(
                "the first Saved Revision must be the parentless initial revision"
            )
        # Explicit v82 metadata must match the immutable first save. Old roots
        # without the field continue to validate their original payload/hash.
        calendar_metadata = None
        if "run_calendar" in run.metadata:
            calendar = RunCalendar.from_metadata(run.metadata["run_calendar"])
            calendar_metadata = calendar.to_metadata()
        expected_payload = initial_saved_revision_payload(
            run_id=run.run_id,
            display_name=run.display_name,
            run_status=run.status,
            timeline_start_season=run.timeline_start_season,
            timeline_end_season=run.timeline_end_season,
            branch_id=branch.branch_id,
            branch_display_name=branch.display_name,
            branch_status=branch.status,
            run_calendar_metadata=calendar_metadata,
        )
        expected_change_summary = initial_saved_revision_change_summary(
            display_name=run.display_name
        )
        if revision.payload != expected_payload:
            raise ValueError(
                "the initial Saved Revision payload must exactly capture the empty Run"
            )
        if revision.change_summary != expected_change_summary:
            raise ValueError("the initial Saved Revision change summary is invalid")
        if (
            revision.content_hash_algorithm != CONTENT_HASH_ALGORITHM
            or revision.content_hash != _saved_revision_record_content_hash(revision)
        ):
            raise ValueError("the initial Saved Revision content hash is invalid")
        if (
            working_draft.run_id != run.run_id
            or working_draft.branch_id != branch.branch_id
            or working_draft.base_revision_id != revision.revision_id
            or working_draft.draft_schema_version != WORKING_DRAFT_SCHEMA_VERSION
        ):
            raise ValueError(
                "the initial Working Draft must be based on the first Saved Revision"
            )
        if (
            working_draft.status != CLEAN_WORKING_DRAFT_STATUS
            or working_draft.change_count != 0
            or working_draft.draft_version != 0
            or working_draft.changes != []
            or working_draft.has_changes
        ):
            raise ValueError(
                "the initial Working Draft must be clean and contain no changes"
            )

        try:
            with self._session_factory.begin() as session:
                if session.get(RunContainerModel, run.run_id) is not None:
                    raise RunIdentityConflictError(
                        f"run_id {run.run_id!r} is already in use"
                    )
                if session.get(RunBranchModel, branch.branch_id) is not None:
                    raise RunIdentityConflictError(
                        f"branch_id {branch.branch_id!r} is already in use"
                    )
                if (
                    session.get(BranchSavedRevisionModel, revision.revision_id)
                    is not None
                ):
                    raise RunIdentityConflictError(
                        f"revision_id {revision.revision_id!r} is already in use"
                    )
                if (
                    session.get(BranchWorkingDraftModel, working_draft.draft_id)
                    is not None
                ):
                    raise RunIdentityConflictError(
                        f"draft_id {working_draft.draft_id!r} is already in use"
                    )
                reserved_by = session.scalar(
                    select(RunContainerModel.run_id)
                    .where(RunContainerModel.display_name == run.display_name)
                    .limit(1)
                )
                if reserved_by is not None:
                    raise RunDisplayNameConflictError(
                        f"Run display name {run.display_name!r} is already reserved"
                    )

                session.add(
                    RunContainerModel(
                        run_id=run.run_id,
                        display_name=run.display_name,
                        storage_kind=run.storage_kind,
                        read_only=int(run.read_only),
                        world_id=run.world_id,
                        world_package_fingerprint=run.world_package_fingerprint,
                        config_version=run.config_version,
                        config_fingerprint=run.config_fingerprint,
                        global_seed=run.global_seed,
                        timeline_start_season=run.timeline_start_season,
                        timeline_end_season=run.timeline_end_season,
                        official_branch_id=branch.branch_id,
                        status=run.status,
                        metadata_json=_to_json(run.metadata),
                    )
                )
                session.add(
                    RunBranchModel(
                        branch_id=branch.branch_id,
                        run_id=branch.run_id,
                        display_name=branch.display_name,
                        status=branch.status,
                        read_only=int(branch.read_only),
                        branch_seed=branch.branch_seed,
                        forked_from_branch_id=branch.forked_from_branch_id,
                        forked_from_checkpoint_id=branch.forked_from_checkpoint_id,
                        forked_from_saved_revision_id=(
                            branch.forked_from_saved_revision_id
                        ),
                        saved_head_revision_id=revision.revision_id,
                        head_checkpoint_id=None,
                        legacy_simulation_run_id=None,
                        metadata_json=_to_json(branch.metadata),
                    )
                )
                session.add(
                    BranchStateModel(
                        branch_id=branch.branch_id,
                        run_id=run.run_id,
                        head_checkpoint_id=None,
                        current_season=None,
                        current_week=None,
                        current_event_id=None,
                        current_event_sequence=None,
                        state_schema_version="branch_state_v1",
                        status="active",
                        metadata_json="{}",
                    )
                )
                session.add(
                    BranchSavedRevisionModel(
                        revision_id=revision.revision_id,
                        run_id=revision.run_id,
                        branch_id=revision.branch_id,
                        sequence=revision.sequence,
                        parent_revision_id=revision.parent_revision_id,
                        kind=revision.kind,
                        payload_schema_version=revision.payload_schema_version,
                        content_hash_algorithm=revision.content_hash_algorithm,
                        content_hash=revision.content_hash,
                        payload_json=_to_json(revision.payload),
                        change_summary_json=_to_json(revision.change_summary),
                    )
                )
                session.add(
                    BranchWorkingDraftModel(
                        draft_id=working_draft.draft_id,
                        run_id=working_draft.run_id,
                        branch_id=working_draft.branch_id,
                        base_revision_id=working_draft.base_revision_id,
                        status=working_draft.status,
                        change_count=working_draft.change_count,
                        draft_version=working_draft.draft_version,
                        draft_schema_version=working_draft.draft_schema_version,
                        changes_json=_to_json(working_draft.changes),
                    )
                )
                # Force all uniqueness checks before the transaction commits so
                # every failure rolls back the complete aggregate.
                session.flush()

        except IntegrityError as exc:
            message = str(exc.orig).lower()
            if "display_name" in message:
                raise RunDisplayNameConflictError(
                    f"Run display name {run.display_name!r} is already reserved"
                ) from exc
            raise RunIdentityConflictError(
                "generated Run, Branch, revision, or draft identity collided with existing data"
            ) from exc

        created = self.get_run_container(run_id=run.run_id)
        if created is None:  # pragma: no cover - protects against adapter corruption
            raise RuntimeError(f"created Run {run.run_id!r} could not be loaded")
        return created

    def get_run_container(self, *, run_id: str) -> RunContainerRecord | None:
        with self._session_factory() as session:
            model = session.get(RunContainerModel, run_id)
            if model is None:
                return None
            count = (
                session.scalar(
                    select(
                        func.count(LegacySimulationRunMappingModel.simulation_run_id)
                    ).where(LegacySimulationRunMappingModel.run_id == run_id)
                )
                or 0
            )
            return self._to_run_container(model, int(count))

    def list_run_containers(self) -> list[RunContainerRecord]:
        with self._session_factory() as session:
            counts = dict(
                session.execute(
                    select(
                        LegacySimulationRunMappingModel.run_id, func.count()
                    ).group_by(LegacySimulationRunMappingModel.run_id)
                ).all()
            )
            return [
                self._to_run_container(model, int(counts.get(model.run_id, 0)))
                for model in session.execute(
                    select(RunContainerModel).order_by(RunContainerModel.run_id)
                ).scalars()
            ]

    def get_run_container_for_simulation_run(
        self, *, simulation_run_id: str
    ) -> RunContainerRecord | None:
        with self._session_factory() as session:
            mapping = session.get(LegacySimulationRunMappingModel, simulation_run_id)
            if mapping is None:
                return None
        return self.get_run_container(run_id=mapping.run_id)

    def ensure_run_container_for_simulation_run(
        self, *, simulation_run_id: str
    ) -> RunContainerRecord | None:
        legacy = self.get_simulation_run(run_id=simulation_run_id)
        if legacy is None:
            return None
        container = self.create_run_container(
            RunContainerRecord(
                run_id=legacy.run_id,
                display_name=None,
                storage_kind="custom_local",
                read_only=False,
                world_id=legacy.world_id,
                world_package_fingerprint=legacy.world_generation_fingerprint,
                config_version=legacy.config_version,
                config_fingerprint=legacy.config_fingerprint,
                global_seed=legacy.seed,
                timeline_start_season=legacy.season,
                timeline_end_season=legacy.season,
                official_branch_id=None,
                status="active",
                metadata={},
            )
        )
        with self._session_factory.begin() as session:
            if session.get(LegacySimulationRunMappingModel, simulation_run_id) is None:
                session.add(
                    LegacySimulationRunMappingModel(
                        simulation_run_id=simulation_run_id, run_id=container.run_id
                    )
                )
        self.ensure_default_branch_for_simulation_run(
            simulation_run_id=simulation_run_id
        )
        return self.get_run_container(run_id=container.run_id)

    def backfill_run_containers_for_existing_simulation_runs(self) -> None:
        for legacy in self.list_simulation_runs():
            self.ensure_run_container_for_simulation_run(
                simulation_run_id=legacy.run_id
            )

    @staticmethod
    def deterministic_default_branch_id(
        *, run_id: str, legacy_simulation_run_id: str
    ) -> str:
        digest = hashlib.sha256(
            f"{run_id}\x00{legacy_simulation_run_id}".encode("utf-8")
        ).hexdigest()[:24]
        return f"branch-{digest}"

    @staticmethod
    def _to_run_branch(
        model: RunBranchModel, *, official_branch_id: str | None
    ) -> RunBranchRecord:
        return RunBranchRecord(
            branch_id=model.branch_id,
            run_id=model.run_id,
            display_name=model.display_name,
            status=model.status,
            read_only=bool(model.read_only),
            branch_seed=model.branch_seed,
            forked_from_branch_id=model.forked_from_branch_id,
            forked_from_checkpoint_id=model.forked_from_checkpoint_id,
            forked_from_saved_revision_id=model.forked_from_saved_revision_id,
            head_checkpoint_id=model.head_checkpoint_id,
            legacy_simulation_run_id=model.legacy_simulation_run_id,
            metadata=_from_json(model.metadata_json),
            saved_head_revision_id=model.saved_head_revision_id,
            is_official=model.branch_id == official_branch_id,
        )

    def create_run_branch(self, record: RunBranchRecord) -> RunBranchRecord:
        with self._session_factory.begin() as session:
            if session.get(RunBranchModel, record.branch_id) is None:
                session.add(
                    RunBranchModel(
                        branch_id=record.branch_id,
                        run_id=record.run_id,
                        display_name=record.display_name,
                        status=record.status,
                        read_only=int(record.read_only),
                        branch_seed=record.branch_seed,
                        forked_from_branch_id=record.forked_from_branch_id,
                        forked_from_checkpoint_id=record.forked_from_checkpoint_id,
                        forked_from_saved_revision_id=(
                            record.forked_from_saved_revision_id
                        ),
                        saved_head_revision_id=record.saved_head_revision_id,
                        head_checkpoint_id=record.head_checkpoint_id,
                        legacy_simulation_run_id=record.legacy_simulation_run_id,
                        metadata_json=_to_json(record.metadata),
                    )
                )
        created = self.get_run_branch(branch_id=record.branch_id)
        self.ensure_branch_state_for_branch(branch_id=record.branch_id)
        return created  # type: ignore[return-value]

    def get_run_branch(self, *, branch_id: str) -> RunBranchRecord | None:
        with self._session_factory() as session:
            model = session.get(RunBranchModel, branch_id)
            if model is None:
                return None
            container = session.get(RunContainerModel, model.run_id)
            return self._to_run_branch(
                model,
                official_branch_id=container.official_branch_id if container else None,
            )

    def _validated_saved_revision_in_session(self, **kwargs):
        from beta_engine.infrastructure.db.native_fork_runtime_state import native_read_proof_scope
        with native_read_proof_scope():
            if kwargs.get('sporting_component_proofs') is None:
                kwargs['sporting_component_proofs'] = {}
            return self._validated_saved_revision_core_in_session(**kwargs)

    def _validated_saved_revision_core_in_session(
        self,
        *,
        session: Session,
        model: BranchSavedRevisionModel,
        materialize_payload: bool = True,
        sporting_component_proofs: dict | None = None,
        _decoded_payload=None,
    ) -> BranchSavedRevisionRecord:
        """Load one immutable revision and validate its stored owner and hash."""

        from beta_engine.infrastructure.db.native_fork_runtime_state import assert_current_saved_row
        try:
            # Copy provenance depends on other actual rows and audits, so it
            # precedes every metadata, projection and snapshot-proof shortcut.
            self._validate_archive_copy_origin_in_session(session=session, model=model)
            assert_current_saved_row(session, model)
        except (TypeError, ValueError) as exc:
            raise BranchRevisionStateConflictError(str(exc)) from exc
        signature = _saved_revision_validation_signature(model)
        work_lock = self._revision_validation_work_locks[
            hash(signature) % len(self._revision_validation_work_locks)
        ]
        key = (id(self), model.revision_id)
        active = _active_saved_revision_proofs.get()
        if key in active:
            raise BranchRevisionStateConflictError(
                "Saved Revision source authority contains a cycle"
            )
        from beta_engine.infrastructure.db.native_fork_runtime_state import snapshot_proofs
        memo = snapshot_proofs(session)
        proof_key = (id(session), signature, materialize_payload)
        if proof_key in memo:
            return memo[proof_key]
        token = _active_saved_revision_proofs.set(active | {key})
        try:
            from beta_engine.infrastructure.db.calendar_global_slot_origins import is_global_slot_row
            # Routing hints are keyed by all actual JSON bytes, including any
            # unexpected mixed-owner component; they never certify a source.
            decoded_value = ({'value': _decoded_payload} if _decoded_payload is not None
                and _decoded_payload[0] == model.payload_json else {})
            global_slots = is_global_slot_row(model, repository=self, _decoded_out=decoded_value,
                # The routing decode feeds only this validation's gates when no
                # payload is returned and no native-root record is memoized.
                _share_decode=not materialize_payload
                    and model.payload_schema_version != NATIVE_FORK_PAYLOAD_SCHEMA)
            if model.payload_schema_version == "native_fork_saved_root.v2" or global_slots:
                from beta_engine.infrastructure.db.native_fork_runtime_state import (
                    actual_dependency_signature,
                    has_actual_dependency_proof,
                )
                dependency_signature = actual_dependency_signature(session, model, repository=self)
                complete = has_actual_dependency_proof(self, dependency_signature,
                    run_id=model.run_id, branch_id=model.branch_id)
                if complete:
                    if not materialize_payload:
                        with self._revision_validation_lock:
                            metadata = self._touch_validated_revision(signature)
                            no_closure = signature in self._revision_validation_no_closure
                        if metadata is not None and no_closure:
                            # The COMPLETE actual dependency graph just matched
                            # a successful physical proof. These exact bytes
                            # also proved the closure key absent. Return only
                            # metadata without decoding every old rally again.
                            # Any marker (including malformed/foreign markers)
                            # or cache miss retains the full path below.
                            memo[proof_key] = metadata
                            return metadata
                    # The cache proves COMPLETE actual dependency bytes, owners,
                    # topology and source reachability, not just this row's hash.
                    # Reparse JSON for isolation; never share mutable payloads.
                    revision = self._to_branch_saved_revision(model, validate_components=False, validate_native_root=False,
                        _decoded_payload=decoded_value.get('value'))
                    from beta_engine.application.native_full_simulation_closure import verify_saved_native_closure
                    verify_saved_native_closure(self, session, revision)
                    if global_slots and sporting_component_proofs is not None:
                        # This exact current row was just decoded after its full
                        # actual dependency proof. Seed the same isolated value
                        # projection used by subsequent live command-source checks.
                        from beta_engine.infrastructure.db.calendar_tour import remember_verified_origin_projection
                        remember_verified_origin_projection(model, revision.payload,
                            sporting_component_proofs.setdefault('_global_origin_inputs', {}))
                    if not materialize_payload:
                        revision = replace(revision, payload={}, change_summary={})
                    memo[proof_key] = revision
                    return revision
            verified_global_prefix = None
            with self._revision_validation_lock:
                needs_component_validation = signature not in self._revision_validation_cache
            already_replayed = False
            if global_slots and needs_component_validation and decoded_value.get('value') is not None:
                # The prefix below only feeds the component replay, which
                # _to_branch_saved_revision skips when this walk's complete
                # replay already produced these exact actual values. Do not
                # decode and copy the parent's sources for a prefix that is then
                # unused. Only the declared identity selects this; if the actual
                # values then differ, the component check replays the complete
                # history without a prefix and reaches the same verdict.
                content = decoded_value['value'][1].get('content', {}) if isinstance(
                    decoded_value['value'][1], dict) else {}
                identity = tuple(
                    (content.get(key) or {}).get('fingerprint') if isinstance(content.get(key), dict) else None
                    for key in ('calendar_player_sporting_checkpoint', 'calendar_tour_authority'))
                evidence = (sporting_component_proofs or {}).get('_prefixes', {}).get('_global_replayed_values', {})
                already_replayed = None not in identity and identity in evidence
            elif global_slots and needs_component_validation:
                # A cached routing hint skipped the decode. The same declared
                # identity (selection only, as above) is read from the exact
                # spans of the PROVEN canonical stored text, if available.
                identity = _declared_global_identity(model)
                evidence = (sporting_component_proofs or {}).get('_prefixes', {}).get('_global_replayed_values', {})
                already_replayed = identity is not None and identity in evidence
            if global_slots and needs_component_validation and model.parent_revision_id and not already_replayed:
                parent_model = session.get(BranchSavedRevisionModel, model.parent_revision_id)
                with self._revision_validation_lock:
                    parent_component_known = (
                        parent_model is not None
                        and _saved_revision_validation_signature(parent_model) in self._revision_validation_cache
                    )
                if (parent_model is not None
                    and parent_component_known
                    and (parent_model.run_id, parent_model.branch_id, parent_model.sequence)
                    == (model.run_id, model.branch_id, model.sequence - 1)
                    and is_global_slot_row(parent_model, repository=self)):
                    # Authenticate the actual immutable predecessor before
                    # entering the striped work lock. Only its unchanged prefix
                    # may anchor this revision's independently replayed suffix.
                    parent_revision = self._validated_saved_revision_in_session(
                        session=session, model=parent_model,
                        sporting_component_proofs=sporting_component_proofs,
                    )
                    from beta_engine.infrastructure.db.calendar_standalone_match_state import decode_prevalidated_calendar_sources
                    from beta_engine.infrastructure.db.native_fork_source_projection import decoded_global_tour_source
                    _, parent_checkpoint, parent_tour = decoded_global_tour_source(
                        self, parent_revision,
                        lambda source: decode_prevalidated_calendar_sources(
                            source.payload, run_id=model.run_id, branch_id=model.branch_id,
                        ),
                    )
                    verified_global_prefix = (parent_checkpoint, parent_tour, parent_revision.payload)
            with work_lock:
                revision, baseline = self._validate_saved_revision_once(
                    session=session, model=model, signature=signature,
                    # Source/closure gates below need the complete native
                    # payload even when the caller wants metadata only. Strip
                    # it only AFTER all physical gates finish successfully.
                    materialize_payload=(materialize_payload or global_slots
                        or model.payload_schema_version == "native_fork_saved_root.v2"),
                    sporting_component_proofs=sporting_component_proofs,
                    verified_global_prefix=verified_global_prefix,
                    _decoded_payload=decoded_value.get('value'),
                )
            # Source resolution can validate other revisions. Never hold a stripe
            # lock here: unrelated source/target signatures may share that lock.
            if baseline is not None:
                verify_native_fork_saved_root(
                    self, session, revision=revision, baseline=baseline
                )
            from beta_engine.infrastructure.db.calendar_global_slot_origins import verify_saved_global_origins
            if global_slots:
                verify_saved_global_origins(self, session, revision, sporting_component_proofs=sporting_component_proofs,
                    _validated_value_signature=signature)
            from beta_engine.infrastructure.db.calendar_terminal_results import verify_saved_terminal_results
            verify_saved_terminal_results(self, session, revision, sporting_component_proofs=sporting_component_proofs)
            from beta_engine.application.native_full_simulation_closure import verify_saved_native_closure
            verify_saved_native_closure(self, session, revision)
            if global_slots:
                from beta_engine.infrastructure.db.native_fork_runtime_state import verify_with_actual_dependencies
                verify_with_actual_dependencies(self, session, revision, lambda: None)
            if baseline is not None:
                memo[(id(session), signature, True)] = revision
            if not materialize_payload:
                revision = replace(revision, payload={}, change_summary={})
            memo[proof_key] = revision
            return revision
        except (TypeError, ValueError) as exc:
            raise BranchRevisionStateConflictError(str(exc)) from exc
        finally:
            _active_saved_revision_proofs.reset(token)

    @staticmethod
    def _validate_archive_copy_origin_in_session(*, session, model):
        """Reconstruct the complete copy group from this read's physical rows."""
        from beta_engine.domain.run_archive_copy_origin import (
            copy_origin_revision_id,
            validate_copy_origin_records,
        )

        origin_id = copy_origin_revision_id(model)
        # SQLAlchemy autobegin alone does not open a SQLite read snapshot. Keep
        # discovery and all group rows/audits in one snapshot, including direct
        # internal reads; an existing writer's BEGIN IMMEDIATE is preserved.
        connection = session.connection().connection.driver_connection
        if not connection.in_transaction:
            session.execute(text("BEGIN"))
        if origin_id is None:
            # Even a row whose copy marker/schema was stripped is still bound by
            # its Run's surviving origin. Never route solely by that row's flags.
            from beta_engine.infrastructure.db.native_fork_runtime_state import snapshot_proofs

            # Only discovery is reused, through the existing actual-snapshot
            # guard (including own writes and savepoint rollback). A normal
            # N-revision history therefore adds one small lookup, not N scans.
            memo = snapshot_proofs(session)
            discovery_key = ("archive_copy_origin_presence", model.run_id)
            if discovery_key not in memo:
                marker = session.scalar(
                    select(BranchSavedRevisionModel.revision_id).where(
                        BranchSavedRevisionModel.run_id == model.run_id,
                        (BranchSavedRevisionModel.payload_schema_version
                         == ARCHIVE_COPY_SAVED_REVISION_PAYLOAD_SCHEMA_VERSION)
                        | (BranchSavedRevisionModel.kind == ARCHIVE_COPY_SAVED_REVISION_KIND),
                    ).limit(1)
                )
                memo[discovery_key] = marker is not None
            if not memo[discovery_key]:
                return
        # Explicit columns bypass the ORM identity map. SavedPayloadText's SELECT
        # expression returns logical v1 text or verifies/materializes Saved v2
        # nodes; raw storage envelopes must never enter the origin verifier.
        revisions = [
            dict(row)
            for row in session.execute(
                select(*BranchSavedRevisionModel.__table__.c).where(
                    BranchSavedRevisionModel.run_id == model.run_id
                )
            ).mappings()
        ]
        audits = [
            dict(row)
            for row in session.execute(
                select(*BranchRevisionAuditEventModel.__table__.c).where(
                    BranchRevisionAuditEventModel.run_id == model.run_id
                )
            ).mappings()
        ]
        actual = next(
            (row for row in revisions if row["revision_id"] == model.revision_id),
            None,
        )
        if actual is None or any(
            getattr(model, field) != value for field, value in actual.items()
        ):
            raise ValueError("Archive-copy Saved row differs from its actual stored bytes")
        # Fresh actual rows above are compared on every read, including warm
        # HEADs. Only reconstruction of the expected immutable copy may be
        # reused inside the existing unchanged SQLite snapshot scope.
        from beta_engine.infrastructure.db.run_archive_copy_derivations import copy_origin_derivations

        validate_copy_origin_records(
            revisions=revisions, audits=audits, require_complete=True,
            derivations=copy_origin_derivations(session),
        )

    def _validate_saved_revision_once(
        self, *, session, model, signature, materialize_payload,
        sporting_component_proofs, verified_global_prefix=None,
        _decoded_payload=None,
    ):
        """One exact-byte validation in flight; every waiter still checks owner."""
        with self._revision_validation_lock:
            verified = self._touch_validated_revision(signature)
        revision = (
            self._to_branch_saved_revision(model, validate_components=verified is None,
                validate_native_root=False,
                sporting_component_proofs=sporting_component_proofs,
                verified_global_prefix=verified_global_prefix,
                _decoded_payload=_decoded_payload)
            if materialize_payload or verified is None
            else verified
        )
        owner = session.get(RunBranchModel, revision.branch_id)
        if owner is None or owner.run_id != revision.run_id:
            raise BranchRevisionStateConflictError(
                f"Saved Revision {revision.revision_id} has no coherent owning Branch"
            )
        if owner.status == NATIVE_FORK_PENDING_STATUS and (
            revision.payload_schema_version != NATIVE_FORK_PAYLOAD_SCHEMA
        ):
            raise BranchRevisionStateConflictError(
                "Pending native fork has no authenticated baseline root"
            )
        # Parse the structural native root once, then carry that exact result
        # into the out-of-lock physical dependency verifier. Re-decoding the
        # growing runtime here and again after recursive replay is redundant.
        baseline = load_native_fork_saved_root(revision)
        if verified is not None:
            return revision, baseline
        payload_run = revision.payload.get("run")
        payload_branch = revision.payload.get("branch")
        if (
            not isinstance(payload_run, dict)
            or payload_run.get("run_id") != revision.run_id
            or not isinstance(payload_branch, dict)
            or payload_branch.get("branch_id") != revision.branch_id
        ):
            raise BranchRevisionStateConflictError(
                f"Saved Revision {revision.revision_id} has incoherent payload identity"
            )
        if revision.sequence < 1 or not revision.kind.strip():
            raise BranchRevisionStateConflictError(
                f"Saved Revision {revision.revision_id} has invalid lineage metadata"
            )
        if (
            revision.content_hash_algorithm != CONTENT_HASH_ALGORITHM
            or revision.content_hash != _saved_revision_model_content_hash(model, revision)
        ):
            raise BranchRevisionStateConflictError(
                f"Saved Revision {revision.revision_id} failed content integrity validation"
            )
        # This root depends on other physical rows. Its own bytes alone cannot
        # certify source integrity; reauthenticate outside the work lock each time.
        if baseline is not None:
            return revision, baseline
        metadata = self._remember_validated_revision(signature, revision)
        return (revision if materialize_payload else metadata), None

    def _remember_validated_revision(self, signature, revision):
        """Retain only proof metadata after all source and identity checks pass."""
        metadata = replace(revision, payload={}, change_summary={})
        if load_native_fork_saved_root(revision) is not None:
            return metadata
        # A small immutable value projection of this hash-verified actual row.
        # It certifies only the existing calendar reader's content-hash gate;
        # physical source/lineage gates remain independently mandatory.
        run_projection = _to_json(revision.payload.get('run'))
        with self._revision_validation_lock:
            if len(run_projection.encode('utf-8')) <= 32 * 1024:
                self._revision_run_projection_cache[signature] = run_projection
                while len(self._revision_run_projection_cache) > 128:
                    self._revision_run_projection_cache.pop(next(iter(self._revision_run_projection_cache)))
            if 'native_branch_closures' not in revision.payload.get('run', {}):
                self._revision_validation_no_closure.add(signature)
            else:
                self._revision_validation_no_closure.discard(signature)
            self._revision_validation_cache.pop(signature, None)
            self._revision_validation_cache[signature] = metadata
            while len(self._revision_validation_cache) > MAX_VALIDATED_REVISION_PROOFS:
                oldest = next(iter(self._revision_validation_cache))
                self._revision_validation_cache.pop(oldest)
                self._revision_validation_no_closure.discard(oldest)
                self._revision_run_projection_cache.pop(oldest, None)
        return metadata

    def _touch_validated_revision(self, signature):
        """Caller holds the lock. Least-recently-used order for lineage walks.

        Every read walks the complete lineage from HEAD to the root. With
        first-in-first-out eviction, a lineage longer than the bound evicted
        each proof just before the next walk needed it, so every request
        re-decoded every revision. The key is still the complete physical
        signature (all metadata and SHA-256 of the exact stored bytes).
        """
        metadata = self._revision_validation_cache.get(signature)
        if metadata is not None:
            self._revision_validation_cache[signature] = self._revision_validation_cache.pop(signature)
        return metadata

    def _known_saved_run_projection(self, model):
        """Pure Run value only when EVERY current raw byte/metadata still matches."""
        signature = _saved_revision_validation_signature(model)
        with self._revision_validation_lock:
            if signature not in self._revision_validation_cache:
                return None
            return self._revision_run_projection_cache.get(signature)

    def _prevalidate_cold_global_lineage(self, *, session, head_model, sporting_component_proofs):
        """Cold native Tour lineage: same validations, bounded memory and depth.

        A cold global-slot validation authenticates each parent inside its
        child's source gate. Starting at HEAD therefore nested one complete
        validation per ancestor: every decoded payload stayed alive at once
        (peak memory linear in the whole history, ~5x its bytes) and the call
        depth grew with every Save. Here, only when HEAD is not yet proven:

        1. HEAD's complete component replay runs first, exactly as HEAD's own
           validation would run it first. It only records replay evidence (each
           value still has to be matched by every ancestor's ACTUAL values).
        2. The not-yet-proven ancestors are then validated oldest first by the
           ordinary validator, so each finds its parent's completed proof and
           releases its decoded payload before the next one.

        Nothing is granted: a proof enters the cache only after that revision's
        own complete physical, owner, source and replay validation. Any failure
        here is discarded; the ordinary walk that follows re-validates in the
        original order and raises its original error.
        """
        if session.new or session.dirty or session.deleted:
            return  # never flush or reorder a writer's pending unit of work
        from beta_engine.infrastructure.db.calendar_global_slot_origins import is_global_slot_row
        from beta_engine.infrastructure.db.native_fork_runtime_state import retain_saved_model

        head_signature = _saved_revision_validation_signature(head_model)
        with self._revision_validation_lock:
            if head_signature in self._revision_validation_cache:
                return  # warm HEAD: the ordinary walk reuses or revalidates as before
        unproven, seen = [], {head_model.revision_id}
        # Replay evidence binds the Run calendar of the replayed payload. A
        # horizon extension changes it, so the newest revision BELOW each
        # extension needs its own replay too (as the HEAD-first order did).
        replay_first, boundary = [], head_model.kind == _HORIZON_EXTENSION_KIND
        from sqlalchemy.orm import defer

        from beta_engine.infrastructure.db.native_fork_runtime_state import (
            may_hold_validation_proof,
            release_snapshot_saved_text,
        )
        with session.no_autoflush:
            parent_id = head_model.parent_revision_id
            while parent_id:
                if parent_id in seen:
                    return  # the ordinary walk reports the cycle
                seen.add(parent_id)
                # The walk needs metadata and the digest of the stored text only.
                # The physical reader binds that digest (Saved v2: the envelope
                # and re-hashed nodes, or the hash of the text it materialized);
                # the ORM row never holds the characters here.
                model = retain_saved_model(session, session.get(
                    BranchSavedRevisionModel, parent_id,
                    options=[defer(BranchSavedRevisionModel.payload_json)]))
                if model is None or model.run_id != head_model.run_id:
                    return  # the ordinary walk reports the missing/foreign parent
                known = False
                if may_hold_validation_proof(session, model.run_id, parent_id):
                    signature = _saved_revision_validation_signature(model)
                    with self._revision_validation_lock:
                        known = signature in self._revision_validation_cache
                if known:
                    break
                unproven.append(parent_id)
                # Bounded memory: the text is validated (and re-read from this
                # snapshot) below, one revision at a time.
                release_snapshot_saved_text(session, model.run_id, parent_id)
                if boundary:
                    replay_first.append(parent_id)
                boundary = model.kind == _HORIZON_EXTENSION_KIND
                parent_id = model.parent_revision_id
                del model
            if len(unproven) < 2:
                return  # nothing deep to unwind; keep the original order
            # Every gate below proves each revision's exact stored text canonical.
            # Prove them now, oldest first: each reuses its parent's proof as a
            # reference (W9 HEAD: 0.9 s instead of 31 s alone), and HEAD's proof
            # is available to its own replay. Only the scope's newest reference
            # proof keeps a text alive; every ancestor's text is released after
            # its proof and verified again from this snapshot when validated.
            from beta_engine.infrastructure.db.canonical_text import exact_text_layout_scope
            from beta_engine.infrastructure.db.exact_text_digest import framed_digest_scope

            # Every ancestor proven below is proven again, from a fresh read of
            # the same snapshot, by its own validation. Within this walk only,
            # that second verification of the same characters against the same
            # reference characters reuses this layout (canonical_text), and its
            # content hash reuses the frame digest of the same characters.
            with exact_text_layout_scope(), framed_digest_scope():
                self._prove_cold_lineage_texts(session, head_model, unproven)
                head_decoded = {}
                if not is_global_slot_row(head_model, repository=self, _decoded_out=head_decoded):
                    return  # nothing deep to unwind; keep the original order
                try:
                    self._prevalidate_oldest_first(
                        session, head_model, unproven, sporting_component_proofs, replay_first,
                        # The routing decode of exactly these HEAD characters; the
                        # replay below otherwise decodes the same text again.
                        _head_decoded=[head_decoded.pop('value')] if 'value' in head_decoded else None)
                except (BranchRevisionStateConflictError, KeyError, TypeError, ValueError):
                    return  # the ordinary walk below raises the original error

    def _prove_cold_lineage_texts(self, session, head_model, unproven):
        """Prove each text oldest first, then HEAD; release every ancestor's text.

        Each proof reuses its parent's proof as a reference, so the previous
        proof (and only it) is kept alive until the next one is made.
        """
        previous_proof = None
        for revision_id in (*reversed(unproven), head_model.revision_id):
            proof = self._prove_cold_lineage_text(
                session, revision_id, is_head=revision_id == head_model.revision_id)
            previous_proof = proof
        del previous_proof

    def _prove_cold_lineage_text(self, session, revision_id, *, is_head):
        from beta_engine.infrastructure.db.canonical_text import PROOFS, bind_exact_text_sha256
        from beta_engine.infrastructure.db.exact_text_digest import remember_framed_sha256, sha256_in_background
        from beta_engine.infrastructure.db.native_fork_runtime_state import (
            load_unloaded_saved_v2_text,
            release_snapshot_saved_text,
            remember_snapshot_text_sha256,
        )

        model = session.get(BranchSavedRevisionModel, revision_id)
        if model is None:
            return None
        # The same verified reader, without copying the whole text through a
        # SQLite value (a v1 or loaded row: no-op).
        load_unloaded_saved_v2_text(session, model)
        text = model.payload_json
        if type(text) is not str:
            return None
        if is_head:
            return PROOFS.prove(text, scope=model.run_id)
        # The release below needs SHA-256 of exactly this text. Hash it in a
        # helper thread while this one proves it; the same chunks also feed this
        # revision's content hash frame, which its validation would otherwise
        # compute in a second pass over the re-read text (see
        # _saved_revision_model_content_hash: reused only for the same text
        # digest and the same frame bytes).
        frame = _declared_content_hash_frame(model)
        pending_digest = sha256_in_background(text, framed=frame)
        proof = PROOFS.prove(text, scope=model.run_id)
        if frame is not None:
            digest, framed_hexdigest = pending_digest()
        else:
            digest, framed_hexdigest = pending_digest(), None
        if proof is not None:
            bind_exact_text_sha256(proof, digest, scope=model.run_id)
            if framed_hexdigest is not None:
                # Only a proven-canonical text is hashed in this frame by validation.
                remember_framed_sha256(digest, len(text), *frame, framed_hexdigest)
        remember_snapshot_text_sha256(session, model, text, digest)
        release_snapshot_saved_text(session, model.run_id, revision_id, repository=self)
        return proof

    def _prevalidate_oldest_first(self, session, head_model, unproven, sporting_component_proofs,
                                  replay_first=(), _head_decoded=None):
        from beta_engine.domain.tournaments.calendar_global_slots import global_replay_projection_scope

        # The replay evidence keeps frozen Tour/checkpoint values that every
        # ancestor's gates fingerprint again; memoize those pure fingerprints by
        # exact object identity for this one cold pass only (as the Tour reader
        # does). Nothing in the scope is a physical or source proof.
        with global_replay_projection_scope(_reuse_simulated_matches=True):
            self._prevalidate_oldest_first_in_scope(
                session, head_model, unproven, sporting_component_proofs, replay_first,
                _head_decoded=_head_decoded)

    def _prevalidate_oldest_first_in_scope(self, session, head_model, unproven,
                                           sporting_component_proofs, replay_first,
                                           _head_decoded=None):
        # 1. HEAD's complete component replay, then (newest first) that of the
        #    newest revision below each horizon extension. These only record
        #    evidence; every revision is still validated in full below.
        # A one-shot holder: once taken, no caller frame keeps the decoded HEAD
        # alive during the ancestor loop below.
        self._to_branch_saved_revision(
            head_model, validate_components=True, validate_native_root=False,
            sporting_component_proofs=sporting_component_proofs,
            _decoded_payload=_head_decoded.pop() if _head_decoded else None,
        )
        from beta_engine.infrastructure.db.native_fork_runtime_state import release_snapshot_saved_text
        for revision_id in replay_first:
            model = session.get(BranchSavedRevisionModel, revision_id)
            if model is None:
                return
            self._to_branch_saved_revision(
                model, validate_components=True, validate_native_root=False,
                sporting_component_proofs=sporting_component_proofs,
            )
            release_snapshot_saved_text(session, model.run_id, revision_id)
            del model
        # 2. The ordinary validator, oldest unproven ancestor first. Each
        #    metadata-only validation may decode its payload sharing the values
        #    unchanged since its predecessor (read-only, this loop only).
        from beta_engine.infrastructure.db.calendar_global_slot_origins import cold_lineage_shared_decodes
        with cold_lineage_shared_decodes():
            self._prevalidate_unproven_oldest_first(session, unproven, sporting_component_proofs)

    def _prevalidate_unproven_oldest_first(self, session, unproven, sporting_component_proofs):
        from beta_engine.infrastructure.db.canonical_text import PROOFS, bind_exact_text_sha256
        from beta_engine.infrastructure.db.native_fork_runtime_state import (
            bind_refreshed_text_digest,
            load_unloaded_saved_v2_text,
            release_snapshot_saved_text,
            snapshot_text_sha256,
        )
        for revision_id in reversed(unproven):
            model = session.get(BranchSavedRevisionModel, revision_id)
            if model is None:
                return
            # Read this revision's actual text once, up front: its own gates
            # decode, prove and hash it, and the dependency reader then shares
            # this text (same SHA-256) instead of reading and parsing it again.
            # The proof pass released it for bounded memory; re-read it with the
            # verified reader directly (no SQLite value copy of the whole text).
            load_unloaded_saved_v2_text(session, model)
            text = model.payload_json
            digest = None
            if bind_refreshed_text_digest(session, model) and type(text) is str:
                # The digest of exactly these re-read characters is now bound
                # to the actual stored envelope and re-hashed nodes. With it,
                # the canonical proof that the gates below request for this
                # same string object (an identity hit) may reuse the layout
                # this walk proved for the same characters and reference.
                digest = snapshot_text_sha256(session, model)
                if digest is not None:
                    PROOFS.prove(text, scope=model.run_id, _text_sha256=digest, _known_layout_only=True)
            self._validated_saved_revision_in_session(
                session=session, model=model, materialize_payload=False,
                sporting_component_proofs=sporting_component_proofs,
            )
            if digest is not None:
                # A proof the gates verified anew (no remembered layout) gets
                # the bound digest too, so the next revision can key its own
                # remembered layout by these reference characters.
                proof = PROOFS.lookup(text)
                if proof is not None and proof.sha256 is None:
                    bind_exact_text_sha256(proof, digest, scope=model.run_id)
            del text, digest
            # Its metadata proof is complete; the next step needs only this
            # revision's proof as its reference (kept by the proof scope) and
            # the one-step shared decode. Stop holding its text in the snapshot,
            # and its parent's again (an unchanged-prefix replay re-reads it).
            release_snapshot_saved_text(session, model.run_id, revision_id, repository=self)
            if model.parent_revision_id:
                release_snapshot_saved_text(session, model.run_id, model.parent_revision_id)
            del model

    def _validated_branch_revision_lineage_in_session(self, **kwargs):
        from beta_engine.infrastructure.db.native_fork_runtime_state import native_read_proof_scope
        with native_read_proof_scope():
            return self._validated_branch_revision_lineage_core_in_session(**kwargs)

    def _validated_branch_revision_lineage_core_in_session(
        self,
        *,
        session: Session,
        branch: RunBranchModel,
        visiting_branch_ids: frozenset[str] = frozenset(),
        payload_revision_ids: frozenset[str] | None = None,
        sporting_component_proofs: dict | None = None,
        include_change_summaries: bool = False,
    ) -> list[BranchSavedRevisionRecord]:
        """Validate every ancestor; retain only requested payloads for internal reads.

        History summaries can retain the verified change summaries alone.
        """

        if branch.branch_id in visiting_branch_ids:
            raise BranchRevisionStateConflictError(
                "Run Branch fork lineage contains a cycle"
            )
        head_revision_id = (branch.saved_head_revision_id or "").strip()
        if not head_revision_id:
            raise BranchRevisionStateConflictError(
                f"run branch {branch.branch_id} has no Saved Revision boundary"
            )
        head_model = session.get(BranchSavedRevisionModel, head_revision_id)
        if head_model is None:
            raise BranchRevisionStateConflictError(
                f"Saved Revision {head_revision_id} was not found"
            )
        lineage: list[BranchSavedRevisionRecord] = []
        visited_revision_ids: set[str] = set()
        current_model: BranchSavedRevisionModel | None = head_model
        # Local to one lineage walk; raw bytes/hash/identity still verify for
        # EVERY revision, including those sharing exact sporting components.
        sporting_component_proofs = sporting_component_proofs if sporting_component_proofs is not None else {}
        self._prevalidate_cold_global_lineage(
            session=session, head_model=head_model,
            sporting_component_proofs=sporting_component_proofs,
        )
        while current_model is not None:
            if current_model.revision_id in visited_revision_ids:
                raise BranchRevisionStateConflictError(
                    "Saved Revision lineage contains a cycle"
                )
            visited_revision_ids.add(current_model.revision_id)
            current = self._validated_saved_revision_in_session(
                session=session,
                model=current_model,
                sporting_component_proofs=sporting_component_proofs,
                materialize_payload=(
                    payload_revision_ids is None
                    or current_model.revision_id in payload_revision_ids
                ),
            )
            if current.run_id != branch.run_id:
                raise BranchRevisionStateConflictError(
                    "Saved Revision lineage crosses Run boundaries"
                )
            if include_change_summaries:
                # The verifier matched the actual row, including these exact
                # summary bytes, before returning a payload-free record.
                current = replace(current, change_summary=_from_json(current_model.change_summary_json))
            lineage.append(current)
            if current.parent_revision_id is None:
                current_model = None
            else:
                # An ancestor's payload is usually needed only as the SHA-256 of
                # its actual stored text, which the physical dependency reader
                # authenticates (Saved v2: envelope and re-hashed nodes). Do not
                # materialize every historical text into the ORM row; any reader
                # that needs the characters loads them from SQLite on access.
                from sqlalchemy.orm import defer

                current_model = session.get(
                    BranchSavedRevisionModel, current.parent_revision_id,
                    options=[defer(BranchSavedRevisionModel.payload_json)],
                )
                if current_model is None:
                    raise BranchRevisionStateConflictError(
                        f"parent Saved Revision {current.parent_revision_id} was not found"
                    )

        for child, parent in zip(lineage, lineage[1:], strict=False):
            if child.sequence != parent.sequence + 1:
                raise BranchRevisionStateConflictError(
                    "Saved Revision lineage has a non-contiguous sequence"
                )
        if lineage[-1].sequence != INITIAL_SAVED_REVISION_SEQUENCE:
            raise BranchRevisionStateConflictError(
                "Saved Revision lineage does not start at the initial sequence"
            )

        shared_origin = next(
            (
                revision
                for revision in lineage
                if revision.branch_id != branch.branch_id
            ),
            None,
        )
        if shared_origin is not None:
            source_branch_id = (branch.forked_from_branch_id or "").strip()
            if (
                branch.forked_from_saved_revision_id != shared_origin.revision_id
                or not source_branch_id
            ):
                raise BranchRevisionStateConflictError(
                    "Saved Revision is not the Branch's declared shared fork origin"
                )
            source_branch = session.get(RunBranchModel, source_branch_id)
            if source_branch is None or source_branch.run_id != branch.run_id:
                raise BranchRevisionStateConflictError(
                    "Run Branch has no coherent source Branch"
                )
            source_lineage = self._validated_branch_revision_lineage_in_session(
                session=session,
                branch=source_branch,
                visiting_branch_ids=(visiting_branch_ids | {branch.branch_id}),
                payload_revision_ids=frozenset(),
            )
            if shared_origin.revision_id not in {
                revision.revision_id for revision in source_lineage
            }:
                raise BranchRevisionStateConflictError(
                    "shared fork origin is not part of the source Branch history"
                )
        if lineage[0].payload and type(head_model.payload_json) is str:
            # The returned HEAD payload is the fresh decode of exactly these
            # stored characters. Hand its EXISTING canonical-text proof to this
            # operation's readers, bound to that payload object's identity, so
            # they hash proven spans instead of re-encoding large components.
            from beta_engine.infrastructure.db.canonical_text import PROOFS
            head_proof = PROOFS.lookup(head_model.payload_json)
            if head_proof is not None:
                sporting_component_proofs['_saved_head_payload_proof'] = (lineage[0].payload, head_proof)
        if lineage[0].payload:
            # The complete physical signature this walk validated HEAD under
            # (all metadata and SHA-256 of the exact stored bytes), bound to the
            # identity of the payload decoded from them. Readers may key only
            # derived admission verdicts by it, never a value or authority.
            sporting_component_proofs['_saved_head_validation_signature'] = (
                lineage[0].payload, _saved_revision_validation_signature(head_model))
        return lineage

    @staticmethod
    def _requires_calendar_extension_rebase(run, source_payload: dict) -> bool:
        """Historical fork sources must get a current-clock child; never rewrite source."""
        metadata = _from_json(run.metadata_json)
        if not isinstance(metadata, dict) or "run_calendar" not in metadata:
            return False
        current = RunCalendar.from_metadata(metadata["run_calendar"])
        saved_run = source_payload.get("run")
        if not isinstance(saved_run, dict):
            raise SavedRevisionBranchForkConflictError("Historical fork Run snapshot is invalid")
        if "run_calendar" not in saved_run:
            # Do not automatically reinterpret truly legacy calendar payloads.
            raise SavedRevisionBranchForkConflictError(
                "Legacy calendar fork into versioned Run requires migration"
            )
        historical = RunCalendar.from_metadata(saved_run["run_calendar"])
        if historical == current:
            return False
        if (
            historical.schema_version != current.schema_version
            or historical.weeks_per_year != current.weeks_per_year
            or historical.season_start_year_week != current.season_start_year_week
            or historical.start_year != current.start_year
            or historical.season_count >= current.season_count
        ):
            raise SavedRevisionBranchForkConflictError(
                "Historical fork calendar is not an earlier compatible Run horizon"
            )
        return True

    def saved_revision_requires_materialized_fork_root(
        self,
        *,
        run_id: str,
        source_branch_id: str,
        source_revision_id: str,
    ) -> bool:
        """Return whether fork creation needs a target-owned materialized root.

        Saved Revisions are immutable, so this read is stable; the write transaction
        still revalidates lineage and support before committing.
        """
        with self._session_factory() as session:
            source_branch = session.get(RunBranchModel, source_branch_id)
            if source_branch is None or source_branch.run_id != run_id:
                raise SavedRevisionBranchForkNotFoundError(
                    f"source Branch {source_branch_id!r} was not found in Run {run_id!r}"
                )
            source_model = session.get(BranchSavedRevisionModel, source_revision_id)
            if source_model is not None and source_model.run_id != run_id:
                raise SavedRevisionBranchForkConflictError(
                    "the source Saved Revision belongs to another Run"
                )
            try:
                lineage = self._validated_branch_revision_lineage_in_session(
                    session=session,
                    branch=source_branch,
                    payload_revision_ids=frozenset({source_revision_id}),
                )
            except BranchRevisionStateConflictError as exc:
                raise SavedRevisionBranchForkConflictError(str(exc)) from exc
            source = next(
                (
                    revision
                    for revision in lineage
                    if revision.revision_id == source_revision_id
                ),
                None,
            )
            if source is None:
                raise SavedRevisionBranchForkConflictError(
                    "the source Saved Revision is not part of the selected Branch history"
                )
            content = source.payload.get("content")
            if not isinstance(content, dict):
                raise SavedRevisionBranchForkConflictError(
                    "the source Saved Revision content is invalid"
                )
            run = session.get(RunContainerModel, run_id)
            if run is None:
                raise SavedRevisionBranchForkConflictError("Run not found")
            return self._requires_calendar_extension_rebase(run, source.payload) or bool(
                {
                    "native_fork_runtime",
                    RANKING_COMPONENT_KEY,
                    INITIAL_WORLD_COMPONENT_KEY,
                    RUN_PACKAGE_COMPONENT_KEY,
                    RUN_TOURNAMENT_LAB_DRAFT_COMPONENT_KEY,
                    PLAYER_HEALTH_COMPONENT_KEY,
                }
                & set(content)
            )

    def _reviewed_branch_creation_result_in_session(
        self, session, *, run_id, source_branch_id, source_revision_id,
        display_name, review,
    ):
        fingerprint = branch_creation_request_fingerprint(
            run_id=run_id, source_branch_id=source_branch_id,
            source_revision_id=source_revision_id, display_name=display_name,
            review=review,
        )
        receipt = session.get(SavedRevisionBranchCommandModel, (run_id, review["command_id"]))
        if receipt is None:
            return None
        if receipt.request_fingerprint != fingerprint:
            raise SavedRevisionBranchForkConflictError(
                "Branch creation command id was already used with different inputs"
            )
        try:
            result = RunBranchRecord(**_from_json(receipt.result_json))
        except (ValueError, TypeError) as exc:
            raise SavedRevisionBranchForkConflictError("Branch creation receipt is corrupt") from exc
        owner = session.get(RunBranchModel, receipt.branch_id)
        if (
            result.run_id != run_id or result.branch_id != receipt.branch_id
            or result.forked_from_branch_id != source_branch_id
            or result.forked_from_saved_revision_id != source_revision_id
            or owner is None or owner.run_id != run_id
            or owner.forked_from_branch_id != source_branch_id
            or owner.forked_from_saved_revision_id != source_revision_id
        ):
            raise SavedRevisionBranchForkConflictError("Branch creation receipt has a foreign or missing owner")
        root = session.get(BranchSavedRevisionModel, result.saved_head_revision_id)
        if root is None or root.run_id != run_id:
            raise SavedRevisionBranchForkConflictError("Branch creation receipt has no actual Saved root")
        if root.payload_schema_version == "native_fork_saved_root.v2":
            self._validated_saved_revision_in_session(session=session, model=root)
        return result

    def get_reviewed_branch_creation_result(self, **kwargs):
        with self._session_factory() as session:
            session.execute(text("BEGIN"))
            return self._reviewed_branch_creation_result_in_session(session, **kwargs)

    def create_branch_from_saved_revision_atomically(
        self,
        *,
        run_id: str,
        source_branch_id: str,
        source_revision_id: str,
        branch_id: str,
        working_draft_id: str,
        requested_display_name: str | None,
        materialized_fork_revision_id: str | None = None,
        review: dict | None = None,
    ) -> RunBranchRecord:
        """Create one timeline from an immutable Saved Revision.

        Simple forks share the selected source revision. Supported ranking-bearing
        forks instead create a target-owned materialized child revision after
        identity remapping. The new Branch owns a distinct clean Working Draft and
        does not become the Viewer Branch.
        """

        if requested_display_name is not None:
            normalized_name = normalize_branch_display_name(requested_display_name)
            if normalized_name != requested_display_name:
                raise ValueError("Branch display name must already be normalized")

        created_display_name: str | None = None
        try:
            with self._session_factory.begin() as session:
                # Serialize the inventory review with identity/name reservation.
                session.execute(text("BEGIN IMMEDIATE"))
                if review is not None:
                    if review.get("explicit_confirmation") is not True:
                        raise SavedRevisionBranchForkConflictError("Explicit confirmation is required")
                    previous = self._reviewed_branch_creation_result_in_session(
                        session, run_id=run_id, source_branch_id=source_branch_id,
                        source_revision_id=source_revision_id,
                        display_name=requested_display_name, review=review,
                    )
                    if previous is not None:
                        return previous
                    current_review = review_branch_creation_in_session(
                        self, session, run_id=run_id, source_branch_id=source_branch_id,
                        source_revision_id=source_revision_id,
                        display_name=requested_display_name,
                    )
                    if current_review["preview_fingerprint"] != review.get("expected_preview_fingerprint"):
                        raise SavedRevisionBranchForkConflictError(
                            "Branch creation review is stale; inspect the current source and Branch inventory"
                        )
                    if not current_review["can_create"]:
                        raise SavedRevisionBranchForkConflictError(
                            "Branch creation is blocked: " + "; ".join(
                                b["message"] for b in current_review["blockers"])
                        )
                run = session.get(RunContainerModel, run_id)
                if run is None:
                    raise SavedRevisionBranchForkNotFoundError(
                        f"Run {run_id!r} was not found"
                    )
                if run.read_only:
                    raise SavedRevisionBranchForkConflictError(
                        f"Run {run_id!r} is read-only"
                    )

                source_branch = session.get(RunBranchModel, source_branch_id)
                if source_branch is None or source_branch.run_id != run_id:
                    raise SavedRevisionBranchForkNotFoundError(
                        f"source Branch {source_branch_id!r} was not found in Run {run_id!r}"
                    )
                source_model = session.get(BranchSavedRevisionModel, source_revision_id)
                if source_model is None:
                    raise SavedRevisionBranchForkNotFoundError(
                        f"Saved Revision {source_revision_id!r} was not found"
                    )
                if source_model.run_id != run_id:
                    raise SavedRevisionBranchForkConflictError(
                        "the source Saved Revision belongs to another Run"
                    )
                try:
                    source_lineage = self._validated_branch_revision_lineage_in_session(
                        session=session,
                        branch=source_branch,
                        payload_revision_ids=frozenset({source_revision_id}),
                    )
                except BranchRevisionStateConflictError as exc:
                    raise SavedRevisionBranchForkConflictError(str(exc)) from exc
                source_revision = next(
                    (
                        revision
                        for revision in source_lineage
                        if revision.revision_id == source_revision_id
                    ),
                    None,
                )
                if source_revision is None:
                    raise SavedRevisionBranchForkConflictError(
                        "the source Saved Revision is not part of the selected Branch history"
                    )

                source_content = source_revision.payload.get("content", {})
                if not isinstance(source_content, dict):
                    raise SavedRevisionBranchForkConflictError(
                        "the source Saved Revision content is invalid"
                    )

                if {"calendar_player_sporting_checkpoint", "native_fork_runtime"} & source_content.keys() and review is not None and current_review.get("native_source_binding") is not None:
                    from beta_engine.domain.run_packages import canonical_hash
                    from beta_engine.infrastructure.db.native_fork_baseline import prepare_native_fork_baseline_in_session
                    from beta_engine.infrastructure.db.native_fork_installation import install_native_fork_baseline_in_session
                    from beta_engine.application.native_fork_runtime_reducer import initial_runtime, source_inputs
                    if materialized_fork_revision_id is None:
                        raise SavedRevisionBranchForkConflictError("Native fork requires its own Saved root")
                    baseline = prepare_native_fork_baseline_in_session(self, session,
                        run_id=run_id, source_branch_id=source_branch_id,
                        source_revision_id=source_revision_id, target_branch_id=branch_id)
                    runtime = initial_runtime(baseline, materialized_fork_revision_id, source_inputs(source_revision, self, session))
                    install_native_fork_baseline_in_session(self, session, baseline=baseline,
                        revision_id=materialized_fork_revision_id, draft_id=working_draft_id,
                        audit_event_id="native-fork-" + canonical_hash({"root": materialized_fork_revision_id}),
                        display_name=current_review["target_display_name"],
                        expected_source_head=current_review["source_head_revision_id"],
                        expected_viewer_branch_id=current_review["viewer_branch_id"], runtime=runtime)
                    result = self._to_run_branch(session.get(RunBranchModel, branch_id), official_branch_id=run.official_branch_id)
                    session.add(SavedRevisionBranchCommandModel(run_id=run_id, command_id=review["command_id"], branch_id=branch_id,
                        request_fingerprint=branch_creation_request_fingerprint(run_id=run_id, source_branch_id=source_branch_id,
                            source_revision_id=source_revision_id, display_name=requested_display_name, review=review), result_json=_to_json(result.__dict__)))
                    session.flush()
                    return result

                remapped_ranking = None
                source_ranking = None
                remapped_initial_world = None
                source_initial_world = None
                historical_calendar_rebase = self._requires_calendar_extension_rebase(
                    run, source_revision.payload
                )
                materialize_fork_root = historical_calendar_rebase or bool(
                    {
                        RANKING_COMPONENT_KEY,
                        INITIAL_WORLD_COMPONENT_KEY,
                        RUN_PACKAGE_COMPONENT_KEY,
                        RUN_TOURNAMENT_LAB_DRAFT_COMPONENT_KEY,
                        PLAYER_HEALTH_COMPONENT_KEY,
                    }
                    & set(source_content)
                )
                if materialize_fork_root:
                    if materialized_fork_revision_id is None:
                        raise SavedRevisionBranchForkConflictError(
                            "Branch-owned world fork requires a materialized fork revision id"
                        )
                    empty_component_loaders = (
                        (
                            RUN_ENTRY_DECISION_SLOT_COMPONENT_KEY,
                            load_saved_run_entry_decision_slots,
                        ),
                        (
                            APPLICATION_VALIDATION_SLOT_COMPONENT_KEY,
                            load_saved_application_validation_slots,
                        ),
                        (
                            TOURNAMENT_APPLICATION_SUBMISSION_COMPONENT_KEY,
                            load_saved_application_submissions,
                        ),
                        (
                            DEFINITIVE_WILD_CARD_ASSIGNMENT_COMPONENT_KEY,
                            load_saved_definitive_wild_card_assignments,
                        ),
                        (
                            PLAYER_TOUR_ENTRY_COMPONENT_KEY,
                            load_saved_tour_entry_triggers,
                        ),
                    )
                    for component_key, loader in empty_component_loaders:
                        if component_key not in source_content:
                            continue
                        loader(
                            source_revision.payload,
                            run_id=run_id,
                            branch_id=source_branch_id,
                        )
                    unsupported_content = unsupported_fork_content(source_content)
                    if unsupported_content:
                        raise SavedRevisionBranchForkConflictError(
                            "ranking-bearing fork currently cannot remap additional "
                            "Branch-owned Saved Revision components: "
                            + ", ".join(sorted(unsupported_content))
                        )
                    try:
                        if INITIAL_WORLD_COMPONENT_KEY in source_content:
                            source_initial_world = load_saved_initial_world(
                                source_revision.payload,
                                run_id=run_id,
                                branch_id=source_branch_id,
                            )
                            remapped_initial_world = remap_saved_initial_world_for_branch(
                                source_revision.payload,
                                run_id=run_id,
                                source_branch_id=source_branch_id,
                                target_branch_id=branch_id,
                            )
                        source_ranking = load_saved_ranking_component(
                            source_revision.payload,
                            run_id=run_id,
                            branch_id=source_branch_id,
                        )
                        remap_week_audit = bool(
                            source_ranking is not None
                            and source_ranking.authoritative_transition_state is not None
                            and (
                                source_ranking.authoritative_transition_state["receipts"]
                                or source_ranking.authoritative_transition_state["events"]
                            )
                        )
                        if source_ranking is not None:
                            # Planning only: build/install the ranking lineage
                            # without audit rows. The frozen source is retained
                            # and the verified audit is installed later, after
                            # target-local player history is materialized.
                            ranking_for_remap = source_ranking
                            if remap_week_audit:
                                transition = source_ranking.authoritative_transition_state
                                ranking_for_remap = source_ranking.model_copy(
                                    update={
                                        "authoritative_transition_state": {
                                            **transition,
                                            "receipts": [],
                                            "events": [],
                                        }
                                    }
                                )
                            remapped_ranking = remap_source_free_ranking_state_for_branch(
                                ranking_for_remap,
                                run_id=run_id,
                                source_branch_id=source_branch_id,
                                target_branch_id=branch_id,
                                target_base_revision_id=materialized_fork_revision_id,
                                source_initial_world=source_initial_world,
                                target_initial_world=remapped_initial_world,
                            )
                    except (ValueError, RankingForkRemapUnsupportedError) as exc:
                        raise SavedRevisionBranchForkConflictError(
                            f"ranking-bearing fork cannot be remapped safely: {exc}"
                        ) from exc
                elif materialized_fork_revision_id is not None:
                    raise SavedRevisionBranchForkConflictError(
                        "materialized fork revision id was supplied for a shared-history fork"
                    )

                fork_season_boundary = SEASON_CLOSURE_COMPONENT_KEY in source_content
                if fork_season_boundary:
                    source_transition = (
                        source_ranking.authoritative_transition_state
                        if source_ranking is not None else None
                    )
                    source_season_events = (
                        tuple(
                            event for event in source_transition["events"]
                            if event.get("event_kind") == "season_transition_completed"
                        )
                        if source_transition is not None else ()
                    )
                    if (
                        not materialize_fork_root
                        or source_revision.kind != SEASON_TRANSITION_SAVED_REVISION_KIND
                        or source_ranking is None
                        or len(source_ranking.season_closing_rankings) != 1
                        or not source_ranking.entries
                        or len(source_season_events) != 1
                        or source_season_events[0]["week_ordinal"]
                        != source_ranking.entries[-1].snapshot.week.ordinal
                        or source_ranking.season_closing_rankings[0].completed_week.ordinal + 1
                        != source_season_events[0]["week_ordinal"]
                    ):
                        raise SavedRevisionBranchForkConflictError(
                            "Season Transition fork supports only one complete terminal "
                            "Season Transition Saved Revision with verified closure"
                        )
                elif (
                    source_ranking is not None
                    and (
                        source_ranking.season_closing_rankings
                        or any(
                            row["event_kind"] == "season_transition_completed"
                            for row in (
                                source_ranking.authoritative_transition_state or {}
                            ).get("events", ())
                        )
                    )
                ):
                    raise SavedRevisionBranchForkConflictError(
                        "Historical Season Transition requires a saved closure component"
                    )

                if session.get(RunBranchModel, branch_id) is not None:
                    raise BranchCreationIdentityConflictError(
                        f"branch_id {branch_id!r} is already in use"
                    )
                if session.get(BranchWorkingDraftModel, working_draft_id) is not None:
                    raise BranchCreationIdentityConflictError(
                        f"draft_id {working_draft_id!r} is already in use"
                    )

                existing_names = list(
                    session.scalars(
                        select(RunBranchModel.display_name).where(
                            RunBranchModel.run_id == run_id
                        )
                    )
                )
                created_display_name = (
                    first_available_timeline_name(existing_names)
                    if requested_display_name is None
                    else requested_display_name
                )
                if created_display_name in existing_names:
                    raise BranchDisplayNameConflictError(
                        f"Branch display name {created_display_name!r} is already "
                        f"reserved in Run {run_id!r}"
                    )

                fork_head_revision_id = (
                    materialized_fork_revision_id
                    if materialize_fork_root
                    else source_revision_id
                )
                session.add(
                    RunBranchModel(
                        branch_id=branch_id,
                        run_id=run_id,
                        display_name=created_display_name,
                        status="active",
                        read_only=0,
                        branch_seed=None,
                        forked_from_branch_id=source_branch_id,
                        forked_from_checkpoint_id=None,
                        forked_from_saved_revision_id=source_revision_id,
                        saved_head_revision_id=fork_head_revision_id,
                        head_checkpoint_id=None,
                        legacy_simulation_run_id=None,
                        metadata_json="{}",
                    )
                )
                session.add(
                    BranchStateModel(
                        branch_id=branch_id,
                        run_id=run_id,
                        head_checkpoint_id=None,
                        current_season=None,
                        current_week=None,
                        current_event_id=None,
                        current_event_sequence=None,
                        state_schema_version="branch_state_v1",
                        status="active",
                        metadata_json="{}",
                    )
                )
                session.add(
                    BranchWorkingDraftModel(
                        draft_id=working_draft_id,
                        run_id=run_id,
                        branch_id=branch_id,
                        base_revision_id=fork_head_revision_id,
                        status=CLEAN_WORKING_DRAFT_STATUS,
                        change_count=0,
                        draft_version=0,
                        draft_schema_version=(
                            SAVED_REVISION_FORK_WORKING_DRAFT_SCHEMA_VERSION
                        ),
                        changes_json="[]",
                    )
                )
                session.flush()

                if materialize_fork_root:
                    assert materialized_fork_revision_id is not None
                    if remapped_initial_world is not None:
                        try:
                            installed_world = put_initial_world(
                                session, remapped_initial_world
                            )
                        except ValueError as exc:
                            raise SavedRevisionBranchForkConflictError(
                                f"remapped InitialWorld could not be installed: {exc}"
                            ) from exc
                        if installed_world.fingerprint != remapped_initial_world.fingerprint:
                            raise SavedRevisionBranchForkConflictError(
                                "remapped InitialWorld did not install exactly"
                            )
                    if remapped_ranking is not None:
                        # Archives need target-owned Week-61 publication first.
                        # Install the ordinary ranking ledger before its separately
                        # proven Season Closing archive, all within this fork.
                        ranking_install_state = (
                            remapped_ranking.model_copy(
                                update={
                                    "season_closing_rankings": (),
                                    "schema_version": (
                                        "ranking_revision_state.v5"
                                        if remapped_ranking.tournament_ranking_snapshot_authorities
                                        else "ranking_revision_state.v4"
                                    ),
                                }
                            )
                            if fork_season_boundary
                            else remapped_ranking
                        )
                        try:
                            installed = install_ranking_revision_state(
                                session,
                                ranking_install_state.model_dump_json(),
                                expected_fingerprint=ranking_install_state.fingerprint,
                                run_id=run_id,
                                branch_id=branch_id,
                                allow_empty_fork_target=True,
                            )
                        except ValueError as exc:
                            raise SavedRevisionBranchForkConflictError(
                                f"remapped ranking state could not be installed: {exc}"
                            ) from exc
                        if installed.fingerprint != ranking_install_state.fingerprint:
                            raise SavedRevisionBranchForkConflictError(
                                "remapped ranking state did not install exactly"
                            )
                        if fork_season_boundary:
                            assert source_ranking is not None
                            try:
                                install_verified_fork_season_closings(
                                    session,
                                    source_state=source_ranking,
                                    target_state=ranking_install_state,
                                    proposed_archives=remapped_ranking.season_closing_rankings,
                                    run_id=run_id,
                                    source_branch_id=source_branch_id,
                                    target_branch_id=branch_id,
                                )
                            except ValueError as exc:
                                raise SavedRevisionBranchForkConflictError(
                                    f"Season Closing archive fork cannot be installed: {exc}"
                                ) from exc

                    target_payload = viewer_branch_saved_revision_payload(
                        base_payload=source_revision.payload,
                        run_id=run_id,
                        display_name=run.display_name or run_id,
                        run_status=run.status,
                        timeline_start_season=run.timeline_start_season,
                        timeline_end_season=run.timeline_end_season,
                        branch_id=branch_id,
                        branch_display_name=created_display_name,
                        branch_status="active",
                        forked_from_branch_id=source_branch_id,
                        forked_from_saved_revision_id=source_revision_id,
                        viewer_branch_id=saved_viewer_branch_id(
                            source_revision.payload
                        ),
                    )
                    if historical_calendar_rebase:
                        target_payload["run"]["run_calendar"] = RunCalendar.from_metadata(
                            _from_json(run.metadata_json)["run_calendar"]
                        ).to_metadata()
                        population_component = source_content.get(INITIAL_WORLD_COMPONENT_KEY)
                        if (
                            isinstance(population_component, dict)
                            and population_component.get("state", {}).get("schema_version")
                            == "initial_world_state.v2"
                        ):
                            target_payload["run"]["run_calendar_content_origin"] = (
                                source_revision.payload["run"].get(
                                    "run_calendar_content_origin",
                                    source_revision.payload["run"]["run_calendar"],
                                )
                            )
                    if RUN_PACKAGE_COMPONENT_KEY in source_content:
                        try:
                            remapped_packages = remap_saved_run_package_state(
                                source_revision.payload, run_id=run_id,
                                source_branch_id=source_branch_id, target_branch_id=branch_id,
                            )
                            put_run_package_state(session, remapped_packages)
                            target_payload["content"][RUN_PACKAGE_COMPONENT_KEY] = {
                                "fingerprint": remapped_packages.fingerprint,
                                "state": remapped_packages.model_dump(mode="json"),
                            }
                        except ValueError as exc:
                            raise SavedRevisionBranchForkConflictError(
                                f"Run Package fork cannot be materialized safely: {exc}"
                            ) from exc
                    if RUN_TOURNAMENT_LAB_DRAFT_COMPONENT_KEY in source_content:
                        try:
                            remapped_lab_drafts = remap_saved_run_tournament_lab_drafts(
                                source_revision.payload,
                                run_id=run_id,
                                source_branch_id=source_branch_id,
                                target_branch_id=branch_id,
                            )
                            if remapped_lab_drafts is not None:
                                for draft_item in remapped_lab_drafts.drafts:
                                    put_run_tournament_lab_draft(session, draft_item)
                                target_payload["content"][
                                    RUN_TOURNAMENT_LAB_DRAFT_COMPONENT_KEY
                                ] = saved_run_tournament_lab_draft_component(
                                    remapped_lab_drafts
                                )
                        except ValueError as exc:
                            raise SavedRevisionBranchForkConflictError(
                                f"Tournament Lab Run draft fork cannot be materialized safely: {exc}"
                            ) from exc
                    if remapped_initial_world is not None:
                        target_payload["content"][INITIAL_WORLD_COMPONENT_KEY] = {
                            "fingerprint": remapped_initial_world.fingerprint,
                            "state": remapped_initial_world.model_dump(mode="json"),
                        }
                    if remapped_ranking is not None:
                        target_payload["content"][RANKING_COMPONENT_KEY] = {
                            "fingerprint": remapped_ranking.fingerprint,
                            "state": remapped_ranking.model_dump(mode="json"),
                        }
                    source_lifecycle_states = (
                        load_saved_lifecycle(
                            source_revision.payload,
                            run_id=run_id,
                            branch_id=source_branch_id,
                        )
                        or ()
                    )
                    remapped_lifecycle_component = remap_saved_lifecycle_component(
                        source_revision.payload,
                        run_id=run_id,
                        source_branch_id=source_branch_id,
                        target_branch_id=branch_id,
                    )
                    remapped_lifecycle_states = ()
                    if remapped_lifecycle_component is not None:
                        target_payload["content"][PLAYER_LIFECYCLE_COMPONENT_KEY] = (
                            remapped_lifecycle_component
                        )
                        remapped_lifecycle_states = load_saved_lifecycle(
                            target_payload,
                            run_id=run_id,
                            branch_id=branch_id,
                        )
                        for lifecycle_state in remapped_lifecycle_states or ():
                            put_lifecycle(session, lifecycle_state)
                    source_to_target_tournament_fingerprint = {
                        source.fingerprint: target.fingerprint
                        for source, target in zip(
                            source_ranking.tournament_sources if source_ranking else (),
                            remapped_ranking.tournament_sources if remapped_ranking else (),
                            strict=True,
                        )
                    }
                    source_health_states = (
                        load_saved_health(
                            source_revision.payload,
                            run_id=run_id,
                            branch_id=source_branch_id,
                        )
                        or ()
                    )
                    remapped_health_component = remap_saved_health_component(
                        source_revision.payload,
                        run_id=run_id,
                        source_branch_id=source_branch_id,
                        target_branch_id=branch_id,
                    )
                    remapped_health_states = ()
                    if remapped_health_component is not None:
                        target_payload["content"][PLAYER_HEALTH_COMPONENT_KEY] = (
                            remapped_health_component
                        )
                        remapped_health_states = load_saved_health(
                            target_payload,
                            run_id=run_id,
                            branch_id=branch_id,
                        )
                        assert remapped_health_states is not None
                        for health_state in remapped_health_states:
                            put_health(session, health_state)

                    source_to_target_health_fingerprint = {
                        source.fingerprint: target.fingerprint
                        for source, target in zip(
                            source_health_states,
                            remapped_health_states,
                            strict=True,
                        )
                    }

                    source_to_target_lifecycle_fingerprint = {
                        source.fingerprint: target.fingerprint
                        for source, target in zip(
                            source_lifecycle_states,
                            remapped_lifecycle_states,
                            strict=True,
                        )
                    }
                    source_to_target_ranking_snapshot_fingerprint = {
                        source.snapshot.fingerprint: target.snapshot.fingerprint
                        for source, target in zip(
                            source_ranking.entries if source_ranking else (),
                            remapped_ranking.entries if remapped_ranking else (),
                            strict=True,
                        )
                    }
                    source_to_target_transition_authority_fingerprint = {
                        source.fingerprint: target.fingerprint
                        for source, target in zip(
                            source_ranking.transition_authorities if source_ranking else (),
                            remapped_ranking.transition_authorities if remapped_ranking else (),
                            strict=True,
                        )
                    }

                    source_to_target_tournament_ranking_authority = {
                        source.fingerprint: target
                        for source, target in zip(
                            source_ranking.tournament_ranking_snapshot_authorities if source_ranking else (),
                            remapped_ranking.tournament_ranking_snapshot_authorities if remapped_ranking else (),
                            strict=True,
                        )
                    }
                    remapped_entry_component, source_to_target_entry_slot = (
                        remap_saved_run_entry_decision_slots_component(
                            source_revision.payload,
                            run_id=run_id,
                            source_branch_id=source_branch_id,
                            target_branch_id=branch_id,
                        )
                    )
                    (
                        remapped_validation_component,
                        source_to_target_resolved_validation,
                        source_to_target_validation_authority,
                    ) = remap_saved_application_validation_slots_component(
                        source_revision.payload,
                        run_id=run_id,
                        source_branch_id=source_branch_id,
                        target_branch_id=branch_id,
                        entry_slot_fingerprint_map=source_to_target_entry_slot,
                    )
                    (
                        remapped_submission_component,
                        source_to_target_application_submission,
                    ) = remap_saved_application_submissions_component(
                        source_revision.payload,
                        run_id=run_id,
                        source_branch_id=source_branch_id,
                        target_branch_id=branch_id,
                        validation_fingerprint_map=(
                            source_to_target_validation_authority
                        ),
                    )
                    if remapped_entry_component is not None:
                        target_payload["content"][
                            RUN_ENTRY_DECISION_SLOT_COMPONENT_KEY
                        ] = remapped_entry_component
                    if remapped_validation_component is not None:
                        target_payload["content"][
                            APPLICATION_VALIDATION_SLOT_COMPONENT_KEY
                        ] = remapped_validation_component
                    if remapped_submission_component is not None:
                        target_payload["content"][
                            TOURNAMENT_APPLICATION_SUBMISSION_COMPONENT_KEY
                        ] = remapped_submission_component
                    coupled_player_slot = None
                    if SIMULATION_SLOT_COMPONENT_KEY in source_content:
                        try:
                            coupled_player_slot = remap_coupled_player_slot_history(
                                source_revision.payload,
                                run_id=run_id,
                                source_branch_id=source_branch_id,
                                target_branch_id=branch_id,
                                target_base_revision_id=materialized_fork_revision_id,
                                v1_source_fingerprint_map=(
                                    source_to_target_tournament_fingerprint
                                ),
                                target_payload=target_payload,
                                tournament_ranking_authority_map=(
                                    source_to_target_tournament_ranking_authority
                                ),
                                lifecycle_fingerprint_map=(
                                    source_to_target_lifecycle_fingerprint
                                ),
                                ranking_snapshot_fingerprint_map=(
                                    source_to_target_ranking_snapshot_fingerprint
                                ),
                                transition_authority_fingerprint_map=(
                                    source_to_target_transition_authority_fingerprint
                                ),
                                entry_validation_fingerprint_map=(
                                    source_to_target_resolved_validation
                                ),
                                health_fingerprint_map=(
                                    source_to_target_health_fingerprint
                                ),
                            )
                        except (
                            ValueError,
                            SimulationSlotForkRemapUnsupportedError,
                        ) as exc:
                            raise SavedRevisionBranchForkConflictError(
                                "Simulation Slot/player sporting fork cannot be "
                                f"remapped safely: {exc}"
                            ) from exc
                        if coupled_player_slot is None:
                            raise SavedRevisionBranchForkConflictError(
                                "Simulation Slot Saved Revision requires captured "
                                "player sporting history for Branch remapping"
                            )

                    (
                        remapped_definitive_wc_component,
                        source_to_target_definitive_wc_assignment,
                    ) = remap_saved_definitive_wild_card_assignments_component(
                        source_revision.payload,
                        run_id=run_id,
                        source_branch_id=source_branch_id,
                        target_branch_id=branch_id,
                        frozen_fingerprint_map=(
                            coupled_player_slot.frozen_fingerprints
                            if coupled_player_slot is not None
                            else {}
                        ),
                    )
                    (
                        remapped_tour_entry_component,
                        _source_to_target_tour_entry_trigger,
                    ) = remap_saved_tour_entry_triggers_component(
                        source_revision.payload,
                        run_id=run_id,
                        source_branch_id=source_branch_id,
                        target_branch_id=branch_id,
                        application_submission_identity_map=(
                            source_to_target_application_submission
                        ),
                        definitive_wild_card_assignment_identity_map=(
                            source_to_target_definitive_wc_assignment
                        ),
                    )
                    if remapped_definitive_wc_component is not None:
                        target_payload["content"][
                            DEFINITIVE_WILD_CARD_ASSIGNMENT_COMPONENT_KEY
                        ] = remapped_definitive_wc_component
                    if remapped_tour_entry_component is not None:
                        target_payload["content"][PLAYER_TOUR_ENTRY_COMPONENT_KEY] = (
                            remapped_tour_entry_component
                        )

                    remapped_sporting_component = (
                        coupled_player_slot.sporting_component
                        if coupled_player_slot is not None
                        else remap_saved_sporting_component(
                            source_revision.payload,
                            run_id=run_id,
                            source_branch_id=source_branch_id,
                            target_branch_id=branch_id,
                            source_fingerprint_map=(
                                source_to_target_tournament_fingerprint
                            ),
                        )
                    )
                    if remapped_sporting_component is not None:
                        target_payload["content"][PLAYER_SPORTING_COMPONENT_KEY] = (
                            remapped_sporting_component
                        )
                        remapped_sporting_bundle = load_saved_sporting_bundle(
                            target_payload,
                            run_id=run_id,
                            branch_id=branch_id,
                        )
                        assert remapped_sporting_bundle is not None
                        sporting_states, sporting_contexts = remapped_sporting_bundle
                        for sporting_context in sporting_contexts:
                            put_completed_context(session, sporting_context)
                        for sporting_state in sporting_states:
                            put_sporting(session, sporting_state)

                    # Do not rely on positional fingerprint zips alone: the
                    # materialized Branch must preserve player facts, policies,
                    # week chronology and completed-week sporting evidence.
                    # All proof checks are inside this fork transaction; a
                    # mismatch aborts before Saved Revision insertion.
                    source_sporting_bundle = load_saved_sporting_bundle(
                        source_revision.payload,
                        run_id=run_id,
                        branch_id=source_branch_id,
                    )
                    try:
                        player_state_proof = verify_fork_player_state_maps(
                            run_id=run_id,
                            source_branch_id=source_branch_id,
                            target_branch_id=branch_id,
                            source_lifecycle=source_lifecycle_states,
                            target_lifecycle=remapped_lifecycle_states or (),
                            source_health=source_health_states,
                            target_health=remapped_health_states or (),
                            source_sporting=(
                                source_sporting_bundle[0]
                                if source_sporting_bundle is not None else ()
                            ),
                            target_sporting=(
                                sporting_states
                                if remapped_sporting_component is not None else ()
                            ),
                            source_contexts=(
                                source_sporting_bundle[1]
                                if source_sporting_bundle is not None else ()
                            ),
                            target_contexts=(
                                sporting_contexts
                                if remapped_sporting_component is not None else ()
                            ),
                        )
                    except PlayerStateForkProofError as exc:
                        raise SavedRevisionBranchForkConflictError(
                            f"Materialized Branch player-state evidence mismatch: {exc}"
                        ) from exc
                    if (
                        player_state_proof.lifecycle
                        != source_to_target_lifecycle_fingerprint
                        or player_state_proof.health
                        != source_to_target_health_fingerprint
                    ):
                        raise SavedRevisionBranchForkConflictError(
                            "Materialized Branch player-state fingerprint maps differ"
                        )

                    if remap_week_audit and source_ranking.tournament_sources:
                        # A ranking source is not sufficient proof of a played
                        # tournament. All competitive match fingerprints must
                        # belong to the original saved Simulation Slot ledger
                        # and must have a validated target-local counterpart.
                        if coupled_player_slot is None:
                            raise SavedRevisionBranchForkConflictError(
                                "Completed tournament fork requires saved Simulation Slot history"
                            )
                        source_match_results = {
                            match.result_fingerprint
                            for source in source_ranking.tournament_sources
                            for match in source.canonical_result.matches
                            if match.result_fingerprint is not None
                        }
                        if (
                            not source_match_results
                            or not source_match_results.issubset(
                                coupled_player_slot.result_fingerprints
                            )
                        ):
                            raise SavedRevisionBranchForkConflictError(
                                "Completed tournament has missing or foreign "
                                "Simulation Slot match result evidence"
                            )

                    verified_season_event = None
                    if fork_season_boundary:
                        # Materialize both closure and historic season event only
                        # after the ranking and player states are independently
                        # verified within this same SQLite transaction.
                        assert source_ranking is not None
                        assert remapped_ranking is not None
                        try:
                            source_closure = load_saved_revision_season_closure(
                                source_revision.payload,
                                run_id=run_id,
                                branch_id=source_branch_id,
                                revision_id=source_revision_id,
                            )
                            if source_closure is None:
                                raise ValueError("Season Transition source closure missing")
                            target_closure = rebind_cross_branch_season_closure(
                                source_revision.payload,
                                target_payload,
                                run_id=run_id,
                                source_branch_id=source_branch_id,
                                source_revision_id=source_revision_id,
                                target_branch_id=branch_id,
                                target_revision_id=materialized_fork_revision_id,
                                source_closing=source_ranking.season_closing_rankings[0],
                                target_closing=remapped_ranking.season_closing_rankings[0],
                            )
                            verified_season_event = rebind_verified_season_transition_event(
                                source_season_events[0],
                                run_id=run_id,
                                source_branch_id=source_branch_id,
                                target_branch_id=branch_id,
                                source_revision_id=source_revision_id,
                                target_revision_id=materialized_fork_revision_id,
                                source_closure=source_closure,
                                target_closure=target_closure,
                                source_ranking=source_ranking,
                                target_ranking=remapped_ranking,
                                lifecycle_fingerprint_map=player_state_proof.lifecycle,
                                sporting_fingerprint_map=player_state_proof.sporting,
                                health_fingerprint_map=player_state_proof.health,
                            )
                        except (ValueError, SeasonTransitionForkEventError) as exc:
                            raise SavedRevisionBranchForkConflictError(
                                f"Season Transition closure/event fork cannot be verified: {exc}"
                            ) from exc

                    if remap_week_audit:
                        # Complete, independently verified target player evidence
                        # is now present in this exact SQLite fork transaction.
                        # Install receipts/events and re-capture full ranking
                        # evidence before the target Saved Revision is written.
                        assert source_ranking is not None
                        assert remapped_ranking is not None
                        try:
                            rebound = bind_event_free_transition_audit_to_ranking_fork(
                                source=source_ranking,
                                target=remapped_ranking,
                                run_id=run_id,
                                source_branch_id=source_branch_id,
                                target_branch_id=branch_id,
                                lifecycle_fingerprint_map=player_state_proof.lifecycle,
                                sporting_fingerprint_map=player_state_proof.sporting,
                                health_fingerprint_map=player_state_proof.health,
                                valid_source_revision_ids=frozenset(
                                    entry.revision_id for entry in source_lineage
                                    if entry.sequence <= source_revision.sequence
                                ),
                                verified_season_event=verified_season_event,
                            )
                            installed_with_audit = install_remapped_week_transition_audit(
                                session,
                                state=rebound,
                                run_id=run_id,
                                branch_id=branch_id,
                                allow_verified_season_boundary=fork_season_boundary,
                            )
                            if not ranking_revision_states_equivalent(
                                installed_with_audit, rebound
                            ):
                                raise ValueError("Installed transition audit changed")
                        except (WeekTransitionForkAuditUnsupportedError, ValueError) as exc:
                            raise SavedRevisionBranchForkConflictError(
                                f"Post-transition Branch fork cannot be materialized safely: {exc}"
                            ) from exc
                        remapped_ranking = rebound
                        target_payload["content"][RANKING_COMPONENT_KEY] = {
                            "fingerprint": rebound.fingerprint,
                            "state": rebound.model_dump(mode="json"),
                        }

                    if remapped_entry_component is not None:
                        try:
                            restore_saved_run_entry_decision_slots(
                                session,
                                current_payload={"content": {}},
                                target_payload=target_payload,
                                run_id=run_id,
                                branch_id=branch_id,
                            )
                        except ValueError as exc:
                            raise SavedRevisionBranchForkConflictError(
                                "remapped Run entry-decision slots could not be installed: "
                                f"{exc}"
                            ) from exc
                    if remapped_validation_component is not None:
                        try:
                            restore_saved_application_validation_slots(
                                session,
                                current_payload={"content": {}},
                                target_payload=target_payload,
                                run_id=run_id,
                                branch_id=branch_id,
                            )
                        except ValueError as exc:
                            raise SavedRevisionBranchForkConflictError(
                                "remapped application validation slots could not be installed: "
                                f"{exc}"
                            ) from exc
                    if remapped_submission_component is not None:
                        try:
                            restore_saved_application_submissions(
                                session,
                                current_payload={"content": {}},
                                target_payload=target_payload,
                                run_id=run_id,
                                branch_id=branch_id,
                            )
                        except ValueError as exc:
                            raise SavedRevisionBranchForkConflictError(
                                "remapped application submissions could not be installed: "
                                f"{exc}"
                            ) from exc
                    if remapped_definitive_wc_component is not None:
                        try:
                            restore_saved_definitive_wild_card_assignments(
                                session,
                                current_payload={"content": {}},
                                target_payload=target_payload,
                                run_id=run_id,
                                branch_id=branch_id,
                            )
                        except ValueError as exc:
                            raise SavedRevisionBranchForkConflictError(
                                "remapped definitive Wild Card assignments could not be installed: "
                                f"{exc}"
                            ) from exc
                    if remapped_tour_entry_component is not None:
                        try:
                            restore_saved_tour_entry_triggers(
                                session,
                                current_payload={"content": {}},
                                target_payload=target_payload,
                                run_id=run_id,
                                branch_id=branch_id,
                            )
                        except ValueError as exc:
                            raise SavedRevisionBranchForkConflictError(
                                "remapped player Tour-entry triggers could not be installed: "
                                f"{exc}"
                            ) from exc

                    if coupled_player_slot is not None:
                        target_payload["content"][SIMULATION_SLOT_COMPONENT_KEY] = (
                            coupled_player_slot.simulation_component
                        )
                        try:
                            restore_saved_simulation_slots(
                                session,
                                current_payload={"content": {}},
                                target_payload=target_payload,
                                run_id=run_id,
                                branch_id=branch_id,
                            )
                        except ValueError as exc:
                            raise SavedRevisionBranchForkConflictError(
                                "remapped Simulation Slot core could not be installed: "
                                f"{exc}"
                            ) from exc
                    summary = branch_fork_materialized_change_summary(
                        source_branch_id=source_branch_id,
                        source_saved_revision_id=source_revision_id,
                        ranking_fingerprint=(
                            remapped_ranking.fingerprint if remapped_ranking else None
                        ),
                        initial_world_fingerprint=(
                            remapped_initial_world.fingerprint
                            if remapped_initial_world else None
                        ),
                    )
                    sequence = source_revision.sequence + 1
                    revision_hash = saved_revision_content_hash(
                        revision_id=materialized_fork_revision_id,
                        run_id=run_id,
                        branch_id=branch_id,
                        sequence=sequence,
                        parent_revision_id=source_revision_id,
                        kind=BRANCH_FORK_MATERIALIZED_SAVED_REVISION_KIND,
                        payload_schema_version=RUN_SAVED_REVISION_PAYLOAD_SCHEMA_VERSION,
                        payload=target_payload,
                        change_summary=summary,
                    )
                    session.add(
                        BranchSavedRevisionModel(
                            revision_id=materialized_fork_revision_id,
                            run_id=run_id,
                            branch_id=branch_id,
                            sequence=sequence,
                            parent_revision_id=source_revision_id,
                            kind=BRANCH_FORK_MATERIALIZED_SAVED_REVISION_KIND,
                            payload_schema_version=RUN_SAVED_REVISION_PAYLOAD_SCHEMA_VERSION,
                            content_hash_algorithm=CONTENT_HASH_ALGORITHM,
                            content_hash=revision_hash,
                            payload_json=_to_json(target_payload),
                            change_summary_json=_to_json(summary),
                        )
                    )
                    session.flush()
                    # The root's original audit is part of the SAME atomic
                    # fork command; a failed audit insert rolls back the
                    # Branch, draft, components and root together. It is
                    # flushed after the root so that failure path is real.
                    session.add(
                        BranchRevisionAuditEventModel(
                            audit_event_id=branch_fork_materialized_audit_event_id(
                                materialized_fork_revision_id
                            ),
                            run_id=run_id,
                            branch_id=branch_id,
                            saved_revision_id=materialized_fork_revision_id,
                            event_kind=BRANCH_FORK_MATERIALIZED_AUDIT_EVENT_KIND,
                            payload_json=_to_json(
                                branch_fork_materialized_audit_payload(
                                    source_branch_id=source_branch_id,
                                    source_saved_revision_id=source_revision_id,
                                    saved_revision_content_hash=revision_hash,
                                    working_draft_id=working_draft_id,
                                    viewer_branch_id=run.official_branch_id,
                                    command_id=(
                                        review["command_id"] if review else None
                                    ),
                                )
                            ),
                        )
                    )
                    session.flush()
                if review is not None:
                    created_model = session.get(RunBranchModel, branch_id)
                    result = self._to_run_branch(created_model, official_branch_id=run.official_branch_id)
                    session.add(SavedRevisionBranchCommandModel(
                        run_id=run_id, command_id=review["command_id"], branch_id=branch_id,
                        request_fingerprint=branch_creation_request_fingerprint(
                            run_id=run_id, source_branch_id=source_branch_id,
                            source_revision_id=source_revision_id,
                            display_name=requested_display_name, review=review,
                        ),
                        result_json=_to_json(result.__dict__),
                    ))
                    session.flush()
        except IntegrityError as exc:
            message = str(exc.orig).lower()
            if (
                "run_branches.run_id" in message
                and "run_branches.display_name" in message
            ):
                raise BranchDisplayNameConflictError(
                    f"Branch display name {created_display_name!r} is already "
                    f"reserved in Run {run_id!r}"
                ) from exc
            raise BranchCreationIdentityConflictError(
                "generated Branch or Working Draft identity collided with existing data"
            ) from exc

        if review is not None:
            return result
        created = self.get_run_branch(branch_id=branch_id)
        if created is None:  # pragma: no cover - protects against adapter corruption
            raise RuntimeError(f"created Branch {branch_id!r} could not be loaded")
        return created

    @staticmethod
    def _to_branch_saved_revision(
        model: BranchSavedRevisionModel,
        *,
        validate_components: bool = True,
        sporting_component_proofs: dict | None = None,
        validate_native_root: bool = True,
        verified_global_prefix=None,
        _decoded_payload=None,
    ) -> BranchSavedRevisionRecord:
        try:
            # The routing peek owns this fresh JSON tree from the SAME complete
            # raw bytes. Reuse only structural decoding; all component, owner,
            # content-hash, source and closure checks below still run.
            payload = (_decoded_payload[1] if _decoded_payload is not None
                and _decoded_payload[0] == model.payload_json else _from_json(model.payload_json))
            change_summary = _from_json(model.change_summary_json)
        except (TypeError, ValueError) as exc:
            raise BranchRevisionStateConflictError(
                f"Saved Revision {model.revision_id} contains malformed JSON"
            ) from exc
        if not isinstance(payload, dict) or not isinstance(change_summary, dict):
            raise BranchRevisionStateConflictError(
                f"Saved Revision {model.revision_id} contains malformed JSON"
            )
        try:
            if validate_components:
                load_saved_ranking_component(
                    payload, run_id=model.run_id, branch_id=model.branch_id
                )
                load_saved_run_package_state(
                    payload, run_id=model.run_id, branch_id=model.branch_id
                )
                from beta_engine.infrastructure.db.calendar_native_competition import has_replayed_global_components
                from beta_engine.infrastructure.db.canonical_text import PROOFS as _canonical_text_proofs
                # ``payload`` was decoded from exactly these stored characters
                # just above; the proof lets component hashes use their spans.
                # Without any replay evidence the check below returns False
                # before reading a proof, so do not prove (and, for a cold HEAD,
                # fully re-encode) the text only to discard the result; the
                # complete replay then uses only an EXISTING proof of exactly
                # these characters for its span hashes.
                replay_evidence = (sporting_component_proofs or {}).get('_prefixes', {}).get(
                    '_global_replayed_values')
                payload_proof = (_canonical_text_proofs.prove(model.payload_json, scope=model.run_id)
                    if replay_evidence and isinstance(model.payload_json, str)
                    else _canonical_text_proofs.lookup(model.payload_json))
                if not has_replayed_global_components(payload, sporting_component_proofs,
                                                      _payload_proof=payload_proof):
                    load_saved_calendar_match(
                        payload, run_id=model.run_id, branch_id=model.branch_id,
                        _sporting_component_proofs=sporting_component_proofs,
                        _verified_global_prefix=verified_global_prefix,
                        _payload_proof=payload_proof,
                    )
        except (TypeError, ValueError) as exc:
            raise BranchRevisionStateConflictError(
                f"Saved Revision {model.revision_id} has invalid ranking content: {exc}"
            ) from exc
        revision = BranchSavedRevisionRecord(
            revision_id=model.revision_id,
            run_id=model.run_id,
            branch_id=model.branch_id,
            sequence=model.sequence,
            parent_revision_id=model.parent_revision_id,
            kind=model.kind,
            payload_schema_version=model.payload_schema_version,
            content_hash_algorithm=model.content_hash_algorithm,
            content_hash=model.content_hash,
            payload=payload,
            change_summary=change_summary,
            created_at=model.created_at,
        )
        try:
            if validate_native_root:
                load_native_fork_saved_root(revision)
        except (TypeError, ValueError) as exc:
            raise BranchRevisionStateConflictError(str(exc)) from exc
        return revision

    @staticmethod
    def _to_branch_working_draft(
        model: BranchWorkingDraftModel,
    ) -> BranchWorkingDraftRecord:
        try:
            changes = _from_json(model.changes_json)
        except (TypeError, ValueError) as exc:
            raise BranchRevisionStateConflictError(
                f"Working Draft {model.draft_id} contains malformed changes JSON"
            ) from exc
        if not isinstance(changes, list):
            raise BranchRevisionStateConflictError(
                f"Working Draft {model.draft_id} contains malformed changes JSON"
            )
        return BranchWorkingDraftRecord(
            draft_id=model.draft_id,
            run_id=model.run_id,
            branch_id=model.branch_id,
            base_revision_id=model.base_revision_id,
            status=model.status,
            change_count=model.change_count,
            draft_version=model.draft_version,
            draft_schema_version=model.draft_schema_version,
            changes=changes,
            updated_at=model.updated_at,
        )

    def get_branch_saved_revision(
        self, *, revision_id: str
    ) -> BranchSavedRevisionRecord | None:
        from beta_engine.infrastructure.db.native_fork_runtime_state import native_read_proof_scope

        with self._session_factory() as session, native_read_proof_scope():
            session.execute(text("BEGIN"))
            model = session.get(BranchSavedRevisionModel, revision_id)
            if model is None:
                return None
            sporting_component_proofs = {}
            self._prevalidate_cold_global_lineage(
                session=session, head_model=model,
                sporting_component_proofs=sporting_component_proofs,
            )
            return self._validated_saved_revision_in_session(
                session=session, model=model,
                sporting_component_proofs=sporting_component_proofs,
            )

    def list_branch_saved_revisions(
        self, *, branch_id: str
    ) -> list[BranchSavedRevisionRecord]:
        from beta_engine.infrastructure.db.native_fork_runtime_state import native_read_proof_scope

        with self._session_factory() as session, native_read_proof_scope():
            session.execute(text("BEGIN"))
            models = session.execute(
                select(BranchSavedRevisionModel)
                .where(BranchSavedRevisionModel.branch_id == branch_id)
                .order_by(BranchSavedRevisionModel.sequence)
            ).scalars()
            return [
                self._validated_saved_revision_in_session(session=session, model=model)
                for model in models
            ]

    def get_branch_saved_revision_history(
        self, *, run_id: str, branch_id: str, summary_only: bool = False
    ) -> BranchSavedRevisionHistoryRecord:
        """Validate the complete lineage and optionally return summary fields alone."""

        with self._session_factory() as session:
            session.execute(text("BEGIN"))
            run = session.get(RunContainerModel, run_id)
            if run is None:
                raise SavedRevisionHistoryNotFoundError(f"Run {run_id!r} was not found")
            branch = session.get(RunBranchModel, branch_id)
            if branch is None or branch.run_id != run_id:
                raise SavedRevisionHistoryNotFoundError(
                    f"Branch {branch_id!r} was not found in Run {run_id!r}"
                )
            try:
                newest_to_oldest = self._validated_branch_revision_lineage_in_session(
                    session=session,
                    branch=branch,
                    payload_revision_ids=frozenset() if summary_only else None,
                    include_change_summaries=summary_only,
                )
            except BranchRevisionStateConflictError as exc:
                raise SavedRevisionHistoryConflictError(str(exc)) from exc

            oldest_to_newest = tuple(reversed(newest_to_oldest))
            if not oldest_to_newest:
                raise SavedRevisionHistoryConflictError(
                    f"Branch {branch_id!r} has no reachable Saved Revision"
                )
            return BranchSavedRevisionHistoryRecord(
                run_id=run_id,
                branch_id=branch_id,
                saved_head_revision_id=newest_to_oldest[0].revision_id,
                saved_revisions=oldest_to_newest,
            )

    def get_branch_working_draft(
        self, *, branch_id: str
    ) -> BranchWorkingDraftRecord | None:
        with self._session_factory() as session:
            model = session.execute(
                select(BranchWorkingDraftModel).where(
                    BranchWorkingDraftModel.branch_id == branch_id
                )
            ).scalar_one_or_none()
            return self._to_branch_working_draft(model) if model is not None else None

    def verify_branch_saved_revision_hash(self, *, revision_id: str) -> bool:
        try:
            revision = self.get_branch_saved_revision(revision_id=revision_id)
        except BranchRevisionStateConflictError:
            return False
        return (
            revision is not None
            and revision.content_hash_algorithm == CONTENT_HASH_ALGORITHM
            and revision.content_hash == _saved_revision_record_content_hash(revision)
        )

    def get_branch_revision_state(self, *, branch_id: str) -> BranchRevisionStateRecord:
        """Load the coherent Saved Revision/Working Draft boundary for a Branch."""

        with self._session_factory() as session:
            session.execute(text("BEGIN"))
            branch = session.get(RunBranchModel, branch_id)
            if branch is None:
                raise BranchRevisionStateNotFoundError(
                    f"run branch {branch_id} was not found"
                )
            return self._validated_branch_revision_state_in_session(
                session=session, branch=branch
            )

    def _validated_branch_revision_state_in_session(
        self, *, session: Session, branch: RunBranchModel, sporting_component_proofs: dict | None = None,
        _saved_run_only: bool = False,
    ) -> BranchRevisionStateRecord:
        # The Working Draft DTO needs only the Saved Run's Viewer selection.
        # Keep ordinary callers' full payload contract. The narrow internal
        # path still authenticates EVERY actual physical dependency below;
        # only already hash-verified exact Run JSON may replace materialization.
        head_model = None
        project_run = False
        if _saved_run_only and branch.saved_head_revision_id:
            head_model = session.get(BranchSavedRevisionModel, branch.saved_head_revision_id)
            if head_model is not None and self._known_saved_run_projection(head_model) is not None:
                from beta_engine.infrastructure.db.calendar_global_slot_origins import (
                    is_global_slot_row,
                )
                project_run = is_global_slot_row(head_model, repository=self)
        revision = self._validated_branch_revision_lineage_in_session(
            session=session,
            branch=branch,
            payload_revision_ids=frozenset() if project_run else frozenset({branch.saved_head_revision_id}),
            sporting_component_proofs=sporting_component_proofs,
        )[0]
        if project_run:
            run_projection = self._known_saved_run_projection(head_model)
            if run_projection is None:
                # Concurrent cache eviction or changed actual bytes must take
                # the original full materialization/validation path.
                revision = self._validated_saved_revision_in_session(
                    session=session, model=head_model,
                    sporting_component_proofs=sporting_component_proofs,
                )
            else:
                revision = replace(revision, payload={'run': _from_json(run_projection)})
        return self._branch_revision_state_from_verified_head(
            session=session, branch=branch, revision=revision
        )

    def _branch_revision_state_from_verified_head(
        self,
        *,
        session: Session,
        branch: RunBranchModel,
        revision: BranchSavedRevisionRecord,
    ) -> BranchRevisionStateRecord:
        draft_model = session.execute(
            select(BranchWorkingDraftModel).where(
                BranchWorkingDraftModel.branch_id == branch.branch_id
            )
        ).scalar_one_or_none()
        if draft_model is None:
            raise BranchRevisionStateConflictError(
                f"run branch {branch.branch_id} has no Working Draft"
            )
        draft = self._to_branch_working_draft(draft_model)

        if (
            draft.run_id != branch.run_id
            or draft.branch_id != branch.branch_id
            or draft.base_revision_id != revision.revision_id
        ):
            raise BranchRevisionStateConflictError(
                "Working Draft is not based on the Branch Saved Revision"
            )
        if draft.change_count != len(draft.changes):
            raise BranchRevisionStateConflictError(
                f"Working Draft {draft.draft_id} change count is inconsistent"
            )
        if draft.draft_version < 0 or not draft.draft_schema_version.strip():
            raise BranchRevisionStateConflictError(
                f"Working Draft {draft.draft_id} has invalid version metadata"
            )
        if draft.status == CLEAN_WORKING_DRAFT_STATUS and draft.change_count != 0:
            raise BranchRevisionStateConflictError(
                f"clean Working Draft {draft.draft_id} contains changes"
            )
        if draft.status == DIRTY_WORKING_DRAFT_STATUS and draft.change_count == 0:
            raise BranchRevisionStateConflictError(
                f"dirty Working Draft {draft.draft_id} contains no changes"
            )
        if draft.status not in {
            CLEAN_WORKING_DRAFT_STATUS,
            DIRTY_WORKING_DRAFT_STATUS,
        }:
            raise BranchRevisionStateConflictError(
                f"Working Draft {draft.draft_id} has unsupported status {draft.status!r}"
            )
        return BranchRevisionStateRecord(
            run_id=branch.run_id,
            branch_id=branch.branch_id,
            saved_head_revision_id=revision.revision_id,
            saved_revision=revision,
            working_draft=draft,
        )

    def _viewer_branch_working_draft_in_session(
        self,
        *,
        session: Session,
        run_id: str,
        branch_id: str,
        include_revision_state: bool = False,
        _verified_head: BranchSavedRevisionRecord | None = None,
    ) -> (
        ViewerBranchWorkingDraftRecord
        | tuple[ViewerBranchWorkingDraftRecord, BranchRevisionStateRecord]
    ):
        # One validated DB snapshot can serve both the draft and its Saved HEAD.
        # Never reuse this across transactions or HTTP requests.
        run = session.get(RunContainerModel, run_id)
        if run is None:
            raise WorkingDraftNotFoundError(f"Run {run_id!r} was not found")
        branch = session.get(RunBranchModel, branch_id)
        if branch is None or branch.run_id != run_id:
            raise WorkingDraftNotFoundError(
                f"Branch {branch_id!r} was not found in Run {run_id!r}"
            )
        try:
            if _verified_head is None:
                state = self._validated_branch_revision_state_in_session(
                    session=session, branch=branch, _saved_run_only=not include_revision_state,
                )
            else:
                # Only the Save transaction that verified and installed this
                # exact physical row can supply the head. Validate the actual
                # draft and its relation to that head with the usual checks.
                if (
                    _verified_head.run_id != run_id
                    or _verified_head.branch_id != branch_id
                    or _verified_head.revision_id != branch.saved_head_revision_id
                ):
                    raise WorkingDraftConflictError("Working Draft Saved HEAD changed")
                state = self._branch_revision_state_from_verified_head(
                    session=session, branch=branch, revision=_verified_head,
                )
            saved_viewer_id = saved_viewer_branch_id(state.saved_revision.payload)
            if state.working_draft.status == CLEAN_WORKING_DRAFT_STATUS:
                proposed_viewer_id = saved_viewer_id
            else:
                if state.working_draft.draft_schema_version == "native_fork_runtime_draft.v1":
                    from beta_engine.application.native_fork_runtime_service import NativeForkRuntimeService
                    NativeForkRuntimeService(self)._context(session, run_id, branch_id)
                elif state.working_draft.draft_schema_version != RUN_WORKING_DRAFT_SCHEMA_VERSION:
                    raise ValueError("dirty Working Draft uses an unsupported schema")
                component_change_kinds = {
                    "run_package_state",
                    "run_tournament_lab_drafts",
                    "player_health_state",
                    "native_fork_runtime",
                }
                viewer_changes = [
                    change
                    for change in state.working_draft.changes
                    if not (
                        isinstance(change, dict)
                        and change.get("kind") in component_change_kinds
                    )
                ]
                if not viewer_changes:
                    proposed_viewer_id = saved_viewer_id
                else:
                    proposed_viewer_id = viewer_branch_id_from_changes(viewer_changes)
        except (BranchRevisionStateConflictError, ValueError) as exc:
            raise WorkingDraftConflictError(str(exc)) from exc

        current_viewer_id = (run.official_branch_id or "").strip()
        current_viewer = session.get(RunBranchModel, current_viewer_id)
        if (
            current_viewer is None
            or current_viewer.run_id != run_id
            or current_viewer.status != "active"
        ):
            raise WorkingDraftConflictError(
                f"Run {run_id!r} has no coherent current Viewer Branch"
            )
        result = ViewerBranchWorkingDraftRecord(
            run_id=run_id,
            branch_id=branch_id,
            draft_id=state.working_draft.draft_id,
            base_saved_revision_id=state.saved_head_revision_id,
            saved_viewer_branch_id=saved_viewer_id,
            proposed_viewer_branch_id=proposed_viewer_id,
            current_viewer_branch_id=current_viewer_id,
            status=state.working_draft.status,
            change_count=state.working_draft.change_count,
            draft_version=state.working_draft.draft_version,
        )
        return (result, state) if include_revision_state else result

    def get_viewer_branch_working_draft(
        self, *, run_id: str, branch_id: str
    ) -> ViewerBranchWorkingDraftRecord:
        with self._session_factory() as session:
            session.execute(text("BEGIN"))
            return self._viewer_branch_working_draft_in_session(
                session=session, run_id=run_id, branch_id=branch_id
            )

    def stage_viewer_branch_selection(
        self,
        *,
        run_id: str,
        branch_id: str,
        viewer_branch_id: str,
        expected_draft_version: int,
    ) -> ViewerBranchWorkingDraftRecord:
        """Replace the pending Viewer selection without changing Viewer state."""

        with self._session_factory.begin() as session:
            draft = self._viewer_branch_working_draft_in_session(
                session=session, run_id=run_id, branch_id=branch_id
            )
            run = session.get(RunContainerModel, run_id)
            branch = session.get(RunBranchModel, branch_id)
            target = session.get(RunBranchModel, viewer_branch_id)
            if target is None or target.run_id != run_id:
                raise WorkingDraftNotFoundError(
                    f"Viewer Branch {viewer_branch_id!r} was not found in Run {run_id!r}"
                )
            if run.read_only or branch.read_only:
                raise WorkingDraftConflictError(
                    "Viewer Branch cannot be changed from a read-only Run or Branch"
                )
            if branch.status != "active" or target.status != "active":
                raise WorkingDraftConflictError(
                    "Viewer Branch changes require active editing and target Branches"
                )
            if expected_draft_version != draft.draft_version:
                raise WorkingDraftVersionConflictError(
                    f"expected draft version {expected_draft_version}, "
                    f"found {draft.draft_version}"
                )

            draft_model = session.get(BranchWorkingDraftModel, draft.draft_id)
            if draft_model.status == "dirty" and draft_model.draft_schema_version == "native_fork_runtime_draft.v1":
                raise WorkingDraftConflictError("Save or discard native Tour changes before changing Viewer Branch")
            existing_changes = _from_json(draft_model.changes_json)
            component_changes = [
                change
                for change in existing_changes
                if isinstance(change, dict)
                and change.get("kind")
                in {
                    "run_package_state",
                    "run_tournament_lab_drafts",
                    "player_health_state",
                }
            ]

            if viewer_branch_id == draft.saved_viewer_branch_id:
                changes: list[object] = component_changes
            else:
                changes = component_changes + [
                    viewer_branch_selection_change(viewer_branch_id=viewer_branch_id)
                ]
            status_value = (
                DIRTY_WORKING_DRAFT_STATUS
                if changes
                else CLEAN_WORKING_DRAFT_STATUS
            )
            if (
                status_value == draft.status
                and viewer_branch_id == draft.proposed_viewer_branch_id
            ):
                return draft

            result = session.execute(
                update(BranchWorkingDraftModel)
                .where(
                    BranchWorkingDraftModel.draft_id == draft.draft_id,
                    BranchWorkingDraftModel.draft_version == expected_draft_version,
                )
                .values(
                    status=status_value,
                    change_count=len(changes),
                    draft_version=expected_draft_version + 1,
                    draft_schema_version=RUN_WORKING_DRAFT_SCHEMA_VERSION,
                    changes_json=_to_json(changes),
                    updated_at=func.current_timestamp(),
                )
            )
            if result.rowcount != 1:
                raise WorkingDraftVersionConflictError(
                    "Working Draft changed concurrently"
                )

        return self.get_viewer_branch_working_draft(run_id=run_id, branch_id=branch_id)

    @staticmethod
    def _to_branch_revision_audit_event(
        model: BranchRevisionAuditEventModel,
    ) -> BranchRevisionAuditEventRecord:
        try:
            payload = _from_json(model.payload_json)
        except (TypeError, ValueError) as exc:
            raise BranchRevisionStateConflictError(
                f"audit event {model.audit_event_id} contains malformed JSON"
            ) from exc
        if not isinstance(payload, dict):
            raise BranchRevisionStateConflictError(
                f"audit event {model.audit_event_id} contains malformed JSON"
            )
        return BranchRevisionAuditEventRecord(
            audit_event_id=model.audit_event_id,
            run_id=model.run_id,
            branch_id=model.branch_id,
            saved_revision_id=model.saved_revision_id,
            event_kind=model.event_kind,
            payload=payload,
            created_at=model.created_at,
        )

    def get_branch_revision_audit_event(
        self, *, audit_event_id: str
    ) -> BranchRevisionAuditEventRecord | None:
        with self._session_factory() as session:
            model = session.get(BranchRevisionAuditEventModel, audit_event_id)
            return (
                self._to_branch_revision_audit_event(model)
                if model is not None
                else None
            )

    def list_branch_revision_audit_events(
        self, *, branch_id: str
    ) -> list[BranchRevisionAuditEventRecord]:
        with self._session_factory() as session:
            models = session.scalars(
                select(BranchRevisionAuditEventModel)
                .where(BranchRevisionAuditEventModel.branch_id == branch_id)
                .order_by(
                    BranchRevisionAuditEventModel.created_at,
                    BranchRevisionAuditEventModel.audit_event_id,
                )
            )
            return [self._to_branch_revision_audit_event(model) for model in models]

    @staticmethod
    def _to_branch_saved_revision_checkpoint(
        model: BranchSavedRevisionCheckpointModel,
    ) -> BranchSavedRevisionCheckpointRecord:
        record = BranchSavedRevisionCheckpointRecord(
            checkpoint_id=model.checkpoint_id,
            run_id=model.run_id,
            branch_id=model.branch_id,
            saved_revision_id=model.saved_revision_id,
            target_saved_revision_id=model.target_saved_revision_id,
            restore_saved_revision_id=model.restore_saved_revision_id,
            kind=model.kind,
            draft_id=model.draft_id,
            draft_version=model.draft_version,
            viewer_branch_id=model.viewer_branch_id,
            content_hash_algorithm=model.content_hash_algorithm,
            content_hash=model.content_hash,
            created_at=model.created_at,
        )
        expected_hash = saved_revision_checkpoint_content_hash(
            checkpoint_id=record.checkpoint_id,
            run_id=record.run_id,
            branch_id=record.branch_id,
            saved_revision_id=record.saved_revision_id,
            target_saved_revision_id=record.target_saved_revision_id,
            restore_saved_revision_id=record.restore_saved_revision_id,
            kind=record.kind,
            draft_id=record.draft_id,
            draft_version=record.draft_version,
            viewer_branch_id=record.viewer_branch_id,
        )
        if (
            record.content_hash_algorithm != CONTENT_HASH_ALGORITHM
            or record.content_hash != expected_hash
        ):
            raise SavedRevisionRestoreConflictError(
                f"restore checkpoint {record.checkpoint_id!r} failed content "
                "integrity validation"
            )
        return record

    def get_branch_saved_revision_checkpoint(
        self, *, checkpoint_id: str
    ) -> BranchSavedRevisionCheckpointRecord | None:
        with self._session_factory() as session:
            model = session.get(BranchSavedRevisionCheckpointModel, checkpoint_id)
            return (
                self._to_branch_saved_revision_checkpoint(model)
                if model is not None
                else None
            )

    def list_branch_saved_revision_checkpoints(
        self, *, branch_id: str
    ) -> list[BranchSavedRevisionCheckpointRecord]:
        with self._session_factory() as session:
            models = session.scalars(
                select(BranchSavedRevisionCheckpointModel)
                .where(BranchSavedRevisionCheckpointModel.branch_id == branch_id)
                .order_by(
                    BranchSavedRevisionCheckpointModel.created_at,
                    BranchSavedRevisionCheckpointModel.checkpoint_id,
                )
            )
            return [
                self._to_branch_saved_revision_checkpoint(model) for model in models
            ]

    def _restore_source_revisions_in_session(
        self, *, session: Session, branch: RunBranchModel, target_saved_revision_id: str
    ) -> tuple[BranchRevisionStateRecord, BranchSavedRevisionRecord | None]:
        # Authenticate the full reachable lineage in this transaction. Only the
        # head and selected target need their complete payloads for Restore.
        lineage = self._validated_branch_revision_lineage_in_session(
            session=session,
            branch=branch,
            payload_revision_ids=frozenset(
                {branch.saved_head_revision_id, target_saved_revision_id}
            ),
        )
        state = self._branch_revision_state_from_verified_head(
            session=session, branch=branch, revision=lineage[0]
        )
        target = next(
            (revision for revision in lineage if revision.revision_id == target_saved_revision_id),
            None,
        )
        return state, target

    def preview_branch_saved_revision_restore(
        self,
        *,
        run_id: str,
        branch_id: str,
        target_saved_revision_id: str,
    ) -> BranchSavedRevisionRestorePreflight:
        """Inspect known restore blockers without mutating Run/Branch state.

        Confirm still repeats all checks under BEGIN IMMEDIATE.  This preview is a
        review aid and stale-prevention contract, not permission to skip confirm-time
        validation.
        """
        from beta_engine.application.native_fork_runtime_service import is_native_fork, NativeForkRuntimeService
        if is_native_fork(self, run_id, branch_id):
            try:
                return NativeForkRuntimeService(self).preview_restore(run_id=run_id, branch_id=branch_id, target_saved_revision_id=target_saved_revision_id)
            except ValueError as exc:
                raise SavedRevisionRestoreConflictError(str(exc)) from exc

        with self._session_factory.begin() as session:
            session.execute(text("BEGIN"))
            run = session.get(RunContainerModel, run_id)
            if run is None:
                raise SavedRevisionRestoreNotFoundError(f"Run {run_id!r} was not found")
            branch = session.get(RunBranchModel, branch_id)
            if branch is None or branch.run_id != run_id:
                raise SavedRevisionRestoreNotFoundError(
                    f"Branch {branch_id!r} was not found in Run {run_id!r}"
                )

            try:
                state, target_revision = self._restore_source_revisions_in_session(
                    session=session, branch=branch,
                    target_saved_revision_id=target_saved_revision_id,
                )
            except BranchRevisionStateConflictError as exc:
                raise SavedRevisionRestoreConflictError(str(exc)) from exc

            if target_revision is None:
                raise SavedRevisionRestoreNotFoundError(
                    f"Saved Revision {target_saved_revision_id!r} was not found "
                    f"in Branch {branch_id!r} history"
                )

            blockers: list[SavedRevisionRestorePreflightBlocker] = []

            def block(code: str, message: str) -> None:
                blockers.append(
                    SavedRevisionRestorePreflightBlocker(
                        code=code,
                        message=message,
                    )
                )

            if run.read_only:
                block("run_read_only", "Restore requires a writable Run.")
            if branch.read_only:
                block("branch_read_only", "Restore requires a writable Branch.")
            if branch.status != "active":
                block("branch_inactive", "Restore requires an active Branch.")
            if target_saved_revision_id == state.saved_head_revision_id:
                block(
                    "target_is_current_head",
                    "The selected Saved Revision is already the current Branch head.",
                )
            if state.working_draft.status != CLEAN_WORKING_DRAFT_STATUS:
                block(
                    "working_draft_dirty",
                    "Save, discard, or branch the dirty Working Draft before restore.",
                )

            current_viewer_branch_id = (run.official_branch_id or "").strip()
            current_viewer = (
                session.get(RunBranchModel, current_viewer_branch_id)
                if current_viewer_branch_id
                else None
            )
            if (
                current_viewer is None
                or current_viewer.run_id != run_id
                or current_viewer.status != "active"
            ):
                block(
                    "current_viewer_branch_incoherent",
                    "Run has no coherent current Viewer Branch.",
                )

            current_content = state.saved_revision.payload.get("content")
            target_content = target_revision.payload.get("content")
            if not isinstance(current_content, dict):
                raise SavedRevisionRestoreUnsupportedError(
                    "current Saved Revision content is invalid"
                )
            if not isinstance(target_content, dict):
                raise SavedRevisionRestoreUnsupportedError(
                    "target Saved Revision content is invalid"
                )

            missing_coverage = missing_component_coverage(
                session,
                run_id=run_id,
                branch_id=branch_id,
                saved_content=current_content,
            )
            for coverage in missing_coverage:
                block(
                    "uncaptured_live_state",
                    "Current Saved Revision does not capture live "
                    + coverage.label
                    + ".",
                )

            missing_run_sources = missing_run_scoped_reference_coverage(
                session,
                run_id=run_id,
                saved_content=current_content,
            )
            for coverage in missing_run_sources:
                block(
                    "uncaptured_run_reference_state",
                    "Current Saved Revision does not capture live "
                    + coverage.label
                    + ".",
                )

            if RUN_PROSPECT_SOURCE_COMPONENT_KEY in current_content:
                try:
                    validate_live_run_prospect_source_against_saved(
                        session,
                        state.saved_revision.payload,
                        run_id=run_id,
                    )
                except ValueError as exc:
                    block("run_prospect_source_mismatch", str(exc))
            try:
                validate_live_run_prospect_source_against_saved(
                    session,
                    target_revision.payload,
                    run_id=run_id,
                )
            except ValueError as exc:
                block("target_run_prospect_source_mismatch", str(exc))

            for transient in active_transient_restore_blockers(
                session,
                run_id=run_id,
                branch_id=branch_id,
            ):
                block(
                    "transient_state_active",
                    "Unsaved transient state blocks restore: " + transient.label + ".",
                )

            supported_payload_schemas = {
                INITIAL_SAVED_REVISION_PAYLOAD_SCHEMA_VERSION,
                RUN_SAVED_REVISION_PAYLOAD_SCHEMA_VERSION,
            }
            if (
                state.saved_revision.payload_schema_version
                not in supported_payload_schemas
                or target_revision.payload_schema_version
                not in supported_payload_schemas
                or set(current_content) - SUPPORTED_CONTENT_KEYS
                or set(target_content) - SUPPORTED_CONTENT_KEYS
            ):
                block(
                    "unsupported_saved_revision_content",
                    "Restore does not yet support every component in the current "
                    "and target Saved Revisions.",
                )

            if any(
                value is not None
                for value in (
                    run.world_id,
                    run.world_package_fingerprint,
                    run.config_version,
                    run.config_fingerprint,
                    run.global_seed,
                    branch.legacy_simulation_run_id,
                    branch.head_checkpoint_id,
                    branch.forked_from_checkpoint_id,
                )
            ):
                block(
                    "unrestorable_run_state",
                    "This pre-alpha restore does not yet capture all legacy-backed "
                    "Run/Branch state.",
                )

            try:
                target_viewer_branch_id = saved_viewer_branch_id(
                    target_revision.payload
                )
            except ValueError as exc:
                raise SavedRevisionRestoreConflictError(str(exc)) from exc
            target_viewer = session.get(RunBranchModel, target_viewer_branch_id)
            if (
                target_viewer is None
                or target_viewer.run_id != run_id
                or target_viewer.status != "active"
            ):
                block(
                    "target_viewer_branch_unavailable",
                    "Target Saved Revision refers to an unavailable Viewer Branch.",
                )

            return BranchSavedRevisionRestorePreflight(
                run_id=run_id,
                branch_id=branch_id,
                target_saved_revision_id=target_saved_revision_id,
                saved_head_revision_id=state.saved_head_revision_id,
                draft_version=state.working_draft.draft_version,
                current_viewer_branch_id=current_viewer_branch_id,
                target_viewer_branch_id=target_viewer_branch_id,
                can_restore=not blockers,
                blockers=tuple(blockers),
            )

    def restore_branch_saved_revision_atomically(
        self,
        *,
        run_id: str,
        branch_id: str,
        target_saved_revision_id: str,
        expected_head_saved_revision_id: str,
        expected_draft_version: int,
        expected_current_viewer_branch_id: str,
        checkpoint_id: str,
        restore_saved_revision_id: str,
        audit_event_id: str,
    ) -> BranchSavedRevisionRestoreResult:
        """Restore one reachable snapshot while preserving a linear full history."""
        from beta_engine.application.native_fork_runtime_service import is_native_fork, NativeForkRuntimeService
        if is_native_fork(self, run_id, branch_id):
            try:
                return NativeForkRuntimeService(self).restore(run_id=run_id, branch_id=branch_id, target_saved_revision_id=target_saved_revision_id, expected_head_saved_revision_id=expected_head_saved_revision_id, expected_draft_version=expected_draft_version, expected_current_viewer_branch_id=expected_current_viewer_branch_id, checkpoint_id=checkpoint_id, restore_saved_revision_id=restore_saved_revision_id, audit_event_id=audit_event_id)
            except ValueError as exc:
                raise SavedRevisionRestoreConflictError(str(exc)) from exc

        previous_head_revision_id = ""
        previous_viewer_branch_id = ""
        restored_viewer_branch_id = ""
        committed_ancestors = None
        from beta_engine.infrastructure.db.calendar_global_slot_origins import is_global_slot_row
        from beta_engine.infrastructure.db.native_fork_runtime_state import (
            actual_dependency_signature,
            native_read_proof_scope,
            remember_committed_ancestor_proofs,
            reuse_verified_append_ancestors,
        )

        try:
            with self._session_factory.begin() as session:
                # Hold the SQLite writer reservation from the first recovery read.
                # Ranking commands must not slip in after the empty-state check.
                session.execute(text("BEGIN IMMEDIATE"))
                run = session.get(RunContainerModel, run_id)
                if run is None:
                    raise SavedRevisionRestoreNotFoundError(
                        f"Run {run_id!r} was not found"
                    )
                branch = session.get(RunBranchModel, branch_id)
                if branch is None or branch.run_id != run_id:
                    raise SavedRevisionRestoreNotFoundError(
                        f"Branch {branch_id!r} was not found in Run {run_id!r}"
                    )
                if run.read_only or branch.read_only:
                    raise SavedRevisionRestoreConflictError(
                        "Saved Revision restore requires a writable Run and Branch"
                    )
                if branch.status != "active":
                    raise SavedRevisionRestoreConflictError(
                        "Saved Revision restore requires an active Branch"
                    )

                try:
                    with native_read_proof_scope():
                        state, target_revision = self._restore_source_revisions_in_session(
                            session=session, branch=branch,
                            target_saved_revision_id=target_saved_revision_id,
                        )
                        original_head = session.get(BranchSavedRevisionModel, state.saved_head_revision_id)
                        before_graph = (
                            actual_dependency_signature(session, original_head, repository=self)
                            if original_head is not None and is_global_slot_row(original_head, repository=self)
                            else None
                        )
                        # The ORM row holds the whole stored text of the head; only its
                        # dependency signature is needed from here on.
                        original_head = None
                except ValueError as exc:
                    raise SavedRevisionRestoreConflictError(str(exc)) from exc

                previous_head_revision_id = state.saved_head_revision_id
                if previous_head_revision_id != expected_head_saved_revision_id:
                    raise SavedRevisionRestoreVersionConflictError(
                        "Saved Revision head changed since restore preview"
                    )
                if state.working_draft.draft_version != expected_draft_version:
                    raise SavedRevisionRestoreVersionConflictError(
                        "Working Draft changed since restore preview"
                    )
                if state.working_draft.status != CLEAN_WORKING_DRAFT_STATUS:
                    raise SavedRevisionRestoreConflictError(
                        "Save, discard, or branch the dirty Working Draft before restore"
                    )
                if target_saved_revision_id == previous_head_revision_id:
                    raise SavedRevisionRestoreConflictError(
                        "selected Saved Revision is already the current Branch head"
                    )

                if target_revision is None:
                    raise SavedRevisionRestoreNotFoundError(
                        f"Saved Revision {target_saved_revision_id!r} was not found "
                        f"in Branch {branch_id!r} history"
                    )

                previous_viewer_branch_id = (run.official_branch_id or "").strip()
                if previous_viewer_branch_id != expected_current_viewer_branch_id:
                    raise SavedRevisionRestoreVersionConflictError(
                        "Viewer Branch changed since restore preview"
                    )
                previous_viewer = session.get(RunBranchModel, previous_viewer_branch_id)
                if (
                    previous_viewer is None
                    or previous_viewer.run_id != run_id
                    or previous_viewer.status != "active"
                ):
                    raise SavedRevisionRestoreConflictError(
                        "Run has no coherent current Viewer Branch"
                    )

                current_saved_content = state.saved_revision.payload.get("content", {})
                if not isinstance(current_saved_content, dict):
                    raise SavedRevisionRestoreUnsupportedError(
                        "restore is blocked because the current Saved Revision content is invalid"
                    )

                missing_coverage = missing_component_coverage(
                    session,
                    run_id=run_id,
                    branch_id=branch_id,
                    saved_content=current_saved_content,
                )
                if missing_coverage:
                    if len(missing_coverage) == 1:
                        detail = missing_coverage[0].label
                    else:
                        detail = "all live state: " + ", ".join(
                            item.label for item in missing_coverage
                        )
                    raise SavedRevisionRestoreUnsupportedError(
                        "restore is blocked because the Saved Revision does not capture "
                        + detail
                    )

                missing_run_sources = missing_run_scoped_reference_coverage(
                    session,
                    run_id=run_id,
                    saved_content=current_saved_content,
                )
                if missing_run_sources:
                    labels = ", ".join(item.label for item in missing_run_sources)
                    raise SavedRevisionRestoreUnsupportedError(
                        "restore is blocked because the Saved Revision does not capture "
                        f"shared Run source state: {labels}"
                    )

                transient_blockers = active_transient_restore_blockers(
                    session,
                    run_id=run_id,
                    branch_id=branch_id,
                )
                if transient_blockers:
                    labels = ", ".join(item.label for item in transient_blockers)
                    raise SavedRevisionRestoreConflictError(
                        "restore is blocked by unsaved transient state: "
                        f"{labels}; finish or discard that authoring state first"
                    )

                supported_payload_schemas = {
                    INITIAL_SAVED_REVISION_PAYLOAD_SCHEMA_VERSION,
                    RUN_SAVED_REVISION_PAYLOAD_SCHEMA_VERSION,
                }
                current_content = state.saved_revision.payload.get("content")
                target_content = target_revision.payload.get("content")
                has_unrestorable_run_state = any(
                    value is not None
                    for value in (
                        run.world_id,
                        run.world_package_fingerprint,
                        run.config_version,
                        run.config_fingerprint,
                        run.global_seed,
                        branch.legacy_simulation_run_id,
                        branch.head_checkpoint_id,
                        branch.forked_from_checkpoint_id,
                    )
                )
                if (
                    state.saved_revision.payload_schema_version
                    not in supported_payload_schemas
                    or target_revision.payload_schema_version
                    not in supported_payload_schemas
                    or not isinstance(current_content, dict)
                    or not isinstance(target_content, dict)
                    or set(current_content) - SUPPORTED_CONTENT_KEYS
                    or set(target_content) - SUPPORTED_CONTENT_KEYS
                    or has_unrestorable_run_state
                ):
                    raise SavedRevisionRestoreUnsupportedError(
                        "restore is blocked because the Saved Revision does not yet "
                        "capture the complete sporting or legacy-backed Run state"
                    )

                try:
                    if RUN_PROSPECT_SOURCE_COMPONENT_KEY in current_content:
                        validate_live_run_prospect_source_against_saved(
                            session,
                            state.saved_revision.payload,
                            run_id=run_id,
                        )
                    validate_live_run_prospect_source_against_saved(
                        session,
                        target_revision.payload,
                        run_id=run_id,
                    )
                except ValueError as exc:
                    raise SavedRevisionRestoreUnsupportedError(
                        f"Cannot restore Run prospect source evidence: {exc}"
                    ) from exc

                try:
                    restored_viewer_branch_id = saved_viewer_branch_id(
                        target_revision.payload
                    )
                except ValueError as exc:
                    raise SavedRevisionRestoreConflictError(str(exc)) from exc
                restored_viewer = session.get(RunBranchModel, restored_viewer_branch_id)
                if (
                    restored_viewer is None
                    or restored_viewer.run_id != run_id
                    or restored_viewer.status != "active"
                ):
                    raise SavedRevisionRestoreConflictError(
                        "target Saved Revision refers to an unavailable Viewer Branch"
                    )

                if (
                    session.get(BranchSavedRevisionCheckpointModel, checkpoint_id)
                    is not None
                    or session.get(BranchSavedRevisionModel, restore_saved_revision_id)
                    is not None
                    or session.get(BranchRevisionAuditEventModel, audit_event_id)
                    is not None
                ):
                    raise SavedRevisionRestoreIdentityConflictError(
                        "generated restore identity is already in use"
                    )

                if (
                    RANKING_COMPONENT_KEY in current_content
                    or RANKING_COMPONENT_KEY in target_content
                ):
                    try:
                        restore_saved_ranking_component(
                            session,
                            current_payload=state.saved_revision.payload,
                            target_payload=target_revision.payload,
                            run_id=run_id,
                            branch_id=branch_id,
                            command_id=restore_saved_revision_id,
                        )
                    except ValueError as exc:
                        raise SavedRevisionRestoreUnsupportedError(
                            f"Cannot restore ranking preparation: {exc}"
                        ) from exc
                if (
                    INITIAL_WORLD_COMPONENT_KEY in current_content
                    or INITIAL_WORLD_COMPONENT_KEY in target_content
                ):
                    try:
                        restore_saved_initial_world(
                            session,
                            current_payload=state.saved_revision.payload,
                            target_payload=target_revision.payload,
                            run_id=run_id,
                            branch_id=branch_id,
                        )
                    except ValueError as exc:
                        raise SavedRevisionRestoreUnsupportedError(
                            f"Cannot restore initial world: {exc}"
                        ) from exc
                if (
                    RUN_PACKAGE_COMPONENT_KEY in current_content
                    or RUN_PACKAGE_COMPONENT_KEY in target_content
                ):
                    try:
                        restore_saved_run_package_state(
                            session, current_payload=state.saved_revision.payload,
                            target_payload=target_revision.payload, run_id=run_id,
                            branch_id=branch_id,
                        )
                    except ValueError as exc:
                        raise SavedRevisionRestoreUnsupportedError(
                            f"Cannot restore Run Package state: {exc}"
                        ) from exc
                if (
                    RUN_TOURNAMENT_LAB_DRAFT_COMPONENT_KEY in current_content
                    or RUN_TOURNAMENT_LAB_DRAFT_COMPONENT_KEY in target_content
                ):
                    try:
                        restore_saved_run_tournament_lab_drafts(
                            session,
                            current_payload=state.saved_revision.payload,
                            target_payload=target_revision.payload,
                            run_id=run_id,
                            branch_id=branch_id,
                        )
                    except ValueError as exc:
                        raise SavedRevisionRestoreUnsupportedError(
                            f"Cannot restore Tournament Lab Run draft state: {exc}"
                        ) from exc
                if (
                    PLAYER_LIFECYCLE_COMPONENT_KEY in current_content
                    or PLAYER_LIFECYCLE_COMPONENT_KEY in target_content
                ):
                    try:
                        # Both Tour-bearing revisions were authenticated
                        # during the complete Saved lineage validation above:
                        # saved_tour validates its coupled lifecycle against
                        # actual births and Entry. Decode the same immutable
                        # lifecycle without re-simulating the entire cohort
                        # history again on a restore. Legacy/non-Tour snapshots
                        # retain the strict original adapter path.
                        tour_lifecycle_sources = None
                        if (
                            "calendar_tour_authority" in current_content
                            and "calendar_tour_authority" in target_content
                        ):
                            from beta_engine.infrastructure.db.player_lifecycle_state import (
                                decode_prevalidated_lifecycle,
                            )

                            tour_lifecycle_sources = tuple(
                                decode_prevalidated_lifecycle(
                                    source, run_id=run_id, branch_id=branch_id
                                )
                                for source in (
                                    state.saved_revision.payload,
                                    target_revision.payload,
                                )
                            )
                        restore_saved_lifecycle(
                            session,
                            current_payload=state.saved_revision.payload,
                            target_payload=target_revision.payload,
                            run_id=run_id,
                            branch_id=branch_id,
                            _validated_states=tour_lifecycle_sources,
                        )
                    except ValueError as exc:
                        raise SavedRevisionRestoreUnsupportedError(
                            f"Cannot restore player lifecycle: {exc}"
                        ) from exc
                if (
                    PLAYER_HEALTH_COMPONENT_KEY in current_content
                    or PLAYER_HEALTH_COMPONENT_KEY in target_content
                ):
                    try:
                        restore_saved_health(
                            session,
                            current_payload=state.saved_revision.payload,
                            target_payload=target_revision.payload,
                            run_id=run_id,
                            branch_id=branch_id,
                        )
                    except ValueError as exc:
                        raise SavedRevisionRestoreUnsupportedError(
                            f"Cannot restore player health: {exc}"
                        ) from exc
                try:
                    validate_saved_entry_match_slot_collisions(
                        state.saved_revision.payload,
                        run_id=run_id,
                        branch_id=branch_id,
                    )
                    validate_saved_entry_match_slot_collisions(
                        target_revision.payload,
                        run_id=run_id,
                        branch_id=branch_id,
                    )
                except ValueError as exc:
                    raise SavedRevisionRestoreUnsupportedError(
                        f"Cannot restore global entry/match slot chronology: {exc}"
                    ) from exc
                if (
                    RUN_ENTRY_DECISION_SLOT_COMPONENT_KEY in current_content
                    or RUN_ENTRY_DECISION_SLOT_COMPONENT_KEY in target_content
                ):
                    try:
                        restore_saved_run_entry_decision_slots(
                            session,
                            current_payload=state.saved_revision.payload,
                            target_payload=target_revision.payload,
                            run_id=run_id,
                            branch_id=branch_id,
                        )
                    except ValueError as exc:
                        raise SavedRevisionRestoreUnsupportedError(
                            f"Cannot restore Run entry-decision slots: {exc}"
                        ) from exc
                if (
                    APPLICATION_VALIDATION_SLOT_COMPONENT_KEY in current_content
                    or APPLICATION_VALIDATION_SLOT_COMPONENT_KEY in target_content
                ):
                    try:
                        restore_saved_application_validation_slots(
                            session,
                            current_payload=state.saved_revision.payload,
                            target_payload=target_revision.payload,
                            run_id=run_id,
                            branch_id=branch_id,
                        )
                    except ValueError as exc:
                        raise SavedRevisionRestoreUnsupportedError(
                            f"Cannot restore application validation slots: {exc}"
                        ) from exc
                if (
                    TOURNAMENT_APPLICATION_SUBMISSION_COMPONENT_KEY in current_content
                    or TOURNAMENT_APPLICATION_SUBMISSION_COMPONENT_KEY in target_content
                ):
                    try:
                        restore_saved_application_submissions(
                            session,
                            current_payload=state.saved_revision.payload,
                            target_payload=target_revision.payload,
                            run_id=run_id,
                            branch_id=branch_id,
                        )
                    except ValueError as exc:
                        raise SavedRevisionRestoreUnsupportedError(
                            f"Cannot restore tournament application submissions: {exc}"
                        ) from exc
                if (
                    DEFINITIVE_WILD_CARD_ASSIGNMENT_COMPONENT_KEY in current_content
                    or DEFINITIVE_WILD_CARD_ASSIGNMENT_COMPONENT_KEY in target_content
                ):
                    try:
                        restore_saved_definitive_wild_card_assignments(
                            session,
                            current_payload=state.saved_revision.payload,
                            target_payload=target_revision.payload,
                            run_id=run_id,
                            branch_id=branch_id,
                        )
                    except ValueError as exc:
                        raise SavedRevisionRestoreUnsupportedError(
                            f"Cannot restore definitive Wild Card assignments: {exc}"
                        ) from exc
                if (
                    PLAYER_TOUR_ENTRY_COMPONENT_KEY in current_content
                    or PLAYER_TOUR_ENTRY_COMPONENT_KEY in target_content
                ):
                    try:
                        restore_saved_tour_entry_triggers(
                            session,
                            current_payload=state.saved_revision.payload,
                            target_payload=target_revision.payload,
                            run_id=run_id,
                            branch_id=branch_id,
                        )
                    except ValueError as exc:
                        raise SavedRevisionRestoreUnsupportedError(
                            f"Cannot restore player Tour-entry triggers: {exc}"
                        ) from exc
                if (
                    PLAYER_SPORTING_COMPONENT_KEY in current_content
                    or PLAYER_SPORTING_COMPONENT_KEY in target_content
                ):
                    try:
                        restore_saved_sporting(
                            session,
                            current_payload=state.saved_revision.payload,
                            target_payload=target_revision.payload,
                            run_id=run_id,
                            branch_id=branch_id,
                        )
                    except ValueError as exc:
                        raise SavedRevisionRestoreUnsupportedError(
                            f"Cannot restore player sporting state: {exc}"
                        ) from exc
                restored_tour_source = None
                if (
                    CALENDAR_MATCH_COMPONENT_KEY in current_content
                    or CALENDAR_MATCH_COMPONENT_KEY in target_content
                ):
                    try:
                        # These EXACT immutable payloads have just passed the
                        # complete repository lineage validation above. Decode
                        # their authenticated source hashes without replaying
                        # the same sporting/Official results another 4 times
                        # across the subordinate restore adapters. Live SQLite
                        # source equality and post-restore capture stay strict.
                        from beta_engine.infrastructure.db.calendar_standalone_match_state import (
                            decode_prevalidated_calendar_sources,
                        )

                        source_pair = tuple(
                            decode_prevalidated_calendar_sources(
                                saved_payload, run_id=run_id, branch_id=branch_id
                            )
                            for saved_payload in (
                                state.saved_revision.payload,
                                target_revision.payload,
                            )
                        )
                        restore_saved_calendar_match(
                            session,
                            current_payload=state.saved_revision.payload,
                            target_payload=target_revision.payload,
                            run_id=run_id, branch_id=branch_id,
                            _validated_saved_sources=source_pair,
                        )
                        restored_tour_source = source_pair[1][2]
                    except ValueError as exc:
                        raise SavedRevisionRestoreUnsupportedError(
                            f"Cannot restore calendar standalone match: {exc}"
                        ) from exc
                if (
                    SIMULATION_SLOT_COMPONENT_KEY in current_content
                    or SIMULATION_SLOT_COMPONENT_KEY in target_content
                ):
                    try:
                        restore_saved_simulation_slots(
                            session,
                            current_payload=state.saved_revision.payload,
                            target_payload=target_revision.payload,
                            run_id=run_id,
                            branch_id=branch_id,
                        )
                    except ValueError as exc:
                        raise SavedRevisionRestoreUnsupportedError(
                            f"Cannot restore Simulation Slot state: {exc}"
                        ) from exc

                # Season closure is embedded evidence rather than a separate live
                # table. Validate both historical identities before copying target
                # content; the new restore revision must then rebind the marker to
                # its own immutable revision id.
                try:
                    if SEASON_CLOSURE_COMPONENT_KEY in current_content:
                        load_saved_revision_season_closure(
                            state.saved_revision.payload,
                            run_id=run_id,
                            branch_id=branch_id,
                            revision_id=state.saved_revision.revision_id,
                        )
                    if SEASON_CLOSURE_COMPONENT_KEY in target_content:
                        load_saved_revision_season_closure(
                            target_revision.payload,
                            run_id=run_id,
                            branch_id=branch_id,
                            revision_id=target_revision.revision_id,
                        )
                except ValueError as exc:
                    raise SavedRevisionRestoreUnsupportedError(
                        f"Cannot restore season closure evidence: {exc}"
                    ) from exc

                # Small facts of the TARGET the steps below still need. They are
                # read here, from the unchanged immutable target, so the decoded
                # target/head can be released right after the payload copy.
                target_revision_id = target_revision.revision_id
                target_run_payload = target_revision.payload.get("run", {})
                target_has_run_calendar = "run_calendar" in target_run_payload
                target_run_calendar = target_run_payload.get("run_calendar")
                target_run_calendar_origin = target_run_payload.get(
                    "run_calendar_content_origin", target_run_calendar
                )
                restored_population = target_content.get(INITIAL_WORLD_COMPONENT_KEY)
                target_initial_world_v2 = (
                    isinstance(restored_population, dict)
                    and restored_population.get("state", {}).get("schema_version")
                    == "initial_world_state.v2"
                )
                restored_population = None
                target_has_season_closure = SEASON_CLOSURE_COMPONENT_KEY in target_content
                native_birth_restore = (
                    target_content.get("calendar_player_sporting_checkpoint", {})
                    .get("state", {}).get("schema_version")
                    in {"calendar_sporting_checkpoint.v11", "calendar_sporting_checkpoint.v12", "calendar_sporting_checkpoint.v13"}
                )
                payload = viewer_branch_saved_revision_payload(
                    base_payload=target_revision.payload,
                    run_id=run_id,
                    display_name=run.display_name or run_id,
                    run_status=run.status,
                    timeline_start_season=run.timeline_start_season,
                    timeline_end_season=run.timeline_end_season,
                    branch_id=branch_id,
                    branch_display_name=branch.display_name,
                    branch_status=branch.status,
                    forked_from_branch_id=branch.forked_from_branch_id,
                    forked_from_saved_revision_id=(
                        branch.forked_from_saved_revision_id
                    ),
                    viewer_branch_id=restored_viewer_branch_id,
                    _stored_json_copy=True,
                )
                # The new payload is an independent copy. Nothing below reads the
                # decoded head or target again (identity, calendar and component
                # facts were extracted above; the capture adapters read live rows
                # and only the new payload), so release them BEFORE the capture and
                # hashing stages decode and serialize the whole Run again. The head
                # keeps its identity and Working Draft, without its decoded payload.
                state = replace(
                    state,
                    saved_revision=replace(state.saved_revision, payload={}, change_summary={}),
                )
                target_revision = target_content = current_content = None
                current_saved_content = original_head = None
                source_pair = tour_lifecycle_sources = None
                # A historical target can carry an older horizon. Restored content
                # remains historical, while the *new* current head must use the
                # Run's existing extended clock. Never alter the target bytes.
                current_metadata = _from_json(run.metadata_json)
                if isinstance(current_metadata, dict) and "run_calendar" in current_metadata:
                    current_calendar = RunCalendar.from_metadata(current_metadata["run_calendar"])
                    historical_calendar = (
                        RunCalendar.from_metadata(target_run_calendar)
                        if target_has_run_calendar
                        else None
                    )
                    if historical_calendar is None or (
                        historical_calendar.weeks_per_year != current_calendar.weeks_per_year
                        or historical_calendar.season_start_year_week != current_calendar.season_start_year_week
                        or historical_calendar.start_year != current_calendar.start_year
                        or historical_calendar.season_count > current_calendar.season_count
                    ):
                        raise SavedRevisionRestoreUnsupportedError(
                            "Historical restore has incompatible Run calendar provenance"
                        )
                    payload["run"]["run_calendar"] = current_calendar.to_metadata()
                    if target_initial_world_v2:
                        payload["run"]["run_calendar_content_origin"] = (
                            target_run_calendar_origin
                        )
                    else:
                        payload["run"].pop("run_calendar_content_origin", None)
                # A compatibility restore may have reconstructed lifecycle from an
                # immutable legacy target. The new restore revision must describe
                # the actual post-restore state, without rewriting that target.
                capture_saved_lifecycle(
                    session, payload, run_id=run_id, branch_id=branch_id
                )
                capture_saved_health(
                    session, payload, run_id=run_id, branch_id=branch_id
                )
                capture_saved_run_entry_decision_slots(
                    session, payload, run_id=run_id, branch_id=branch_id
                )
                capture_saved_application_validation_slots(
                    session, payload, run_id=run_id, branch_id=branch_id
                )
                capture_saved_application_submissions(
                    session, payload, run_id=run_id, branch_id=branch_id
                )
                capture_saved_definitive_wild_card_assignments(
                    session, payload, run_id=run_id, branch_id=branch_id
                )
                capture_saved_tour_entry_triggers(
                    session, payload, run_id=run_id, branch_id=branch_id
                )
                capture_saved_sporting(
                    session, payload, run_id=run_id, branch_id=branch_id
                )
                capture_saved_run_prospect_source(session, payload, run_id=run_id)
                capture_saved_simulation_slots(
                    session, payload, run_id=run_id, branch_id=branch_id
                )
                capture_saved_calendar_match(
                    session, payload, run_id=run_id, branch_id=branch_id,
                    _defer_full_verification=native_birth_restore,
                    # The target's actual Saved authorities already passed the
                    # physical lineage gate. capture_tour still compares the
                    # complete live prefix and checks the current origin rows.
                    _authenticated_tour_prefix=restored_tour_source,
                )
                # A deferred native capture is validated from the actual
                # flushed row below, while the whole Restore can still roll back.
                if target_has_season_closure:
                    try:
                        rebind_saved_revision_season_closure(
                            payload,
                            run_id=run_id,
                            branch_id=branch_id,
                            source_revision_id=target_revision_id,
                            target_revision_id=restore_saved_revision_id,
                        )
                    except ValueError as exc:
                        raise SavedRevisionRestoreUnsupportedError(
                            f"Cannot rebind season closure evidence: {exc}"
                        ) from exc
                summary = branch_restore_saved_revision_change_summary(
                    previous_head_revision_id=previous_head_revision_id,
                    target_saved_revision_id=target_saved_revision_id,
                    previous_viewer_branch_id=previous_viewer_branch_id,
                    restored_viewer_branch_id=restored_viewer_branch_id,
                )
                sequence = state.saved_revision.sequence + 1
                payload_json = _to_json(payload)
                summary_json = _to_json(summary)
                revision_hash = _saved_revision_content_hash_from_new_canonical_parts(
                    revision_id=restore_saved_revision_id,
                    run_id=run_id,
                    branch_id=branch_id,
                    sequence=sequence,
                    parent_revision_id=previous_head_revision_id,
                    kind=BRANCH_RESTORE_SAVED_REVISION_KIND,
                    payload_schema_version=RUN_SAVED_REVISION_PAYLOAD_SCHEMA_VERSION,
                    payload_json=payload_json,
                    change_summary_json=summary_json,
                )
                checkpoint_hash = saved_revision_checkpoint_content_hash(
                    checkpoint_id=checkpoint_id,
                    run_id=run_id,
                    branch_id=branch_id,
                    saved_revision_id=previous_head_revision_id,
                    target_saved_revision_id=target_saved_revision_id,
                    restore_saved_revision_id=restore_saved_revision_id,
                    kind=PRE_RESTORE_CHECKPOINT_KIND,
                    draft_id=state.working_draft.draft_id,
                    draft_version=expected_draft_version,
                    viewer_branch_id=previous_viewer_branch_id,
                )

                claimed = session.execute(
                    update(BranchWorkingDraftModel)
                    .where(
                        BranchWorkingDraftModel.draft_id
                        == state.working_draft.draft_id,
                        BranchWorkingDraftModel.base_revision_id
                        == expected_head_saved_revision_id,
                        BranchWorkingDraftModel.draft_version == expected_draft_version,
                        BranchWorkingDraftModel.status == CLEAN_WORKING_DRAFT_STATUS,
                    )
                    .values(
                        base_revision_id=restore_saved_revision_id,
                        status=CLEAN_WORKING_DRAFT_STATUS,
                        change_count=0,
                        draft_version=expected_draft_version + 1,
                        draft_schema_version=RUN_WORKING_DRAFT_SCHEMA_VERSION,
                        changes_json="[]",
                        updated_at=func.current_timestamp(),
                    )
                )
                if claimed.rowcount != 1:
                    raise SavedRevisionRestoreVersionConflictError(
                        "Working Draft changed concurrently"
                    )

                session.add(
                    BranchSavedRevisionCheckpointModel(
                        checkpoint_id=checkpoint_id,
                        run_id=run_id,
                        branch_id=branch_id,
                        saved_revision_id=previous_head_revision_id,
                        target_saved_revision_id=target_saved_revision_id,
                        restore_saved_revision_id=restore_saved_revision_id,
                        kind=PRE_RESTORE_CHECKPOINT_KIND,
                        draft_id=state.working_draft.draft_id,
                        draft_version=expected_draft_version,
                        viewer_branch_id=previous_viewer_branch_id,
                        content_hash_algorithm=CONTENT_HASH_ALGORITHM,
                        content_hash=checkpoint_hash,
                    )
                )
                session.add(
                    BranchSavedRevisionModel(
                        revision_id=restore_saved_revision_id,
                        run_id=run_id,
                        branch_id=branch_id,
                        sequence=sequence,
                        parent_revision_id=previous_head_revision_id,
                        kind=BRANCH_RESTORE_SAVED_REVISION_KIND,
                        payload_schema_version=(
                            RUN_SAVED_REVISION_PAYLOAD_SCHEMA_VERSION
                        ),
                        content_hash_algorithm=CONTENT_HASH_ALGORITHM,
                        content_hash=revision_hash,
                        payload_json=payload_json,
                        change_summary_json=summary_json,
                    )
                )
                head_claimed = session.execute(
                    update(RunBranchModel)
                    .where(
                        RunBranchModel.branch_id == branch_id,
                        RunBranchModel.run_id == run_id,
                        RunBranchModel.saved_head_revision_id
                        == expected_head_saved_revision_id,
                    )
                    .values(saved_head_revision_id=restore_saved_revision_id)
                )
                if head_claimed.rowcount != 1:
                    raise SavedRevisionRestoreVersionConflictError(
                        "Saved Revision head changed concurrently"
                    )
                viewer_claimed = session.execute(
                    update(RunContainerModel)
                    .where(
                        RunContainerModel.run_id == run_id,
                        RunContainerModel.official_branch_id
                        == expected_current_viewer_branch_id,
                    )
                    .values(official_branch_id=restored_viewer_branch_id)
                )
                if viewer_claimed.rowcount != 1:
                    raise SavedRevisionRestoreVersionConflictError(
                        "Viewer Branch changed concurrently"
                    )
                session.add(
                    BranchRevisionAuditEventModel(
                        audit_event_id=audit_event_id,
                        run_id=run_id,
                        branch_id=branch_id,
                        saved_revision_id=restore_saved_revision_id,
                        event_kind=BRANCH_RESTORE_AUDIT_EVENT_KIND,
                        payload_json=_to_json(
                            {
                                "checkpoint_id": checkpoint_id,
                                "previous_saved_head_revision_id": (
                                    previous_head_revision_id
                                ),
                                "target_saved_revision_id": (target_saved_revision_id),
                                "previous_viewer_branch_id": (
                                    previous_viewer_branch_id
                                ),
                                "viewer_branch_id": restored_viewer_branch_id,
                                "draft_id": state.working_draft.draft_id,
                                "previous_draft_version": expected_draft_version,
                                "draft_version": expected_draft_version + 1,
                                "explicit_confirmation": True,
                            }
                        ),
                    )
                )
                session.flush()
                # Everything below validates the bytes SQLite now holds. The old
                # HEAD, the target, the decoded authorities and the new payload
                # (each a complete decoded Run, hundreds of MB on a long Run) are
                # no longer read: drop their last references BEFORE the new HEAD
                # is decoded and replayed, so the verification does not coexist
                # with four copies of the same history. Bound names only; nothing
                # is validated or written differently.
                state = target_revision = original_head = payload = payload_json = None
                current_content = target_content = current_saved_content = None
                source_pair = restored_tour_source = tour_lifecycle_sources = None
                # Validate the actual flushed head and draft together. A failure
                # here rolls back the entire Restore, including its checkpoint.
                # No separate head or draft read is needed to build the receipt.
                session.expire_all()
                try:
                    with native_read_proof_scope():
                        restored_head = session.get(BranchSavedRevisionModel, restore_saved_revision_id)
                        reuse = nullcontext()
                        after_graph = None
                        if before_graph is not None and restored_head is not None:
                            after_graph = actual_dependency_signature(session, restored_head, repository=self)
                            reuse = reuse_verified_append_ancestors(
                                self, before_graph, after_graph, run_id=run_id, branch_id=branch_id,
                            )
                        with reuse as verified_ancestors:
                            working_draft, restored_state = self._viewer_branch_working_draft_in_session(
                                session=session, run_id=run_id, branch_id=branch_id,
                                include_revision_state=True,
                            )
                        if after_graph is not None and verified_ancestors:
                            committed_ancestors = after_graph, verified_ancestors
                except ValueError as exc:
                    raise SavedRevisionRestoreConflictError(str(exc)) from exc
                revision = restored_state.saved_revision
                checkpoint_row = session.get(BranchSavedRevisionCheckpointModel, checkpoint_id)
                audit_row = session.get(BranchRevisionAuditEventModel, audit_event_id)
                if (
                    revision.revision_id != restore_saved_revision_id
                    or revision.content_hash != revision_hash
                    or working_draft.status != CLEAN_WORKING_DRAFT_STATUS
                    or working_draft.draft_version != expected_draft_version + 1
                    or working_draft.current_viewer_branch_id != restored_viewer_branch_id
                    or checkpoint_row is None
                    or audit_row is None
                ):
                    raise SavedRevisionRestoreConflictError("Restore receipt could not be verified")
                checkpoint = self._to_branch_saved_revision_checkpoint(checkpoint_row)
                audit = self._to_branch_revision_audit_event(audit_row)
        except IntegrityError as exc:
            raise SavedRevisionRestoreIdentityConflictError(
                "generated restore checkpoint, revision, or audit identity collided"
            ) from exc

        if committed_ancestors is not None:
            remember_committed_ancestor_proofs(self, *committed_ancestors)
        return BranchSavedRevisionRestoreResult(
            run_id=run_id,
            branch_id=branch_id,
            previous_saved_head_revision_id=previous_head_revision_id,
            target_saved_revision_id=target_saved_revision_id,
            previous_viewer_branch_id=previous_viewer_branch_id,
            viewer_branch_id=restored_viewer_branch_id,
            safety_checkpoint=checkpoint,
            saved_revision=revision,
            working_draft=working_draft,
            audit_event=audit,
        )

    def preview_ranking_save(self, *, run_id: str, branch_id: str) -> dict:
        from beta_engine.infrastructure.db.ranking_revision_state import (
            capture_ranking_revision_state,
        )

        with self._session_factory.begin() as session:
            session.execute(text("BEGIN"))
            draft, state = self._viewer_branch_working_draft_in_session(
                session=session, run_id=run_id, branch_id=branch_id,
                include_revision_state=True,
            )
            ranking = capture_ranking_revision_state(
                session, run_id=run_id, branch_id=branch_id
            )

            saved = load_saved_ranking_component(
                state.saved_revision.payload, run_id=run_id, branch_id=branch_id
            )
            changed = (
                bool(
                    ranking.entries
                    or ranking.sources
                    or ranking.transition_authorities
                    or ranking.authoritative_transition_state is not None
                )
                if saved is None
                else saved.fingerprint != ranking.fingerprint
            )
            return {
                "run_id": run_id,
                "branch_id": branch_id,
                "ranking_fingerprint": ranking.fingerprint,
                "saved_head_revision_id": state.saved_head_revision_id,
                "draft_version": draft.draft_version,
                "has_unsaved_changes": changed,
                "can_save": changed
                and draft.status == CLEAN_WORKING_DRAFT_STATUS
                and not session.get(RunContainerModel, run_id).read_only
                and not session.get(RunBranchModel, branch_id).read_only
                and session.get(RunBranchModel, branch_id).status == "active",
            }

    def preview_initial_world_save(self, *, run_id: str, branch_id: str) -> dict:
        with self._session_factory.begin() as session:
            session.execute(text("BEGIN"))
            draft, state = self._viewer_branch_working_draft_in_session(
                session=session, run_id=run_id, branch_id=branch_id,
                include_revision_state=True,
            )
            world = get_initial_world(session, run_id=run_id, branch_id=branch_id)
            if world is None:
                raise ValueError("Initial world has not been adopted")

            saved = load_saved_initial_world(
                state.saved_revision.payload, run_id=run_id, branch_id=branch_id
            )
            changed = saved is None or saved.fingerprint != world.fingerprint
            run = session.get(RunContainerModel, run_id)
            branch = session.get(RunBranchModel, branch_id)
            return {
                "run_id": run_id,
                "branch_id": branch_id,
                "initial_world_fingerprint": world.fingerprint,
                "saved_head_revision_id": state.saved_head_revision_id,
                "draft_version": draft.draft_version,
                "has_unsaved_changes": changed,
                "can_save": changed
                and draft.status == CLEAN_WORKING_DRAFT_STATUS
                and not run.read_only
                and not branch.read_only
                and branch.status == "active",
            }

    def preview_simulation_save(self, *, run_id: str, branch_id: str) -> dict:
        with self._session_factory.begin() as session:
            session.execute(text("BEGIN"))
            draft, state = self._viewer_branch_working_draft_in_session(
                session=session, run_id=run_id, branch_id=branch_id,
                include_revision_state=True,
            )

            payload = {"content": {}}
            capture_saved_simulation_slots(
                session, payload, run_id=run_id, branch_id=branch_id
            )
            component = payload["content"].get(SIMULATION_SLOT_COMPONENT_KEY)
            saved = state.saved_revision.payload["content"].get(
                SIMULATION_SLOT_COMPONENT_KEY
            )
            changed = component is not None and component != saved
            run = session.get(RunContainerModel, run_id)
            branch = session.get(RunBranchModel, branch_id)
            return {
                "run_id": run_id,
                "branch_id": branch_id,
                "simulation_fingerprint": component["fingerprint"]
                if component
                else None,
                "saved_head_revision_id": state.saved_head_revision_id,
                "draft_version": draft.draft_version,
                "has_unsaved_changes": changed,
                "can_save": changed
                and draft.status == CLEAN_WORKING_DRAFT_STATUS
                and not run.read_only
                and not branch.read_only
                and branch.status == "active",
            }

    def preview_calendar_match_save(self, *, run_id: str, branch_id: str) -> dict:
        """Preview an actual Run-calendar MatchEngine result before manual Save."""
        with self._session_factory.begin() as session:
            session.execute(text("BEGIN"))
            draft, state = self._viewer_branch_working_draft_in_session(
                session=session, run_id=run_id, branch_id=branch_id,
                include_revision_state=True,
            )

            payload = {"content": {}}
            capture_saved_calendar_match(
                session, payload, run_id=run_id, branch_id=branch_id
            )
            component = payload["content"].get(CALENDAR_MATCH_COMPONENT_KEY)
            saved = state.saved_revision.payload["content"].get(
                CALENDAR_MATCH_COMPONENT_KEY
            )
            changed = component is not None and component != saved
            run = session.get(RunContainerModel, run_id)
            branch = session.get(RunBranchModel, branch_id)
            return {
                "run_id": run_id,
                "branch_id": branch_id,
                "calendar_match_fingerprint": (
                    component["fingerprint"] if component else None
                ),
                "saved_head_revision_id": state.saved_head_revision_id,
                "draft_version": draft.draft_version,
                "has_unsaved_changes": changed,
                "can_save": changed
                and draft.status == CLEAN_WORKING_DRAFT_STATUS
                and not run.read_only
                and not branch.read_only
                and branch.status == "active",
            }

    def preview_run_prospect_source_save(self, *, run_id: str, branch_id: str) -> dict:
        with self._session_factory.begin() as session:
            session.execute(text("BEGIN"))
            draft, state = self._viewer_branch_working_draft_in_session(
                session=session, run_id=run_id, branch_id=branch_id,
                include_revision_state=True,
            )

            live = capture_run_prospect_source_snapshot(session, run_id=run_id)
            saved = load_saved_run_prospect_source(
                state.saved_revision.payload,
                run_id=run_id,
            )
            changed = live is not None and (
                saved is None or saved.records != live.records
            )
            run = session.get(RunContainerModel, run_id)
            branch = session.get(RunBranchModel, branch_id)
            blockers = []
            if changed:
                try:
                    examined = json.loads(json.dumps(state.saved_revision.payload))
                    capture_saved_run_prospect_source(
                        session, examined, run_id=run_id, branch_id=branch_id,
                        allow_append=True,
                    )
                except (ValueError, KeyError, TypeError) as exc:
                    blockers = [str(exc)]
            return {
                "run_id": run_id,
                "branch_id": branch_id,
                "run_prospect_source_fingerprint": (
                    live.fingerprint if live is not None else None
                ),
                "prospect_count": len(live.records) if live is not None else 0,
                "saved_head_revision_id": state.saved_head_revision_id,
                "draft_version": draft.draft_version,
                "has_unsaved_changes": changed,
                "blockers": blockers,
                "can_save": changed
                and not blockers
                and draft.status == CLEAN_WORKING_DRAFT_STATUS
                and not run.read_only
                and not branch.read_only
                and branch.status == "active",
            }

    def save_viewer_branch_selection_atomically(
        self,
        *,
        run_id: str,
        branch_id: str,
        expected_draft_version: int,
        revision_id: str,
        audit_event_id: str,
        expected_ranking_fingerprint: str | None = None,
        expected_initial_world_fingerprint: str | None = None,
        expected_simulation_fingerprint: str | None = None,
        expected_calendar_match_fingerprint: str | None = None,
        expected_calendar_sporting_fingerprint: str | None = None,
        expected_calendar_tour_fingerprint: str | None = None,
        expected_run_prospect_source_fingerprint: str | None = None,
        expected_saved_head_revision_id: str | None = None,
        expected_run_package_fingerprint: str | None = None,
        expected_run_tournament_lab_draft_fingerprint: str | None = None,
        expected_player_health_fingerprint: str | None = None,
    ) -> ViewerBranchSaveResult:
        """Commit one dirty draft as revision, audit, Viewer pointer, and clean draft."""
        from beta_engine.application.native_fork_runtime_service import is_native_fork, NativeForkRuntimeService
        if is_native_fork(self, run_id, branch_id):
            unsupported = [value for value in (expected_ranking_fingerprint, expected_initial_world_fingerprint, expected_simulation_fingerprint, expected_calendar_match_fingerprint, expected_calendar_sporting_fingerprint, expected_run_prospect_source_fingerprint, expected_run_package_fingerprint, expected_run_tournament_lab_draft_fingerprint, expected_player_health_fingerprint) if value is not None]
            if unsupported:
                raise WorkingDraftConflictError("Use the complete native fork Tour Save")
            try:
                return NativeForkRuntimeService(self).save(run_id=run_id, branch_id=branch_id,
                    expected_draft_version=expected_draft_version, expected_calendar_tour_fingerprint=expected_calendar_tour_fingerprint,
                    revision_id=revision_id, audit_event_id=audit_event_id,
                    expected_saved_head_revision_id=expected_saved_head_revision_id)
            except ValueError as exc:
                raise WorkingDraftConflictError(str(exc)) from exc

        component_only = any(
            fingerprint is not None
            for fingerprint in (
                expected_ranking_fingerprint,
                expected_initial_world_fingerprint,
                expected_simulation_fingerprint,
                expected_calendar_match_fingerprint,
                expected_calendar_sporting_fingerprint,
                expected_calendar_tour_fingerprint,
                expected_run_prospect_source_fingerprint,
                expected_run_package_fingerprint,
                expected_run_tournament_lab_draft_fingerprint,
                expected_player_health_fingerprint,
            )
        )
        ranking_only = expected_ranking_fingerprint is not None
        if ranking_only:
            revision_kind = "ranking_preparation"
        elif expected_initial_world_fingerprint is not None:
            revision_kind = "initial_world"
        elif expected_simulation_fingerprint is not None:
            revision_kind = "authoritative_simulation"
        elif expected_calendar_tour_fingerprint is not None:
            revision_kind = "calendar_tour_authority"
        elif expected_calendar_sporting_fingerprint is not None:
            revision_kind = "calendar_sporting_checkpoint"
        elif expected_calendar_match_fingerprint is not None:
            revision_kind = "calendar_standalone_match"
        elif expected_run_prospect_source_fingerprint is not None:
            revision_kind = "run_prospect_source"
        elif expected_run_package_fingerprint is not None:
            revision_kind = "run_package_state"
        elif expected_run_tournament_lab_draft_fingerprint is not None:
            revision_kind = "tournament_lab_run_draft"
        elif expected_player_health_fingerprint is not None:
            revision_kind = "player_health_state"
        else:
            revision_kind = VIEWER_BRANCH_SELECTION_SAVED_REVISION_KIND
        previous_current_viewer_id = ""
        target_viewer_id = ""
        verified_native_save_receipt = None
        verified_native_save_draft = None
        verified_native_save_signature = None
        global_append_before = None
        global_append_ancestors = ()
        committed_global_append = None
        origin_value_projections = {}
        try:
            with self._session_factory.begin() as session:
                session.execute(text("BEGIN IMMEDIATE"))
                from beta_engine.infrastructure.db.native_fork_runtime_state import (
                    actual_dependency_signature,
                    actual_saved_revision_reference,
                    has_actual_dependency_proof,
                    native_read_proof_scope,
                )

                # The draft and the append's old graph are read from the same
                # locked SQLite snapshot. Keep the already authenticated rows
                # and their digests through that second check, then release
                # the historical payloads before capturing and writing the new one.
                is_tour_save = expected_calendar_tour_fingerprint is not None
                read_scope = native_read_proof_scope() if is_tour_save else nullcontext()
                with read_scope:
                    draft, state = self._viewer_branch_working_draft_in_session(
                        session=session, run_id=run_id, branch_id=branch_id,
                        include_revision_state=True,
                    )
                    old_payload = state.saved_revision.payload
                    if (
                        is_tour_save
                        and 'native_branch_closures' not in old_payload.get('run', {})
                        and old_payload.get('content', {}).get('calendar_tour_authority', {})
                        .get('state', {}).get('schema_version') == 'calendar_tour_authority.v5'
                    ):
                        actual = actual_dependency_signature(session,
                            session.get(BranchSavedRevisionModel, state.saved_head_revision_id), repository=self)
                        if has_actual_dependency_proof(self, actual, run_id=run_id, branch_id=branch_id):
                            global_append_before = actual
                            own = []
                            cursor = state.saved_head_revision_id
                            while cursor:
                                reference = actual_saved_revision_reference(session, run_id, cursor)
                                if reference is None or reference[1:3] != (run_id, branch_id):
                                    break
                                if cursor in own:
                                    raise WorkingDraftConflictError('Global Save ancestry contains a cycle')
                                own.append(cursor)
                                cursor = reference[4]
                            global_append_ancestors = tuple(own)
                run = session.get(RunContainerModel, run_id)
                branch = session.get(RunBranchModel, branch_id)
                if run.read_only or branch.read_only:
                    raise WorkingDraftConflictError(
                        "Working Draft cannot be saved from a read-only Run or Branch"
                    )
                if branch.status != "active":
                    raise WorkingDraftConflictError(
                        "Working Draft can be saved only from an active Branch"
                    )
                if expected_draft_version != draft.draft_version:
                    raise WorkingDraftVersionConflictError(
                        f"expected draft version {expected_draft_version}, "
                        f"found {draft.draft_version}"
                    )
                if (
                    expected_run_prospect_source_fingerprint is not None
                    and expected_saved_head_revision_id is not None
                    and expected_saved_head_revision_id != state.saved_head_revision_id
                ):
                    raise WorkingDraftConflictError(
                        "Reviewed prospect source Saved HEAD changed"
                    )
                staged_component_dirty = (
                    (
                        expected_run_package_fingerprint is not None
                        or expected_run_tournament_lab_draft_fingerprint is not None
                        or expected_player_health_fingerprint is not None
                    )
                    and draft.status == DIRTY_WORKING_DRAFT_STATUS
                )
                if component_only and draft.status != CLEAN_WORKING_DRAFT_STATUS and not staged_component_dirty:
                    raise WorkingDraftConflictError(
                        "Resolve the pending Working Draft before saving a component separately"
                    )
                if not component_only and not draft.can_save:
                    raise WorkingDraftConflictError(
                        "Working Draft is clean and has nothing to save"
                    )
                target_viewer_id = (
                    draft.current_viewer_branch_id
                    if component_only
                    else draft.proposed_viewer_branch_id
                )
                target = session.get(RunBranchModel, target_viewer_id)
                if target is None or target.run_id != run_id:
                    raise WorkingDraftConflictError(
                        "pending Viewer Branch is missing or belongs to another Run"
                    )
                if target.status != "active":
                    raise WorkingDraftConflictError(
                        "pending Viewer Branch is not active"
                    )
                if session.get(BranchSavedRevisionModel, revision_id) is not None:
                    raise WorkingDraftIdentityConflictError(
                        f"revision_id {revision_id!r} is already in use"
                    )
                if (
                    session.get(BranchRevisionAuditEventModel, audit_event_id)
                    is not None
                ):
                    raise WorkingDraftIdentityConflictError(
                        f"audit_event_id {audit_event_id!r} is already in use"
                    )

                try:
                    saved_viewer_id = saved_viewer_branch_id(
                        state.saved_revision.payload
                    )
                    parsed_target_id = (
                        target_viewer_id
                        if component_only
                        else viewer_branch_id_from_changes(
                            [
                                change
                                for change in state.working_draft.changes
                                if not (
                                    isinstance(change, dict)
                                    and change.get("kind")
                                    in {
                                        "run_package_state",
                                        "run_tournament_lab_drafts",
                                        "player_health_state",
                                    }
                                )
                            ]
                        )
                    )
                except (BranchRevisionStateConflictError, ValueError) as exc:
                    raise WorkingDraftConflictError(str(exc)) from exc
                if parsed_target_id != target_viewer_id:
                    raise WorkingDraftConflictError(
                        "pending Viewer Branch is inconsistent"
                    )
                if expected_run_tournament_lab_draft_fingerprint is not None:
                    lab_changes = state.working_draft.changes
                    if (
                        len(lab_changes) != 1
                        or not isinstance(lab_changes[0], dict)
                        or lab_changes[0].get("kind") != "run_tournament_lab_drafts"
                        or lab_changes[0].get("fingerprint")
                        != expected_run_tournament_lab_draft_fingerprint
                    ):
                        raise WorkingDraftConflictError(
                            "Tournament Lab Run draft Working Draft evidence is inconsistent"
                        )
                if expected_player_health_fingerprint is not None:
                    health_changes = state.working_draft.changes
                    if (
                        not health_changes
                        or any(
                            not isinstance(change, dict)
                            or change.get("kind") != "player_health_state"
                            for change in health_changes
                        )
                        or health_changes[-1].get("fingerprint")
                        != expected_player_health_fingerprint
                    ):
                        raise WorkingDraftConflictError(
                            "Player Health Working Draft evidence is inconsistent"
                        )
                if not component_only and saved_viewer_id == target_viewer_id:
                    raise WorkingDraftConflictError(
                        "Working Draft contains no effective Viewer Branch change"
                    )

                from beta_engine.infrastructure.db.calendar_sporting_checkpoint import (
                    COMPONENT_KEY as CALENDAR_SPORTING_COMPONENT_KEY,
                    read_checkpoint_for_save,
                )

                base_payload = state.saved_revision.payload
                base_content = base_payload["content"]
                previous_checkpoint = base_content.get(CALENDAR_SPORTING_COMPONENT_KEY)
                signed_parent_checkpoint = None
                if (
                    isinstance(previous_checkpoint, dict)
                    and isinstance(previous_checkpoint.get("state"), dict)
                    and previous_checkpoint["state"].get("schema_version") == "calendar_sporting_checkpoint.v13"
                ):
                    # The transaction already authenticated this parent. Do
                    # not deep-copy its largest component only to replace it
                    # or independently confirm the same immutable value below.
                    signed_parent_checkpoint = previous_checkpoint
                    base_payload = {
                        **base_payload,
                        "content": {
                            key: value for key, value in base_content.items()
                            if key != CALENDAR_SPORTING_COMPONENT_KEY
                        },
                    }
                payload = viewer_branch_saved_revision_payload(
                    base_payload=base_payload,
                    _stored_json_copy=True,
                    run_id=run_id,
                    display_name=run.display_name or run_id,
                    run_status=run.status,
                    timeline_start_season=run.timeline_start_season,
                    timeline_end_season=run.timeline_end_season,
                    branch_id=branch_id,
                    branch_display_name=branch.display_name,
                    branch_status=branch.status,
                    forked_from_branch_id=branch.forked_from_branch_id,
                    forked_from_saved_revision_id=(
                        branch.forked_from_saved_revision_id
                    ),
                    viewer_branch_id=target_viewer_id,
                )
                try:
                    capture_saved_ranking_component(
                        session, payload, run_id=run_id, branch_id=branch_id
                    )
                except ValueError as exc:
                    raise WorkingDraftConflictError(
                        f"Cannot save complete ranking preparation: {exc}"
                    ) from exc
                capture_saved_initial_world(
                    session, payload, run_id=run_id, branch_id=branch_id
                )
                capture_saved_run_package_state(
                    session, payload, run_id=run_id, branch_id=branch_id
                )
                capture_saved_run_tournament_lab_drafts(
                    session, payload, run_id=run_id, branch_id=branch_id
                )
                capture_saved_lifecycle(
                    session, payload, run_id=run_id, branch_id=branch_id
                )
                capture_saved_health(
                    session, payload, run_id=run_id, branch_id=branch_id
                )
                capture_saved_run_entry_decision_slots(
                    session, payload, run_id=run_id, branch_id=branch_id
                )
                capture_saved_application_validation_slots(
                    session, payload, run_id=run_id, branch_id=branch_id
                )
                capture_saved_application_submissions(
                    session, payload, run_id=run_id, branch_id=branch_id
                )
                capture_saved_definitive_wild_card_assignments(
                    session, payload, run_id=run_id, branch_id=branch_id
                )
                capture_saved_tour_entry_triggers(
                    session, payload, run_id=run_id, branch_id=branch_id
                )
                capture_saved_sporting(
                    session, payload, run_id=run_id, branch_id=branch_id
                )
                capture_saved_run_prospect_source(
                    session, payload, run_id=run_id, branch_id=branch_id,
                    allow_append=expected_run_prospect_source_fingerprint is not None,
                )
                capture_saved_simulation_slots(
                    session, payload, run_id=run_id, branch_id=branch_id
                )
                checkpoint_read = read_checkpoint_for_save(
                    session, run_id=run_id, branch_id=branch_id, repository=self,
                )
                verify_coupled_calendar = (
                    expected_calendar_tour_fingerprint is not None
                    or (
                        checkpoint_read is not None
                        and checkpoint_read.state.schema_version
                        in {"calendar_sporting_checkpoint.v11", "calendar_sporting_checkpoint.v12", "calendar_sporting_checkpoint.v13"}
                    )
                )
                if verify_coupled_calendar:
                    from beta_engine.infrastructure.db.calendar_tour import (
                        borrow_origin_projection_values,
                    )

                    # Immutable decode values only, in this Save's own map.
                    # Each lookup still hashes every actual source-row byte;
                    # capture and the staged/installed physical gates below
                    # independently authenticate owners, topology and history.
                    borrow_origin_projection_values(self, origin_value_projections)
                from beta_engine.infrastructure.db.calendar_tour import decode_authenticated_tour
                # This exact predecessor passed the physical lineage gate in
                # the current Save transaction. Only NEW origins need another
                # source fold; the captured successor still gets full replay.
                authenticated_tour = decode_authenticated_tour(
                    state.saved_revision.payload, run_id=run_id, branch_id=branch_id,
                )
                captured_sources = capture_saved_calendar_match(
                    session, payload, run_id=run_id, branch_id=branch_id,
                    _defer_full_verification=verify_coupled_calendar,
                    _authenticated_tour_prefix=authenticated_tour,
                    _repository=self,
                    _captured_checkpoint=checkpoint_read,
                    _origin_cache=origin_value_projections.get('_global_origin_inputs'),
                    _signed_parent_checkpoint=signed_parent_checkpoint,
                )
                canonical_payload_json = None
                if verify_coupled_calendar:
                    # A native Tour Save captures every actual live row first.
                    # Its COMPLETE source math must either replay now or match
                    # the exact complete payload independently replayed by the
                    # mandatory post-command context. That fold authenticates
                    # MatchEngine events, 57-attribute population checkpoints,
                    # Official ranking transitions, lifecycle/Entry history and
                    # source fingerprints. Pre-play Saved origins were checked
                    # by capture_tour. Failure rolls back the entire Save.
                    from beta_engine.infrastructure.db.calendar_standalone_match_state import (
                        decode_prevalidated_calendar_sources,
                    )
                    from beta_engine.infrastructure.db.native_fork_source_projection import (
                        decoded_global_tour_source,
                    )
                    # The existing Saved HEAD was fully authenticated by
                    # _viewer_branch_working_draft_in_session inside THIS
                    # transaction. Its exact sporting source is now a trusted
                    # prefix; every NEW event must have been independently
                    # replayed and the full successor compared byte-for-byte.
                    # The command's mandatory post-write context independently
                    # replayed this EXACT complete live payload already. A Save
                    # captures every actual live component again and authenticates
                    # its physical Saved sources above/below; only identical
                    # mathematical input may reuse that completed math proof.
                    proof_key, reusable_json = _working_proof_and_saved_json(
                        state.saved_head_revision_id, payload,
                    )
                    with self._revision_validation_lock:
                        replayed = proof_key in getattr(self, '_global_working_proofs', {})
                    if replayed:
                        canonical_payload_json = reusable_json
                    del reusable_json
                    if not replayed:
                        _saved_evidence, signed_prefix, _saved_tour = decoded_global_tour_source(
                            self, state.saved_revision,
                            lambda source: decode_prevalidated_calendar_sources(
                                source.payload, run_id=run_id, branch_id=branch_id,
                            ),
                        )
                        load_saved_calendar_sources(
                            payload, run_id=run_id, branch_id=branch_id,
                            _verified_saved_prefix=signed_prefix,
                            _verified_global_prefix=(signed_prefix, _saved_tour, state.saved_revision.payload),
                        )
                summary = viewer_branch_saved_revision_change_summary(
                    previous_viewer_branch_id=saved_viewer_id,
                    viewer_branch_id=target_viewer_id,
                )
                if ranking_only:
                    component = payload["content"].get(RANKING_COMPONENT_KEY)
                    if (
                        component is None
                        or component["fingerprint"] != expected_ranking_fingerprint
                    ):
                        raise WorkingDraftConflictError(
                            "Ranking preparation changed since preview"
                        )
                    previous_component = state.saved_revision.payload["content"].get(
                        RANKING_COMPONENT_KEY
                    )
                    if previous_component == component:
                        raise WorkingDraftConflictError(
                            "Ranking preparation is already saved"
                        )
                    summary = {
                        "kind": "ranking_preparation",
                        "summary": "Saved ranking preparation",
                        "ranking_fingerprint": component["fingerprint"],
                    }
                elif expected_initial_world_fingerprint is not None:
                    component = payload["content"].get(INITIAL_WORLD_COMPONENT_KEY)
                    if (
                        component is None
                        or component["fingerprint"]
                        != expected_initial_world_fingerprint
                    ):
                        raise WorkingDraftConflictError(
                            "Initial world changed since preview"
                        )
                    if (
                        state.saved_revision.payload["content"].get(
                            INITIAL_WORLD_COMPONENT_KEY
                        )
                        == component
                    ):
                        raise WorkingDraftConflictError(
                            "Initial world is already saved"
                        )
                    summary = {
                        "kind": "initial_world",
                        "summary": "Saved initial world",
                        "initial_world_fingerprint": component["fingerprint"],
                    }
                elif expected_simulation_fingerprint is not None:
                    component = payload["content"].get(SIMULATION_SLOT_COMPONENT_KEY)
                    if (
                        component is None
                        or component["fingerprint"] != expected_simulation_fingerprint
                    ):
                        raise WorkingDraftConflictError(
                            "Simulation state changed since preview"
                        )
                    if (
                        state.saved_revision.payload["content"].get(
                            SIMULATION_SLOT_COMPONENT_KEY
                        )
                        == component
                    ):
                        raise WorkingDraftConflictError(
                            "Simulation state is already saved"
                        )
                    summary = {
                        "kind": "authoritative_simulation",
                        "summary": "Saved authoritative simulation state",
                        "simulation_fingerprint": component["fingerprint"],
                    }
                elif expected_calendar_tour_fingerprint is not None:
                    component = payload["content"].get("calendar_tour_authority")
                    if component is None or component["fingerprint"] != expected_calendar_tour_fingerprint:
                        raise WorkingDraftConflictError("Tour authority changed since Save review")
                    if state.saved_revision.payload["content"].get("calendar_tour_authority") == component:
                        raise WorkingDraftConflictError("Tour authority is already saved")
                    summary = {"kind":"calendar_tour_authority", "summary":"Saved configured Tour, sporting state and Official ranking", "tour_fingerprint":component["fingerprint"]}
                elif expected_calendar_sporting_fingerprint is not None:
                    component = payload["content"].get("calendar_player_sporting_checkpoint")
                    if component is None or component["fingerprint"] != expected_calendar_sporting_fingerprint:
                        raise WorkingDraftConflictError("Population sporting checkpoint changed since Save review")
                    if state.saved_revision.payload["content"].get("calendar_player_sporting_checkpoint") == component:
                        raise WorkingDraftConflictError("Population sporting checkpoint is already saved")
                    summary = {
                        "kind": "calendar_sporting_checkpoint", "summary": "Saved continued calendar sporting state and played matches",
                        "population_sporting_checkpoint_fingerprint": component["fingerprint"],
                        "continuation_match_count": len(component["state"].get("continuations", [])) + sum(e.get("schema_version", "").startswith("calendar_continuation_match.") for e in component["state"].get("week_events", [])),
                        "sporting_week_advance_count": sum(e.get("schema_version") in {"calendar_sporting_week_advance.v1", "calendar_sporting_week_advance.v4"} for e in component["state"].get("week_events", [])),
                    }
                elif expected_calendar_match_fingerprint is not None:
                    component = payload["content"].get(CALENDAR_MATCH_COMPONENT_KEY)
                    if (
                        component is None
                        or component["fingerprint"] != expected_calendar_match_fingerprint
                    ):
                        raise WorkingDraftConflictError(
                            "Calendar match changed since Save preview"
                        )
                    if state.saved_revision.payload["content"].get(
                        CALENDAR_MATCH_COMPONENT_KEY
                    ) == component:
                        raise WorkingDraftConflictError("Calendar match is already saved")
                    summary = {
                        "kind": "calendar_standalone_match",
                        "summary": "Saved played Run-calendar MatchEngine result",
                        "calendar_match_fingerprint": component["fingerprint"],
                    }
                    sporting_checkpoint = payload["content"].get("calendar_player_sporting_checkpoint")
                    if sporting_checkpoint is not None:
                        summary["population_sporting_checkpoint_fingerprint"] = sporting_checkpoint["fingerprint"]
                elif expected_run_prospect_source_fingerprint is not None:
                    component = payload["content"].get(
                        RUN_PROSPECT_SOURCE_COMPONENT_KEY
                    )
                    live_source = capture_run_prospect_source_snapshot(
                        session, run_id=run_id,
                    )
                    if (
                        component is None or live_source is None
                        or live_source.fingerprint != expected_run_prospect_source_fingerprint
                    ):
                        raise WorkingDraftConflictError(
                            "Run prospect source changed since preview"
                        )
                    if (
                        state.saved_revision.payload["content"].get(
                            RUN_PROSPECT_SOURCE_COMPONENT_KEY
                        )
                        == component
                    ):
                        raise WorkingDraftConflictError(
                            "Run prospect source is already saved"
                        )
                    summary = {
                        "kind": "run_prospect_source",
                        "summary": "Saved Run prospect source",
                        "run_prospect_source_fingerprint": component["fingerprint"],
                        "prospect_count": len(live_source.records),
                    }
                elif expected_run_package_fingerprint is not None:
                    component = payload["content"].get(RUN_PACKAGE_COMPONENT_KEY)
                    if component is None or component["fingerprint"] != expected_run_package_fingerprint:
                        raise WorkingDraftConflictError("Run Package state changed since preview")
                    if state.saved_revision.payload["content"].get(RUN_PACKAGE_COMPONENT_KEY) == component:
                        raise WorkingDraftConflictError("Run Package state is already saved")
                    summary = {"kind": "run_package_state", "summary": "Saved Run Package state",
                               "run_package_fingerprint": component["fingerprint"]}
                elif expected_run_tournament_lab_draft_fingerprint is not None:
                    component = payload["content"].get(RUN_TOURNAMENT_LAB_DRAFT_COMPONENT_KEY)
                    if (
                        component is None
                        or component["fingerprint"] != expected_run_tournament_lab_draft_fingerprint
                    ):
                        raise WorkingDraftConflictError(
                            "Tournament Lab Run draft state changed since preview"
                        )
                    if (
                        state.saved_revision.payload["content"].get(
                            RUN_TOURNAMENT_LAB_DRAFT_COMPONENT_KEY
                        )
                        == component
                    ):
                        raise WorkingDraftConflictError(
                            "Tournament Lab Run draft state is already saved"
                        )
                    summary = {
                        "kind": "tournament_lab_run_draft",
                        "summary": "Saved reviewed Tournament Lab Run draft",
                        "tournament_lab_run_draft_fingerprint": component["fingerprint"],
                    }
                elif expected_player_health_fingerprint is not None:
                    component = payload["content"].get(PLAYER_HEALTH_COMPONENT_KEY)
                    if (
                        component is None
                        or component["fingerprint"] != expected_player_health_fingerprint
                    ):
                        raise WorkingDraftConflictError(
                            "Player Health state changed since preview"
                        )
                    if (
                        state.saved_revision.payload["content"].get(
                            PLAYER_HEALTH_COMPONENT_KEY
                        )
                        == component
                    ):
                        raise WorkingDraftConflictError(
                            "Player Health state is already saved"
                        )
                    summary = {
                        "kind": "player_health_state",
                        "summary": "Saved reviewed Admin Player Health state",
                        "player_health_fingerprint": component["fingerprint"],
                    }
                sequence = state.saved_revision.sequence + 1
                if 'native_branch_closures' in payload.get('run', {}):
                    global_append_before = None
                # Canonicalize the new body once. The old hash builder encoded
                # the complete multi-MB payload inside the envelope, then
                # _to_json(payload) encoded the same body again for the row.
                # Independent post-insert checks below still parse/hash the
                # actual flushed bytes; no historical proof is weakened.
                if canonical_payload_json is None:
                    canonical_payload_json = _to_json(payload)
                canonical_change_summary_json = _to_json(summary)
                content_hash = _saved_revision_content_hash_from_new_canonical_parts(
                    revision_id=revision_id,
                    run_id=run_id,
                    branch_id=branch_id,
                    sequence=sequence,
                    parent_revision_id=state.saved_revision.revision_id,
                    kind=revision_kind,
                    payload_schema_version=RUN_SAVED_REVISION_PAYLOAD_SCHEMA_VERSION,
                    payload_json=canonical_payload_json,
                    change_summary_json=canonical_change_summary_json,
                )
                previous_current_viewer_id = (run.official_branch_id or "").strip()
                if not previous_current_viewer_id:
                    raise WorkingDraftConflictError("Run has no current Viewer Branch")

                claimed = session.execute(
                    update(BranchWorkingDraftModel)
                    .where(
                        BranchWorkingDraftModel.draft_id == draft.draft_id,
                        BranchWorkingDraftModel.draft_version == expected_draft_version,
                    )
                    .values(
                        base_revision_id=revision_id,
                        status=CLEAN_WORKING_DRAFT_STATUS,
                        change_count=0,
                        draft_version=expected_draft_version + 1,
                        draft_schema_version=RUN_WORKING_DRAFT_SCHEMA_VERSION,
                        changes_json="[]",
                        updated_at=func.current_timestamp(),
                    )
                )
                if claimed.rowcount != 1:
                    raise WorkingDraftVersionConflictError(
                        "Working Draft changed concurrently"
                    )

                session.add(
                    BranchSavedRevisionModel(
                        revision_id=revision_id,
                        run_id=run_id,
                        branch_id=branch_id,
                        sequence=sequence,
                        parent_revision_id=state.saved_revision.revision_id,
                        kind=revision_kind,
                        payload_schema_version=(
                            RUN_SAVED_REVISION_PAYLOAD_SCHEMA_VERSION
                        ),
                        content_hash_algorithm=CONTENT_HASH_ALGORITHM,
                        content_hash=content_hash,
                        payload_json=canonical_payload_json,
                        change_summary_json=canonical_change_summary_json,
                    )
                )
                # For a verified global append, keep the old HEAD installed
                # until the new actual row passes physical source gates. Its
                # unchanged ancestors retain their real proofs during that
                # verification. No transient state escapes this transaction.
                if global_append_before is None:
                    branch.saved_head_revision_id = revision_id
                run.official_branch_id = target_viewer_id
                session.add(
                    BranchRevisionAuditEventModel(
                        audit_event_id=audit_event_id,
                        run_id=run_id,
                        branch_id=branch_id,
                        saved_revision_id=revision_id,
                        event_kind=SAVED_REVISION_AUDIT_EVENT_KIND,
                        payload_json=_to_json(
                            {
                                "base_saved_revision_id": (
                                    state.saved_revision.revision_id
                                ),
                                "draft_id": draft.draft_id,
                                "saved_draft_version": expected_draft_version,
                                "previous_viewer_branch_id": (
                                    previous_current_viewer_id
                                ),
                                "viewer_branch_id": target_viewer_id,
                            }
                        ),
                    )
                )
                session.flush()
                if expected_calendar_tour_fingerprint is not None:
                    # This exact just-inserted Signed payload was fully
                    # authenticated above BEFORE committing. Build the Save
                    # receipt from the flushed SQL row rather than re-running
                    # the same expensive entire sporting/lifecycle replay
                    # immediately after commit. Normal independent history,
                    # Viewer and restore reads still perform full validation.
                    new_row = session.get(
                        BranchSavedRevisionModel, revision_id, populate_existing=True,
                    )
                    # The hash for this exact canonical encoding was computed
                    # earlier in this transaction. Compare the actual flushed
                    # bytes as well as the hash and every envelope field below.
                    # This rejects even equivalent JSON with different bytes
                    # without serializing the entire decoded history again.
                    if (
                        new_row is None
                        or new_row.payload_json != canonical_payload_json
                        or new_row.change_summary_json != canonical_change_summary_json
                    ):
                        raise WorkingDraftConflictError(
                            "Native Tour Save receipt has inconsistent immutable revision bytes"
                        )
                    verified_native_save_receipt = self._to_branch_saved_revision(
                        new_row, validate_components=False
                    )
                    saved_run = verified_native_save_receipt.payload.get("run")
                    saved_branch = verified_native_save_receipt.payload.get("branch")
                    if (
                        verified_native_save_receipt.content_hash_algorithm
                        != CONTENT_HASH_ALGORITHM
                        or verified_native_save_receipt.revision_id != revision_id
                        or verified_native_save_receipt.content_hash != content_hash
                        or verified_native_save_receipt.payload != payload
                        or verified_native_save_receipt.change_summary != summary
                        or verified_native_save_receipt.sequence != sequence
                        or verified_native_save_receipt.parent_revision_id != state.saved_head_revision_id
                        or verified_native_save_receipt.kind != revision_kind
                        or verified_native_save_receipt.payload_schema_version != RUN_SAVED_REVISION_PAYLOAD_SCHEMA_VERSION
                        or (verified_native_save_receipt.run_id,
                            verified_native_save_receipt.branch_id)
                        != (run_id, branch_id)
                        or not isinstance(saved_run, dict)
                        or saved_run.get("run_id") != run_id
                        or not isinstance(saved_branch, dict)
                        or saved_branch.get("branch_id") != branch_id
                        or verified_native_save_receipt.sequence < 1
                        or not verified_native_save_receipt.kind.strip()
                    ):
                        raise WorkingDraftConflictError(
                            "Native Tour Save receipt has inconsistent immutable revision bytes"
                        )
                    # The coupled sporting/Tour sources above have already
                    # passed the complete verifier. Authenticate the remaining
                    # components checked by _to_branch_saved_revision as well,
                    # so this exact row earns the same existing proof only IF
                    # the surrounding transaction commits successfully.
                    load_saved_ranking_component(
                        verified_native_save_receipt.payload,
                        run_id=run_id, branch_id=branch_id,
                    )
                    load_saved_run_package_state(
                        verified_native_save_receipt.payload,
                        run_id=run_id, branch_id=branch_id,
                    )
                    if global_append_before is not None:
                        from beta_engine.infrastructure.db.native_fork_runtime_state import (
                            assert_global_save_append,
                            install_verified_global_save_head,
                            snapshot_proofs,
                        )
                        from beta_engine.infrastructure.db.calendar_global_slot_origins import verify_saved_global_origins
                        from beta_engine.infrastructure.db.calendar_terminal_results import verify_saved_terminal_results
                        from beta_engine.application.native_full_simulation_closure import verify_saved_native_closure

                        with native_read_proof_scope():
                            staged = actual_dependency_signature(session, new_row, repository=self)
                            staged_proofs = snapshot_proofs(session)
                            assert_global_save_append(global_append_before, staged,
                                run_id=run_id, branch_id=branch_id, revision_id=revision_id, installed=False)
                            # The new components passed complete mathematical
                            # replay above. These are the independent actual-row
                            # origin/terminal/closure gates, BEFORE installing it.
                            verify_saved_global_origins(self, session, verified_native_save_receipt,
                                sporting_component_proofs=origin_value_projections,
                                _validated_value_signature=_saved_revision_validation_signature(new_row),
                                _reuse_actual_payload=True)
                            verify_saved_terminal_results(self, session, verified_native_save_receipt)
                            verify_saved_native_closure(self, session, verified_native_save_receipt)
                            installed = install_verified_global_save_head(
                                session, branch, new_row, staged, staged_proofs, repository=self,
                            )
                            if installed[1] != staged[1]:
                                raise WorkingDraftConflictError("Installing the Saved HEAD changed verified revision data")
                            eligible = assert_global_save_append(global_append_before, installed,
                                run_id=run_id, branch_id=branch_id, revision_id=revision_id, installed=True)
                            ancestors = (*global_append_ancestors, revision_id)
                            if not set(ancestors) <= set(eligible):
                                raise WorkingDraftConflictError('Global Save lost authenticated own ancestry')
                            committed_global_append = installed, ancestors
                    verified_native_save_signature = _saved_revision_validation_signature(new_row)
                    if committed_global_append is not None:
                        # The flushed head and every dependency passed the
                        # physical gates above. Read the flushed Working Draft
                        # and Viewer selection in that same transaction so an
                        # inconsistent receipt rolls the Save back. Capture
                        # no intermediate ORM values left over from the write.
                        session.expire_all()
                        verified_native_save_draft = self._viewer_branch_working_draft_in_session(
                            session=session, run_id=run_id, branch_id=branch_id,
                            _verified_head=verified_native_save_receipt,
                        )
                        if (
                            verified_native_save_draft.draft_id != draft.draft_id
                            or verified_native_save_draft.draft_version != expected_draft_version + 1
                            or verified_native_save_draft.status != CLEAN_WORKING_DRAFT_STATUS
                            or verified_native_save_draft.current_viewer_branch_id != target_viewer_id
                            or verified_native_save_draft.saved_viewer_branch_id != target_viewer_id
                        ):
                            raise WorkingDraftConflictError("Native Tour Save draft receipt could not be verified")
        except IntegrityError as exc:
            raise WorkingDraftIdentityConflictError(
                "generated Saved Revision or audit event identity collided"
            ) from exc

        if verified_native_save_signature is not None:
            # This is AFTER successful transaction exit, never a rolled-back
            # or merely staged row. Later independent history and Viewer
            # reads still verify actual stored bytes, ancestry, and owner.
            self._remember_validated_revision(
                verified_native_save_signature, verified_native_save_receipt,
            )
        if committed_global_append is not None:
            from beta_engine.infrastructure.db.native_fork_runtime_state import remember_committed_global_append

            remember_committed_global_append(self, *committed_global_append,
                run_id=run_id, branch_id=branch_id)
            # These exact models were strictly captured from actual live rows,
            # their complete payload passed math and physical origin gates, and
            # the inserted row matched it before successful commit. Transfer
            # these private models to the decode cache. The receipt holds the
            # separate JSON payload and independent readers still verify and copy.
            from beta_engine.infrastructure.db.native_fork_source_projection import remember_committed_global_sources
            remember_committed_global_sources(
                self, verified_native_save_receipt, captured_sources, _take_ownership=True,
                # The exact canonical text this Save hashed and inserted, which
                # equalled the flushed row and decodes to the receipt payload.
                # Only an oversize decision uses it; never a key or a proof.
                _payload_text=canonical_payload_json,
            )
            # Publish only immutable JSON values after the complete Save
            # transaction succeeds. No typed source/math proofs survive it.
            from beta_engine.infrastructure.db.calendar_tour import (
                retain_origin_projection_values,
            )
            retain_origin_projection_values(self, origin_value_projections)
        revision = (
            verified_native_save_receipt
            if verified_native_save_receipt is not None
            else self.get_branch_saved_revision(revision_id=revision_id)
        )
        audit = self.get_branch_revision_audit_event(audit_event_id=audit_event_id)
        if revision is None or audit is None:  # pragma: no cover
            raise RuntimeError("saved revision result could not be reloaded")
        return ViewerBranchSaveResult(
            run_id=run_id,
            branch_id=branch_id,
            previous_viewer_branch_id=previous_current_viewer_id,
            viewer_branch_id=target_viewer_id,
            saved_revision=revision,
            working_draft=verified_native_save_draft or self.get_viewer_branch_working_draft(
                run_id=run_id, branch_id=branch_id
            ),
            audit_event=audit,
        )

    def get_viewer_official_run_context(
        self, *, product_run_id: str
    ) -> ViewerOfficialRunContext:
        """Resolve the saved Viewer Branch head without requiring legacy state."""
        return self.get_viewer_saved_revision_snapshot(
            product_run_id=product_run_id
        ).context

    def get_viewer_saved_revision_snapshot(
        self, *, product_run_id: str
    ) -> ViewerSavedRevisionSnapshot:
        """Resolve and validate the sole immutable source for Viewer reads."""
        with self._session_factory() as session:
            # Owner, selected HEAD and every physical dependency belong to one
            # SQLite snapshot. Autogenerated SQLAlchemy transactions alone do
            # not begin a SQLite read transaction on the supported drivers.
            session.execute(text("BEGIN"))
            container = session.get(RunContainerModel, product_run_id)
            if container is None:
                raise ViewerOfficialRunContextNotFoundError(
                    f"product run {product_run_id} was not found"
                )
            viewer_branch_id = (container.official_branch_id or "").strip()
            if not viewer_branch_id:
                raise ViewerOfficialRunContextConflictError(
                    "product run has no Viewer Branch"
                )
            branch = session.get(RunBranchModel, viewer_branch_id)
            if branch is None or branch.run_id != product_run_id:
                raise ViewerOfficialRunContextConflictError(
                    "Viewer Branch is missing or belongs to another product run"
                )
            revision_id = (branch.saved_head_revision_id or "").strip()
            if not revision_id:
                raise ViewerOfficialRunContextConflictError(
                    "Viewer Branch has no Saved Revision boundary"
                )
            model = session.get(BranchSavedRevisionModel, revision_id)
            if model is None:
                raise ViewerOfficialRunContextConflictError(
                    "Viewer Branch Saved Revision was not found"
                )
            try:
                lineage = self._validated_branch_revision_lineage_in_session(
                    session=session,
                    branch=branch,
                    payload_revision_ids=frozenset({revision_id}),
                )
                revision = lineage[0]
                if revision.revision_id != revision_id:
                    raise ValueError("Viewer Saved Revision head is incoherent")
                component_branch_id = revision.branch_id
                ranking = load_saved_ranking_component(
                    revision.payload,
                    run_id=product_run_id,
                    branch_id=component_branch_id,
                )
                simulation = load_saved_simulation_slot_component(
                    revision.payload,
                    run_id=product_run_id,
                    branch_id=component_branch_id,
                )
                wild_cards = load_saved_definitive_wild_card_assignments(
                    revision.payload,
                    run_id=product_run_id,
                    branch_id=component_branch_id,
                )
                run_package_state = load_saved_run_package_state(
                    revision.payload,
                    run_id=product_run_id,
                    branch_id=component_branch_id,
                )
            except (BranchRevisionStateConflictError, TypeError, ValueError) as exc:
                raise ViewerOfficialRunContextConflictError(str(exc)) from exc

            # Legacy fields remain nullable compatibility metadata only.  They
            # are never authority for the public clock or current event.
            state = session.get(BranchStateModel, viewer_branch_id)
            checkpoint = None
            if (
                state is not None
                and state.run_id == product_run_id
                and state.head_checkpoint_id
            ):
                candidate = session.get(BranchCheckpointModel, state.head_checkpoint_id)
                if candidate is not None and (
                    candidate.run_id,
                    candidate.branch_id,
                ) == (product_run_id, viewer_branch_id):
                    checkpoint = candidate
            saved_world = (
                ranking.authoritative_transition_state.get("world")
                if ranking is not None
                and ranking.authoritative_transition_state is not None
                else None
            )
            public_ordinal = (
                saved_world.get("current_ordinal")
                if isinstance(saved_world, dict)
                else None
            )
            from beta_engine.infrastructure.db.calendar_tour import decode_authenticated_tour
            # The exact payload just passed the complete physical lineage and
            # sporting replay gate. Decode its projection; never replay the
            # same matches again to obtain the public clock or response.
            native_tour = decode_authenticated_tour(
                revision.payload, run_id=product_run_id, branch_id=component_branch_id,
            )
            context = ViewerOfficialRunContext(
                product_run_id=container.run_id,
                product_run_display_name=container.display_name or container.run_id,
                product_run_status=container.status,
                product_run_storage_kind=container.storage_kind,
                product_run_read_only=bool(container.read_only),
                official_branch_id=branch.branch_id,
                official_branch_display_name=branch.display_name,
                official_branch_status=branch.status,
                official_branch_read_only=bool(branch.read_only),
                official_branch_seed=branch.branch_seed,
                saved_head_revision_id=revision.revision_id,
                legacy_simulation_run_id=(branch.legacy_simulation_run_id or "").strip()
                or None,
                head_checkpoint_id=checkpoint.checkpoint_id if checkpoint else None,
                head_checkpoint_kind=checkpoint.kind if checkpoint else None,
                current_season=(
                    native_tour.week.calendar.start_year+native_tour.week.season_index
                    if native_tour else
                    2000 + public_ordinal // 61
                    if isinstance(public_ordinal, int)
                    else None
                ),
                current_week=(
                    native_tour.week.week if native_tour else
                    public_ordinal % 61 + 1 if isinstance(public_ordinal, int) else None
                ),
                current_event_id=None,
                current_event_sequence=None,
            )
            return ViewerSavedRevisionSnapshot(
                context=context,
                revision=revision,
                ranking=ranking,
                simulation_slot_component=simulation,
                definitive_wild_cards=wild_cards,
                run_package_state=run_package_state,
                calendar_tour=native_tour,
            )

    def get_branch_execution_target(self, *, branch_id: str) -> BranchExecutionTarget:
        """Resolve a Branch to its existing legacy simulation execution namespace.

        The resolver is intentionally read-only.  It neither treats BranchState as
        simulation state nor changes any branch, checkpoint, or legacy-run record.
        ``active`` is the sole executable branch status currently produced by the
        branch foundation, so unknown/future status values fail closed.
        """
        with self._session_factory() as session:
            branch = session.get(RunBranchModel, branch_id)
            if branch is None:
                raise KeyError(f"run branch {branch_id} was not found")

            container = session.get(RunContainerModel, branch.run_id)
            if container is None:
                raise BranchExecutionTargetConflictError(
                    f"run branch {branch_id} references missing product run {branch.run_id}"
                )

            legacy_simulation_run_id = (branch.legacy_simulation_run_id or "").strip()
            if not legacy_simulation_run_id:
                raise BranchExecutionTargetConflictError(
                    f"run branch {branch_id} has no legacy simulation run binding"
                )
            if session.get(SimulationRunModel, legacy_simulation_run_id) is None:
                raise BranchExecutionTargetNotFoundError(
                    f"run branch {branch_id} references missing legacy simulation run {legacy_simulation_run_id}"
                )
            if branch.read_only:
                raise BranchExecutionTargetConflictError(
                    f"run branch {branch_id} is read-only and cannot execute simulation commands"
                )
            if branch.status != "active":
                raise BranchExecutionTargetConflictError(
                    f"run branch {branch_id} has non-executable status {branch.status!r}"
                )

            return BranchExecutionTarget(
                branch_id=branch.branch_id,
                product_run_id=container.run_id,
                legacy_simulation_run_id=legacy_simulation_run_id,
                branch_status=branch.status,
                branch_read_only=bool(branch.read_only),
                is_official=branch.branch_id == container.official_branch_id,
                display_name=branch.display_name,
                branch_seed=branch.branch_seed,
                head_checkpoint_id=branch.head_checkpoint_id,
            )

    @staticmethod
    def _clone_inventory_value(value: object) -> object:
        """Normalize durable values without relying on database row identity."""
        if isinstance(value, str) and (value.startswith("{") or value.startswith("[")):
            try:
                return json.loads(value)
            except json.JSONDecodeError:
                pass
        return value

    @classmethod
    def _clone_inventory_section(
        cls, *, name: str, models: list[object], copy_policy: str = "copy"
    ) -> LegacyRunCloneInventorySection:
        rows = [
            {
                column.name: cls._clone_inventory_value(getattr(model, column.name))
                for column in model.__table__.columns
                if column.name != "id"
            }
            for model in models
        ]
        # Sorting canonicalized rows makes the inventory independent of SQL row order.
        rows.sort(key=lambda row: _to_json(row))
        content_hash = hashlib.sha256(
            _to_json({"name": name, "rows": rows}).encode("utf-8")
        ).hexdigest()
        return LegacyRunCloneInventorySection(
            name=name,
            count=len(rows),
            content_hash=content_hash,
            copy_policy=copy_policy,
        )

    def inspect_legacy_run_clone_inventory(
        self,
        *,
        simulation_run_id: str,
        branch_id: str | None = None,
        checkpoint_id: str | None = None,
    ) -> LegacyRunClonePreflightResult:
        """Inspect, but never copy or mutate, a future legacy-run clone source.

        R4C0 deliberately treats checkpoints as readiness context only. Their
        existing payload limitations remain authoritative: no checkpoint is
        restored or claimed to be forkable by this inspection.
        """
        with self._session_factory() as session:
            simulation_run = session.get(SimulationRunModel, simulation_run_id)
            if simulation_run is None:
                raise UnsupportedCloneSourceError(
                    f"legacy simulation run {simulation_run_id} was not found"
                )

            mapping = session.get(LegacySimulationRunMappingModel, simulation_run_id)
            selected_branch = (
                session.get(RunBranchModel, branch_id) if branch_id else None
            )
            if selected_branch is None and branch_id is None:
                selected_branch = (
                    session.execute(
                        select(RunBranchModel)
                        .where(
                            RunBranchModel.legacy_simulation_run_id == simulation_run_id
                        )
                        .order_by(RunBranchModel.branch_id)
                    )
                    .scalars()
                    .first()
                )
            resolved_branch_id = (
                selected_branch.branch_id if selected_branch is not None else branch_id
            )
            product_run_id = (
                selected_branch.run_id
                if selected_branch is not None
                else (mapping.run_id if mapping is not None else None)
            )
            checkpoint = (
                session.get(BranchCheckpointModel, checkpoint_id)
                if checkpoint_id
                else None
            )

            scoped = lambda model: (
                session.execute(select(model).where(model.run_id == simulation_run_id))
                .scalars()
                .all()
            )
            sections = [
                self._clone_inventory_section(
                    name="simulation_run", models=[simulation_run]
                ),
                self._clone_inventory_section(
                    name="season_state", models=scoped(SeasonStateModel)
                ),
                self._clone_inventory_section(
                    name="completed_events", models=scoped(CompletedEventModel)
                ),
                self._clone_inventory_section(
                    name="completed_event_metadata",
                    models=scoped(CompletedEventMetadataModel),
                ),
                self._clone_inventory_section(
                    name="completed_tournament_inputs",
                    models=scoped(CompletedTournamentInputModel),
                ),
                self._clone_inventory_section(
                    name="ranking_snapshots", models=scoped(RankingSnapshotModel)
                ),
                self._clone_inventory_section(
                    name="race_snapshots", models=scoped(RaceSnapshotModel)
                ),
                self._clone_inventory_section(
                    name="finals_qualification", models=scoped(FinalsQualificationModel)
                ),
                self._clone_inventory_section(
                    name="finals_results", models=scoped(FinalsResultModel)
                ),
                self._clone_inventory_section(
                    name="admin_actions", models=scoped(AdminActionModel)
                ),
                self._clone_inventory_section(
                    name="season_rollovers", models=scoped(SeasonRolloverModel)
                ),
                self._clone_inventory_section(
                    name="player_season_transitions",
                    models=scoped(PlayerSeasonTransitionModel),
                ),
                self._clone_inventory_section(
                    name="next_season_players", models=scoped(NextSeasonPlayerModel)
                ),
                self._clone_inventory_section(
                    name="run_talent_plans", models=scoped(RunTalentPlanModel)
                ),
                self._clone_inventory_section(
                    name="run_talent_country_allocations",
                    models=scoped(RunTalentCountryAllocationModel),
                ),
                self._clone_inventory_section(
                    name="run_generated_player_provenance",
                    models=scoped(RunGeneratedPlayerProvenanceModel),
                ),
                self._clone_inventory_section(
                    name="run_prospects",
                    models=scoped(RunProspectModel),
                    copy_policy="unsupported",
                ),
            ]
            if product_run_id is not None:
                product_scoped = lambda model: (
                    session.execute(select(model).where(model.run_id == product_run_id))
                    .scalars()
                    .all()
                )
                sections.extend(
                    [
                        self._clone_inventory_section(
                            name="run_branches",
                            models=product_scoped(RunBranchModel),
                            copy_policy="excluded_metadata",
                        ),
                        self._clone_inventory_section(
                            name="branch_states",
                            models=product_scoped(BranchStateModel),
                            copy_policy="excluded_metadata",
                        ),
                        self._clone_inventory_section(
                            name="branch_checkpoints",
                            models=product_scoped(BranchCheckpointModel),
                            copy_policy="excluded_metadata",
                        ),
                    ]
                )
            else:
                for name in ("run_branches", "branch_states", "branch_checkpoints"):
                    sections.append(
                        self._clone_inventory_section(
                            name=name, models=[], copy_policy="excluded_metadata"
                        )
                    )

            state = session.get(SeasonStateModel, simulation_run_id)
            reasons: list[str] = []
            if state is None:
                reasons.append("season_state_missing")
            elif state.active_tournament_json not in (None, "", "null", "{}", "[]"):
                reasons.append("active_tournament_present")
            if branch_id is not None:
                if selected_branch is None:
                    reasons.append("source_branch_not_found")
                elif selected_branch.legacy_simulation_run_id != simulation_run_id:
                    reasons.append("source_branch_legacy_simulation_run_mismatch")
                elif (
                    product_run_id is not None
                    and selected_branch.run_id != product_run_id
                ):
                    reasons.append("source_branch_product_run_mismatch")
                elif mapping is not None and mapping.run_id != selected_branch.run_id:
                    reasons.append("source_branch_mapping_product_run_mismatch")
            if checkpoint_id is not None:
                if checkpoint is None:
                    reasons.append("source_checkpoint_not_found")
                else:
                    if checkpoint.kind not in {
                        BRANCH_CHECKPOINT_KIND_INITIAL,
                        BRANCH_CHECKPOINT_KIND_CURRENT_STATE_CAPTURE,
                    }:
                        reasons.append(
                            f"checkpoint_kind_{checkpoint.kind}_is_not_clone_safe_yet"
                        )
                    if product_run_id is None or checkpoint.run_id != product_run_id:
                        reasons.append("source_checkpoint_product_run_mismatch")
                    if branch_id is not None and (
                        selected_branch is None
                        or checkpoint.branch_id != selected_branch.branch_id
                    ):
                        reasons.append("source_checkpoint_branch_mismatch")
            prospects = next(
                section for section in sections if section.name == "run_prospects"
            )
            if prospects.count:
                reasons.append(
                    "run_prospects_are_legacy_run_scoped_and_not_clone_safe_yet"
                )

            checkpoint_kind = checkpoint.kind if checkpoint is not None else None
            inventory_fields = {
                "source_legacy_simulation_run_id": simulation_run_id,
                "source_product_run_id": product_run_id,
                "source_branch_id": resolved_branch_id,
                "source_checkpoint_id": checkpoint_id,
                "source_checkpoint_kind": checkpoint_kind,
                "season": state.season if state else simulation_run.season,
                "week": checkpoint.week if checkpoint else None,
                "next_event_index": state.next_event_index if state else None,
                "sections": tuple(sections),
            }
            inventory_hash_payload = {
                **inventory_fields,
                "sections": [section.__dict__ for section in sections],
            }
            inventory = LegacyRunCloneInventory(
                **inventory_fields,
                inventory_hash=hashlib.sha256(
                    _to_json(inventory_hash_payload).encode("utf-8")
                ).hexdigest(),
            )
            return LegacyRunClonePreflightResult(
                inventory=inventory,
                clone_safe=not reasons,
                unsupported_reasons=tuple(reasons),
            )

    @classmethod
    def _normalized_clone_content_hash(
        cls, *, session: Session, run_id: str, expected_clone_seed: int | None = None
    ) -> str:
        """Hash all cloned durable data after normalizing namespace/provenance."""
        models = (
            SimulationRunModel,
            SeasonStateModel,
            CompletedEventModel,
            CompletedEventMetadataModel,
            CompletedTournamentInputModel,
            RankingSnapshotModel,
            RaceSnapshotModel,
            FinalsQualificationModel,
            FinalsResultModel,
            AdminActionModel,
            SeasonRolloverModel,
            PlayerSeasonTransitionModel,
            NextSeasonPlayerModel,
            RunTalentPlanModel,
            RunTalentCountryAllocationModel,
            RunGeneratedPlayerProvenanceModel,
        )
        sections: dict[str, list[dict[str, object]]] = {}
        for model in models:
            rows = (
                session.execute(select(model).where(model.run_id == run_id))
                .scalars()
                .all()
            )
            canonical_rows = []
            for row in rows:
                item = {
                    column.name: cls._clone_inventory_value(getattr(row, column.name))
                    for column in model.__table__.columns
                    if column.name != "id"
                }
                item["run_id"] = "<legacy-run>"
                if model is SimulationRunModel:
                    # These are intentional target-clone provenance differences.
                    item["source_type"] = "branch_clone"
                    item["parent_run_id"] = "<legacy-run>"
                    if expected_clone_seed is not None:
                        item["seed"] = expected_clone_seed
                canonical_rows.append(item)
            sections[model.__tablename__] = sorted(canonical_rows, key=_to_json)
        return hashlib.sha256(_to_json(sections).encode("utf-8")).hexdigest()

    def _clone_legacy_simulation_run_namespace_in_session(
        self,
        *,
        session: Session,
        source_simulation_run_id: str,
        target_simulation_run_id: str,
        target_seed: int | None = None,
        preserve_source_seed: bool = False,
    ) -> tuple[SimulationRunModel, SeasonStateModel, str]:
        """Copy a legacy namespace without opening or committing a transaction."""
        if session.get(SimulationRunModel, target_simulation_run_id) is not None:
            raise BranchForkTargetExistsError(
                f"target legacy simulation run {target_simulation_run_id} already exists"
            )
        source_run = session.get(SimulationRunModel, source_simulation_run_id)
        source_state = session.get(SeasonStateModel, source_simulation_run_id)
        if source_run is None or source_state is None:
            raise BranchForkSourceStateMismatchError(
                "source simulation run or season state is missing"
            )
        copy_models = (
            CompletedEventModel,
            CompletedEventMetadataModel,
            CompletedTournamentInputModel,
            RankingSnapshotModel,
            RaceSnapshotModel,
            FinalsQualificationModel,
            FinalsResultModel,
            AdminActionModel,
            SeasonRolloverModel,
            PlayerSeasonTransitionModel,
            NextSeasonPlayerModel,
            RunTalentPlanModel,
            RunTalentCountryAllocationModel,
            RunGeneratedPlayerProvenanceModel,
        )
        run_values = {
            column.name: getattr(source_run, column.name)
            for column in SimulationRunModel.__table__.columns
        }
        run_values.update(
            {
                "run_id": target_simulation_run_id,
                "seed": source_run.seed
                if preserve_source_seed
                else (target_seed if target_seed is not None else source_run.seed),
                "parent_run_id": source_simulation_run_id,
                "source_type": "branch_clone",
            }
        )
        target_run = SimulationRunModel(**run_values)
        session.add(target_run)
        state_values = {
            column.name: getattr(source_state, column.name)
            for column in SeasonStateModel.__table__.columns
        }
        state_values["run_id"] = target_simulation_run_id
        target_state = SeasonStateModel(**state_values)
        session.add(target_state)
        for model in copy_models:
            for row in session.execute(
                select(model)
                .where(model.run_id == source_simulation_run_id)
                .order_by(*model.__table__.primary_key.columns)
            ).scalars():
                values = {
                    column.name: getattr(row, column.name)
                    for column in model.__table__.columns
                    if column.name != "id"
                }
                values["run_id"] = target_simulation_run_id
                session.add(model(**values))
        session.flush()
        expected = self._normalized_clone_content_hash(
            session=session,
            run_id=source_simulation_run_id,
            expected_clone_seed=source_run.seed
            if preserve_source_seed
            else (target_seed if target_seed is not None else source_run.seed),
        )
        actual = self._normalized_clone_content_hash(
            session=session, run_id=target_simulation_run_id
        )
        if actual != expected:
            raise LegacyRunCloneError(
                "cloned namespace failed normalized durable-content equivalence verification"
            )
        return target_run, target_state, actual

    def _season_state_payload_in_session(
        self, *, session: Session, model: SeasonStateModel
    ) -> dict[str, object]:
        """Return the canonical SeasonState payload without opening a second Session."""
        completed_inputs = self._load_completed_inputs(
            session=session, run_id=model.run_id
        )
        return SeasonState.model_validate(
            {
                "season": model.season,
                "ordered_events": _from_json(model.ordered_events_json),
                "next_event_index": model.next_event_index,
                "completed_event_ids": _from_json(model.completed_event_ids_json),
                "completed_tournament_inputs": [
                    payload.model_dump() for payload in completed_inputs
                ],
                "ranking_snapshot": _from_json(model.ranking_snapshot_json)
                if model.ranking_snapshot_json
                else None,
                "race_snapshot": _from_json(model.race_snapshot_json)
                if model.race_snapshot_json
                else None,
                "active_tournament": _from_json(model.active_tournament_json)
                if model.active_tournament_json
                else None,
            }
        ).model_dump(mode="json")

    def _legacy_run_clone_inventory_hash_in_session(
        self,
        *,
        session: Session,
        simulation_run_id: str,
        branch_id: str,
        checkpoint_id: str,
    ) -> str:
        """Compute the R4C0 inventory hash in an existing transaction."""
        simulation_run = session.get(SimulationRunModel, simulation_run_id)
        mapping = session.get(LegacySimulationRunMappingModel, simulation_run_id)
        branch = session.get(RunBranchModel, branch_id)
        checkpoint = session.get(BranchCheckpointModel, checkpoint_id)
        if simulation_run is None or branch is None or checkpoint is None:
            raise BranchForkSourceStateMismatchError("fork inventory source is missing")
        if branch.legacy_simulation_run_id != simulation_run_id:
            raise BranchForkSourceStateMismatchError(
                "fork inventory branch legacy binding mismatch"
            )
        product_run_id = branch.run_id
        if mapping is not None and mapping.run_id != product_run_id:
            raise BranchForkSourceStateMismatchError(
                "fork inventory mapping product run mismatch"
            )
        scoped = lambda model: (
            session.execute(select(model).where(model.run_id == simulation_run_id))
            .scalars()
            .all()
        )
        sections = [
            self._clone_inventory_section(
                name=name, models=scoped(model), copy_policy=policy
            )
            for name, model, policy in (
                ("simulation_run", SimulationRunModel, "copy"),
                ("season_state", SeasonStateModel, "copy"),
                ("completed_events", CompletedEventModel, "copy"),
                ("completed_event_metadata", CompletedEventMetadataModel, "copy"),
                ("completed_tournament_inputs", CompletedTournamentInputModel, "copy"),
                ("ranking_snapshots", RankingSnapshotModel, "copy"),
                ("race_snapshots", RaceSnapshotModel, "copy"),
                ("finals_qualification", FinalsQualificationModel, "copy"),
                ("finals_results", FinalsResultModel, "copy"),
                ("admin_actions", AdminActionModel, "copy"),
                ("season_rollovers", SeasonRolloverModel, "copy"),
                ("player_season_transitions", PlayerSeasonTransitionModel, "copy"),
                ("next_season_players", NextSeasonPlayerModel, "copy"),
                ("run_talent_plans", RunTalentPlanModel, "copy"),
                (
                    "run_talent_country_allocations",
                    RunTalentCountryAllocationModel,
                    "copy",
                ),
                (
                    "run_generated_player_provenance",
                    RunGeneratedPlayerProvenanceModel,
                    "copy",
                ),
                ("run_prospects", RunProspectModel, "unsupported"),
            )
        ]
        # SimulationRun is primary-key scoped and is the sole exception to run_id filtering.
        sections[0] = self._clone_inventory_section(
            name="simulation_run", models=[simulation_run]
        )
        for name, model in (
            ("run_branches", RunBranchModel),
            ("branch_states", BranchStateModel),
            ("branch_checkpoints", BranchCheckpointModel),
        ):
            rows = (
                session.execute(select(model).where(model.run_id == product_run_id))
                .scalars()
                .all()
            )
            sections.append(
                self._clone_inventory_section(
                    name=name, models=rows, copy_policy="excluded_metadata"
                )
            )
        state = session.get(SeasonStateModel, simulation_run_id)
        fields = {
            "source_legacy_simulation_run_id": simulation_run_id,
            "source_product_run_id": product_run_id,
            "source_branch_id": branch_id,
            "source_checkpoint_id": checkpoint_id,
            "source_checkpoint_kind": checkpoint.kind,
            "season": state.season if state else simulation_run.season,
            "week": checkpoint.week,
            "next_event_index": state.next_event_index if state else None,
            "sections": tuple(sections),
        }
        return hashlib.sha256(
            _to_json(
                {**fields, "sections": [item.__dict__ for item in sections]}
            ).encode("utf-8")
        ).hexdigest()

    @staticmethod
    def _insert_fork_run_branch_in_session(
        *, session: Session, model: RunBranchModel
    ) -> None:
        session.add(model)

    @staticmethod
    def _insert_fork_branch_state_in_session(
        *, session: Session, model: BranchStateModel
    ) -> None:
        session.add(model)

    @staticmethod
    def _insert_fork_checkpoint_in_session(
        *, session: Session, model: BranchCheckpointModel
    ) -> None:
        session.add(model)

    @staticmethod
    def _insert_fork_command_in_session(
        *, session: Session, model: BranchForkCommandModel
    ) -> None:
        session.add(model)

    def clone_legacy_simulation_run_namespace(
        self,
        *,
        source_simulation_run_id: str,
        target_simulation_run_id: str,
        source_branch_id: str | None = None,
        source_checkpoint_id: str | None = None,
        target_seed: int | None = None,
    ) -> LegacyRunCloneResult:
        """Transactionally copy a safe legacy-run namespace without product metadata.

        This is deliberately clone infrastructure, not a branch fork or checkpoint
        restore operation.  The target is an unmapped legacy simulation run.
        """
        if not target_simulation_run_id or not target_simulation_run_id.strip():
            raise LegacyRunCloneError(
                "target legacy simulation run id must not be empty"
            )
        if target_simulation_run_id == source_simulation_run_id:
            raise LegacyRunCloneError(
                "target legacy simulation run id must differ from source"
            )
        preflight = self.inspect_legacy_run_clone_inventory(
            simulation_run_id=source_simulation_run_id,
            branch_id=source_branch_id,
            checkpoint_id=source_checkpoint_id,
        )
        if not preflight.clone_safe:
            raise UnsafeLegacyRunCloneSourceError(
                "legacy simulation run is not clone safe: "
                + ", ".join(preflight.unsupported_reasons)
            )

        with self._session_factory.begin() as session:
            if session.get(SimulationRunModel, target_simulation_run_id) is not None:
                raise LegacyRunCloneTargetExistsError(
                    f"target legacy simulation run {target_simulation_run_id} already exists"
                )
            source_run = session.get(SimulationRunModel, source_simulation_run_id)
            source_state = session.get(SeasonStateModel, source_simulation_run_id)
            if source_run is None or source_state is None:
                # The source may have changed since the separate read-only preflight.
                raise UnsafeLegacyRunCloneSourceError(
                    "source changed after clone preflight"
                )
            if source_checkpoint_id is not None:
                checkpoint = session.get(BranchCheckpointModel, source_checkpoint_id)
                branch = (
                    session.get(RunBranchModel, source_branch_id)
                    if source_branch_id
                    else None
                )
                if checkpoint is None:
                    raise UnsafeLegacyRunCloneSourceError(
                        "source checkpoint no longer exists"
                    )
                if source_branch_id is not None:
                    effective_head = (
                        session.get(
                            BranchStateModel, source_branch_id
                        ).head_checkpoint_id
                        if session.get(BranchStateModel, source_branch_id) is not None
                        else branch.head_checkpoint_id
                        if branch is not None
                        else None
                    )
                    if effective_head != checkpoint.checkpoint_id:
                        raise UnsafeLegacyRunCloneSourceError(
                            "source checkpoint is not the current effective branch head"
                        )
                if checkpoint.kind == BRANCH_CHECKPOINT_KIND_INITIAL:
                    if (
                        source_state.next_event_index != 0
                        or source_state.active_tournament_json
                        not in (None, "", "null", "{}", "[]")
                        or session.execute(
                            select(CompletedEventModel).where(
                                CompletedEventModel.run_id == source_simulation_run_id
                            )
                        )
                        .scalars()
                        .first()
                        is not None
                    ):
                        raise UnsafeLegacyRunCloneSourceError(
                            "initial checkpoint source is no longer at season start"
                        )
                elif checkpoint.kind == BRANCH_CHECKPOINT_KIND_CURRENT_STATE_CAPTURE:
                    payload = _from_json(checkpoint.payload_json)
                    captured = (
                        payload.get("season_state")
                        if isinstance(payload, dict)
                        else None
                    )
                    current = self._season_state_payload_in_session(
                        session=session, model=source_state
                    )
                    if not isinstance(captured, dict) or _to_json(captured) != _to_json(
                        current
                    ):
                        raise UnsafeLegacyRunCloneSourceError(
                            "current_state_capture cannot be proven to match current persisted source state"
                        )

            try:
                _, _, target_normalized_clone_hash = (
                    self._clone_legacy_simulation_run_namespace_in_session(
                        session=session,
                        source_simulation_run_id=source_simulation_run_id,
                        target_simulation_run_id=target_simulation_run_id,
                        target_seed=target_seed,
                    )
                )
            except BranchForkTargetExistsError as exc:
                raise LegacyRunCloneTargetExistsError(str(exc)) from exc
            except BranchForkSourceStateMismatchError as exc:
                raise UnsafeLegacyRunCloneSourceError(str(exc)) from exc

        target = self.inspect_legacy_run_clone_inventory(
            simulation_run_id=target_simulation_run_id
        )
        counts = tuple(
            LegacyRunCloneSectionResult(section.name, section.count)
            for section in preflight.inventory.sections
            if section.copy_policy == "copy"
        )
        return LegacyRunCloneResult(
            source_legacy_simulation_run_id=source_simulation_run_id,
            target_legacy_simulation_run_id=target_simulation_run_id,
            source_branch_id=preflight.inventory.source_branch_id,
            source_checkpoint_id=source_checkpoint_id,
            source_checkpoint_kind=preflight.inventory.source_checkpoint_kind,
            source_inventory_hash=preflight.inventory.inventory_hash,
            target_inventory_hash=target.inventory.inventory_hash,
            cloned_section_counts=counts,
            normalized_clone_equivalence_hash=target_normalized_clone_hash,
            source_product_run_id=preflight.inventory.source_product_run_id,
            target_product_run_id=None,
        )

    def fork_run_branch_atomically(
        self, command: ForkRunBranchCommand
    ) -> ForkRunBranchResult:
        """Atomically materialize a Branch fork and its legacy execution namespace."""
        fields = command.__dict__
        if any(
            not isinstance(value, str) or not value.strip()
            for key, value in fields.items()
            if key != "target_branch_seed"
        ) or not isinstance(command.target_branch_seed, int):
            raise BranchForkValidationError(
                "fork command fields must be non-empty and target_branch_seed must be an integer"
            )
        canonical = {
            key: (value.strip() if isinstance(value, str) else value)
            for key, value in fields.items()
        }
        command = ForkRunBranchCommand(**canonical)
        with self._session_factory.begin() as session:
            container = session.get(RunContainerModel, command.product_run_id)
            branch = session.get(RunBranchModel, command.source_branch_id)
            checkpoint = session.get(
                BranchCheckpointModel, command.source_checkpoint_id
            )
            source_run = (
                session.get(SimulationRunModel, branch.legacy_simulation_run_id)
                if branch and branch.legacy_simulation_run_id
                else None
            )
            provenance = {
                "run_world_id": container.world_id if container else None,
                "run_config_version": container.config_version if container else None,
                "run_config_fingerprint": container.config_fingerprint
                if container
                else None,
                "run_global_seed": container.global_seed if container else None,
                "source_checkpoint_hash": checkpoint.content_hash
                if checkpoint
                else None,
                "source_legacy_seed": source_run.seed if source_run else None,
            }
            fingerprint = hashlib.sha256(
                self.canonical_json(
                    {"command": canonical, "source_provenance": provenance}
                ).encode("utf-8")
            ).hexdigest()
            existing = session.get(BranchForkCommandModel, command.command_id)
            if existing is not None:
                if existing.request_fingerprint != fingerprint:
                    raise BranchForkIdempotencyConflictError(
                        "command_id already exists with different fork request"
                    )
                result_branch = session.get(RunBranchModel, existing.result_branch_id)
                result_state = session.get(BranchStateModel, existing.result_branch_id)
                result_checkpoint = session.get(
                    BranchCheckpointModel, existing.result_checkpoint_id
                )
                result_run = session.get(
                    SimulationRunModel, existing.result_legacy_simulation_run_id
                )
                result_season_state = session.get(
                    SeasonStateModel, existing.result_legacy_simulation_run_id
                )
                mapping = session.get(
                    LegacySimulationRunMappingModel,
                    existing.result_legacy_simulation_run_id,
                )
                if (
                    result_branch is None
                    or result_state is None
                    or result_checkpoint is None
                    or result_run is None
                    or result_season_state is None
                    or mapping is not None
                    or existing.target_branch_id != command.target_branch_id
                    or existing.target_legacy_simulation_run_id
                    != command.target_legacy_simulation_run_id
                    or existing.result_branch_id != command.target_branch_id
                    or existing.result_legacy_simulation_run_id
                    != command.target_legacy_simulation_run_id
                    or result_branch.run_id != command.product_run_id
                    or result_state.run_id != command.product_run_id
                    or result_branch.legacy_simulation_run_id
                    != existing.result_legacy_simulation_run_id
                    or result_branch.head_checkpoint_id
                    != result_state.head_checkpoint_id
                    or result_branch.head_checkpoint_id != existing.result_checkpoint_id
                    or result_checkpoint.checkpoint_id != existing.result_checkpoint_id
                    or result_checkpoint.branch_id != existing.result_branch_id
                    or result_checkpoint.run_id != command.product_run_id
                    or result_checkpoint.kind
                    != BRANCH_CHECKPOINT_KIND_BRANCH_FORK_START
                ):
                    raise BranchForkSourceStateMismatchError(
                        "idempotent fork result is missing or inconsistent"
                    )
                metadata = _from_json(existing.metadata_json)
                return ForkRunBranchResult(
                    command.product_run_id,
                    command.source_branch_id,
                    command.source_checkpoint_id,
                    command.target_branch_id,
                    command.target_legacy_simulation_run_id,
                    existing.result_checkpoint_id,
                    command.target_branch_seed,
                    metadata["source_inventory_hash"],
                    metadata["normalized_clone_equivalence_hash"],
                    fingerprint,
                    True,
                )
            if container is None:
                raise BranchForkValidationError("product run was not found")
            if (
                container.storage_kind != "custom_local"
                or container.read_only
                or container.status != "active"
            ):
                raise BranchForkValidationError(
                    "product run is not editable and active"
                )
            if branch is None or branch.run_id != command.product_run_id:
                raise BranchForkValidationError(
                    "source branch was not found in product run"
                )
            if (
                branch.read_only
                or branch.status != "active"
                or not (branch.legacy_simulation_run_id or "").strip()
            ):
                raise BranchForkValidationError(
                    "source branch is not writable and active with a legacy binding"
                )
            branch_state = session.get(BranchStateModel, command.source_branch_id)
            if branch_state is None:
                raise BranchForkValidationError("source branch state was not found")
            if branch.head_checkpoint_id != branch_state.head_checkpoint_id:
                raise BranchForkSourceStateMismatchError(
                    "source branch and branch state heads disagree"
                )
            if (
                checkpoint is None
                or checkpoint.run_id != command.product_run_id
                or checkpoint.branch_id != command.source_branch_id
                or checkpoint.checkpoint_id != branch_state.head_checkpoint_id
            ):
                raise BranchForkSourceStateMismatchError(
                    "source checkpoint is not the effective branch head"
                )
            record = self._to_branch_checkpoint(checkpoint)
            if (
                record.content_hash_algorithm != "sha256"
                or self.checkpoint_envelope_content_hash(record) != record.content_hash
            ):
                raise BranchForkSourceStateMismatchError(
                    "source checkpoint content hash is invalid"
                )
            if checkpoint.kind not in {
                BRANCH_CHECKPOINT_KIND_INITIAL,
                BRANCH_CHECKPOINT_KIND_CURRENT_STATE_CAPTURE,
            }:
                raise BranchForkValidationError(
                    "source checkpoint kind is not fork-safe"
                )
            source_run = session.get(
                SimulationRunModel, branch.legacy_simulation_run_id
            )
            source_state = session.get(
                SeasonStateModel, branch.legacy_simulation_run_id
            )
            if source_run is None or source_state is None:
                raise BranchForkSourceStateMismatchError(
                    "source legacy state is missing"
                )
            if source_state.active_tournament_json not in (
                None,
                "",
                "null",
                "{}",
                "[]",
            ):
                raise BranchForkValidationError("source has an active tournament")
            if (
                session.execute(
                    select(RunProspectModel).where(
                        RunProspectModel.run_id == source_run.run_id
                    )
                )
                .scalars()
                .first()
                is not None
            ):
                raise BranchForkValidationError("source has unsupported run prospects")
            if checkpoint.kind == BRANCH_CHECKPOINT_KIND_INITIAL and (
                source_state.next_event_index != 0
                or session.execute(
                    select(CompletedEventModel).where(
                        CompletedEventModel.run_id == source_run.run_id
                    )
                )
                .scalars()
                .first()
                is not None
            ):
                raise BranchForkSourceStateMismatchError(
                    "initial source is no longer season start"
                )
            if checkpoint.kind == BRANCH_CHECKPOINT_KIND_CURRENT_STATE_CAPTURE:
                payload = _from_json(checkpoint.payload_json)
                captured = (
                    payload.get("season_state") if isinstance(payload, dict) else None
                )
                if not isinstance(captured, dict) or _to_json(captured) != _to_json(
                    self._season_state_payload_in_session(
                        session=session, model=source_state
                    )
                ):
                    raise BranchForkSourceStateMismatchError(
                        "current state capture is stale"
                    )
            if (
                container.world_id != source_run.world_id
                or container.world_id != checkpoint.world_id
            ):
                raise BranchForkSourceStateMismatchError(
                    "locked world_id provenance mismatch"
                )
            if (
                (
                    container.config_version
                    and checkpoint.config_version
                    and container.config_version != checkpoint.config_version
                )
                or (
                    container.config_fingerprint
                    and checkpoint.config_fingerprint
                    and container.config_fingerprint != checkpoint.config_fingerprint
                )
                or (
                    container.global_seed is not None
                    and checkpoint.global_seed is not None
                    and container.global_seed != checkpoint.global_seed
                )
            ):
                raise BranchForkSourceStateMismatchError("run provenance mismatch")
            if (
                command.target_branch_id == command.source_branch_id
                or session.get(RunBranchModel, command.target_branch_id) is not None
            ):
                raise BranchForkTargetExistsError(
                    "target branch already exists or equals source"
                )
            if (
                command.target_legacy_simulation_run_id == source_run.run_id
                or session.get(
                    SimulationRunModel, command.target_legacy_simulation_run_id
                )
                is not None
                or session.execute(
                    select(RunBranchModel).where(
                        RunBranchModel.legacy_simulation_run_id
                        == command.target_legacy_simulation_run_id
                    )
                ).scalar_one_or_none()
                is not None
            ):
                raise BranchForkTargetExistsError(
                    "target legacy simulation run already exists or is bound"
                )
            if (
                session.execute(
                    select(RunBranchModel.branch_id).where(
                        RunBranchModel.run_id == command.product_run_id,
                        RunBranchModel.display_name
                        == command.target_branch_display_name,
                    )
                ).scalar_one_or_none()
                is not None
            ):
                raise BranchForkValidationError(
                    "target branch display name already exists in product run"
                )
            source_inventory_hash = self._legacy_run_clone_inventory_hash_in_session(
                session=session,
                simulation_run_id=source_run.run_id,
                branch_id=command.source_branch_id,
                checkpoint_id=command.source_checkpoint_id,
            )
            target_run, target_state, equivalence_hash = (
                self._clone_legacy_simulation_run_namespace_in_session(
                    session=session,
                    source_simulation_run_id=source_run.run_id,
                    target_simulation_run_id=command.target_legacy_simulation_run_id,
                    preserve_source_seed=True,
                )
            )
            if target_run.world_id != container.world_id:
                raise BranchForkSourceStateMismatchError(
                    "cloned target world_id mismatch"
                )
            checkpoint_material = "\x00".join(
                ("branch-fork-v1", command.target_branch_id, command.command_id)
            )
            checkpoint_digest = hashlib.sha256(
                checkpoint_material.encode("utf-8")
            ).hexdigest()[:24]
            checkpoint_id = f"checkpoint-{checkpoint_digest}"
            seed_namespace = {
                "hierarchy": ["global", "branch"],
                "global_seed": container.global_seed,
                "source_branch_seed": branch.branch_seed,
                "source_legacy_simulation_run_seed": source_run.seed,
                "target_branch_seed": command.target_branch_seed,
            }
            payload = {
                "product_run_id": command.product_run_id,
                "source_branch_id": command.source_branch_id,
                "source_checkpoint_id": command.source_checkpoint_id,
                "source_checkpoint_kind": checkpoint.kind,
                "source_checkpoint_content_hash": checkpoint.content_hash,
                "source_legacy_simulation_run_id": source_run.run_id,
                "target_branch_id": command.target_branch_id,
                "target_legacy_simulation_run_id": command.target_legacy_simulation_run_id,
                "source_inventory_hash": source_inventory_hash,
                "normalized_clone_equivalence_hash": equivalence_hash,
                "request_fingerprint": fingerprint,
                "provenance": {
                    "world_id": container.world_id,
                    "world_fingerprint": container.world_package_fingerprint,
                    "config_version": container.config_version,
                    "config_fingerprint": container.config_fingerprint,
                    "global_seed": container.global_seed,
                    "source_branch_seed": branch.branch_seed,
                    "source_legacy_simulation_run_seed": source_run.seed,
                    "target_branch_seed": command.target_branch_seed,
                },
                "fork_semantics": "cloned_current_state_not_checkpoint_replay",
            }
            branch_metadata = {
                "fork_command_id": command.command_id,
                "request_fingerprint": fingerprint,
                "source_checkpoint_id": checkpoint.checkpoint_id,
            }
            self._insert_fork_run_branch_in_session(
                session=session,
                model=RunBranchModel(
                    branch_id=command.target_branch_id,
                    run_id=command.product_run_id,
                    display_name=command.target_branch_display_name,
                    status="active",
                    read_only=0,
                    branch_seed=command.target_branch_seed,
                    forked_from_branch_id=command.source_branch_id,
                    forked_from_checkpoint_id=command.source_checkpoint_id,
                    head_checkpoint_id=checkpoint_id,
                    legacy_simulation_run_id=command.target_legacy_simulation_run_id,
                    metadata_json=_to_json(branch_metadata),
                ),
            )
            state_metadata = {
                "fork_command_id": command.command_id,
                "source_checkpoint_id": checkpoint.checkpoint_id,
            }
            self._insert_fork_branch_state_in_session(
                session=session,
                model=BranchStateModel(
                    branch_id=command.target_branch_id,
                    run_id=command.product_run_id,
                    head_checkpoint_id=checkpoint_id,
                    current_season=target_state.season,
                    current_week=checkpoint.week,
                    current_event_id=checkpoint.event_id,
                    current_event_sequence=checkpoint.event_sequence,
                    state_schema_version="branch_state_v1",
                    status="active",
                    metadata_json=_to_json(state_metadata),
                ),
            )
            incomplete = BranchCheckpointRecord(
                checkpoint_id,
                command.product_run_id,
                command.target_branch_id,
                None,
                1,
                BRANCH_CHECKPOINT_KIND_BRANCH_FORK_START,
                target_state.season,
                checkpoint.week,
                checkpoint.event_id,
                checkpoint.event_sequence,
                command.command_id,
                BRANCH_CHECKPOINT_COMMAND_KIND_FORK_BRANCH,
                BRANCH_CHECKPOINT_COMMAND_BOUNDARY_AFTER_ATOMIC_FORK_MATERIALIZATION,
                container.config_version,
                container.config_fingerprint,
                container.world_id,
                container.world_package_fingerprint,
                container.global_seed,
                command.target_branch_seed,
                seed_namespace,
                "branch_checkpoint_payload_v1",
                "sha256",
                "",
                payload,
            )
            fork_checkpoint = BranchCheckpointRecord(
                **{
                    **incomplete.__dict__,
                    "content_hash": self.checkpoint_envelope_content_hash(incomplete),
                }
            )
            self._insert_fork_checkpoint_in_session(
                session=session,
                model=BranchCheckpointModel(
                    checkpoint_id=fork_checkpoint.checkpoint_id,
                    run_id=fork_checkpoint.run_id,
                    branch_id=fork_checkpoint.branch_id,
                    parent_checkpoint_id=None,
                    sequence=1,
                    kind=fork_checkpoint.kind,
                    season=fork_checkpoint.season,
                    week=fork_checkpoint.week,
                    event_id=fork_checkpoint.event_id,
                    event_sequence=fork_checkpoint.event_sequence,
                    command_id=fork_checkpoint.command_id,
                    command_kind=fork_checkpoint.command_kind,
                    command_boundary=fork_checkpoint.command_boundary,
                    config_version=fork_checkpoint.config_version,
                    config_fingerprint=fork_checkpoint.config_fingerprint,
                    world_id=fork_checkpoint.world_id,
                    world_fingerprint=fork_checkpoint.world_fingerprint,
                    global_seed=fork_checkpoint.global_seed,
                    branch_seed=fork_checkpoint.branch_seed,
                    seed_namespace_json=self.canonical_json(
                        fork_checkpoint.seed_namespace
                    ),
                    payload_schema_version=fork_checkpoint.payload_schema_version,
                    content_hash_algorithm="sha256",
                    content_hash=fork_checkpoint.content_hash,
                    payload_json=self.canonical_json(fork_checkpoint.payload),
                ),
            )
            metadata = {
                "source_inventory_hash": source_inventory_hash,
                "normalized_clone_equivalence_hash": equivalence_hash,
            }
            self._insert_fork_command_in_session(
                session=session,
                model=BranchForkCommandModel(
                    command_id=command.command_id,
                    product_run_id=command.product_run_id,
                    request_fingerprint=fingerprint,
                    source_branch_id=command.source_branch_id,
                    source_checkpoint_id=command.source_checkpoint_id,
                    target_branch_id=command.target_branch_id,
                    target_legacy_simulation_run_id=command.target_legacy_simulation_run_id,
                    result_branch_id=command.target_branch_id,
                    result_checkpoint_id=checkpoint_id,
                    result_legacy_simulation_run_id=command.target_legacy_simulation_run_id,
                    metadata_json=_to_json(metadata),
                ),
            )
            try:
                session.flush()
            except IntegrityError as exc:
                raise BranchForkTargetExistsError(
                    "fork target conflicts with existing durable state"
                ) from exc
            return ForkRunBranchResult(
                command.product_run_id,
                command.source_branch_id,
                command.source_checkpoint_id,
                command.target_branch_id,
                command.target_legacy_simulation_run_id,
                checkpoint_id,
                command.target_branch_seed,
                source_inventory_hash,
                equivalence_hash,
                fingerprint,
                False,
            )

    def set_official_run_branch_atomically(
        self, command: SetOfficialRunBranchCommand
    ) -> SetOfficialRunBranchResult:
        """Atomically validate and publish an existing Branch as a Run's official Branch."""
        if (
            not all(
                isinstance(value, str) and value.strip()
                for value in (
                    command.product_run_id,
                    command.target_branch_id,
                    command.command_id,
                    command.audit_reason,
                )
            )
            or command.expected_current_official_branch_id is not None
            and (
                not isinstance(command.expected_current_official_branch_id, str)
                or not command.expected_current_official_branch_id.strip()
            )
            or command.explicit_confirmation is not True
        ):
            raise OfficialBranchSelectionValidationError(
                "official Branch selection requires non-empty fields and explicit confirmation"
            )
        canonical = {
            key: (value.strip() if isinstance(value, str) else value)
            for key, value in command.__dict__.items()
        }
        command = SetOfficialRunBranchCommand(**canonical)
        fingerprint = hashlib.sha256(
            self.canonical_json(canonical).encode("utf-8")
        ).hexdigest()
        with self._session_factory.begin() as session:
            existing = session.get(
                OfficialBranchSelectionCommandModel, command.command_id
            )
            if existing is not None:
                if existing.request_fingerprint != fingerprint:
                    raise OfficialBranchSelectionIdempotencyConflictError(
                        "command_id already exists with different official Branch selection request"
                    )
                container = session.get(RunContainerModel, command.product_run_id)
                if (
                    container is None
                    or container.official_branch_id
                    != existing.result_official_branch_id
                ):
                    raise OfficialBranchSelectionStateMismatchError(
                        "official Branch changed since recorded command result"
                    )
                return SetOfficialRunBranchResult(
                    command.product_run_id,
                    existing.result_previous_official_branch_id,
                    existing.result_official_branch_id,
                    existing.target_branch_id,
                    existing.result_previous_official_branch_id
                    != existing.result_official_branch_id,
                    True,
                    fingerprint,
                )
            container = session.get(RunContainerModel, command.product_run_id)
            if container is None:
                raise KeyError(f"product_run_id {command.product_run_id} was not found")
            if (
                container.storage_kind == "built_in"
                or container.read_only
                or container.status != "active"
            ):
                raise OfficialBranchSelectionValidationError(
                    "product run is not editable and active"
                )
            if (
                container.official_branch_id
                != command.expected_current_official_branch_id
            ):
                raise OfficialBranchSelectionConflictError(
                    "current official Branch does not match expected official Branch"
                )
            branch = session.get(RunBranchModel, command.target_branch_id)
            if branch is None:
                raise KeyError(
                    f"target_branch_id {command.target_branch_id} was not found"
                )
            if (
                branch.run_id != command.product_run_id
                or branch.status != "active"
                or not (branch.legacy_simulation_run_id or "").strip()
            ):
                raise OfficialBranchSelectionValidationError(
                    "target Branch is not active in product run with a legacy binding"
                )
            if session.get(SimulationRunModel, branch.legacy_simulation_run_id) is None:
                raise OfficialBranchSelectionValidationError(
                    "target Branch legacy SimulationRun was not found"
                )
            state = session.get(BranchStateModel, command.target_branch_id)
            if state is None or state.run_id != command.product_run_id:
                raise OfficialBranchSelectionValidationError(
                    "target BranchState is missing or belongs to another product run"
                )
            if branch.head_checkpoint_id != state.head_checkpoint_id:
                raise OfficialBranchSelectionValidationError(
                    "target Branch and BranchState heads disagree"
                )
            head = branch.head_checkpoint_id
            checkpoint = session.get(BranchCheckpointModel, head) if head else None
            if (
                checkpoint is None
                or checkpoint.branch_id != command.target_branch_id
                or checkpoint.run_id != command.product_run_id
            ):
                raise OfficialBranchSelectionValidationError(
                    "target effective head checkpoint is missing or incoherent"
                )
            previous = container.official_branch_id
            container.official_branch_id = command.target_branch_id
            session.add(
                OfficialBranchSelectionCommandModel(
                    command_id=command.command_id,
                    product_run_id=command.product_run_id,
                    request_fingerprint=fingerprint,
                    expected_previous_official_branch_id=command.expected_current_official_branch_id,
                    target_branch_id=command.target_branch_id,
                    result_previous_official_branch_id=previous,
                    result_official_branch_id=command.target_branch_id,
                    audit_reason=command.audit_reason,
                )
            )
            try:
                session.flush()
            except IntegrityError as exc:
                raise OfficialBranchSelectionConflictError(
                    "official Branch selection conflicts with existing durable state"
                ) from exc
            return SetOfficialRunBranchResult(
                command.product_run_id,
                previous,
                command.target_branch_id,
                command.target_branch_id,
                previous != command.target_branch_id,
                False,
                fingerprint,
            )

    def get_branch_next_match_command_replay(
        self, command: BranchSimulateNextMatchCommand
    ) -> BranchSimulateNextMatchResult | None:
        return self._get_branch_simulation_command_replay(command, _NEXT_MATCH_ACTION)  # type: ignore[return-value]

    def get_branch_next_round_command_replay(
        self, command: BranchSimulateNextRoundCommand
    ) -> BranchSimulateNextRoundResult | None:
        return self._get_branch_simulation_command_replay(command, _NEXT_ROUND_ACTION)  # type: ignore[return-value]

    def get_branch_next_week_command_replay(
        self, command: BranchSimulateNextWeekCommand
    ) -> BranchSimulateNextWeekResult | None:
        return self._get_branch_simulation_command_replay(command, _NEXT_WEEK_ACTION)  # type: ignore[return-value]

    def get_branch_next_tournament_command_replay(
        self, command: BranchSimulateNextTournamentCommand
    ) -> BranchSimulateNextTournamentResult | None:
        return self._get_branch_simulation_command_replay(
            command, _NEXT_TOURNAMENT_ACTION
        )  # type: ignore[return-value]

    def get_branch_full_season_command_replay(
        self, command: BranchSimulateFullSeasonCommand
    ) -> BranchSimulateFullSeasonResult | None:
        return self._get_branch_simulation_command_replay(command, _FULL_SEASON_ACTION)  # type: ignore[return-value]

    @staticmethod
    def _finals_request_fingerprint(
        command: BranchSimulateWorldTourFinalsCommand,
    ) -> str:
        canonical = {
            "product_run_id": command.product_run_id,
            "branch_id": command.branch_id,
            "expected_head_checkpoint_id": command.expected_head_checkpoint_id,
            "action_kind": "simulate_world_tour_finals",
            "audit_reason": command.audit_reason,
            "explicit_confirmation": True,
        }
        return hashlib.sha256(
            SimulationPersistenceRepository.canonical_json(canonical).encode()
        ).hexdigest()

    @staticmethod
    def _normalize_and_validate_world_tour_finals_command(
        command: BranchSimulateWorldTourFinalsCommand,
    ) -> BranchSimulateWorldTourFinalsCommand:
        normalized = BranchSimulateWorldTourFinalsCommand(
            **{
                key: value.strip() if isinstance(value, str) else value
                for key, value in command.__dict__.items()
            }
        )
        if (
            not all(
                isinstance(value, str) and value
                for value in (
                    normalized.product_run_id,
                    normalized.branch_id,
                    normalized.expected_head_checkpoint_id,
                    normalized.command_id,
                    normalized.audit_reason,
                )
            )
            or normalized.explicit_confirmation is not True
        ):
            raise BranchSimulationValidationError(
                "Branch World Tour Finals requires non-empty identifiers, audit reason, and explicit confirmation"
            )
        return normalized

    @staticmethod
    def _finals_replay_result(
        payload: dict[str, object],
    ) -> BranchSimulateWorldTourFinalsResult:
        values = dict(payload)
        values["finals"] = FinalsSimulationResult.model_validate(values["finals"])
        values["idempotent_replay"] = True
        return BranchSimulateWorldTourFinalsResult(**values)  # type: ignore[arg-type]

    def get_branch_world_tour_finals_command_replay(
        self, command: BranchSimulateWorldTourFinalsCommand
    ) -> BranchSimulateWorldTourFinalsResult | None:
        command = self._normalize_and_validate_world_tour_finals_command(command)
        fingerprint = self._finals_request_fingerprint(command)
        with self._session_factory() as session:
            existing = session.get(BranchSimulationCommandModel, command.command_id)
            if existing is None:
                return None
            if (
                existing.request_fingerprint != fingerprint
                or existing.action_kind != "simulate_world_tour_finals"
            ):
                raise BranchSimulationIdempotencyConflictError(
                    "command_id already exists with a different Branch simulation request"
                )
            return self._finals_replay_result(_from_json(existing.result_json))  # type: ignore[arg-type]

    def get_finals_phase_descriptor(
        self, *, run_id: str, season: int
    ) -> ReviewedFinalsPhaseDescriptor:
        with self._session_factory() as session:
            return self._finals_phase_descriptor_in_session(
                session=session, run_id=run_id, season=season
            )

    @classmethod
    def _finals_phase_descriptor_in_session(
        cls, *, session: Session, run_id: str, season: int
    ) -> ReviewedFinalsPhaseDescriptor:
        qualification = session.execute(
            select(FinalsQualificationModel).where(
                FinalsQualificationModel.run_id == run_id,
                FinalsQualificationModel.season == season,
            )
        ).scalar_one_or_none()
        result = session.execute(
            select(FinalsResultModel).where(
                FinalsResultModel.run_id == run_id, FinalsResultModel.season == season
            )
        ).scalar_one_or_none()
        q_payload = (
            {
                "source_as_of_season": qualification.source_as_of_season,
                "source_as_of_week": qualification.source_as_of_week,
                "qualification": _from_json(qualification.payload_json),
            }
            if qualification
            else None
        )
        r_payload = (
            {
                "event_id": result.event_id,
                "source_as_of_season": result.source_as_of_season,
                "source_as_of_week": result.source_as_of_week,
                "result": _from_json(result.payload_json),
            }
            if result
            else None
        )
        return ReviewedFinalsPhaseDescriptor(
            qualification is not None,
            cls.checkpoint_content_hash(q_payload) if q_payload else None,
            result is not None,
            cls.checkpoint_content_hash(r_payload) if r_payload else None,
        )

    def simulate_world_tour_finals_on_branch_atomically(
        self,
        command: BranchSimulateWorldTourFinalsCommand,
        *,
        finals: FinalsSimulationResult,
        reviewed_pre_state_fingerprint: str,
        reviewed_finals_phase: ReviewedFinalsPhaseDescriptor,
    ) -> BranchSimulateWorldTourFinalsResult:
        command = self._normalize_and_validate_world_tour_finals_command(command)
        fingerprint = self._finals_request_fingerprint(command)
        with self._session_factory.begin() as session:
            existing = session.get(BranchSimulationCommandModel, command.command_id)
            if existing is not None:
                if (
                    existing.request_fingerprint != fingerprint
                    or existing.action_kind != "simulate_world_tour_finals"
                ):
                    raise BranchSimulationIdempotencyConflictError(
                        "command_id already exists with a different Branch simulation request"
                    )
                return self._finals_replay_result(_from_json(existing.result_json))  # type: ignore[arg-type]
            container = session.get(RunContainerModel, command.product_run_id)
            if container is None:
                raise KeyError(f"product_run_id {command.product_run_id} was not found")
            if (
                container.storage_kind == "built_in"
                or container.read_only
                or container.status != "active"
            ):
                raise BranchSimulationConflictError(
                    "product run is not writable and active"
                )
            branch = session.get(RunBranchModel, command.branch_id)
            if branch is None:
                raise KeyError(f"branch_id {command.branch_id} was not found")
            if branch.run_id != command.product_run_id:
                raise BranchSimulationConflictError(
                    "branch belongs to another product run"
                )
            legacy_id = (branch.legacy_simulation_run_id or "").strip()
            if branch.read_only or branch.status != "active" or not legacy_id:
                raise BranchSimulationConflictError(
                    "branch is not writable and active with a legacy binding"
                )
            legacy, state_model = (
                session.get(SimulationRunModel, legacy_id),
                session.get(SeasonStateModel, legacy_id),
            )
            if legacy is None:
                raise KeyError(f"legacy SimulationRun {legacy_id} was not found")
            if state_model is None:
                raise BranchSimulationConflictError(
                    "legacy SimulationRun has no SeasonState"
                )
            branch_state = session.get(BranchStateModel, command.branch_id)
            if branch_state is None:
                raise BranchSimulationConflictError("BranchState was not found")
            if (
                branch_state.run_id != command.product_run_id
                or branch.head_checkpoint_id != branch_state.head_checkpoint_id
            ):
                raise BranchSimulationConflictError(
                    "Branch and BranchState heads disagree"
                )
            head = branch.head_checkpoint_id
            if head != command.expected_head_checkpoint_id:
                raise BranchSimulationConflictError("expected head checkpoint is stale")
            checkpoint = session.get(BranchCheckpointModel, head)
            if checkpoint is None:
                raise KeyError(f"expected checkpoint {head} was not found")
            if (
                checkpoint.branch_id != command.branch_id
                or checkpoint.run_id != command.product_run_id
            ):
                raise BranchSimulationConflictError(
                    "effective head checkpoint is incoherent"
                )
            before = self._season_state_payload_in_session(
                session=session, model=state_model
            )
            if checkpoint.kind not in {
                BRANCH_CHECKPOINT_KIND_INITIAL,
                BRANCH_CHECKPOINT_KIND_CURRENT_STATE_CAPTURE,
                BRANCH_CHECKPOINT_KIND_BRANCH_FORK_START,
            }:
                raise BranchSimulationConflictError(
                    "effective head checkpoint kind cannot prove current legacy state"
                )
            checkpoint_payload = _from_json(checkpoint.payload_json)
            if checkpoint.kind != BRANCH_CHECKPOINT_KIND_BRANCH_FORK_START:
                captured = (
                    checkpoint_payload.get("season_state")
                    if isinstance(checkpoint_payload, dict)
                    else None
                )
                if not isinstance(captured, dict) or _to_json(captured) != _to_json(
                    before
                ):
                    raise BranchSimulationConflictError(
                        "effective head does not match current legacy state"
                    )
            elif (
                not isinstance(checkpoint_payload, dict)
                or checkpoint_payload.get("target_legacy_simulation_run_id")
                != legacy_id
            ):
                raise BranchSimulationConflictError(
                    "fork head provenance cannot prove selected legacy namespace"
                )
            state_hash = self.checkpoint_content_hash(before)
            if state_hash != reviewed_pre_state_fingerprint:
                raise BranchSimulationConflictError(
                    "legacy SeasonState changed after Finals review"
                )
            current_phase = self._finals_phase_descriptor_in_session(
                session=session, run_id=legacy_id, season=legacy.season
            )
            if current_phase != reviewed_finals_phase:
                raise BranchSimulationConflictError(
                    "Finals artifacts changed after review"
                )
            if current_phase.result_exists:
                raise BranchSimulationConflictError(
                    "World Tour Finals result already exists"
                )
            self._upsert_finals_qualification_in_session(
                session=session,
                run_id=legacy_id,
                season=legacy.season,
                source_as_of_season=finals.qualification.source_as_of_season,
                source_as_of_week=finals.qualification.source_as_of_week,
                qualification=finals.qualification.qualification,
            )
            self._upsert_finals_result_in_session(
                session=session,
                run_id=legacy_id,
                season=legacy.season,
                event_id=finals.event_id,
                source_as_of_season=finals.result.source_as_of_season,
                source_as_of_week=finals.result.source_as_of_week,
                result=finals.result.result,
            )
            sequence = (
                session.execute(
                    select(func.max(BranchCheckpointModel.sequence)).where(
                        BranchCheckpointModel.branch_id == command.branch_id
                    )
                ).scalar_one()
                or 0
            )
            checkpoint_id = (
                "checkpoint-"
                + hashlib.sha256(
                    (command.branch_id + "\x00" + command.command_id).encode()
                ).hexdigest()[:24]
            )
            locator = (
                branch_state.current_season
                if branch_state.current_season is not None
                else legacy.season,
                branch_state.current_week,
                branch_state.current_event_id,
                branch_state.current_event_sequence,
            )
            summary = {
                "mode": "simulate_world_tour_finals",
                "season": legacy.season,
                "event_id": finals.event_id,
                "qualification_source_season": finals.qualification.source_as_of_season,
                "qualification_source_week": finals.qualification.source_as_of_week,
                "already_simulated": False,
                "regular_season_completed_event_count": len(
                    before["completed_event_ids"]
                ),
                "season_state_fingerprint": state_hash,
            }
            payload = {
                "run_id": command.product_run_id,
                "branch_id": command.branch_id,
                "legacy_simulation_run_id": legacy_id,
                "parent_checkpoint_id": head,
                "season_state": before,
                "before_state_fingerprint": state_hash,
                "after_state_fingerprint": state_hash,
                "simulation_result": summary,
                "command_id": command.command_id,
                "request_fingerprint": fingerprint,
                "provenance": {
                    "world_id": container.world_id,
                    "config_version": container.config_version,
                    "config_fingerprint": container.config_fingerprint,
                    "global_seed": container.global_seed,
                },
            }
            incomplete = BranchCheckpointRecord(
                checkpoint_id,
                command.product_run_id,
                command.branch_id,
                head,
                int(sequence) + 1,
                BRANCH_CHECKPOINT_KIND_CURRENT_STATE_CAPTURE,
                locator[0],
                locator[1],
                locator[2],
                locator[3],
                command.command_id,
                BRANCH_CHECKPOINT_COMMAND_KIND_SIMULATE_WORLD_TOUR_FINALS_BRANCH,
                BRANCH_CHECKPOINT_COMMAND_BOUNDARY_AFTER_BRANCH_WORLD_TOUR_FINALS_PERSISTED,
                container.config_version,
                container.config_fingerprint,
                container.world_id,
                container.world_package_fingerprint,
                container.global_seed,
                branch.branch_seed,
                {
                    "hierarchy": ["global", "branch"],
                    "global_seed": container.global_seed,
                    "branch_seed": branch.branch_seed,
                },
                "branch_checkpoint_payload_v1",
                "sha256",
                "",
                payload,
            )
            record = BranchCheckpointRecord(
                **{
                    **incomplete.__dict__,
                    "content_hash": self.checkpoint_envelope_content_hash(incomplete),
                }
            )
            session.add(
                BranchCheckpointModel(
                    checkpoint_id=record.checkpoint_id,
                    run_id=record.run_id,
                    branch_id=record.branch_id,
                    parent_checkpoint_id=record.parent_checkpoint_id,
                    sequence=record.sequence,
                    kind=record.kind,
                    season=record.season,
                    week=record.week,
                    event_id=record.event_id,
                    event_sequence=record.event_sequence,
                    command_id=record.command_id,
                    command_kind=record.command_kind,
                    command_boundary=record.command_boundary,
                    config_version=record.config_version,
                    config_fingerprint=record.config_fingerprint,
                    world_id=record.world_id,
                    world_fingerprint=record.world_fingerprint,
                    global_seed=record.global_seed,
                    branch_seed=record.branch_seed,
                    seed_namespace_json=_to_json(record.seed_namespace),
                    payload_schema_version=record.payload_schema_version,
                    content_hash_algorithm="sha256",
                    content_hash=record.content_hash,
                    payload_json=_to_json(record.payload),
                )
            )
            if (
                session.execute(
                    update(RunBranchModel)
                    .where(
                        RunBranchModel.branch_id == command.branch_id,
                        RunBranchModel.run_id == command.product_run_id,
                        RunBranchModel.head_checkpoint_id == head,
                    )
                    .values(head_checkpoint_id=checkpoint_id)
                ).rowcount
                != 1
            ):
                raise BranchSimulationConflictError("Branch head changed concurrently")
            if (
                session.execute(
                    update(BranchStateModel)
                    .where(
                        BranchStateModel.branch_id == command.branch_id,
                        BranchStateModel.run_id == command.product_run_id,
                        BranchStateModel.head_checkpoint_id == head,
                    )
                    .values(head_checkpoint_id=checkpoint_id)
                ).rowcount
                != 1
            ):
                raise BranchSimulationConflictError(
                    "BranchState head changed concurrently"
                )
            result = BranchSimulateWorldTourFinalsResult(
                command.product_run_id,
                command.branch_id,
                legacy_id,
                command.command_id,
                fingerprint,
                False,
                head,
                checkpoint_id,
                *locator,
                *locator,
                False,
                finals,
            )
            result_json = {**result.__dict__, "finals": finals.model_dump(mode="json")}
            session.add(
                BranchSimulationCommandModel(
                    command_id=command.command_id,
                    product_run_id=command.product_run_id,
                    branch_id=command.branch_id,
                    action_kind="simulate_world_tour_finals",
                    expected_head_checkpoint_id=head,
                    previous_head_checkpoint_id=head,
                    resulting_head_checkpoint_id=checkpoint_id,
                    legacy_simulation_run_id=legacy_id,
                    request_fingerprint=fingerprint,
                    result_json=_to_json(result_json),
                    audit_reason=command.audit_reason,
                )
            )
            try:
                session.flush()
            except IntegrityError as exc:
                raise BranchSimulationConflictError(
                    "concurrent Branch World Tour Finals command conflict"
                ) from exc
            return result

    def _get_branch_simulation_command_replay(
        self,
        command: BranchSimulateNextMatchCommand
        | BranchSimulateNextRoundCommand
        | BranchSimulateNextWeekCommand
        | BranchSimulateNextTournamentCommand,
        action: _BranchSimulationActionSpec,
    ) -> (
        BranchSimulateNextMatchResult
        | BranchSimulateNextRoundResult
        | BranchSimulateNextWeekResult
        | BranchSimulateNextTournamentResult
        | None
    ):
        """Journal-only idempotency check; deliberately performs no Branch resolution."""
        if (
            not all(
                isinstance(v, str) and v.strip()
                for v in (
                    command.product_run_id,
                    command.branch_id,
                    command.expected_head_checkpoint_id,
                    command.command_id,
                    command.audit_reason,
                )
            )
            or command.explicit_confirmation is not True
        ):
            raise BranchSimulationValidationError(
                f"{action.label} requires non-empty identifiers, audit reason, and explicit confirmation"
            )
        normalized = {
            k: (v.strip() if isinstance(v, str) else v)
            for k, v in command.__dict__.items()
        }
        fingerprint = hashlib.sha256(
            self.canonical_json(
                {
                    "product_run_id": normalized["product_run_id"],
                    "branch_id": normalized["branch_id"],
                    "expected_head_checkpoint_id": normalized[
                        "expected_head_checkpoint_id"
                    ],
                    "action_kind": action.action_kind,
                    "audit_reason": normalized["audit_reason"],
                    "explicit_confirmation": True,
                }
            ).encode("utf-8")
        ).hexdigest()
        with self._session_factory() as session:
            existing = session.get(
                BranchSimulationCommandModel, normalized["command_id"]
            )
            if existing is None:
                return None
            if existing.request_fingerprint != fingerprint:
                raise BranchSimulationIdempotencyConflictError(
                    f"command_id already exists with different {action.label} request"
                )
            return action.result_type(
                **{**_from_json(existing.result_json), "idempotent_replay": True}
            )

    def simulate_next_match_on_branch_atomically(
        self,
        command: BranchSimulateNextMatchCommand,
        *,
        step: object,
        reviewed_pre_state: object | None = None,
        reviewed_pre_state_fingerprint: str,
    ) -> BranchSimulateNextMatchResult:
        return self._simulate_on_branch_atomically(
            command,
            action=_NEXT_MATCH_ACTION,
            step=step,
            reviewed_pre_state=reviewed_pre_state,
            reviewed_pre_state_fingerprint=reviewed_pre_state_fingerprint,
        )  # type: ignore[return-value]

    def simulate_next_round_on_branch_atomically(
        self,
        command: BranchSimulateNextRoundCommand,
        *,
        step: object,
        reviewed_pre_state: object | None = None,
        reviewed_pre_state_fingerprint: str,
    ) -> BranchSimulateNextRoundResult:
        return self._simulate_on_branch_atomically(
            command,
            action=_NEXT_ROUND_ACTION,
            step=step,
            reviewed_pre_state=reviewed_pre_state,
            reviewed_pre_state_fingerprint=reviewed_pre_state_fingerprint,
        )  # type: ignore[return-value]

    def simulate_next_week_on_branch_atomically(
        self,
        command: BranchSimulateNextWeekCommand,
        *,
        step: object,
        reviewed_pre_state: object,
        reviewed_pre_state_fingerprint: str,
    ) -> BranchSimulateNextWeekResult:
        return self._simulate_on_branch_atomically(
            command,
            action=_NEXT_WEEK_ACTION,
            step=step,
            reviewed_pre_state=reviewed_pre_state,
            reviewed_pre_state_fingerprint=reviewed_pre_state_fingerprint,
        )  # type: ignore[return-value]

    def simulate_next_tournament_on_branch_atomically(
        self,
        command: BranchSimulateNextTournamentCommand,
        *,
        step: object,
        reviewed_pre_state: object,
        reviewed_pre_state_fingerprint: str,
    ) -> BranchSimulateNextTournamentResult:
        return self._simulate_on_branch_atomically(
            command,
            action=_NEXT_TOURNAMENT_ACTION,
            step=step,
            reviewed_pre_state=reviewed_pre_state,
            reviewed_pre_state_fingerprint=reviewed_pre_state_fingerprint,
        )  # type: ignore[return-value]

    def simulate_full_season_on_branch_atomically(
        self,
        command: BranchSimulateFullSeasonCommand,
        *,
        step: object,
        reviewed_pre_state: object,
        reviewed_pre_state_fingerprint: str,
    ) -> BranchSimulateFullSeasonResult:
        return self._simulate_on_branch_atomically(
            command,
            action=_FULL_SEASON_ACTION,
            step=step,
            reviewed_pre_state=reviewed_pre_state,
            reviewed_pre_state_fingerprint=reviewed_pre_state_fingerprint,
        )  # type: ignore[return-value]

    def _simulate_on_branch_atomically(
        self,
        command: BranchSimulateNextMatchCommand
        | BranchSimulateNextRoundCommand
        | BranchSimulateNextWeekCommand
        | BranchSimulateNextTournamentCommand,
        *,
        action: _BranchSimulationActionSpec,
        step: object,
        reviewed_pre_state: object | None,
        reviewed_pre_state_fingerprint: str,
    ) -> (
        BranchSimulateNextMatchResult
        | BranchSimulateNextRoundResult
        | BranchSimulateNextWeekResult
        | BranchSimulateNextTournamentResult
    ):
        """Commit one legacy progression step, checkpoint, locators, and journal as one unit."""
        if (
            not all(
                isinstance(v, str) and v.strip()
                for v in (
                    command.product_run_id,
                    command.branch_id,
                    command.expected_head_checkpoint_id,
                    command.command_id,
                    command.audit_reason,
                )
            )
            or command.explicit_confirmation is not True
        ):
            raise BranchSimulationValidationError(
                f"{action.label} requires non-empty identifiers, audit reason, and explicit confirmation"
            )
        command = type(command)(
            **{
                k: (v.strip() if isinstance(v, str) else v)
                for k, v in command.__dict__.items()
            }
        )
        canonical = {
            "product_run_id": command.product_run_id,
            "branch_id": command.branch_id,
            "expected_head_checkpoint_id": command.expected_head_checkpoint_id,
            "action_kind": action.action_kind,
            "audit_reason": command.audit_reason,
            "explicit_confirmation": True,
        }
        fingerprint = hashlib.sha256(
            self.canonical_json(canonical).encode("utf-8")
        ).hexdigest()
        with self._session_factory.begin() as session:
            existing = session.get(BranchSimulationCommandModel, command.command_id)
            if existing is not None:
                if existing.request_fingerprint != fingerprint:
                    raise BranchSimulationIdempotencyConflictError(
                        f"command_id already exists with different {action.label} request"
                    )
                data = _from_json(existing.result_json)
                return action.result_type(**{**data, "idempotent_replay": True})
            container = session.get(RunContainerModel, command.product_run_id)
            if container is None:
                raise KeyError(f"product_run_id {command.product_run_id} was not found")
            if (
                container.storage_kind == "built_in"
                or container.read_only
                or container.status != "active"
            ):
                raise BranchSimulationConflictError(
                    "product run is not writable and active"
                )
            branch = session.get(RunBranchModel, command.branch_id)
            if branch is None:
                raise KeyError(f"branch_id {command.branch_id} was not found")
            if branch.run_id != command.product_run_id:
                raise BranchSimulationConflictError(
                    "branch belongs to another product run"
                )
            legacy_id = (branch.legacy_simulation_run_id or "").strip()
            if branch.read_only or branch.status != "active" or not legacy_id:
                raise BranchSimulationConflictError(
                    "branch is not writable and active with a legacy binding"
                )
            legacy = session.get(SimulationRunModel, legacy_id)
            state_model = session.get(SeasonStateModel, legacy_id)
            if legacy is None:
                raise KeyError(f"legacy SimulationRun {legacy_id} was not found")
            if state_model is None:
                raise BranchSimulationConflictError(
                    "legacy SimulationRun has no SeasonState"
                )
            branch_state = session.get(BranchStateModel, command.branch_id)
            if branch_state is None:
                raise BranchSimulationConflictError("BranchState was not found")
            if (
                branch_state.run_id != command.product_run_id
                or branch.head_checkpoint_id != branch_state.head_checkpoint_id
            ):
                raise BranchSimulationConflictError(
                    "Branch and BranchState heads disagree"
                )
            head = branch.head_checkpoint_id
            if head != command.expected_head_checkpoint_id:
                raise BranchSimulationConflictError("expected head checkpoint is stale")
            checkpoint = session.get(BranchCheckpointModel, head)
            if checkpoint is None:
                raise KeyError(f"expected checkpoint {head} was not found")
            if (
                checkpoint.branch_id != command.branch_id
                or checkpoint.run_id != command.product_run_id
            ):
                raise BranchSimulationConflictError(
                    "effective head checkpoint is incoherent"
                )
            if checkpoint.kind not in {
                BRANCH_CHECKPOINT_KIND_INITIAL,
                BRANCH_CHECKPOINT_KIND_CURRENT_STATE_CAPTURE,
                BRANCH_CHECKPOINT_KIND_BRANCH_FORK_START,
            }:
                raise BranchSimulationConflictError(
                    "effective head checkpoint kind cannot prove current legacy state"
                )
            payload = _from_json(checkpoint.payload_json)
            if checkpoint.kind != BRANCH_CHECKPOINT_KIND_BRANCH_FORK_START:
                captured = (
                    payload.get("season_state") if isinstance(payload, dict) else None
                )
                if not isinstance(captured, dict) or _to_json(captured) != _to_json(
                    self._season_state_payload_in_session(
                        session=session, model=state_model
                    )
                ):
                    raise BranchSimulationConflictError(
                        "effective head does not match current legacy state"
                    )
            elif (
                not isinstance(payload, dict)
                or payload.get("target_legacy_simulation_run_id") != legacy_id
            ):
                raise BranchSimulationConflictError(
                    "fork head provenance cannot prove selected legacy namespace"
                )
            before = self._season_state_payload_in_session(
                session=session, model=state_model
            )
            if self.checkpoint_content_hash(before) != reviewed_pre_state_fingerprint:
                raise BranchSimulationConflictError(
                    f"legacy SeasonState changed after {action.label} review"
                )
            previous_locator = (
                branch_state.current_season,
                branch_state.current_week,
                branch_state.current_event_id,
                branch_state.current_event_sequence,
            )
            self._persist_branch_simulation_step_in_session(
                session=session,
                run_id=legacy_id,
                step=step,
                reviewed_pre_state=reviewed_pre_state,
            )
            # Materialize pending tournament artifacts before capturing the
            # canonical state represented by the new effective head.
            session.flush()
            after_model = session.get(SeasonStateModel, legacy_id)
            after = self._season_state_payload_in_session(
                session=session, model=after_model
            )
            active = (
                step.season_state.active_tournament.event
                if step.season_state.active_tournament
                else None
            )
            sequence = (
                session.execute(
                    select(func.max(BranchCheckpointModel.sequence)).where(
                        BranchCheckpointModel.branch_id == command.branch_id
                    )
                ).scalar_one()
                or 0
            )
            checkpoint_id = (
                "checkpoint-"
                + hashlib.sha256(
                    (command.branch_id + "\x00" + command.command_id).encode()
                ).hexdigest()[:24]
            )
            summary = action.summary_builder(step)
            if action.action_kind == "simulate_full_season":
                summary["completed_in_command_count"] = len(
                    step.season_state.completed_event_ids
                ) - len(reviewed_pre_state.completed_event_ids)
            checkpoint_payload = {
                "run_id": command.product_run_id,
                "branch_id": command.branch_id,
                "legacy_simulation_run_id": legacy_id,
                "parent_checkpoint_id": head,
                "season_state": after,
                "before_state_fingerprint": self.checkpoint_content_hash(before),
                "after_state_fingerprint": self.checkpoint_content_hash(after),
                "simulation_result": summary,
                "command_id": command.command_id,
                "request_fingerprint": fingerprint,
                "provenance": {
                    "world_id": container.world_id,
                    "config_version": container.config_version,
                    "config_fingerprint": container.config_fingerprint,
                    "global_seed": container.global_seed,
                },
            }
            incomplete = BranchCheckpointRecord(
                checkpoint_id,
                command.product_run_id,
                command.branch_id,
                head,
                int(sequence) + 1,
                BRANCH_CHECKPOINT_KIND_CURRENT_STATE_CAPTURE,
                step.season_state.season,
                active.week if active else None,
                active.event_id if active else None,
                step.season_state.next_event_index if active else None,
                command.command_id,
                action.checkpoint_command_kind,
                action.checkpoint_command_boundary,
                container.config_version,
                container.config_fingerprint,
                container.world_id,
                container.world_package_fingerprint,
                container.global_seed,
                branch.branch_seed,
                {
                    "hierarchy": ["global", "branch"],
                    "global_seed": container.global_seed,
                    "branch_seed": branch.branch_seed,
                },
                "branch_checkpoint_payload_v1",
                "sha256",
                "",
                checkpoint_payload,
            )
            record = BranchCheckpointRecord(
                **{
                    **incomplete.__dict__,
                    "content_hash": self.checkpoint_envelope_content_hash(incomplete),
                }
            )
            session.add(
                BranchCheckpointModel(
                    checkpoint_id=record.checkpoint_id,
                    run_id=record.run_id,
                    branch_id=record.branch_id,
                    parent_checkpoint_id=record.parent_checkpoint_id,
                    sequence=record.sequence,
                    kind=record.kind,
                    season=record.season,
                    week=record.week,
                    event_id=record.event_id,
                    event_sequence=record.event_sequence,
                    command_id=record.command_id,
                    command_kind=record.command_kind,
                    command_boundary=record.command_boundary,
                    config_version=record.config_version,
                    config_fingerprint=record.config_fingerprint,
                    world_id=record.world_id,
                    world_fingerprint=record.world_fingerprint,
                    global_seed=record.global_seed,
                    branch_seed=record.branch_seed,
                    seed_namespace_json=_to_json(record.seed_namespace),
                    payload_schema_version=record.payload_schema_version,
                    content_hash_algorithm="sha256",
                    content_hash=record.content_hash,
                    payload_json=_to_json(record.payload),
                )
            )
            branch_updated = session.execute(
                update(RunBranchModel)
                .where(
                    RunBranchModel.branch_id == command.branch_id,
                    RunBranchModel.run_id == command.product_run_id,
                    RunBranchModel.head_checkpoint_id == head,
                )
                .values(head_checkpoint_id=checkpoint_id)
            ).rowcount
            state_updated = session.execute(
                update(BranchStateModel)
                .where(
                    BranchStateModel.branch_id == command.branch_id,
                    BranchStateModel.run_id == command.product_run_id,
                    BranchStateModel.head_checkpoint_id == head,
                )
                .values(
                    head_checkpoint_id=checkpoint_id,
                    current_season=record.season,
                    current_week=record.week,
                    current_event_id=record.event_id,
                    current_event_sequence=record.event_sequence,
                )
            ).rowcount
            if branch_updated != 1 or state_updated != 1:
                raise BranchSimulationConflictError("Branch head changed concurrently")
            result = action.result_type(
                command.product_run_id,
                command.branch_id,
                legacy_id,
                command.command_id,
                fingerprint,
                False,
                head,
                checkpoint_id,
                previous_locator[0]
                if previous_locator[0] is not None
                else before["season"],
                previous_locator[1],
                previous_locator[2],
                previous_locator[3],
                record.season,
                record.week,
                record.event_id,
                record.event_sequence,
                False,
                summary,
            )
            session.add(
                BranchSimulationCommandModel(
                    command_id=command.command_id,
                    product_run_id=command.product_run_id,
                    branch_id=command.branch_id,
                    action_kind=action.action_kind,
                    expected_head_checkpoint_id=head,
                    previous_head_checkpoint_id=head,
                    resulting_head_checkpoint_id=checkpoint_id,
                    legacy_simulation_run_id=legacy_id,
                    request_fingerprint=fingerprint,
                    result_json=_to_json(result.__dict__),
                    audit_reason=command.audit_reason,
                )
            )
            try:
                session.flush()
            except IntegrityError as exc:
                raise BranchSimulationConflictError(
                    f"concurrent {action.label} command conflict"
                ) from exc
            return result

    def list_run_branches(self, *, run_id: str | None = None) -> list[RunBranchRecord]:
        with self._session_factory() as session:
            statement = select(RunBranchModel).order_by(RunBranchModel.branch_id)
            if run_id is not None:
                statement = statement.where(RunBranchModel.run_id == run_id)
            models = session.execute(statement).scalars().all()
            official_by_run = {
                container.run_id: container.official_branch_id
                for container in session.execute(select(RunContainerModel)).scalars()
            }
            return [
                self._to_run_branch(
                    model, official_branch_id=official_by_run.get(model.run_id)
                )
                for model in models
            ]

    def ensure_default_branch_for_simulation_run(
        self, *, simulation_run_id: str
    ) -> RunBranchRecord | None:
        container = self.get_run_container_for_simulation_run(
            simulation_run_id=simulation_run_id
        )
        if container is None:
            return None
        branch_id = self.deterministic_default_branch_id(
            run_id=container.run_id, legacy_simulation_run_id=simulation_run_id
        )
        record = self.create_run_branch(
            RunBranchRecord(
                branch_id=branch_id,
                run_id=container.run_id,
                display_name="Main",
                status="active",
                read_only=container.read_only,
                branch_seed=container.global_seed,
                forked_from_branch_id=None,
                forked_from_checkpoint_id=None,
                head_checkpoint_id=None,
                legacy_simulation_run_id=simulation_run_id,
                metadata={},
            )
        )
        with self._session_factory.begin() as session:
            model = session.get(RunContainerModel, container.run_id)
            if model is not None and model.official_branch_id is None:
                model.official_branch_id = branch_id
        return self.get_run_branch(branch_id=record.branch_id)

    def backfill_default_branches_for_existing_run_containers(self) -> None:
        self.backfill_run_containers_for_existing_simulation_runs()
        for legacy in self.list_simulation_runs():
            self.ensure_default_branch_for_simulation_run(
                simulation_run_id=legacy.run_id
            )

    @staticmethod
    def _to_branch_state(model: BranchStateModel) -> RunBranchStateRecord:
        return RunBranchStateRecord(
            branch_id=model.branch_id,
            run_id=model.run_id,
            head_checkpoint_id=model.head_checkpoint_id,
            current_season=model.current_season,
            current_week=model.current_week,
            current_event_id=model.current_event_id,
            current_event_sequence=model.current_event_sequence,
            state_schema_version=model.state_schema_version,
            status=model.status,
            metadata=_from_json(model.metadata_json),
        )

    def create_or_update_branch_state(
        self, record: RunBranchStateRecord
    ) -> RunBranchStateRecord:
        with self._session_factory.begin() as session:
            model = session.get(BranchStateModel, record.branch_id)
            values = {
                "run_id": record.run_id,
                "head_checkpoint_id": record.head_checkpoint_id,
                "current_season": record.current_season,
                "current_week": record.current_week,
                "current_event_id": record.current_event_id,
                "current_event_sequence": record.current_event_sequence,
                "state_schema_version": record.state_schema_version,
                "status": record.status,
                "metadata_json": _to_json(record.metadata),
            }
            if model is None:
                session.add(BranchStateModel(branch_id=record.branch_id, **values))
            else:
                for field, value in values.items():
                    setattr(model, field, value)
        return self.get_branch_state(branch_id=record.branch_id)  # type: ignore[return-value]

    def get_branch_state(self, *, branch_id: str) -> RunBranchStateRecord | None:
        with self._session_factory() as session:
            model = session.get(BranchStateModel, branch_id)
            return self._to_branch_state(model) if model is not None else None

    def list_branch_states(
        self, *, run_id: str | None = None
    ) -> list[RunBranchStateRecord]:
        with self._session_factory() as session:
            statement = select(BranchStateModel).order_by(BranchStateModel.branch_id)
            if run_id is not None:
                statement = statement.where(BranchStateModel.run_id == run_id)
            return [
                self._to_branch_state(model)
                for model in session.execute(statement).scalars()
            ]

    def ensure_branch_state_for_branch(
        self, *, branch_id: str
    ) -> RunBranchStateRecord | None:
        branch = self.get_run_branch(branch_id=branch_id)
        if branch is None:
            return None
        return self.ensure_branch_state_for_checkpoint(
            checkpoint_id=branch.head_checkpoint_id, branch=branch
        )

    def ensure_branch_state_for_checkpoint(
        self, *, checkpoint_id: str | None, branch: RunBranchRecord | None = None
    ) -> RunBranchStateRecord | None:
        if branch is None:
            if checkpoint_id is None:
                return None
            checkpoint = self.get_branch_checkpoint(checkpoint_id=checkpoint_id)
            if checkpoint is None:
                return None
            branch = self.get_run_branch(branch_id=checkpoint.branch_id)
        if branch is None:
            return None
        checkpoint = (
            self.get_branch_checkpoint(checkpoint_id=checkpoint_id)
            if checkpoint_id is not None
            else None
        )
        return self.create_or_update_branch_state(
            RunBranchStateRecord(
                branch_id=branch.branch_id,
                run_id=branch.run_id,
                head_checkpoint_id=checkpoint_id,
                current_season=checkpoint.season if checkpoint else None,
                current_week=checkpoint.week if checkpoint else None,
                current_event_id=checkpoint.event_id if checkpoint else None,
                current_event_sequence=checkpoint.event_sequence
                if checkpoint
                else None,
                state_schema_version="branch_state_v1",
                status=branch.status,
                metadata={},
            )
        )

    def backfill_branch_states_for_existing_branches(self) -> None:
        for branch in self.list_run_branches():
            self.ensure_branch_state_for_branch(branch_id=branch.branch_id)

    @staticmethod
    def canonical_json(payload: object) -> str:
        """Serialize deterministic JSON for payload hashes and checkpoint envelopes."""
        return json.dumps(
            payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False
        )

    @classmethod
    def checkpoint_content_hash(cls, payload: dict[str, object]) -> str:
        """Return a payload-only hash (for example, ``admin_actions_hash``)."""
        return hashlib.sha256(cls.canonical_json(payload).encode("utf-8")).hexdigest()

    @staticmethod
    def checkpoint_hash_envelope(record: BranchCheckpointRecord) -> dict[str, object]:
        """Return the deterministic, immutable fields protected by a checkpoint hash."""
        return {
            "checkpoint_id": record.checkpoint_id,
            "run_id": record.run_id,
            "branch_id": record.branch_id,
            "parent_checkpoint_id": record.parent_checkpoint_id,
            "sequence": record.sequence,
            "kind": record.kind,
            "season": record.season,
            "week": record.week,
            "event_id": record.event_id,
            "event_sequence": record.event_sequence,
            "command_id": record.command_id,
            "command_kind": record.command_kind,
            "command_boundary": record.command_boundary,
            "config_version": record.config_version,
            "config_fingerprint": record.config_fingerprint,
            "world_id": record.world_id,
            "world_fingerprint": record.world_fingerprint,
            "global_seed": record.global_seed,
            "branch_seed": record.branch_seed,
            "seed_namespace": record.seed_namespace,
            "payload_schema_version": record.payload_schema_version,
            "payload": record.payload,
        }

    @classmethod
    def checkpoint_envelope_content_hash(cls, record: BranchCheckpointRecord) -> str:
        """Return the SHA-256 hash of the full deterministic checkpoint envelope."""
        return hashlib.sha256(
            cls.canonical_json(cls.checkpoint_hash_envelope(record)).encode("utf-8")
        ).hexdigest()

    @staticmethod
    def _to_branch_checkpoint(model: BranchCheckpointModel) -> BranchCheckpointRecord:
        return BranchCheckpointRecord(
            checkpoint_id=model.checkpoint_id,
            run_id=model.run_id,
            branch_id=model.branch_id,
            parent_checkpoint_id=model.parent_checkpoint_id,
            sequence=model.sequence,
            kind=model.kind,
            season=model.season,
            week=model.week,
            event_id=model.event_id,
            event_sequence=model.event_sequence,
            command_id=model.command_id,
            command_kind=model.command_kind,
            command_boundary=model.command_boundary,
            config_version=model.config_version,
            config_fingerprint=model.config_fingerprint,
            world_id=model.world_id,
            world_fingerprint=model.world_fingerprint,
            global_seed=model.global_seed,
            branch_seed=model.branch_seed,
            seed_namespace=_from_json(model.seed_namespace_json),
            payload_schema_version=model.payload_schema_version,
            content_hash_algorithm=model.content_hash_algorithm,
            content_hash=model.content_hash,
            payload=_from_json(model.payload_json),
        )

    def next_checkpoint_sequence(self, *, branch_id: str) -> int:
        with self._session_factory() as session:
            value = session.execute(
                select(func.max(BranchCheckpointModel.sequence)).where(
                    BranchCheckpointModel.branch_id == branch_id
                )
            ).scalar_one()
            return 1 if value is None else int(value) + 1

    def get_branch_checkpoint(
        self, *, checkpoint_id: str
    ) -> BranchCheckpointRecord | None:
        with self._session_factory() as session:
            model = session.get(BranchCheckpointModel, checkpoint_id)
            return self._to_branch_checkpoint(model) if model is not None else None

    def get_branch_checkpoint_season_state(
        self, *, product_run_id: str, branch_id: str, checkpoint_id: str
    ) -> HistoricalBranchSeasonStateRecord:
        """Validate checkpoint identity, integrity and its canonical historical SeasonState."""
        if self.get_run_container(run_id=product_run_id) is None:
            raise KeyError(f"product Run {product_run_id} was not found")
        branch = self.get_run_branch(branch_id=branch_id)
        if branch is None or branch.run_id != product_run_id:
            raise KeyError(
                f"Branch {branch_id} was not found in product Run {product_run_id}"
            )
        try:
            checkpoint = self.get_branch_checkpoint(checkpoint_id=checkpoint_id)
        except (TypeError, ValueError, json.JSONDecodeError) as exc:
            raise HistoricalSeasonStateUnavailableError(
                "historical SeasonState unavailable: malformed checkpoint payload JSON"
            ) from exc
        if (
            checkpoint is None
            or checkpoint.run_id != product_run_id
            or checkpoint.branch_id != branch_id
            or checkpoint.checkpoint_id != checkpoint_id
        ):
            raise KeyError(
                f"checkpoint {checkpoint_id} was not found in Branch {branch_id} of product Run {product_run_id}"
            )
        if not self.verify_branch_checkpoint_hash(checkpoint_id=checkpoint_id):
            raise HistoricalSeasonStateUnavailableError(
                "historical SeasonState unavailable: checkpoint content integrity validation failed"
            )
        if checkpoint.payload_schema_version != "branch_checkpoint_payload_v1":
            raise HistoricalSeasonStateUnavailableError(
                "historical SeasonState unavailable: unsupported checkpoint payload schema"
            )
        payload = checkpoint.payload
        if not isinstance(payload, dict) or not isinstance(
            payload.get("season_state"), dict
        ):
            raise HistoricalSeasonStateUnavailableError(
                "historical SeasonState unavailable: checkpoint has no canonical season_state"
            )
        for key, expected in (("run_id", product_run_id), ("branch_id", branch_id)):
            if key in payload and payload[key] != expected:
                raise HistoricalSeasonStateUnavailableError(
                    f"historical SeasonState unavailable: payload {key} identity is inconsistent"
                )
        try:
            season_state = SeasonState.model_validate(payload["season_state"])
        except Exception as exc:
            raise HistoricalSeasonStateUnavailableError(
                "historical SeasonState unavailable: malformed canonical season_state"
            ) from exc
        return HistoricalBranchSeasonStateRecord(
            product_run_id,
            branch_id,
            checkpoint_id,
            checkpoint.sequence,
            checkpoint.kind,
            checkpoint.content_hash,
            checkpoint.payload_schema_version,
            checkpoint.season,
            checkpoint.week,
            checkpoint.event_id,
            checkpoint.event_sequence,
            season_state,
        )

    def get_branch_checkpoint_by_command_id(
        self, *, branch_id: str, command_id: str
    ) -> BranchCheckpointRecord | None:
        with self._session_factory() as session:
            model = session.execute(
                select(BranchCheckpointModel).where(
                    BranchCheckpointModel.branch_id == branch_id,
                    BranchCheckpointModel.command_id == command_id,
                )
            ).scalar_one_or_none()
            return self._to_branch_checkpoint(model) if model is not None else None

    def get_initial_branch_checkpoint(
        self, *, branch_id: str
    ) -> BranchCheckpointRecord | None:
        with self._session_factory() as session:
            model = (
                session.execute(
                    select(BranchCheckpointModel).where(
                        BranchCheckpointModel.branch_id == branch_id,
                        BranchCheckpointModel.kind == BRANCH_CHECKPOINT_KIND_INITIAL,
                    )
                )
                .scalars()
                .first()
            )
            return self._to_branch_checkpoint(model) if model is not None else None

    def get_event_completed_branch_checkpoint(
        self, *, branch_id: str, event_sequence: int
    ) -> BranchCheckpointRecord | None:
        """Return the sole capture-only event boundary for a branch/event sequence."""
        with self._session_factory() as session:
            model = (
                session.execute(
                    select(BranchCheckpointModel).where(
                        BranchCheckpointModel.branch_id == branch_id,
                        BranchCheckpointModel.kind
                        == BRANCH_CHECKPOINT_KIND_EVENT_COMPLETED,
                        BranchCheckpointModel.event_sequence == event_sequence,
                    )
                )
                .scalars()
                .first()
            )
            return self._to_branch_checkpoint(model) if model is not None else None

    def get_week_completed_branch_checkpoint(
        self, *, branch_id: str, season: int, week: int
    ) -> BranchCheckpointRecord | None:
        """Return the sole capture-only completed-week boundary for a branch/week."""
        with self._session_factory() as session:
            model = (
                session.execute(
                    select(BranchCheckpointModel).where(
                        BranchCheckpointModel.branch_id == branch_id,
                        BranchCheckpointModel.kind
                        == BRANCH_CHECKPOINT_KIND_WEEK_COMPLETED,
                        BranchCheckpointModel.season == season,
                        BranchCheckpointModel.week == week,
                    )
                )
                .scalars()
                .first()
            )
            return self._to_branch_checkpoint(model) if model is not None else None

    def get_admin_action_applied_branch_checkpoint(
        self, *, branch_id: str, action_sequence: int
    ) -> BranchCheckpointRecord | None:
        """Return the sole R3H capture for a legacy ordered admin-action sequence."""
        for checkpoint in self.list_branch_checkpoints(branch_id=branch_id):
            if checkpoint.kind != BRANCH_CHECKPOINT_KIND_ADMIN_ACTION_APPLIED:
                continue
            action = checkpoint.payload.get("admin_action", {})
            if (
                isinstance(action, dict)
                and action.get("action_sequence") == action_sequence
            ):
                return checkpoint
        return None

    def get_season_rollover_branch_checkpoint(
        self, *, branch_id: str, from_season: int, to_season: int
    ) -> BranchCheckpointRecord | None:
        """Find the sole capture-only checkpoint for a persisted rollover locator."""
        for checkpoint in self.list_branch_checkpoints(branch_id=branch_id):
            rollover = checkpoint.payload.get("rollover", {})
            if (
                checkpoint.kind == BRANCH_CHECKPOINT_KIND_SEASON_ROLLOVER
                and isinstance(rollover, dict)
                and rollover.get("from_season") == from_season
                and rollover.get("to_season") == to_season
            ):
                return checkpoint
        return None

    def list_branch_checkpoints(
        self, *, branch_id: str | None = None, run_id: str | None = None
    ) -> list[BranchCheckpointRecord]:
        with self._session_factory() as session:
            statement = select(BranchCheckpointModel)
            if branch_id is not None:
                statement = statement.where(
                    BranchCheckpointModel.branch_id == branch_id
                )
            if run_id is not None:
                statement = statement.where(BranchCheckpointModel.run_id == run_id)
            return [
                self._to_branch_checkpoint(model)
                for model in session.execute(
                    statement.order_by(
                        BranchCheckpointModel.branch_id, BranchCheckpointModel.sequence
                    )
                ).scalars()
            ]

    def verify_branch_checkpoint_hash(self, *, checkpoint_id: str) -> bool:
        record = self.get_branch_checkpoint(checkpoint_id=checkpoint_id)
        return (
            record is not None
            and record.content_hash_algorithm == "sha256"
            and self.checkpoint_envelope_content_hash(record) == record.content_hash
        )

    def create_branch_checkpoint(
        self, record: BranchCheckpointRecord
    ) -> BranchCheckpointRecord:
        if (
            record.content_hash_algorithm != "sha256"
            or self.checkpoint_envelope_content_hash(record) != record.content_hash
        ):
            raise ValueError("branch checkpoint content hash is invalid")
        with self._session_factory.begin() as session:
            existing = session.get(BranchCheckpointModel, record.checkpoint_id)
            if existing is not None:
                persisted = self._to_branch_checkpoint(existing)
                if persisted == record:
                    return persisted
                raise ValueError(
                    f"checkpoint_id {record.checkpoint_id} already exists with different content"
                )
            by_command = session.execute(
                select(BranchCheckpointModel).where(
                    BranchCheckpointModel.branch_id == record.branch_id,
                    BranchCheckpointModel.command_id == record.command_id,
                )
            ).scalar_one_or_none()
            if by_command is not None:
                return self._to_branch_checkpoint(by_command)
            if record.kind == BRANCH_CHECKPOINT_KIND_INITIAL:
                existing_initial = (
                    session.execute(
                        select(BranchCheckpointModel).where(
                            BranchCheckpointModel.branch_id == record.branch_id,
                            BranchCheckpointModel.kind
                            == BRANCH_CHECKPOINT_KIND_INITIAL,
                        )
                    )
                    .scalars()
                    .first()
                )
                if existing_initial is not None:
                    raise ValueError(
                        f"branch_id {record.branch_id} already has an initial checkpoint"
                    )
            if record.kind == BRANCH_CHECKPOINT_KIND_EVENT_COMPLETED:
                existing_event = (
                    session.execute(
                        select(BranchCheckpointModel).where(
                            BranchCheckpointModel.branch_id == record.branch_id,
                            BranchCheckpointModel.kind
                            == BRANCH_CHECKPOINT_KIND_EVENT_COMPLETED,
                            BranchCheckpointModel.event_sequence
                            == record.event_sequence,
                        )
                    )
                    .scalars()
                    .first()
                )
                if existing_event is not None:
                    raise ValueError(
                        f"branch_id {record.branch_id} already has an event_completed checkpoint "
                        f"for event_sequence {record.event_sequence}"
                    )
            if record.kind == BRANCH_CHECKPOINT_KIND_WEEK_COMPLETED:
                existing_week = (
                    session.execute(
                        select(BranchCheckpointModel).where(
                            BranchCheckpointModel.branch_id == record.branch_id,
                            BranchCheckpointModel.kind
                            == BRANCH_CHECKPOINT_KIND_WEEK_COMPLETED,
                            BranchCheckpointModel.season == record.season,
                            BranchCheckpointModel.week == record.week,
                        )
                    )
                    .scalars()
                    .first()
                )
                if existing_week is not None:
                    raise ValueError(
                        f"branch_id {record.branch_id} already has a week_completed checkpoint "
                        f"for season {record.season} week {record.week}"
                    )
            expected = session.execute(
                select(func.max(BranchCheckpointModel.sequence)).where(
                    BranchCheckpointModel.branch_id == record.branch_id
                )
            ).scalar_one()
            if record.sequence != (1 if expected is None else int(expected) + 1):
                raise ValueError("branch checkpoint sequence must increase by one")
            if (
                record.kind == BRANCH_CHECKPOINT_KIND_INITIAL
                and record.parent_checkpoint_id is not None
            ):
                raise ValueError("initial checkpoint parent must be null")
            session.add(
                BranchCheckpointModel(
                    checkpoint_id=record.checkpoint_id,
                    run_id=record.run_id,
                    branch_id=record.branch_id,
                    parent_checkpoint_id=record.parent_checkpoint_id,
                    sequence=record.sequence,
                    kind=record.kind,
                    season=record.season,
                    week=record.week,
                    event_id=record.event_id,
                    event_sequence=record.event_sequence,
                    command_id=record.command_id,
                    command_kind=record.command_kind,
                    command_boundary=record.command_boundary,
                    config_version=record.config_version,
                    config_fingerprint=record.config_fingerprint,
                    world_id=record.world_id,
                    world_fingerprint=record.world_fingerprint,
                    global_seed=record.global_seed,
                    branch_seed=record.branch_seed,
                    seed_namespace_json=self.canonical_json(record.seed_namespace),
                    payload_schema_version=record.payload_schema_version,
                    content_hash_algorithm=record.content_hash_algorithm,
                    content_hash=record.content_hash,
                    payload_json=self.canonical_json(record.payload),
                )
            )
            try:
                session.flush()
            except IntegrityError as exc:
                raise ValueError(
                    f"branch checkpoint boundary conflict for branch_id {record.branch_id}"
                ) from exc
        return record

    def capture_initial_checkpoint_for_legacy_simulation_run(
        self, *, simulation_run_id: str, command_id: str | None = None
    ) -> BranchCheckpointRecord:
        legacy = self.get_simulation_run(run_id=simulation_run_id)
        if legacy is None:
            raise KeyError(f"run_id {simulation_run_id} was not found")
        branch = self.ensure_default_branch_for_simulation_run(
            simulation_run_id=simulation_run_id
        )
        if branch is None:
            raise KeyError(
                f"default branch for run_id {simulation_run_id} was not found"
            )
        state = self.load_season_state(run_id=simulation_run_id)
        if state is None:
            raise ValueError(f"run_id {simulation_run_id} has no season state")
        command_id = command_id or f"legacy-initial-capture:{simulation_run_id}"
        existing = self.get_branch_checkpoint_by_command_id(
            branch_id=branch.branch_id, command_id=command_id
        )
        if existing is not None:
            self.ensure_branch_state_for_branch(branch_id=branch.branch_id)
            return existing
        existing_initial = self.get_initial_branch_checkpoint(
            branch_id=branch.branch_id
        )
        if existing_initial is not None:
            self.ensure_branch_state_for_branch(branch_id=branch.branch_id)
            return existing_initial
        actions = [
            action.__dict__
            for action in self.list_admin_actions(run_id=simulation_run_id)
        ]
        seed_namespace = {
            "hierarchy": [
                "global",
                "season",
                "entries",
                "draws",
                "tournament_progression",
            ],
            "global_seed": legacy.seed,
            "branch_seed": branch.branch_seed,
        }
        payload: dict[str, object] = {
            "fork_capability": "not_forkable_player_state_not_migrated",
            "capture_mode": "legacy_initial_capture_only",
            "payload_schema_version": "branch_checkpoint_payload_v1",
            "run_id": branch.run_id,
            "branch_id": branch.branch_id,
            "legacy_simulation_run_id": simulation_run_id,
            "simulation_run": legacy.__dict__,
            "season_state": state.model_dump(mode="json"),
            "admin": {
                "actions": actions,
                "admin_actions_hash": self.checkpoint_content_hash(
                    {"actions": actions}
                ),
            },
            "provenance": {
                "world_id": legacy.world_id,
                "world_fingerprint": legacy.world_generation_fingerprint,
                "config_version": legacy.config_version,
                "config_fingerprint": legacy.config_fingerprint,
                "global_seed": legacy.seed,
                "branch_seed": branch.branch_seed,
                "seed_namespace": seed_namespace,
            },
            "limitations": {
                "player_state": "hash_only_or_not_migrated",
                "prospects": "legacy_run_scoped_not_captured_as_durable_identity",
                "forkable": False,
            },
        }
        separator = "\x00"
        checkpoint_identity = separator.join([branch.branch_id, command_id])
        checkpoint_suffix = hashlib.sha256(
            checkpoint_identity.encode("utf-8")
        ).hexdigest()[:24]
        checkpoint_id = f"checkpoint-{checkpoint_suffix}"
        checkpoint_without_hash = BranchCheckpointRecord(
            checkpoint_id=checkpoint_id,
            run_id=branch.run_id,
            branch_id=branch.branch_id,
            parent_checkpoint_id=None,
            sequence=self.next_checkpoint_sequence(branch_id=branch.branch_id),
            kind=BRANCH_CHECKPOINT_KIND_INITIAL,
            season=legacy.season,
            week=None,
            event_id=None,
            event_sequence=None,
            command_id=command_id,
            command_kind=BRANCH_CHECKPOINT_COMMAND_KIND_CAPTURE_INITIAL,
            command_boundary="after_legacy_state_load",
            config_version=legacy.config_version,
            config_fingerprint=legacy.config_fingerprint,
            world_id=legacy.world_id,
            world_fingerprint=legacy.world_generation_fingerprint,
            global_seed=legacy.seed,
            branch_seed=branch.branch_seed,
            seed_namespace=seed_namespace,
            payload_schema_version="branch_checkpoint_payload_v1",
            content_hash_algorithm="sha256",
            content_hash="",
            payload=payload,
        )
        checkpoint = BranchCheckpointRecord(
            **{
                **checkpoint_without_hash.__dict__,
                "content_hash": self.checkpoint_envelope_content_hash(
                    checkpoint_without_hash
                ),
            }
        )
        created = self.create_branch_checkpoint(checkpoint)
        with self._session_factory.begin() as session:
            model = session.get(RunBranchModel, branch.branch_id)
            if model is not None and model.head_checkpoint_id is None:
                model.head_checkpoint_id = created.checkpoint_id
        self.ensure_branch_state_for_branch(branch_id=branch.branch_id)
        return created

    def capture_current_checkpoint_for_legacy_simulation_run(
        self, *, simulation_run_id: str, command_id: str | None = None
    ) -> BranchCheckpointRecord:
        """Capture the legacy run's current state as an immutable, non-forkable checkpoint.

        This intentionally reads the legacy ``season_state`` and does not make branch
        state authoritative for simulation or provide replay/fork behavior.
        """
        legacy = self.get_simulation_run(run_id=simulation_run_id)
        if legacy is None:
            raise KeyError(f"run_id {simulation_run_id} was not found")
        branch = self.ensure_default_branch_for_simulation_run(
            simulation_run_id=simulation_run_id
        )
        if branch is None:
            raise KeyError(
                f"default branch for run_id {simulation_run_id} was not found"
            )
        state = self.load_season_state(run_id=simulation_run_id)
        if state is None:
            raise ValueError(f"run_id {simulation_run_id} has no season state")

        # BranchState is the mutable checkpoint-head locator.  Older branches may
        # not have one yet, in which case it is backfilled from run_branches.
        branch_state = self.get_branch_state(branch_id=branch.branch_id)
        if branch_state is None:
            branch_state = self.ensure_branch_state_for_branch(
                branch_id=branch.branch_id
            )
        effective_head_id = (
            branch_state.head_checkpoint_id
            if branch_state is not None
            else branch.head_checkpoint_id
        )
        if effective_head_id is None:
            raise ValueError(
                f"branch {branch.branch_id} has no existing head checkpoint; capture initial first"
            )
        parent = self.get_branch_checkpoint(checkpoint_id=effective_head_id)
        if parent is None:
            raise ValueError(
                f"branch {branch.branch_id} head checkpoint {effective_head_id} was not found"
            )

        actions = [
            action.__dict__
            for action in self.list_admin_actions(run_id=simulation_run_id)
        ]
        seed_namespace = {
            "hierarchy": [
                "global",
                "season",
                "entries",
                "draws",
                "tournament_progression",
            ],
            "global_seed": legacy.seed,
            "branch_seed": branch.branch_seed,
        }
        serialized_state = state.model_dump(mode="json")
        payload: dict[str, object] = {
            "fork_capability": "not_forkable_player_state_not_migrated",
            "capture_mode": "legacy_current_state_capture_only",
            "payload_schema_version": "branch_checkpoint_payload_v1",
            "run_id": branch.run_id,
            "branch_id": branch.branch_id,
            "legacy_simulation_run_id": simulation_run_id,
            "parent_checkpoint_id": effective_head_id,
            "simulation_run": legacy.__dict__,
            "season_state": serialized_state,
            "admin": {
                "actions": actions,
                "admin_actions_hash": self.checkpoint_content_hash(
                    {"actions": actions}
                ),
            },
            "provenance": {
                "world_id": legacy.world_id,
                "world_fingerprint": legacy.world_generation_fingerprint,
                "config_version": legacy.config_version,
                "config_fingerprint": legacy.config_fingerprint,
                "global_seed": legacy.seed,
                "branch_seed": branch.branch_seed,
                "seed_namespace": seed_namespace,
            },
            "limitations": {
                "forkable": False,
                "player_state": "hash_only_or_not_migrated",
                "prospects": "legacy_run_scoped_not_captured_as_durable_identity",
                "simulation_source": "legacy_simulation_run_state",
            },
        }
        # The default command identity represents the captured logical legacy state,
        # not the mutable branch head.  Keeping the parent out makes a repeated
        # no-command capture idempotent even after its first call advances the head.
        state_fingerprint = self.checkpoint_content_hash(
            {
                key: value
                for key, value in payload.items()
                if key != "parent_checkpoint_id"
            }
        )
        command_id = (
            command_id
            or f"legacy-current-capture:{simulation_run_id}:{state_fingerprint[:24]}"
        )
        existing = self.get_branch_checkpoint_by_command_id(
            branch_id=branch.branch_id, command_id=command_id
        )
        if existing is not None:
            self.ensure_branch_state_for_branch(branch_id=branch.branch_id)
            return existing

        checkpoint_suffix = hashlib.sha256(
            f"{branch.branch_id}\x00{command_id}".encode("utf-8")
        ).hexdigest()[:24]
        active_event = (
            state.active_tournament.event
            if state.active_tournament is not None
            else None
        )
        checkpoint_without_hash = BranchCheckpointRecord(
            checkpoint_id=f"checkpoint-{checkpoint_suffix}",
            run_id=branch.run_id,
            branch_id=branch.branch_id,
            parent_checkpoint_id=effective_head_id,
            sequence=self.next_checkpoint_sequence(branch_id=branch.branch_id),
            kind=BRANCH_CHECKPOINT_KIND_CURRENT_STATE_CAPTURE,
            season=state.season,
            week=active_event.week if active_event is not None else None,
            event_id=active_event.event_id if active_event is not None else None,
            event_sequence=state.next_event_index if active_event is not None else None,
            command_id=command_id,
            command_kind=BRANCH_CHECKPOINT_COMMAND_KIND_CAPTURE_CURRENT_LEGACY_STATE,
            command_boundary="after_legacy_state_load",
            config_version=legacy.config_version,
            config_fingerprint=legacy.config_fingerprint,
            world_id=legacy.world_id,
            world_fingerprint=legacy.world_generation_fingerprint,
            global_seed=legacy.seed,
            branch_seed=branch.branch_seed,
            seed_namespace=seed_namespace,
            payload_schema_version="branch_checkpoint_payload_v1",
            content_hash_algorithm="sha256",
            content_hash="",
            payload=payload,
        )
        checkpoint = BranchCheckpointRecord(
            **{
                **checkpoint_without_hash.__dict__,
                "content_hash": self.checkpoint_envelope_content_hash(
                    checkpoint_without_hash
                ),
            }
        )
        created = self.create_branch_checkpoint(checkpoint)
        with self._session_factory.begin() as session:
            model = session.get(RunBranchModel, branch.branch_id)
            if model is not None:
                model.head_checkpoint_id = created.checkpoint_id
        self.ensure_branch_state_for_branch(branch_id=branch.branch_id)
        return created

    def capture_completed_event_checkpoint_for_legacy_simulation_run(
        self,
        *,
        simulation_run_id: str,
        event_id: str | None = None,
        event_sequence: int | None = None,
        command_id: str | None = None,
    ) -> BranchCheckpointRecord:
        """Capture an already persisted legacy event; this does not replay or fork it."""
        if event_id is None and event_sequence is None:
            raise ValueError("an event_id or event_sequence is required")
        legacy = self.get_simulation_run(run_id=simulation_run_id)
        if legacy is None:
            raise KeyError(f"run_id {simulation_run_id} was not found")
        branch = self.ensure_default_branch_for_simulation_run(
            simulation_run_id=simulation_run_id
        )
        if branch is None:
            raise KeyError(
                f"default branch for run_id {simulation_run_id} was not found"
            )
        state = self.load_season_state(run_id=simulation_run_id)
        if state is None:
            raise ValueError(f"run_id {simulation_run_id} has no season state")
        events = self.list_completed_events(run_id=simulation_run_id)
        by_id = (
            next((item for item in events if item.event_id == event_id), None)
            if event_id is not None
            else None
        )
        by_sequence = (
            next(
                (item for item in events if item.event_sequence == event_sequence), None
            )
            if event_sequence is not None
            else None
        )
        if (
            event_id is not None
            and event_sequence is not None
            and (
                by_id is None
                or by_sequence is None
                or by_id.event_id != by_sequence.event_id
            )
        ):
            raise ValueError(
                "event_id and event_sequence identify different completed events"
            )
        target = by_id or by_sequence
        if target is None:
            raise ValueError("completed event locator was not found")
        if target.event_id not in state.completed_event_ids:
            raise ValueError(
                f"event_id {target.event_id} is not completed in the current season state"
            )

        branch_state = self.get_branch_state(
            branch_id=branch.branch_id
        ) or self.ensure_branch_state_for_branch(branch_id=branch.branch_id)
        effective_head_id = (
            branch_state.head_checkpoint_id
            if branch_state is not None
            else branch.head_checkpoint_id
        )
        if effective_head_id is None:
            raise ValueError(
                f"branch {branch.branch_id} has no existing head checkpoint; capture initial first"
            )
        if self.get_branch_checkpoint(checkpoint_id=effective_head_id) is None:
            raise ValueError(
                f"branch {branch.branch_id} head checkpoint {effective_head_id} was not found"
            )
        # A branch has one durable historical event boundary per legacy event.
        existing_event = self.get_event_completed_branch_checkpoint(
            branch_id=branch.branch_id, event_sequence=target.event_sequence
        )
        if existing_event is not None:
            self.ensure_branch_state_for_branch(branch_id=branch.branch_id)
            return existing_event

        completed_input = next(
            (
                item.model_dump(mode="json")
                for item in state.completed_tournament_inputs
                if item.event_id == target.event_id
            ),
            None,
        )
        actions = [
            action.__dict__
            for action in self.list_admin_actions(run_id=simulation_run_id)
        ]
        seed_namespace = {
            "hierarchy": [
                "global",
                "season",
                "entries",
                "draws",
                "tournament_progression",
            ],
            "global_seed": legacy.seed,
            "branch_seed": branch.branch_seed,
        }
        ranking_refs = [
            item.__dict__
            for item in self.list_ranking_snapshot_records(run_id=simulation_run_id)
            if item.source_event_id == target.event_id
        ]
        race_refs = [
            item.__dict__
            for item in self.list_race_snapshot_records(run_id=simulation_run_id)
            if item.source_event_id == target.event_id
        ]
        serialized_state = state.model_dump(mode="json")
        event_payload = {
            "event_id": target.event_id,
            "event_sequence": target.event_sequence,
            "season": target.season or state.season,
            "week": target.week,
            "template_id": target.template_id,
            "source": "legacy_completed_event",
        }
        payload: dict[str, object] = {
            "fork_capability": "not_forkable_player_state_not_migrated",
            "capture_mode": "legacy_event_completed_capture_only",
            "payload_schema_version": "branch_checkpoint_payload_v1",
            "run_id": branch.run_id,
            "branch_id": branch.branch_id,
            "legacy_simulation_run_id": simulation_run_id,
            "parent_checkpoint_id": effective_head_id,
            "event": event_payload,
            "simulation_run": legacy.__dict__,
            "season_state": serialized_state,
            "completed_event": {
                "record": target.__dict__,
                "metadata": {
                    "season": target.season,
                    "week": target.week,
                    "template_id": target.template_id,
                },
                "tournament_result": target.tournament_result,
                "tournament_result_hash": self.checkpoint_content_hash(
                    target.tournament_result or {}
                ),
                "completed_tournament_input": completed_input,
                "completed_tournament_input_hash": self.checkpoint_content_hash(
                    completed_input or {}
                ),
            },
            "publications": {
                "ranking_snapshot_references": ranking_refs,
                "race_snapshot_references": race_refs,
            },
            "admin": {
                "actions": actions,
                "admin_actions_hash": self.checkpoint_content_hash(
                    {"actions": actions}
                ),
            },
            "provenance": {
                "world_id": legacy.world_id,
                "world_fingerprint": legacy.world_generation_fingerprint,
                "config_version": legacy.config_version,
                "config_fingerprint": legacy.config_fingerprint,
                "global_seed": legacy.seed,
                "branch_seed": branch.branch_seed,
                "seed_namespace": seed_namespace,
            },
            "limitations": {
                "forkable": False,
                "replayable": False,
                "player_state": "hash_only_or_not_migrated",
                "prospects": "legacy_run_scoped_not_captured_as_durable_identity",
                "simulation_source": "legacy_simulation_run_state",
                "match_level_checkpoints": "declared_future_boundary_not_supported_by_current_precomputed_tournament_model",
            },
        }
        logical_fingerprint = self.checkpoint_content_hash(
            {
                key: value
                for key, value in payload.items()
                if key != "parent_checkpoint_id"
            }
        )
        command_id = (
            command_id
            or f"legacy-event-completed-capture:{simulation_run_id}:{target.event_id}:{target.event_sequence}:{logical_fingerprint[:24]}"
        )
        existing = self.get_branch_checkpoint_by_command_id(
            branch_id=branch.branch_id, command_id=command_id
        )
        if existing is not None:
            self.ensure_branch_state_for_branch(branch_id=branch.branch_id)
            return existing
        suffix = hashlib.sha256(
            f"{branch.branch_id}\x00{command_id}".encode("utf-8")
        ).hexdigest()[:24]
        incomplete = BranchCheckpointRecord(
            checkpoint_id=f"checkpoint-{suffix}",
            run_id=branch.run_id,
            branch_id=branch.branch_id,
            parent_checkpoint_id=effective_head_id,
            sequence=self.next_checkpoint_sequence(branch_id=branch.branch_id),
            kind=BRANCH_CHECKPOINT_KIND_EVENT_COMPLETED,
            season=target.season or state.season,
            week=target.week,
            event_id=target.event_id,
            event_sequence=target.event_sequence,
            command_id=command_id,
            command_kind=BRANCH_CHECKPOINT_COMMAND_KIND_CAPTURE_COMPLETED_EVENT_LEGACY_STATE,
            command_boundary="after_completed_event_persisted",
            config_version=legacy.config_version,
            config_fingerprint=legacy.config_fingerprint,
            world_id=legacy.world_id,
            world_fingerprint=legacy.world_generation_fingerprint,
            global_seed=legacy.seed,
            branch_seed=branch.branch_seed,
            seed_namespace=seed_namespace,
            payload_schema_version="branch_checkpoint_payload_v1",
            content_hash_algorithm="sha256",
            content_hash="",
            payload=payload,
        )
        checkpoint = BranchCheckpointRecord(
            **{
                **incomplete.__dict__,
                "content_hash": self.checkpoint_envelope_content_hash(incomplete),
            }
        )
        created = self.create_branch_checkpoint(checkpoint)
        with self._session_factory.begin() as session:
            model = session.get(RunBranchModel, branch.branch_id)
            if model is not None:
                model.head_checkpoint_id = created.checkpoint_id
        self.ensure_branch_state_for_branch(branch_id=branch.branch_id)
        return created

    def capture_completed_week_checkpoint_for_legacy_simulation_run(
        self,
        *,
        simulation_run_id: str,
        week: int,
        command_id: str | None = None,
    ) -> BranchCheckpointRecord:
        """Capture an already completed scheduled legacy week without replaying or forking it."""
        if not 1 <= week <= 61:
            raise ValueError("week must be within the FAX season range 1..61")
        legacy = self.get_simulation_run(run_id=simulation_run_id)
        if legacy is None:
            raise KeyError(f"run_id {simulation_run_id} was not found")
        branch = self.ensure_default_branch_for_simulation_run(
            simulation_run_id=simulation_run_id
        )
        if branch is None:
            raise KeyError(
                f"default branch for run_id {simulation_run_id} was not found"
            )
        state = self.load_season_state(run_id=simulation_run_id)
        if state is None:
            raise ValueError(f"run_id {simulation_run_id} has no season state")
        scheduled = [event for event in state.ordered_events if event.week == week]
        if not scheduled:
            raise ValueError(
                f"week {week} has no scheduled events; empty-week checkpoints are not supported"
            )
        scheduled_ids = [event.event_id for event in scheduled]
        incomplete = [
            event_id
            for event_id in scheduled_ids
            if event_id not in state.completed_event_ids
        ]
        if incomplete:
            raise ValueError(
                f"week {week} is not completed; scheduled events are incomplete: {', '.join(incomplete)}"
            )
        persisted_by_id = {
            item.event_id: item
            for item in self.list_completed_events(run_id=simulation_run_id)
        }
        missing = [
            event_id for event_id in scheduled_ids if event_id not in persisted_by_id
        ]
        if missing:
            raise ValueError(
                f"week {week} has completed events without persisted completed-event records: {', '.join(missing)}"
            )
        branch_state = self.get_branch_state(
            branch_id=branch.branch_id
        ) or self.ensure_branch_state_for_branch(branch_id=branch.branch_id)
        effective_head_id = (
            branch_state.head_checkpoint_id
            if branch_state is not None
            else branch.head_checkpoint_id
        )
        if effective_head_id is None:
            raise ValueError(
                f"branch {branch.branch_id} has no existing head checkpoint; capture initial first"
            )
        if self.get_branch_checkpoint(checkpoint_id=effective_head_id) is None:
            raise ValueError(
                f"branch {branch.branch_id} head checkpoint {effective_head_id} was not found"
            )
        existing_week = self.get_week_completed_branch_checkpoint(
            branch_id=branch.branch_id, season=state.season, week=week
        )
        if existing_week is not None:
            self.ensure_branch_state_for_branch(branch_id=branch.branch_id)
            return existing_week
        completed = [persisted_by_id[event_id] for event_id in scheduled_ids]
        completed.sort(key=lambda item: item.event_sequence)
        completed_inputs = {
            item.event_id: item.model_dump(mode="json")
            for item in state.completed_tournament_inputs
            if item.event_id in set(scheduled_ids)
        }
        actions = [
            action.__dict__
            for action in self.list_admin_actions(run_id=simulation_run_id)
        ]
        seed_namespace = {
            "hierarchy": [
                "global",
                "season",
                "entries",
                "draws",
                "tournament_progression",
            ],
            "global_seed": legacy.seed,
            "branch_seed": branch.branch_seed,
        }
        ranking_refs = [
            item.__dict__
            for item in self.list_ranking_snapshot_records(run_id=simulation_run_id)
            if item.source_event_id in scheduled_ids
        ]
        race_refs = [
            item.__dict__
            for item in self.list_race_snapshot_records(run_id=simulation_run_id)
            if item.source_event_id in scheduled_ids
        ]
        event_rows = [
            {
                "record": item.__dict__,
                "metadata": {
                    "season": item.season,
                    "week": item.week,
                    "template_id": item.template_id,
                },
                "tournament_result": item.tournament_result,
                "tournament_result_hash": self.checkpoint_content_hash(
                    item.tournament_result or {}
                ),
                "completed_tournament_input": completed_inputs.get(item.event_id),
                "completed_tournament_input_hash": self.checkpoint_content_hash(
                    completed_inputs.get(item.event_id) or {}
                ),
            }
            for item in completed
        ]
        sequences = [item.event_sequence for item in completed]
        payload: dict[str, object] = {
            "fork_capability": "not_forkable_player_state_not_migrated",
            "capture_mode": "legacy_week_completed_capture_only",
            "payload_schema_version": "branch_checkpoint_payload_v1",
            "run_id": branch.run_id,
            "branch_id": branch.branch_id,
            "legacy_simulation_run_id": simulation_run_id,
            "parent_checkpoint_id": effective_head_id,
            "week": {
                "season": state.season,
                "week": week,
                "source": "legacy_completed_week",
                "scheduled_event_count": len(scheduled),
                "completed_event_count": len(completed),
                "completed_event_ids": scheduled_ids,
                "completed_event_sequences": sequences,
            },
            "simulation_run": legacy.__dict__,
            "season_state": state.model_dump(mode="json"),
            "completed_events": event_rows,
            "publications": {
                "ranking_snapshot_references": ranking_refs,
                "race_snapshot_references": race_refs,
            },
            "admin": {
                "actions": actions,
                "admin_actions_hash": self.checkpoint_content_hash(
                    {"actions": actions}
                ),
            },
            "provenance": {
                "world_id": legacy.world_id,
                "world_fingerprint": legacy.world_generation_fingerprint,
                "config_version": legacy.config_version,
                "config_fingerprint": legacy.config_fingerprint,
                "global_seed": legacy.seed,
                "branch_seed": branch.branch_seed,
                "seed_namespace": seed_namespace,
            },
            "limitations": {
                "forkable": False,
                "replayable": False,
                "player_state": "hash_only_or_not_migrated",
                "prospects": "legacy_run_scoped_not_captured_as_durable_identity",
                "simulation_source": "legacy_simulation_run_state",
                "empty_week_checkpoints": "not_supported_until_calendar_week_state_exists",
                "match_level_checkpoints": "declared_future_boundary_not_supported_by_current_precomputed_tournament_model",
            },
        }
        logical_fingerprint = self.checkpoint_content_hash(
            {
                key: value
                for key, value in payload.items()
                if key != "parent_checkpoint_id"
            }
        )
        command_id = (
            command_id
            or f"legacy-week-completed-capture:{simulation_run_id}:{state.season}:{week}:{','.join(scheduled_ids)}:{','.join(map(str, sequences))}:{logical_fingerprint[:24]}"
        )
        existing = self.get_branch_checkpoint_by_command_id(
            branch_id=branch.branch_id, command_id=command_id
        )
        if existing is not None:
            self.ensure_branch_state_for_branch(branch_id=branch.branch_id)
            return existing
        suffix = hashlib.sha256(
            f"{branch.branch_id}\x00{command_id}".encode("utf-8")
        ).hexdigest()[:24]
        incomplete_checkpoint = BranchCheckpointRecord(
            checkpoint_id=f"checkpoint-{suffix}",
            run_id=branch.run_id,
            branch_id=branch.branch_id,
            parent_checkpoint_id=effective_head_id,
            sequence=self.next_checkpoint_sequence(branch_id=branch.branch_id),
            kind=BRANCH_CHECKPOINT_KIND_WEEK_COMPLETED,
            season=state.season,
            week=week,
            event_id=None,
            event_sequence=max(sequences) if sequences else None,
            command_id=command_id,
            command_kind=BRANCH_CHECKPOINT_COMMAND_KIND_CAPTURE_COMPLETED_WEEK_LEGACY_STATE,
            command_boundary="after_completed_week_persisted",
            config_version=legacy.config_version,
            config_fingerprint=legacy.config_fingerprint,
            world_id=legacy.world_id,
            world_fingerprint=legacy.world_generation_fingerprint,
            global_seed=legacy.seed,
            branch_seed=branch.branch_seed,
            seed_namespace=seed_namespace,
            payload_schema_version="branch_checkpoint_payload_v1",
            content_hash_algorithm="sha256",
            content_hash="",
            payload=payload,
        )
        checkpoint = BranchCheckpointRecord(
            **{
                **incomplete_checkpoint.__dict__,
                "content_hash": self.checkpoint_envelope_content_hash(
                    incomplete_checkpoint
                ),
            }
        )
        created = self.create_branch_checkpoint(checkpoint)
        with self._session_factory.begin() as session:
            model = session.get(RunBranchModel, branch.branch_id)
            if model is not None:
                model.head_checkpoint_id = created.checkpoint_id
        self.ensure_branch_state_for_branch(branch_id=branch.branch_id)
        return created

    def capture_season_rollover_checkpoint_for_legacy_simulation_run(
        self,
        *,
        simulation_run_id: str,
        from_season: int | None = None,
        to_season: int | None = None,
        command_id: str | None = None,
    ) -> BranchCheckpointRecord:
        """Capture an already persisted legacy season rollover; never execute or replay it."""
        legacy = self.get_simulation_run(run_id=simulation_run_id)
        if legacy is None:
            raise KeyError(f"run_id {simulation_run_id} was not found")
        branch = self.ensure_default_branch_for_simulation_run(
            simulation_run_id=simulation_run_id
        )
        if branch is None:
            raise KeyError(
                f"default branch for run_id {simulation_run_id} was not found"
            )
        state = self.load_season_state(run_id=simulation_run_id)
        if state is None:
            raise ValueError(f"run_id {simulation_run_id} has no season state")
        rollovers = self.list_season_rollovers(run_id=simulation_run_id)
        if not rollovers:
            raise ValueError(
                f"run_id {simulation_run_id} has no persisted season rollover artifact"
            )
        matches = [
            row
            for row in rollovers
            if (from_season is None or row.from_season == from_season)
            and (to_season is None or row.to_season == to_season)
        ]
        if not matches:
            raise ValueError(
                "rollover locator does not match a persisted season rollover artifact"
            )
        if len(matches) > 1:
            raise ValueError(
                "season rollover locator is ambiguous; provide from_season and to_season"
            )
        rollover = matches[0]
        branch_state = self.get_branch_state(
            branch_id=branch.branch_id
        ) or self.ensure_branch_state_for_branch(branch_id=branch.branch_id)
        head_id = (
            branch_state.head_checkpoint_id
            if branch_state is not None
            else branch.head_checkpoint_id
        )
        if head_id is None:
            raise ValueError(
                f"branch {branch.branch_id} has no existing head checkpoint; capture initial first"
            )
        if self.get_branch_checkpoint(checkpoint_id=head_id) is None:
            raise ValueError(
                f"branch {branch.branch_id} head checkpoint {head_id} was not found"
            )
        existing_rollover = self.get_season_rollover_branch_checkpoint(
            branch_id=branch.branch_id,
            from_season=rollover.from_season,
            to_season=rollover.to_season,
        )
        if existing_rollover is not None:
            # Keep both mutable head locators aligned with the durable branch head.
            self.ensure_branch_state_for_branch(branch_id=branch.branch_id)
            return existing_rollover
        transitions = [
            row.__dict__ | {"transition": row.transition.model_dump(mode="json")}
            for row in self.list_player_transitions(
                run_id=simulation_run_id, to_season=rollover.to_season
            )
        ]
        next_players = [
            row.__dict__ | {"state": row.state.model_dump(mode="json")}
            for row in self.list_next_season_players(
                run_id=simulation_run_id, to_season=rollover.to_season
            )
        ]
        rollover_record = rollover.__dict__
        artifacts = {
            "player_transition_rows": transitions,
            "player_transition_rows_hash": self.checkpoint_content_hash(
                {"rows": transitions}
            ),
            "next_season_player_rows": next_players,
            "next_season_player_rows_hash": self.checkpoint_content_hash(
                {"rows": next_players}
            ),
            "rollover_summary": rollover_record,
        }
        artifacts["rollover_artifacts_hash"] = self.checkpoint_content_hash(artifacts)
        actions = [
            action.__dict__
            for action in self.list_admin_actions(run_id=simulation_run_id)
        ]
        seed_namespace = {
            "hierarchy": [
                "global",
                "season",
                "entries",
                "draws",
                "tournament_progression",
            ],
            "global_seed": legacy.seed,
            "branch_seed": branch.branch_seed,
        }
        payload: dict[str, object] = {
            "fork_capability": "not_forkable_player_state_not_migrated",
            "capture_mode": "legacy_season_rollover_capture_only",
            "payload_schema_version": "branch_checkpoint_payload_v1",
            "run_id": branch.run_id,
            "branch_id": branch.branch_id,
            "legacy_simulation_run_id": simulation_run_id,
            "parent_checkpoint_id": head_id,
            "rollover": {
                "locator": {
                    "from_season": rollover.from_season,
                    "to_season": rollover.to_season,
                },
                "from_season": rollover.from_season,
                "to_season": rollover.to_season,
                "source_run_id": rollover.run_id,
                "target_run_id": None,
                "target_run_id_source": "not_available_in_legacy_rollover_artifact",
                "record": rollover_record,
                "source": "legacy_season_rollover",
            },
            "simulation_run": legacy.__dict__,
            "season_state": state.model_dump(mode="json"),
            "rollover_artifacts": artifacts,
            "publications": {
                "latest_ranking_snapshot_references": [
                    x.__dict__
                    for x in self.list_ranking_snapshot_records(
                        run_id=simulation_run_id
                    )
                ][-1:],
                "latest_race_snapshot_references": [
                    x.__dict__
                    for x in self.list_race_snapshot_records(run_id=simulation_run_id)
                ][-1:],
            },
            "admin": {
                "actions": actions,
                "admin_actions_hash": self.checkpoint_content_hash(
                    {"actions": actions}
                ),
            },
            "provenance": {
                "world_id": legacy.world_id,
                "world_fingerprint": legacy.world_generation_fingerprint,
                "config_version": legacy.config_version,
                "config_fingerprint": legacy.config_fingerprint,
                "global_seed": legacy.seed,
                "branch_seed": branch.branch_seed,
                "seed_namespace": seed_namespace,
            },
            "limitations": {
                "forkable": False,
                "replayable": False,
                "player_state": "hash_only_or_not_migrated",
                "prospects": "legacy_run_scoped_not_captured_as_durable_identity",
                "simulation_source": "legacy_simulation_run_state",
                "rollover_replay": "not_supported_yet",
                "bootstrap_state": "not_captured_by_season_rollover_checkpoint",
            },
        }
        logical = self.checkpoint_content_hash(
            {
                key: value
                for key, value in payload.items()
                if key != "parent_checkpoint_id"
            }
        )
        command_id = (
            command_id
            or f"legacy-season-rollover-capture:{simulation_run_id}:{rollover.from_season}:{rollover.to_season}:{artifacts['rollover_artifacts_hash'][:24]}:{logical[:16]}"
        )
        existing = self.get_branch_checkpoint_by_command_id(
            branch_id=branch.branch_id, command_id=command_id
        )
        if existing is not None:
            self.ensure_branch_state_for_branch(branch_id=branch.branch_id)
            return existing
        suffix = hashlib.sha256(
            f"{branch.branch_id}\x00{command_id}".encode()
        ).hexdigest()[:24]
        incomplete = BranchCheckpointRecord(
            checkpoint_id=f"checkpoint-{suffix}",
            run_id=branch.run_id,
            branch_id=branch.branch_id,
            parent_checkpoint_id=head_id,
            sequence=self.next_checkpoint_sequence(branch_id=branch.branch_id),
            kind=BRANCH_CHECKPOINT_KIND_SEASON_ROLLOVER,
            season=rollover.from_season,
            week=61,
            event_id=None,
            event_sequence=None,
            command_id=command_id,
            command_kind=BRANCH_CHECKPOINT_COMMAND_KIND_CAPTURE_SEASON_ROLLOVER_LEGACY_STATE,
            command_boundary="after_season_rollover_persisted",
            config_version=legacy.config_version,
            config_fingerprint=legacy.config_fingerprint,
            world_id=legacy.world_id,
            world_fingerprint=legacy.world_generation_fingerprint,
            global_seed=legacy.seed,
            branch_seed=branch.branch_seed,
            seed_namespace=seed_namespace,
            payload_schema_version="branch_checkpoint_payload_v1",
            content_hash_algorithm="sha256",
            content_hash="",
            payload=payload,
        )
        checkpoint = BranchCheckpointRecord(
            **{
                **incomplete.__dict__,
                "content_hash": self.checkpoint_envelope_content_hash(incomplete),
            }
        )
        created = self.create_branch_checkpoint(checkpoint)
        with self._session_factory.begin() as session:
            model = session.get(RunBranchModel, branch.branch_id)
            if model is not None:
                model.head_checkpoint_id = created.checkpoint_id
        self.ensure_branch_state_for_branch(branch_id=branch.branch_id)
        return created

    def get_bootstrap_start_branch_checkpoint(
        self,
        *,
        branch_id: str,
        simulation_run_id: str,
        source_run_id: str | None,
        from_season: int | None,
        to_season: int | None,
    ) -> BranchCheckpointRecord | None:
        """Find the single capture-only bootstrap boundary for its persisted locator."""
        for checkpoint in self.list_branch_checkpoints(branch_id=branch_id):
            bootstrap = checkpoint.payload.get("bootstrap", {})
            if (
                checkpoint.kind == BRANCH_CHECKPOINT_KIND_BOOTSTRAP_START
                and isinstance(bootstrap, dict)
                and (
                    bootstrap.get("simulation_run_id") == simulation_run_id
                    and bootstrap.get("source_run_id") == source_run_id
                    and bootstrap.get("from_season") == from_season
                    and bootstrap.get("to_season") == to_season
                )
            ):
                return checkpoint
        return None

    def capture_bootstrap_start_checkpoint_for_legacy_simulation_run(
        self,
        *,
        simulation_run_id: str,
        source_run_id: str | None = None,
        from_season: int | None = None,
        to_season: int | None = None,
        command_id: str | None = None,
    ) -> BranchCheckpointRecord:
        """Capture an already persisted rollover-bootstrap target state, without replaying it."""
        legacy = self.get_simulation_run(run_id=simulation_run_id)
        if legacy is None:
            raise KeyError(f"run_id {simulation_run_id} was not found")
        if legacy.source_type != "rollover_bootstrap" or not (
            legacy.parent_run_id or legacy.source_rollover_run_id
        ):
            raise ValueError(
                f"run_id {simulation_run_id} has no stable bootstrap/rollover provenance"
            )
        persisted_source = legacy.source_rollover_run_id or legacy.parent_run_id
        if source_run_id is not None and source_run_id not in {
            legacy.parent_run_id,
            legacy.source_rollover_run_id,
        }:
            raise ValueError(
                "source_run_id does not match persisted bootstrap provenance"
            )
        if (
            from_season is not None
            and from_season != legacy.source_rollover_from_season
        ):
            raise ValueError(
                "from_season does not match persisted bootstrap provenance"
            )
        if to_season is not None and to_season != legacy.source_rollover_to_season:
            raise ValueError("to_season does not match persisted bootstrap provenance")
        if (
            legacy.source_rollover_from_season is None
            or legacy.source_rollover_to_season is None
        ):
            raise ValueError(
                f"run_id {simulation_run_id} has incomplete stable bootstrap/rollover provenance"
            )
        branch = self.ensure_default_branch_for_simulation_run(
            simulation_run_id=simulation_run_id
        )
        if branch is None:
            raise KeyError(
                f"default branch for run_id {simulation_run_id} was not found"
            )
        state = self.load_season_state(run_id=simulation_run_id)
        if state is None:
            raise ValueError(f"run_id {simulation_run_id} has no season state")
        branch_state = self.get_branch_state(
            branch_id=branch.branch_id
        ) or self.ensure_branch_state_for_branch(branch_id=branch.branch_id)
        head_id = (
            branch_state.head_checkpoint_id
            if branch_state is not None
            else branch.head_checkpoint_id
        )
        if head_id is None:
            raise ValueError(
                f"branch {branch.branch_id} has no existing head checkpoint; capture initial first"
            )
        if self.get_branch_checkpoint(checkpoint_id=head_id) is None:
            raise ValueError(
                f"branch {branch.branch_id} head checkpoint {head_id} was not found"
            )
        # Normalize omitted locators to durable target provenance for one-per-bootstrap identity.
        locator_source = source_run_id or persisted_source
        locator_from = (
            from_season
            if from_season is not None
            else legacy.source_rollover_from_season
        )
        locator_to = (
            to_season if to_season is not None else legacy.source_rollover_to_season
        )
        existing_bootstrap = self.get_bootstrap_start_branch_checkpoint(
            branch_id=branch.branch_id,
            simulation_run_id=simulation_run_id,
            source_run_id=locator_source,
            from_season=locator_from,
            to_season=locator_to,
        )
        if existing_bootstrap is not None:
            self.ensure_branch_state_for_branch(branch_id=branch.branch_id)
            return existing_bootstrap
        transitions = [
            row.__dict__ | {"transition": row.transition.model_dump(mode="json")}
            for row in self.list_player_transitions(
                run_id=persisted_source, to_season=locator_to
            )
        ]
        next_players = [
            row.__dict__ | {"state": row.state.model_dump(mode="json")}
            for row in self.list_next_season_players(
                run_id=persisted_source, to_season=locator_to
            )
        ]
        source_rollovers = [
            row.__dict__
            for row in self.list_season_rollovers(run_id=persisted_source)
            if row.from_season == locator_from and row.to_season == locator_to
        ]
        initial_player_refs = [{"player_id": row["player_id"]} for row in next_players]
        artifacts: dict[str, object] = {
            "target_initial_player_state_refs": initial_player_refs,
            "source_rollover_references": source_rollovers,
            "source_transition_rows": transitions,
            "source_next_season_player_rows": next_players,
            "target_initial_player_state_refs_hash": self.checkpoint_content_hash(
                {"rows": initial_player_refs}
            ),
            "source_rollover_references_hash": self.checkpoint_content_hash(
                {"rows": source_rollovers}
            ),
            "source_transition_rows_hash": self.checkpoint_content_hash(
                {"rows": transitions}
            ),
            "source_next_season_player_rows_hash": self.checkpoint_content_hash(
                {"rows": next_players}
            ),
        }
        artifacts["bootstrap_artifacts_hash"] = self.checkpoint_content_hash(artifacts)
        actions = [
            action.__dict__
            for action in self.list_admin_actions(run_id=simulation_run_id)
        ]
        seed_namespace = {
            "hierarchy": [
                "global",
                "season",
                "entries",
                "draws",
                "tournament_progression",
            ],
            "global_seed": legacy.seed,
            "branch_seed": branch.branch_seed,
        }
        serialized_state = state.model_dump(mode="json")
        payload: dict[str, object] = {
            "fork_capability": "not_forkable_player_state_not_migrated",
            "capture_mode": "legacy_bootstrap_start_capture_only",
            "payload_schema_version": "branch_checkpoint_payload_v1",
            "run_id": branch.run_id,
            "branch_id": branch.branch_id,
            "legacy_simulation_run_id": simulation_run_id,
            "parent_checkpoint_id": head_id,
            "bootstrap": {
                "locator": {
                    "source_run_id": locator_source,
                    "from_season": locator_from,
                    "to_season": locator_to,
                },
                "target_run_id": simulation_run_id,
                "simulation_run_id": simulation_run_id,
                "source_run_id": persisted_source,
                "from_season": locator_from,
                "to_season": locator_to,
                "source_type": legacy.source_type,
                "parent_run_id": legacy.parent_run_id,
                "source_rollover_run_id": legacy.source_rollover_run_id,
                "source_rollover_from_season": legacy.source_rollover_from_season,
                "source_rollover_to_season": legacy.source_rollover_to_season,
                "source": "legacy_bootstrap_start",
            },
            "simulation_run": legacy.__dict__,
            "season_state": serialized_state,
            "bootstrap_artifacts": artifacts,
            "publications": {
                "latest_ranking_snapshot_references": [
                    x.__dict__
                    for x in self.list_ranking_snapshot_records(
                        run_id=simulation_run_id
                    )
                ][-1:],
                "latest_race_snapshot_references": [
                    x.__dict__
                    for x in self.list_race_snapshot_records(run_id=simulation_run_id)
                ][-1:],
            },
            "admin": {
                "actions": actions,
                "admin_actions_hash": self.checkpoint_content_hash(
                    {"actions": actions}
                ),
            },
            "provenance": {
                "world_id": legacy.world_id,
                "world_fingerprint": legacy.world_generation_fingerprint,
                "config_version": legacy.config_version,
                "config_fingerprint": legacy.config_fingerprint,
                "global_seed": legacy.seed,
                "branch_seed": branch.branch_seed,
                "seed_namespace": seed_namespace,
            },
            "limitations": {
                "forkable": False,
                "replayable": False,
                "player_state": "hash_only_or_not_migrated",
                "prospects": "legacy_run_scoped_not_captured_as_durable_identity",
                "simulation_source": "legacy_simulation_run_state",
                "bootstrap_replay": "not_supported_yet",
                "cross_run_parent_link": "not_supported_in_r3j",
                "branch_timeline_stitching": "not_supported_yet",
            },
        }
        logical = self.checkpoint_content_hash(
            {
                key: value
                for key, value in payload.items()
                if key != "parent_checkpoint_id"
            }
        )
        command_id = (
            command_id
            or f"legacy-bootstrap-start-capture:{simulation_run_id}:{locator_source}:{locator_from}:{locator_to}:{artifacts['bootstrap_artifacts_hash'][:24]}:{logical[:16]}"
        )
        existing = self.get_branch_checkpoint_by_command_id(
            branch_id=branch.branch_id, command_id=command_id
        )
        if existing is not None:
            self.ensure_branch_state_for_branch(branch_id=branch.branch_id)
            return existing
        suffix = hashlib.sha256(
            f"{branch.branch_id}\x00{command_id}".encode()
        ).hexdigest()[:24]
        incomplete = BranchCheckpointRecord(
            checkpoint_id=f"checkpoint-{suffix}",
            run_id=branch.run_id,
            branch_id=branch.branch_id,
            parent_checkpoint_id=head_id,
            sequence=self.next_checkpoint_sequence(branch_id=branch.branch_id),
            kind=BRANCH_CHECKPOINT_KIND_BOOTSTRAP_START,
            season=legacy.season,
            week=1 if state.next_event_index == 0 else None,
            event_id=None,
            event_sequence=None,
            command_id=command_id,
            command_kind=BRANCH_CHECKPOINT_COMMAND_KIND_CAPTURE_BOOTSTRAP_START_LEGACY_STATE,
            command_boundary="after_bootstrap_start_persisted",
            config_version=legacy.config_version,
            config_fingerprint=legacy.config_fingerprint,
            world_id=legacy.world_id,
            world_fingerprint=legacy.world_generation_fingerprint,
            global_seed=legacy.seed,
            branch_seed=branch.branch_seed,
            seed_namespace=seed_namespace,
            payload_schema_version="branch_checkpoint_payload_v1",
            content_hash_algorithm="sha256",
            content_hash="",
            payload=payload,
        )
        checkpoint = BranchCheckpointRecord(
            **{
                **incomplete.__dict__,
                "content_hash": self.checkpoint_envelope_content_hash(incomplete),
            }
        )
        created = self.create_branch_checkpoint(checkpoint)
        with self._session_factory.begin() as session:
            model = session.get(RunBranchModel, branch.branch_id)
            if model is not None:
                model.head_checkpoint_id = created.checkpoint_id
        self.ensure_branch_state_for_branch(branch_id=branch.branch_id)
        return created

    def capture_admin_action_checkpoint_for_legacy_simulation_run(
        self,
        *,
        simulation_run_id: str,
        action_id: str | None = None,
        action_sequence: int | None = None,
        command_id: str | None = None,
    ) -> BranchCheckpointRecord:
        """Capture a persisted legacy admin action without replaying or applying it.

        Legacy actions have no durable action id.  ``action_sequence`` is therefore
        the deterministic one-based position in ``list_admin_actions(run_id=...)``
        (``legacy_admin_action_sequence``), whose order is event_id, local action
        sequence, then immutable database row order.
        """
        if action_id is not None:
            raise ValueError(
                "legacy admin actions do not have stable action_id; use action_sequence"
            )
        if action_sequence is None:
            raise ValueError("an action_id or action_sequence is required")
        if action_sequence < 1:
            raise ValueError("action_sequence must be positive")
        legacy = self.get_simulation_run(run_id=simulation_run_id)
        if legacy is None:
            raise KeyError(f"run_id {simulation_run_id} was not found")
        branch = self.ensure_default_branch_for_simulation_run(
            simulation_run_id=simulation_run_id
        )
        if branch is None:
            raise KeyError(
                f"default branch for run_id {simulation_run_id} was not found"
            )
        state = self.load_season_state(run_id=simulation_run_id)
        if state is None:
            raise ValueError(f"run_id {simulation_run_id} has no season state")
        branch_state = self.get_branch_state(
            branch_id=branch.branch_id
        ) or self.ensure_branch_state_for_branch(branch_id=branch.branch_id)
        effective_head_id = (
            branch_state.head_checkpoint_id
            if branch_state is not None
            else branch.head_checkpoint_id
        )
        if effective_head_id is None:
            raise ValueError(
                f"branch {branch.branch_id} has no existing head checkpoint; capture initial first"
            )
        if self.get_branch_checkpoint(checkpoint_id=effective_head_id) is None:
            raise ValueError(
                f"branch {branch.branch_id} head checkpoint {effective_head_id} was not found"
            )
        actions = [
            action.__dict__
            for action in self.list_admin_actions(run_id=simulation_run_id)
        ]
        if action_sequence > len(actions):
            raise ValueError(
                f"legacy admin action sequence {action_sequence} was not found for run_id {simulation_run_id}"
            )
        target = actions[action_sequence - 1]
        existing_action = self.get_admin_action_applied_branch_checkpoint(
            branch_id=branch.branch_id, action_sequence=action_sequence
        )
        if existing_action is not None:
            self.ensure_branch_state_for_branch(branch_id=branch.branch_id)
            return existing_action
        target_hash = self.checkpoint_content_hash(target)
        active_event = (
            state.active_tournament.event
            if state.active_tournament is not None
            else None
        )
        event = next(
            (
                item
                for item in state.ordered_events
                if item.event_id == target["event_id"]
            ),
            None,
        )
        event_sequence = (
            state.ordered_events.index(event) if event is not None else None
        )
        week = (
            event.week
            if event is not None
            else (active_event.week if active_event is not None else None)
        )
        serialized_state = state.model_dump(mode="json")
        seed_namespace = {
            "hierarchy": [
                "global",
                "season",
                "entries",
                "draws",
                "tournament_progression",
            ],
            "global_seed": legacy.seed,
            "branch_seed": branch.branch_seed,
        }
        payload: dict[str, object] = {
            "fork_capability": "not_forkable_player_state_not_migrated",
            "capture_mode": "legacy_admin_action_applied_capture_only",
            "payload_schema_version": "branch_checkpoint_payload_v1",
            "run_id": branch.run_id,
            "branch_id": branch.branch_id,
            "legacy_simulation_run_id": simulation_run_id,
            "parent_checkpoint_id": effective_head_id,
            "admin_action": {
                "locator": "legacy_admin_action_sequence",
                "action_id": None,
                "action_sequence": action_sequence,
                "record": target,
                "source": "legacy_admin_action",
            },
            "simulation_run": legacy.__dict__,
            "season_state": serialized_state,
            "admin": {
                "actions": actions,
                "admin_actions_hash": self.checkpoint_content_hash(
                    {"actions": actions}
                ),
                "target_admin_action_hash": target_hash,
            },
            "provenance": {
                "world_id": legacy.world_id,
                "world_fingerprint": legacy.world_generation_fingerprint,
                "config_version": legacy.config_version,
                "config_fingerprint": legacy.config_fingerprint,
                "global_seed": legacy.seed,
                "branch_seed": branch.branch_seed,
                "seed_namespace": seed_namespace,
            },
            "limitations": {
                "forkable": False,
                "replayable": False,
                "player_state": "hash_only_or_not_migrated",
                "prospects": "legacy_run_scoped_not_captured_as_durable_identity",
                "simulation_source": "legacy_simulation_run_state",
                "admin_action_replay": "not_supported_yet",
            },
        }
        state_fingerprint = self.checkpoint_content_hash(
            {
                key: value
                for key, value in payload.items()
                if key != "parent_checkpoint_id"
            }
        )
        command_id = (
            command_id
            or f"legacy-admin-action-capture:{simulation_run_id}:{action_sequence}:{target_hash[:24]}:{state_fingerprint[:24]}"
        )
        existing = self.get_branch_checkpoint_by_command_id(
            branch_id=branch.branch_id, command_id=command_id
        )
        if existing is not None:
            self.ensure_branch_state_for_branch(branch_id=branch.branch_id)
            return existing
        suffix = hashlib.sha256(
            f"{branch.branch_id}\x00{command_id}".encode("utf-8")
        ).hexdigest()[:24]
        incomplete = BranchCheckpointRecord(
            checkpoint_id=f"checkpoint-{suffix}",
            run_id=branch.run_id,
            branch_id=branch.branch_id,
            parent_checkpoint_id=effective_head_id,
            sequence=self.next_checkpoint_sequence(branch_id=branch.branch_id),
            kind=BRANCH_CHECKPOINT_KIND_ADMIN_ACTION_APPLIED,
            season=state.season,
            week=week,
            event_id=target["event_id"],
            event_sequence=event_sequence,
            command_id=command_id,
            command_kind=BRANCH_CHECKPOINT_COMMAND_KIND_CAPTURE_ADMIN_ACTION_LEGACY_STATE,
            command_boundary="after_admin_action_persisted",
            config_version=legacy.config_version,
            config_fingerprint=legacy.config_fingerprint,
            world_id=legacy.world_id,
            world_fingerprint=legacy.world_generation_fingerprint,
            global_seed=legacy.seed,
            branch_seed=branch.branch_seed,
            seed_namespace=seed_namespace,
            payload_schema_version="branch_checkpoint_payload_v1",
            content_hash_algorithm="sha256",
            content_hash="",
            payload=payload,
        )
        checkpoint = BranchCheckpointRecord(
            **{
                **incomplete.__dict__,
                "content_hash": self.checkpoint_envelope_content_hash(incomplete),
            }
        )
        created = self.create_branch_checkpoint(checkpoint)
        with self._session_factory.begin() as session:
            model = session.get(RunBranchModel, branch.branch_id)
            if model is not None:
                model.head_checkpoint_id = created.checkpoint_id
        self.ensure_branch_state_for_branch(branch_id=branch.branch_id)
        return created

    def save_season_state(self, *, run_id: str, state: SeasonState) -> None:
        with self._session_factory.begin() as session:
            model = session.get(SeasonStateModel, run_id)
            ordered_events_json = _to_json(
                [event.model_dump() for event in state.ordered_events]
            )
            completed_event_ids_json = _to_json(state.completed_event_ids)
            ranking_snapshot_json = (
                _to_json(state.ranking_snapshot.model_dump())
                if state.ranking_snapshot
                else None
            )
            race_snapshot_json = (
                _to_json(state.race_snapshot.model_dump())
                if state.race_snapshot
                else None
            )
            active_tournament_json = (
                _to_json(state.active_tournament.model_dump())
                if state.active_tournament
                else None
            )
            if model is None:
                session.add(
                    SeasonStateModel(
                        run_id=run_id,
                        season=state.season,
                        next_event_index=state.next_event_index,
                        ordered_events_json=ordered_events_json,
                        completed_event_ids_json=completed_event_ids_json,
                        ranking_snapshot_json=ranking_snapshot_json,
                        race_snapshot_json=race_snapshot_json,
                        active_tournament_json=active_tournament_json,
                    )
                )
            else:
                model.season = state.season
                model.next_event_index = state.next_event_index
                model.ordered_events_json = ordered_events_json
                model.completed_event_ids_json = completed_event_ids_json
                model.ranking_snapshot_json = ranking_snapshot_json
                model.race_snapshot_json = race_snapshot_json
                model.active_tournament_json = active_tournament_json

            self._upsert_completed_inputs(
                session=session,
                run_id=run_id,
                completed_inputs=state.completed_tournament_inputs,
            )
            self._upsert_completed_events(
                session=session,
                run_id=run_id,
                completed_event_ids=state.completed_event_ids,
            )

    def _persist_completed_tournament_artifacts_in_session(
        self,
        *,
        session: Session,
        run_id: str,
        event_sequence: int,
        tournament: object,
    ) -> None:
        """Persist one completed tournament and its tournament-bound snapshots."""
        if (
            tournament.ranking_snapshot is None
            or tournament.race_snapshot is None
            or tournament.completed_tournament_input is None
        ):
            raise ValueError(
                "completed tournament persistence requires ranking/race snapshots and completed input"
            )
        metadata = session.execute(
            select(CompletedEventMetadataModel).where(
                CompletedEventMetadataModel.run_id == run_id,
                CompletedEventMetadataModel.event_id == tournament.event.event_id,
            )
        ).scalar_one_or_none()
        payload = _to_json(tournament.tournament_result.model_dump())
        if metadata is None:
            session.add(
                CompletedEventMetadataModel(
                    run_id=run_id,
                    event_id=tournament.event.event_id,
                    season=tournament.event.season,
                    week=tournament.event.week,
                    template_id=tournament.event.template_id,
                    tournament_result_json=payload,
                )
            )
        else:
            metadata.season, metadata.week, metadata.template_id = (
                tournament.event.season,
                tournament.event.week,
                tournament.event.template_id,
            )
            metadata.tournament_result_json = payload
        self._upsert_completed_events(
            session=session,
            run_id=run_id,
            completed_event_ids=[tournament.event.event_id],
            start_sequence=event_sequence,
        )
        self._upsert_completed_inputs(
            session=session,
            run_id=run_id,
            completed_inputs=[tournament.completed_tournament_input],
            start_sequence=event_sequence,
        )
        self._upsert_ranking_snapshot(
            session=session,
            run_id=run_id,
            snapshot_sequence=event_sequence * 10 + 1,
            snapshot_kind="tournament",
            source_event_id=tournament.event.event_id,
            snapshot=tournament.ranking_snapshot,
        )
        self._upsert_race_snapshot(
            session=session,
            run_id=run_id,
            snapshot_sequence=event_sequence * 10 + 1,
            snapshot_kind="tournament",
            source_event_id=tournament.event.event_id,
            snapshot=tournament.race_snapshot,
        )

    def _persist_branch_simulation_step_in_session(
        self,
        *,
        session: Session,
        run_id: str,
        step: object,
        reviewed_pre_state: object | None = None,
    ) -> None:
        """Persist a shared deterministic simulation step without a nested transaction."""
        state = step.season_state
        model = session.get(SeasonStateModel, run_id)
        values = dict(
            season=state.season,
            next_event_index=state.next_event_index,
            ordered_events_json=_to_json(
                [event.model_dump() for event in state.ordered_events]
            ),
            completed_event_ids_json=_to_json(state.completed_event_ids),
            ranking_snapshot_json=_to_json(state.ranking_snapshot.model_dump())
            if state.ranking_snapshot
            else None,
            race_snapshot_json=_to_json(state.race_snapshot.model_dump())
            if state.race_snapshot
            else None,
            active_tournament_json=_to_json(state.active_tournament.model_dump())
            if state.active_tournament
            else None,
        )
        if model is None:
            session.add(SeasonStateModel(run_id=run_id, **values))
        else:
            for key, value in values.items():
                setattr(model, key, value)
        tournament = step.tournament_result
        if tournament is not None and state.active_tournament is None:
            self._persist_completed_tournament_artifacts_in_session(
                session=session,
                run_id=run_id,
                event_sequence=state.next_event_index - 1,
                tournament=tournament,
            )
        weekly = step.weekly_result
        next_week_sequence = (
            state.next_event_index - len(weekly.tournaments)
            if weekly is not None
            else state.next_event_index
        )
        if (
            step.mode == "simulate_next_week"
            and reviewed_pre_state is not None
            and reviewed_pre_state.active_tournament is not None
        ):
            self._persist_completed_tournament_artifacts_in_session(
                session=session,
                run_id=run_id,
                event_sequence=reviewed_pre_state.next_event_index,
                tournament=reviewed_pre_state.active_tournament.full_result,
            )
        if weekly is not None:
            end_sequence = state.next_event_index - 1
            start_sequence = next_week_sequence
            for offset, completed in enumerate(weekly.tournaments):
                event_sequence = start_sequence + offset
                self._persist_completed_tournament_artifacts_in_session(
                    session=session,
                    run_id=run_id,
                    event_sequence=event_sequence,
                    tournament=completed,
                )
            source_event_id = weekly.tournaments[-1].event.event_id
            self._upsert_ranking_snapshot(
                session=session,
                run_id=run_id,
                snapshot_sequence=end_sequence * 10 + 9,
                snapshot_kind="week",
                source_event_id=source_event_id,
                snapshot=weekly.ranking_snapshot,
            )
            self._upsert_race_snapshot(
                session=session,
                run_id=run_id,
                snapshot_sequence=end_sequence * 10 + 9,
                snapshot_kind="week",
                source_event_id=source_event_id,
                snapshot=weekly.race_snapshot,
            )
        if (
            step.mode == "simulate_full_season"
            and reviewed_pre_state is not None
            and reviewed_pre_state.active_tournament is not None
        ):
            self._persist_completed_tournament_artifacts_in_session(
                session=session,
                run_id=run_id,
                event_sequence=reviewed_pre_state.next_event_index,
                tournament=reviewed_pre_state.active_tournament.full_result,
            )
        if step.season_result is not None:
            season_events_count = sum(
                len(group.tournaments) for group in step.season_result.weekly_results
            )
            event_sequence = len(state.completed_event_ids) - season_events_count - 1
            for group in step.season_result.weekly_results:
                for completed in group.tournaments:
                    event_sequence += 1
                    self._persist_completed_tournament_artifacts_in_session(
                        session=session,
                        run_id=run_id,
                        event_sequence=event_sequence,
                        tournament=completed,
                    )
                if group.tournaments:
                    source_event_id = group.tournaments[-1].event.event_id
                    self._upsert_ranking_snapshot(
                        session=session,
                        run_id=run_id,
                        snapshot_sequence=event_sequence * 10 + 9,
                        snapshot_kind="week",
                        source_event_id=source_event_id,
                        snapshot=group.ranking_snapshot,
                    )
                    self._upsert_race_snapshot(
                        session=session,
                        run_id=run_id,
                        snapshot_sequence=event_sequence * 10 + 9,
                        snapshot_kind="week",
                        source_event_id=source_event_id,
                        snapshot=group.race_snapshot,
                    )

    def save_completed_tournament_result(
        self,
        *,
        run_id: str,
        event_sequence: int,
        tournament_result: TournamentSimulationResult,
    ) -> None:
        if tournament_result.completed_tournament_input is None:
            raise ValueError(
                "tournament_result.completed_tournament_input is required for completed-event persistence"
            )
        with self._session_factory.begin() as session:
            statement: Select[tuple[CompletedEventMetadataModel]] = select(
                CompletedEventMetadataModel
            ).where(
                CompletedEventMetadataModel.run_id == run_id,
                CompletedEventMetadataModel.event_id
                == tournament_result.event.event_id,
            )
            model = session.execute(statement).scalar_one_or_none()
            payload = _to_json(tournament_result.tournament_result.model_dump())
            if model is None:
                session.add(
                    CompletedEventMetadataModel(
                        run_id=run_id,
                        event_id=tournament_result.event.event_id,
                        season=tournament_result.event.season,
                        week=tournament_result.event.week,
                        template_id=tournament_result.event.template_id,
                        tournament_result_json=payload,
                    )
                )
            else:
                model.season = tournament_result.event.season
                model.week = tournament_result.event.week
                model.template_id = tournament_result.event.template_id
                model.tournament_result_json = payload

            self._upsert_completed_events(
                session=session,
                run_id=run_id,
                completed_event_ids=[tournament_result.event.event_id],
                start_sequence=event_sequence,
            )
            self._upsert_completed_inputs(
                session=session,
                run_id=run_id,
                completed_inputs=[tournament_result.completed_tournament_input],
                start_sequence=event_sequence,
            )

    def append_snapshot(
        self,
        *,
        run_id: str,
        snapshot_sequence: int,
        snapshot_kind: SnapshotKind,
        source_event_id: str | None,
        ranking_snapshot: RankingSnapshot,
        race_snapshot: RaceSnapshot,
    ) -> None:
        with self._session_factory.begin() as session:
            self._upsert_ranking_snapshot(
                session=session,
                run_id=run_id,
                snapshot_sequence=snapshot_sequence,
                snapshot_kind=snapshot_kind,
                source_event_id=source_event_id,
                snapshot=ranking_snapshot,
            )
            self._upsert_race_snapshot(
                session=session,
                run_id=run_id,
                snapshot_sequence=snapshot_sequence,
                snapshot_kind=snapshot_kind,
                source_event_id=source_event_id,
                snapshot=race_snapshot,
            )

    def load_season_state(self, *, run_id: str) -> SeasonState | None:
        with self._session_factory() as session:
            model = session.get(SeasonStateModel, run_id)
            if model is None:
                return None

            completed_inputs = self._load_completed_inputs(
                session=session, run_id=run_id
            )
            ranking_snapshot = (
                RankingSnapshot.model_validate(_from_json(model.ranking_snapshot_json))
                if model.ranking_snapshot_json
                else None
            )
            race_snapshot = (
                RaceSnapshot.model_validate(_from_json(model.race_snapshot_json))
                if model.race_snapshot_json
                else None
            )
            active_tournament = (
                _from_json(model.active_tournament_json)
                if model.active_tournament_json
                else None
            )
            return SeasonState.model_validate(
                {
                    "season": model.season,
                    "ordered_events": _from_json(model.ordered_events_json),
                    "next_event_index": model.next_event_index,
                    "completed_event_ids": _from_json(model.completed_event_ids_json),
                    "completed_tournament_inputs": [
                        payload.model_dump() for payload in completed_inputs
                    ],
                    "ranking_snapshot": ranking_snapshot.model_dump()
                    if ranking_snapshot
                    else None,
                    "race_snapshot": race_snapshot.model_dump()
                    if race_snapshot
                    else None,
                    "active_tournament": active_tournament,
                }
            )

    def get_simulation_run(self, *, run_id: str) -> SimulationRunInfo | None:
        with self._session_factory() as session:
            model = session.get(SimulationRunModel, run_id)
            if model is None:
                return None
            return SimulationRunInfo(
                run_id=model.run_id,
                season=model.season,
                seed=model.seed,
                config_version=model.config_version,
                config_fingerprint=model.config_fingerprint,
                world_id=model.world_id or OFFICIAL_FAX_WORLD_ID,
                world_generation_fingerprint=model.world_generation_fingerprint,
                parent_run_id=model.parent_run_id,
                source_type=model.source_type,
                source_rollover_run_id=model.source_rollover_run_id,
                source_rollover_from_season=model.source_rollover_from_season,
                source_rollover_to_season=model.source_rollover_to_season,
            )

    def get_run_lineage(self, *, run_id: str) -> RunLineageRecord | None:
        with self._session_factory() as session:
            model = session.get(SimulationRunModel, run_id)
            if model is None:
                return None
            return RunLineageRecord(
                run_id=model.run_id,
                parent_run_id=model.parent_run_id,
                source_type=model.source_type,
                source_rollover_run_id=model.source_rollover_run_id,
                source_rollover_from_season=model.source_rollover_from_season,
                source_rollover_to_season=model.source_rollover_to_season,
                world_id=model.world_id or OFFICIAL_FAX_WORLD_ID,
            )

    def list_simulation_runs(self) -> list[SimulationRunInfo]:
        with self._session_factory() as session:
            statement = select(SimulationRunModel).order_by(
                SimulationRunModel.run_id.asc()
            )
            return [
                SimulationRunInfo(
                    run_id=model.run_id,
                    season=model.season,
                    seed=model.seed,
                    config_version=model.config_version,
                    config_fingerprint=model.config_fingerprint,
                    world_id=model.world_id or OFFICIAL_FAX_WORLD_ID,
                    world_generation_fingerprint=model.world_generation_fingerprint,
                    parent_run_id=model.parent_run_id,
                    source_type=model.source_type,
                    source_rollover_run_id=model.source_rollover_run_id,
                    source_rollover_from_season=model.source_rollover_from_season,
                    source_rollover_to_season=model.source_rollover_to_season,
                )
                for model in session.execute(statement).scalars().all()
            ]

    def list_child_run_counts(self) -> dict[str, int]:
        with self._session_factory() as session:
            statement = (
                select(
                    SimulationRunModel.parent_run_id,
                    func.count(SimulationRunModel.run_id),
                )
                .where(SimulationRunModel.parent_run_id.is_not(None))
                .group_by(SimulationRunModel.parent_run_id)
            )
            return {
                str(parent_run_id): int(count)
                for parent_run_id, count in session.execute(statement).all()
            }

    def list_child_runs(self, *, parent_run_id: str) -> list[RunLineageRecord]:
        with self._session_factory() as session:
            statement = (
                select(SimulationRunModel)
                .where(SimulationRunModel.parent_run_id == parent_run_id)
                .order_by(SimulationRunModel.run_id.asc())
            )
            return [
                RunLineageRecord(
                    run_id=model.run_id,
                    parent_run_id=model.parent_run_id,
                    source_type=model.source_type,
                    source_rollover_run_id=model.source_rollover_run_id,
                    source_rollover_from_season=model.source_rollover_from_season,
                    source_rollover_to_season=model.source_rollover_to_season,
                )
                for model in session.execute(statement).scalars().all()
            ]

    def save_run_talent_plan(self, record: PersistedRunTalentPlanRecord) -> None:
        with self._session_factory.begin() as session:
            statement: Select[tuple[RunTalentPlanModel]] = select(
                RunTalentPlanModel
            ).where(
                RunTalentPlanModel.run_id == record.run_id,
                RunTalentPlanModel.season == record.season,
            )
            model = session.execute(statement).scalar_one_or_none()
            if model is None:
                session.add(
                    RunTalentPlanModel(
                        run_id=record.run_id,
                        season=record.season,
                        seed=record.seed,
                        total_talents=record.total_talents,
                        dataset_status=record.dataset_status,
                        config_version=record.config_version,
                        config_fingerprint=record.config_fingerprint,
                    )
                )
                return
            model.seed = record.seed
            model.total_talents = record.total_talents
            model.dataset_status = record.dataset_status
            model.config_version = record.config_version
            model.config_fingerprint = record.config_fingerprint

    def get_run_talent_plan(
        self, *, run_id: str
    ) -> PersistedRunTalentPlanRecord | None:
        with self._session_factory() as session:
            statement: Select[tuple[RunTalentPlanModel]] = (
                select(RunTalentPlanModel)
                .where(RunTalentPlanModel.run_id == run_id)
                .order_by(RunTalentPlanModel.season.desc())
                .limit(1)
            )
            model = session.execute(statement).scalar_one_or_none()
            if model is None:
                return None
            return PersistedRunTalentPlanRecord(
                run_id=model.run_id,
                season=model.season,
                seed=model.seed,
                total_talents=model.total_talents,
                dataset_status=model.dataset_status,
                config_version=model.config_version,
                config_fingerprint=model.config_fingerprint,
            )

    def replace_run_talent_country_allocations(
        self,
        *,
        run_id: str,
        season: int,
        records: list[PersistedRunTalentCountryAllocationRecord],
    ) -> None:
        with self._session_factory.begin() as session:
            session.query(RunTalentCountryAllocationModel).filter(
                RunTalentCountryAllocationModel.run_id == run_id,
                RunTalentCountryAllocationModel.season == season,
            ).delete()
            for record in records:
                session.add(
                    RunTalentCountryAllocationModel(
                        run_id=record.run_id,
                        season=record.season,
                        country_code=record.country_code,
                        planned_count=record.planned_count,
                        quality_weights_json=_to_json(record.quality_weights),
                        actual_band_counts_json=_to_json(record.actual_band_counts),
                        bias_profile_json=_to_json(record.bias_profile),
                        dampener_json=_to_json(record.dampener),
                    )
                )

    def list_run_talent_country_allocations(
        self, *, run_id: str
    ) -> list[PersistedRunTalentCountryAllocationRecord]:
        with self._session_factory() as session:
            statement: Select[tuple[RunTalentCountryAllocationModel]] = (
                select(RunTalentCountryAllocationModel)
                .where(RunTalentCountryAllocationModel.run_id == run_id)
                .order_by(
                    RunTalentCountryAllocationModel.season.asc(),
                    RunTalentCountryAllocationModel.country_code.asc(),
                )
            )
            return [
                PersistedRunTalentCountryAllocationRecord(
                    run_id=model.run_id,
                    season=model.season,
                    country_code=model.country_code,
                    planned_count=model.planned_count,
                    quality_weights=_from_json(model.quality_weights_json),
                    actual_band_counts=_from_json(model.actual_band_counts_json),
                    bias_profile=_from_json(model.bias_profile_json),
                    dampener=_from_json(model.dampener_json or "{}"),
                )
                for model in session.execute(statement).scalars().all()
            ]

    def upsert_run_prospects(self, records: list[RunProspectRecord]) -> None:
        with self._session_factory.begin() as session:
            pending_updates: list[tuple[RunProspectModel, dict[str, object]]] = []
            changed_existing_ids_by_run: dict[str, set[str]] = {}

            for record in records:
                statement: Select[tuple[RunProspectModel]] = select(
                    RunProspectModel
                ).where(
                    RunProspectModel.run_id == record.run_id,
                    RunProspectModel.prospect_id == record.prospect_id,
                )
                model = session.execute(statement).scalar_one_or_none()
                payload: dict[str, object] = dict(
                    world_id=record.world_id,
                    season_start_year=record.season_start_year,
                    season_label=record.season_label,
                    season_week=record.season_week,
                    calendar_year=record.calendar_year,
                    year_week=record.year_week,
                    birth_year=record.birth_year,
                    birth_year_week=record.birth_year_week,
                    age=record.age,
                    country_code=record.country_code.upper(),
                    country_name=record.country_name,
                    status=record.status,
                    source_type=record.source_type,
                    cohort_policy_version=record.cohort_policy_version,
                    profile_version=record.profile_version,
                    first_name=record.first_name,
                    last_name=record.last_name,
                    display_name=record.display_name,
                    short_name=record.short_name,
                    identity_seed=record.identity_seed,
                    profile_seed=record.profile_seed,
                    development_seed=record.development_seed,
                    potential_seed=record.potential_seed,
                    trait_seed=record.trait_seed,
                    profile_json=_to_json(record.profile_json),
                    development_json=_to_json(record.development_json),
                    potential_json=_to_json(record.potential_json),
                    trait_json=_to_json(record.trait_json),
                )
                if model is None:
                    session.add(
                        RunProspectModel(
                            prospect_id=record.prospect_id,
                            run_id=record.run_id,
                            **payload,
                        )
                    )
                    continue

                if any(getattr(model, key) != value for key, value in payload.items()):
                    pending_updates.append((model, payload))
                    changed_existing_ids_by_run.setdefault(record.run_id, set()).add(
                        record.prospect_id
                    )

            if pending_updates:
                for changed_run_id, changed_ids in changed_existing_ids_by_run.items():
                    protected = self._activated_run_prospect_ids_in_session(
                        session,
                        run_id=changed_run_id,
                        prospect_ids=changed_ids,
                    )
                    protected |= self._signed_run_prospect_ids_in_session(
                        session, run_id=changed_run_id, prospect_ids=changed_ids,
                    )
                    if protected:
                        raise ValueError(
                            "Saved or lifecycle-activated Run prospect metadata is immutable"
                        )
                for model, payload in pending_updates:
                    for key, value in payload.items():
                        setattr(model, key, value)

    def delete_run_prospects_by_ids(
        self, *, run_id: str, prospect_ids: list[str]
    ) -> None:
        """Delete only the explicitly identified prospects for a run."""
        if not prospect_ids:
            return
        with self._session_factory.begin() as session:
            protected = self._activated_run_prospect_ids_in_session(
                session,
                run_id=run_id,
                prospect_ids=set(prospect_ids),
            )
            protected |= self._signed_run_prospect_ids_in_session(
                session, run_id=run_id, prospect_ids=set(prospect_ids),
            )
            if protected:
                raise ValueError(
                    "Saved or lifecycle-activated Run prospect metadata is immutable"
                )
            session.query(RunProspectModel).filter(
                RunProspectModel.run_id == run_id,
                RunProspectModel.prospect_id.in_(prospect_ids),
            ).delete(synchronize_session=False)

    def list_run_prospects(
        self,
        *,
        run_id: str,
        country_code: str | None = None,
        status: str | None = None,
        season_start_year: int | None = None,
        season_week: int | None = None,
        limit: int | None = None,
        offset: int = 0,
    ) -> list[RunProspectRecord]:
        with self._session_factory() as session:
            statement: Select[tuple[RunProspectModel]] = select(RunProspectModel).where(
                RunProspectModel.run_id == run_id
            )
            if country_code is not None:
                statement = statement.where(
                    RunProspectModel.country_code == country_code.upper()
                )
            if status is not None:
                statement = statement.where(RunProspectModel.status == status)
            if season_start_year is not None:
                statement = statement.where(
                    RunProspectModel.season_start_year == season_start_year
                )
            if season_week is not None:
                statement = statement.where(RunProspectModel.season_week == season_week)
            statement = statement.order_by(
                RunProspectModel.season_start_year.asc(),
                RunProspectModel.season_week.asc(),
                RunProspectModel.country_code.asc(),
                RunProspectModel.prospect_id.asc(),
            )
            if offset > 0:
                statement = statement.offset(offset)
            if limit is not None:
                statement = statement.limit(limit)
            return [
                self._to_run_prospect_record(model)
                for model in session.execute(statement).scalars().all()
            ]

    @classmethod
    def _signed_run_prospect_ids_in_session(
        cls, session: Session, *, run_id: str, prospect_ids: set[str],
    ) -> set[str]:
        """No historic Signed prospect identity may be mutated before its birth.

        Called only for writes to pre-existing rows or deletes, not for
        append-only materialization. Every immutable Saved Revision is checked
        (not only the current Branch HEAD, which can move on restore).
        """
        if not prospect_ids:
            return set()
        from beta_engine.infrastructure.db.run_prospect_source_state import (
            load_saved_run_prospect_source,
        )

        found: set[str] = set()
        models = session.scalars(
            select(BranchSavedRevisionModel)
            .where(BranchSavedRevisionModel.run_id == run_id)
            .order_by(BranchSavedRevisionModel.sequence.desc())
        )
        for model in models:
            revision = cls._to_branch_saved_revision(
                model, validate_components=False,
            )
            if (
                revision.content_hash_algorithm != CONTENT_HASH_ALGORITHM
                or revision.content_hash != _saved_revision_record_content_hash(revision)
            ):
                raise ValueError("Historic Signed prospect source revision is corrupted")
            source = load_saved_run_prospect_source(
                revision.payload, run_id=run_id,
            )
            if source is not None:
                found.update(
                    row["prospect_id"] for row in source.records
                    if row["prospect_id"] in prospect_ids
                )
                if found == prospect_ids:
                    break
        return found

    @staticmethod
    def _activated_run_prospect_ids_in_session(
        session: Session,
        *,
        run_id: str,
        prospect_ids: set[str],
    ) -> set[str]:
        if not prospect_ids:
            return set()

        found: set[str] = set()
        statement = (
            select(PlayerLifecycleWeekStateModel.payload_json)
            .where(PlayerLifecycleWeekStateModel.run_id == run_id)
            .order_by(PlayerLifecycleWeekStateModel.week_ordinal.desc())
        )
        for payload_json in session.execute(statement).scalars():
            payload = json.loads(payload_json)
            if payload.get("schema_version") == "player_lifecycle_calendar_state.v4":
                from beta_engine.infrastructure.db.player_lifecycle_state import (
                    _parse_lifecycle_json,
                )
                native_life = _parse_lifecycle_json(payload_json)
                found.update(
                    b.player_id for b in native_life.birth_event.births
                    if b.player_id in prospect_ids
                )
            players = payload.get("players", [])
            if not isinstance(players, list):
                continue
            for player in players:
                if not isinstance(player, dict):
                    continue
                player_id = player.get("player_id")
                origin = player.get("origin")
                if (
                    isinstance(player_id, str)
                    and player_id in prospect_ids
                    and isinstance(origin, str)
                    and origin.startswith("run_prospect:")
                ):
                    found.add(player_id)
            if found == prospect_ids:
                break
        return found

    def list_activated_run_prospect_ids(
        self,
        *,
        run_id: str,
        prospect_ids: list[str] | tuple[str, ...] | set[str],
    ) -> set[str]:
        """Return prospect ids already frozen into any branch lifecycle snapshot."""

        wanted = {prospect_id for prospect_id in prospect_ids if prospect_id}
        with self._session_factory() as session:
            return self._activated_run_prospect_ids_in_session(
                session,
                run_id=run_id,
                prospect_ids=wanted,
            )

    def count_run_prospects(
        self,
        *,
        run_id: str,
        country_code: str | None = None,
        status: str | None = None,
        season_start_year: int | None = None,
        season_week: int | None = None,
    ) -> int:
        with self._session_factory() as session:
            statement = (
                select(func.count())
                .select_from(RunProspectModel)
                .where(RunProspectModel.run_id == run_id)
            )
            if country_code is not None:
                statement = statement.where(
                    RunProspectModel.country_code == country_code.upper()
                )
            if status is not None:
                statement = statement.where(RunProspectModel.status == status)
            if season_start_year is not None:
                statement = statement.where(
                    RunProspectModel.season_start_year == season_start_year
                )
            if season_week is not None:
                statement = statement.where(RunProspectModel.season_week == season_week)
            return int(session.execute(statement).scalar_one())

    def get_run_prospect(
        self, *, run_id: str, prospect_id: str
    ) -> RunProspectRecord | None:
        with self._session_factory() as session:
            statement = select(RunProspectModel).where(
                RunProspectModel.run_id == run_id,
                RunProspectModel.prospect_id == prospect_id,
            )
            model = session.execute(statement).scalar_one_or_none()
            return None if model is None else self._to_run_prospect_record(model)

    @staticmethod
    def _to_run_prospect_record(model: RunProspectModel) -> RunProspectRecord:
        return RunProspectRecord(
            prospect_id=model.prospect_id,
            run_id=model.run_id,
            world_id=model.world_id,
            season_start_year=model.season_start_year,
            season_label=model.season_label,
            season_week=model.season_week,
            calendar_year=model.calendar_year,
            year_week=model.year_week,
            birth_year=model.birth_year,
            birth_year_week=model.birth_year_week,
            age=model.age,
            country_code=model.country_code,
            country_name=model.country_name,
            status=model.status,
            source_type=model.source_type,
            cohort_policy_version=model.cohort_policy_version,
            profile_version=model.profile_version,
            first_name=model.first_name,
            last_name=model.last_name,
            display_name=model.display_name,
            short_name=model.short_name,
            identity_seed=model.identity_seed,
            profile_seed=model.profile_seed,
            development_seed=model.development_seed,
            potential_seed=model.potential_seed,
            trait_seed=model.trait_seed,
            profile_json=_from_json(model.profile_json or "{}"),
            development_json=_from_json(model.development_json or "{}"),
            potential_json=_from_json(model.potential_json or "{}"),
            trait_json=_from_json(model.trait_json or "{}"),
        )

    def replace_generated_player_provenance(
        self,
        *,
        run_id: str,
        season: int,
        records: list[PersistedGeneratedPlayerProvenanceRecord],
    ) -> None:
        with self._session_factory.begin() as session:
            session.query(RunGeneratedPlayerProvenanceModel).filter(
                RunGeneratedPlayerProvenanceModel.run_id == run_id,
                RunGeneratedPlayerProvenanceModel.season == season,
            ).delete()
            for record in records:
                session.add(
                    RunGeneratedPlayerProvenanceModel(
                        run_id=record.run_id,
                        season=record.season,
                        player_id=record.player_id,
                        country_code=record.country_code,
                        talent_sequence=record.talent_sequence,
                        talent_seed_value=(
                            str(record.talent_seed_value)
                            if record.talent_seed_value is not None
                            else None
                        ),
                        quality_band=record.quality_band,
                        is_top_band=1 if record.is_top_band else 0,
                        source_type=record.source_type,
                        override_id=record.override_id,
                        origin_source_type=record.origin_source_type,
                        origin_quality_band=record.origin_quality_band,
                        origin_override_id=record.origin_override_id,
                        origin_season=record.origin_season,
                    )
                )

    def list_generated_player_provenance(
        self,
        *,
        run_id: str,
        country_code: str | None = None,
        quality_band: str | None = None,
        limit: int | None = None,
        offset: int = 0,
    ) -> list[PersistedGeneratedPlayerProvenanceRecord]:
        with self._session_factory() as session:
            statement: Select[tuple[RunGeneratedPlayerProvenanceModel]] = select(
                RunGeneratedPlayerProvenanceModel
            ).where(RunGeneratedPlayerProvenanceModel.run_id == run_id)
            if country_code is not None:
                statement = statement.where(
                    RunGeneratedPlayerProvenanceModel.country_code
                    == country_code.upper()
                )
            if quality_band is not None:
                statement = statement.where(
                    RunGeneratedPlayerProvenanceModel.quality_band == quality_band
                )
            statement = statement.order_by(
                RunGeneratedPlayerProvenanceModel.season.asc(),
                RunGeneratedPlayerProvenanceModel.country_code.asc(),
                RunGeneratedPlayerProvenanceModel.talent_sequence.asc(),
            )
            if offset > 0:
                statement = statement.offset(offset)
            if limit is not None:
                statement = statement.limit(limit)
            try:
                models = session.execute(statement).scalars().all()
            except OperationalError as exc:
                # Only an older database without this optional table means "no
                # provenance". A disk I/O error, lock timeout or memory failure
                # must not become an empty list: the legacy next-season writer
                # would then permanently record carried players without origin.
                from beta_engine.infrastructure.db.storage_faults import is_missing_schema_object

                if not is_missing_schema_object(exc):
                    raise
                return []
            return [
                PersistedGeneratedPlayerProvenanceRecord(
                    run_id=model.run_id,
                    season=model.season,
                    player_id=model.player_id,
                    country_code=model.country_code,
                    talent_sequence=model.talent_sequence,
                    talent_seed_value=(
                        int(model.talent_seed_value)
                        if model.talent_seed_value is not None
                        else None
                    ),
                    quality_band=model.quality_band,
                    is_top_band=model.is_top_band > 0,
                    source_type=model.source_type or "planner_generated",
                    override_id=model.override_id,
                    origin_source_type=model.origin_source_type,
                    origin_quality_band=model.origin_quality_band,
                    origin_override_id=model.origin_override_id,
                    origin_season=model.origin_season,
                )
                for model in models
            ]

    def get_generated_player_provenance(
        self,
        *,
        run_id: str,
        player_id: str,
    ) -> PersistedGeneratedPlayerProvenanceRecord | None:
        with self._session_factory() as session:
            statement: Select[tuple[RunGeneratedPlayerProvenanceModel]] = (
                select(RunGeneratedPlayerProvenanceModel)
                .where(
                    RunGeneratedPlayerProvenanceModel.run_id == run_id,
                    RunGeneratedPlayerProvenanceModel.player_id == player_id,
                )
                .order_by(RunGeneratedPlayerProvenanceModel.season.desc())
                .limit(1)
            )
            model = session.execute(statement).scalar_one_or_none()
            if model is None:
                return None
            return PersistedGeneratedPlayerProvenanceRecord(
                run_id=model.run_id,
                season=model.season,
                player_id=model.player_id,
                country_code=model.country_code,
                talent_sequence=model.talent_sequence,
                talent_seed_value=(
                    int(model.talent_seed_value)
                    if model.talent_seed_value is not None
                    else None
                ),
                quality_band=model.quality_band,
                is_top_band=model.is_top_band > 0,
                source_type=model.source_type or "planner_generated",
                override_id=model.override_id,
                origin_source_type=model.origin_source_type,
                origin_quality_band=model.origin_quality_band,
                origin_override_id=model.origin_override_id,
                origin_season=model.origin_season,
            )

    def list_generated_player_provenance_history(
        self,
        *,
        season_lt: int,
        season_gte: int | None = None,
        country_code: str | None = None,
        source_type: str | None = None,
        world_id: str | None = None,
    ) -> list[PersistedGeneratedPlayerProvenanceRecord]:
        with self._session_factory() as session:
            statement: Select[tuple[RunGeneratedPlayerProvenanceModel]] = select(
                RunGeneratedPlayerProvenanceModel
            ).where(RunGeneratedPlayerProvenanceModel.season < season_lt)
            if season_gte is not None:
                statement = statement.where(
                    RunGeneratedPlayerProvenanceModel.season >= season_gte
                )
            if country_code is not None:
                statement = statement.where(
                    RunGeneratedPlayerProvenanceModel.country_code
                    == country_code.upper()
                )
            if source_type is not None:
                statement = statement.where(
                    RunGeneratedPlayerProvenanceModel.source_type == source_type
                )
            if world_id is not None:
                statement = statement.join(
                    SimulationRunModel,
                    SimulationRunModel.run_id
                    == RunGeneratedPlayerProvenanceModel.run_id,
                ).where(SimulationRunModel.world_id == world_id)
            statement = statement.order_by(
                RunGeneratedPlayerProvenanceModel.season.desc(),
                RunGeneratedPlayerProvenanceModel.country_code.asc(),
                RunGeneratedPlayerProvenanceModel.player_id.asc(),
            )
            try:
                models = session.execute(statement).scalars().all()
            except OperationalError as exc:
                # Only an older database without this optional table means "no
                # provenance". A disk I/O error, lock timeout or memory failure
                # must not become an empty list: the legacy next-season writer
                # would then permanently record carried players without origin.
                from beta_engine.infrastructure.db.storage_faults import is_missing_schema_object

                if not is_missing_schema_object(exc):
                    raise
                return []
            return [
                PersistedGeneratedPlayerProvenanceRecord(
                    run_id=model.run_id,
                    season=model.season,
                    player_id=model.player_id,
                    country_code=model.country_code,
                    talent_sequence=model.talent_sequence,
                    talent_seed_value=(
                        int(model.talent_seed_value)
                        if model.talent_seed_value is not None
                        else None
                    ),
                    quality_band=model.quality_band,
                    is_top_band=model.is_top_band > 0,
                    source_type=model.source_type or "planner_generated",
                    override_id=model.override_id,
                    origin_source_type=model.origin_source_type,
                    origin_quality_band=model.origin_quality_band,
                    origin_override_id=model.origin_override_id,
                    origin_season=model.origin_season,
                )
                for model in models
            ]

    def list_table_names(self) -> list[str]:
        with self._session_factory() as session:
            return sorted(session.bind.dialect.get_table_names(session.connection()))

    def append_admin_action(
        self,
        *,
        run_id: str,
        event_id: str,
        action_kind: str,
        payload: dict[str, object],
    ) -> PersistedAdminActionRecord:
        with self._session_factory.begin() as session:
            max_statement = select(func.max(AdminActionModel.action_sequence)).where(
                AdminActionModel.run_id == run_id,
                AdminActionModel.event_id == event_id,
            )
            prior_max = session.execute(max_statement).scalar_one_or_none()
            next_sequence = 1 if prior_max is None else int(prior_max) + 1
            model = AdminActionModel(
                run_id=run_id,
                event_id=event_id,
                action_sequence=next_sequence,
                action_kind=action_kind,
                payload_json=_to_json(payload),
            )
            session.add(model)
            return PersistedAdminActionRecord(
                run_id=run_id,
                event_id=event_id,
                action_sequence=next_sequence,
                action_kind=action_kind,
                payload=payload,
            )

    def list_admin_actions(
        self,
        *,
        run_id: str,
        event_id: str | None = None,
        action_kind: str | None = None,
    ) -> list[PersistedAdminActionRecord]:
        with self._session_factory() as session:
            statement = select(AdminActionModel).where(
                AdminActionModel.run_id == run_id
            )
            if event_id is not None:
                statement = statement.where(AdminActionModel.event_id == event_id)
            if action_kind is not None:
                statement = statement.where(AdminActionModel.action_kind == action_kind)
            statement = statement.order_by(
                AdminActionModel.event_id.asc(),
                AdminActionModel.action_sequence.asc(),
                AdminActionModel.id.asc(),
            )
            return [
                PersistedAdminActionRecord(
                    run_id=row.run_id,
                    event_id=row.event_id,
                    action_sequence=row.action_sequence,
                    action_kind=row.action_kind,
                    payload=_from_json(row.payload_json),
                )
                for row in session.execute(statement).scalars().all()
            ]

    def get_wildcard_assignments_for_event(
        self, *, run_id: str, event_id: str
    ) -> dict[int, str]:
        assignments: dict[int, str] = {}
        for action in self.list_admin_actions(
            run_id=run_id,
            event_id=event_id,
            action_kind="assign_wildcards",
        ):
            raw_assignments = action.payload.get("assignments", [])
            if not isinstance(raw_assignments, list):
                continue
            for raw_assignment in raw_assignments:
                if not isinstance(raw_assignment, dict):
                    continue
                raw_slot_index = raw_assignment.get("slot_index")
                raw_player_id = raw_assignment.get("player_id")
                if not isinstance(raw_slot_index, int) or not isinstance(
                    raw_player_id, str
                ):
                    continue
                assignments[raw_slot_index] = raw_player_id
        return assignments

    def get_wildcard_assignments_for_run(
        self, *, run_id: str
    ) -> dict[str, dict[int, str]]:
        event_ids = {
            action.event_id
            for action in self.list_admin_actions(
                run_id=run_id,
                action_kind="assign_wildcards",
            )
        }
        return {
            event_id: self.get_wildcard_assignments_for_event(
                run_id=run_id, event_id=event_id
            )
            for event_id in sorted(event_ids)
        }

    def get_pre_draw_withdrawal_replacements_for_event(
        self, *, run_id: str, event_id: str
    ) -> list[dict[str, object]]:
        return [
            dict(action.payload)
            for action in self.list_admin_actions(
                run_id=run_id,
                event_id=event_id,
                action_kind="pre_draw_withdrawal_replacement",
            )
        ]

    def get_pre_draw_withdrawal_replacements_for_run(
        self, *, run_id: str
    ) -> dict[str, list[dict[str, object]]]:
        actions = self.list_admin_actions(
            run_id=run_id, action_kind="pre_draw_withdrawal_replacement"
        )
        event_ids = sorted({action.event_id for action in actions})
        return {
            event_id: self.get_pre_draw_withdrawal_replacements_for_event(
                run_id=run_id, event_id=event_id
            )
            for event_id in event_ids
        }

    def get_late_replacements_for_event(
        self, *, run_id: str, event_id: str
    ) -> list[dict[str, object]]:
        return [
            dict(action.payload)
            for action in self.list_admin_actions(
                run_id=run_id,
                event_id=event_id,
                action_kind="late_replacement_lucky_loser",
            )
        ]

    def get_late_replacements_for_run(
        self, *, run_id: str
    ) -> dict[str, list[dict[str, object]]]:
        actions = self.list_admin_actions(
            run_id=run_id, action_kind="late_replacement_lucky_loser"
        )
        event_ids = sorted({action.event_id for action in actions})
        return {
            event_id: self.get_late_replacements_for_event(
                run_id=run_id, event_id=event_id
            )
            for event_id in event_ids
        }

    def list_completed_event_ids(self, *, run_id: str) -> list[str]:
        with self._session_factory() as session:
            statement = (
                select(CompletedEventModel)
                .where(CompletedEventModel.run_id == run_id)
                .order_by(
                    CompletedEventModel.event_sequence.asc(),
                    CompletedEventModel.id.asc(),
                )
            )
            return [row.event_id for row in session.execute(statement).scalars().all()]

    def list_completed_events(
        self, *, run_id: str
    ) -> list[PersistedCompletedEventRecord]:
        with self._session_factory() as session:
            statement = (
                select(CompletedEventModel)
                .where(CompletedEventModel.run_id == run_id)
                .order_by(
                    CompletedEventModel.event_sequence.asc(),
                    CompletedEventModel.id.asc(),
                )
            )
            events = session.execute(statement).scalars().all()
            records: list[PersistedCompletedEventRecord] = []
            for event in events:
                metadata_statement = select(CompletedEventMetadataModel).where(
                    CompletedEventMetadataModel.run_id == run_id,
                    CompletedEventMetadataModel.event_id == event.event_id,
                )
                metadata = session.execute(metadata_statement).scalar_one_or_none()
                records.append(
                    PersistedCompletedEventRecord(
                        event_sequence=event.event_sequence,
                        event_id=event.event_id,
                        season=metadata.season if metadata else None,
                        week=metadata.week if metadata else None,
                        template_id=metadata.template_id if metadata else None,
                        tournament_result=(
                            _from_json(metadata.tournament_result_json)
                            if metadata and metadata.tournament_result_json
                            else None
                        ),
                    )
                )
            return records

    def get_completed_event(
        self, *, run_id: str, event_id: str
    ) -> PersistedCompletedEventRecord | None:
        with self._session_factory() as session:
            event_statement = select(CompletedEventModel).where(
                CompletedEventModel.run_id == run_id,
                CompletedEventModel.event_id == event_id,
            )
            event = session.execute(event_statement).scalar_one_or_none()
            if event is None:
                return None

            metadata_statement = select(CompletedEventMetadataModel).where(
                CompletedEventMetadataModel.run_id == run_id,
                CompletedEventMetadataModel.event_id == event_id,
            )
            metadata = session.execute(metadata_statement).scalar_one_or_none()
            return PersistedCompletedEventRecord(
                event_sequence=event.event_sequence,
                event_id=event.event_id,
                season=metadata.season if metadata else None,
                week=metadata.week if metadata else None,
                template_id=metadata.template_id if metadata else None,
                tournament_result=(
                    _from_json(metadata.tournament_result_json)
                    if metadata and metadata.tournament_result_json
                    else None
                ),
            )

    def list_ranking_snapshot_records(
        self, *, run_id: str
    ) -> list[PersistedSnapshotRecord]:
        with self._session_factory() as session:
            statement = (
                select(RankingSnapshotModel)
                .where(RankingSnapshotModel.run_id == run_id)
                .order_by(
                    RankingSnapshotModel.snapshot_sequence.asc(),
                    RankingSnapshotModel.id.asc(),
                )
            )
            return [
                PersistedSnapshotRecord(
                    snapshot_sequence=row.snapshot_sequence,
                    snapshot_kind=row.snapshot_kind,
                    source_event_id=row.source_event_id,
                    as_of_season=row.as_of_season,
                    as_of_week=row.as_of_week,
                )
                for row in session.execute(statement).scalars().all()
            ]

    def list_ranking_snapshots(
        self, *, run_id: str
    ) -> list[tuple[int, str, str | None, RankingSnapshot]]:
        with self._session_factory() as session:
            statement = (
                select(RankingSnapshotModel)
                .where(RankingSnapshotModel.run_id == run_id)
                .order_by(
                    RankingSnapshotModel.snapshot_sequence.asc(),
                    RankingSnapshotModel.id.asc(),
                )
            )
            rows = session.execute(statement).scalars().all()
            return [
                (
                    row.snapshot_sequence,
                    row.snapshot_kind,
                    row.source_event_id,
                    RankingSnapshot.model_validate(_from_json(row.payload_json)),
                )
                for row in rows
            ]

    def get_ranking_snapshot(
        self,
        *,
        run_id: str,
        snapshot_sequence: int,
    ) -> tuple[int, str, str | None, RankingSnapshot] | None:
        with self._session_factory() as session:
            statement = (
                select(RankingSnapshotModel)
                .where(
                    RankingSnapshotModel.run_id == run_id,
                    RankingSnapshotModel.snapshot_sequence == snapshot_sequence,
                )
                .order_by(RankingSnapshotModel.id.asc())
            )
            row = session.execute(statement).scalars().first()
            if row is None:
                return None
            return (
                row.snapshot_sequence,
                row.snapshot_kind,
                row.source_event_id,
                RankingSnapshot.model_validate(_from_json(row.payload_json)),
            )

    def list_race_snapshot_records(
        self, *, run_id: str
    ) -> list[PersistedSnapshotRecord]:
        with self._session_factory() as session:
            statement = (
                select(RaceSnapshotModel)
                .where(RaceSnapshotModel.run_id == run_id)
                .order_by(
                    RaceSnapshotModel.snapshot_sequence.asc(),
                    RaceSnapshotModel.id.asc(),
                )
            )
            return [
                PersistedSnapshotRecord(
                    snapshot_sequence=row.snapshot_sequence,
                    snapshot_kind=row.snapshot_kind,
                    source_event_id=row.source_event_id,
                    as_of_season=row.as_of_season,
                    as_of_week=row.as_of_week,
                )
                for row in session.execute(statement).scalars().all()
            ]

    def list_race_snapshots(
        self, *, run_id: str
    ) -> list[tuple[int, str, str | None, RaceSnapshot]]:
        with self._session_factory() as session:
            statement = (
                select(RaceSnapshotModel)
                .where(RaceSnapshotModel.run_id == run_id)
                .order_by(
                    RaceSnapshotModel.snapshot_sequence.asc(),
                    RaceSnapshotModel.id.asc(),
                )
            )
            rows = session.execute(statement).scalars().all()
            return [
                (
                    row.snapshot_sequence,
                    row.snapshot_kind,
                    row.source_event_id,
                    RaceSnapshot.model_validate(_from_json(row.payload_json)),
                )
                for row in rows
            ]

    def get_race_snapshot(
        self,
        *,
        run_id: str,
        snapshot_sequence: int,
    ) -> tuple[int, str, str | None, RaceSnapshot] | None:
        with self._session_factory() as session:
            statement = (
                select(RaceSnapshotModel)
                .where(
                    RaceSnapshotModel.run_id == run_id,
                    RaceSnapshotModel.snapshot_sequence == snapshot_sequence,
                )
                .order_by(RaceSnapshotModel.id.asc())
            )
            row = session.execute(statement).scalars().first()
            if row is None:
                return None
            return (
                row.snapshot_sequence,
                row.snapshot_kind,
                row.source_event_id,
                RaceSnapshot.model_validate(_from_json(row.payload_json)),
            )

    def count_ranking_snapshots(self, *, run_id: str) -> int:
        return len(self.list_ranking_snapshot_records(run_id=run_id))

    def count_race_snapshots(self, *, run_id: str) -> int:
        return len(self.list_race_snapshot_records(run_id=run_id))

    def upsert_finals_qualification(
        self,
        *,
        run_id: str,
        season: int,
        source_as_of_season: int,
        source_as_of_week: int,
        qualification: FinalsQualificationResult,
    ) -> None:
        with self._session_factory.begin() as session:
            self._upsert_finals_qualification_in_session(
                session=session,
                run_id=run_id,
                season=season,
                source_as_of_season=source_as_of_season,
                source_as_of_week=source_as_of_week,
                qualification=qualification,
            )

    def _upsert_finals_qualification_in_session(
        self,
        *,
        session: Session,
        run_id: str,
        season: int,
        source_as_of_season: int,
        source_as_of_week: int,
        qualification: FinalsQualificationResult,
    ) -> None:
        statement = select(FinalsQualificationModel).where(
            FinalsQualificationModel.run_id == run_id,
            FinalsQualificationModel.season == season,
        )
        model = session.execute(statement).scalar_one_or_none()
        payload = _to_json(qualification.model_dump())
        if model is None:
            session.add(
                FinalsQualificationModel(
                    run_id=run_id,
                    season=season,
                    source_as_of_season=source_as_of_season,
                    source_as_of_week=source_as_of_week,
                    payload_json=payload,
                )
            )
        else:
            model.source_as_of_season = source_as_of_season
            model.source_as_of_week = source_as_of_week
            model.payload_json = payload

    def get_finals_qualification(
        self, *, run_id: str, season: int
    ) -> PersistedFinalsQualificationRecord | None:
        with self._session_factory() as session:
            statement = select(FinalsQualificationModel).where(
                FinalsQualificationModel.run_id == run_id,
                FinalsQualificationModel.season == season,
            )
            model = session.execute(statement).scalar_one_or_none()
            if model is None:
                return None
            return PersistedFinalsQualificationRecord(
                run_id=model.run_id,
                season=model.season,
                source_as_of_season=model.source_as_of_season,
                source_as_of_week=model.source_as_of_week,
                qualification=FinalsQualificationResult.model_validate(
                    _from_json(model.payload_json)
                ),
            )

    def upsert_finals_result(
        self,
        *,
        run_id: str,
        season: int,
        event_id: str,
        source_as_of_season: int,
        source_as_of_week: int,
        result: FinalsResult,
    ) -> None:
        with self._session_factory.begin() as session:
            self._upsert_finals_result_in_session(
                session=session,
                run_id=run_id,
                season=season,
                event_id=event_id,
                source_as_of_season=source_as_of_season,
                source_as_of_week=source_as_of_week,
                result=result,
            )

    def _upsert_finals_result_in_session(
        self,
        *,
        session: Session,
        run_id: str,
        season: int,
        event_id: str,
        source_as_of_season: int,
        source_as_of_week: int,
        result: FinalsResult,
    ) -> None:
        statement = select(FinalsResultModel).where(
            FinalsResultModel.run_id == run_id,
            FinalsResultModel.season == season,
        )
        model = session.execute(statement).scalar_one_or_none()
        payload = _to_json(result.model_dump())
        if model is None:
            session.add(
                FinalsResultModel(
                    run_id=run_id,
                    season=season,
                    event_id=event_id,
                    source_as_of_season=source_as_of_season,
                    source_as_of_week=source_as_of_week,
                    payload_json=payload,
                )
            )
        else:
            model.event_id = event_id
            model.source_as_of_season = source_as_of_season
            model.source_as_of_week = source_as_of_week
            model.payload_json = payload

    def get_finals_result(
        self, *, run_id: str, season: int
    ) -> PersistedFinalsResultRecord | None:
        with self._session_factory() as session:
            statement = select(FinalsResultModel).where(
                FinalsResultModel.run_id == run_id,
                FinalsResultModel.season == season,
            )
            model = session.execute(statement).scalar_one_or_none()
            if model is None:
                return None
            return PersistedFinalsResultRecord(
                run_id=model.run_id,
                season=model.season,
                event_id=model.event_id,
                source_as_of_season=model.source_as_of_season,
                source_as_of_week=model.source_as_of_week,
                result=FinalsResult.model_validate(_from_json(model.payload_json)),
            )

    def list_finals_qualifications(
        self, *, run_id: str
    ) -> list[PersistedFinalsQualificationRecord]:
        with self._session_factory() as session:
            statement = (
                select(FinalsQualificationModel)
                .where(FinalsQualificationModel.run_id == run_id)
                .order_by(
                    FinalsQualificationModel.season.asc(),
                    FinalsQualificationModel.id.asc(),
                )
            )
            return [
                PersistedFinalsQualificationRecord(
                    run_id=model.run_id,
                    season=model.season,
                    source_as_of_season=model.source_as_of_season,
                    source_as_of_week=model.source_as_of_week,
                    qualification=FinalsQualificationResult.model_validate(
                        _from_json(model.payload_json)
                    ),
                )
                for model in session.execute(statement).scalars().all()
            ]

    def list_finals_results(self, *, run_id: str) -> list[PersistedFinalsResultRecord]:
        with self._session_factory() as session:
            statement = (
                select(FinalsResultModel)
                .where(FinalsResultModel.run_id == run_id)
                .order_by(FinalsResultModel.season.asc(), FinalsResultModel.id.asc())
            )
            return [
                PersistedFinalsResultRecord(
                    run_id=model.run_id,
                    season=model.season,
                    event_id=model.event_id,
                    source_as_of_season=model.source_as_of_season,
                    source_as_of_week=model.source_as_of_week,
                    result=FinalsResult.model_validate(_from_json(model.payload_json)),
                )
                for model in session.execute(statement).scalars().all()
            ]

    def upsert_season_rollover(
        self,
        *,
        run_id: str,
        from_season: int,
        to_season: int,
        transitioned_players: int,
        metadata: dict[str, object],
        transitions: list[PlayerSeasonTransition],
        next_player_states: list[NextSeasonPlayerState],
    ) -> None:
        with self._session_factory.begin() as session:
            statement = select(SeasonRolloverModel).where(
                SeasonRolloverModel.run_id == run_id,
                SeasonRolloverModel.to_season == to_season,
            )
            model = session.execute(statement).scalar_one_or_none()
            metadata_json = _to_json(metadata)
            if model is None:
                session.add(
                    SeasonRolloverModel(
                        run_id=run_id,
                        from_season=from_season,
                        to_season=to_season,
                        transitioned_players=transitioned_players,
                        metadata_json=metadata_json,
                    )
                )
            else:
                model.from_season = from_season
                model.transitioned_players = transitioned_players
                model.metadata_json = metadata_json

            for transition in transitions:
                transition_statement = select(PlayerSeasonTransitionModel).where(
                    PlayerSeasonTransitionModel.run_id == run_id,
                    PlayerSeasonTransitionModel.to_season == to_season,
                    PlayerSeasonTransitionModel.player_id == transition.player_id,
                )
                transition_model = session.execute(
                    transition_statement
                ).scalar_one_or_none()
                transition_payload = _to_json(transition.model_dump())
                if transition_model is None:
                    session.add(
                        PlayerSeasonTransitionModel(
                            run_id=run_id,
                            from_season=from_season,
                            to_season=to_season,
                            player_id=transition.player_id,
                            payload_json=transition_payload,
                        )
                    )
                else:
                    transition_model.from_season = from_season
                    transition_model.payload_json = transition_payload

            for next_state in next_player_states:
                next_player_id = next_state.player.player_id
                next_state_statement = select(NextSeasonPlayerModel).where(
                    NextSeasonPlayerModel.run_id == run_id,
                    NextSeasonPlayerModel.to_season == to_season,
                    NextSeasonPlayerModel.player_id == next_player_id,
                )
                next_state_model = session.execute(
                    next_state_statement
                ).scalar_one_or_none()
                next_state_payload = _to_json(next_state.model_dump())
                if next_state_model is None:
                    session.add(
                        NextSeasonPlayerModel(
                            run_id=run_id,
                            from_season=from_season,
                            to_season=to_season,
                            player_id=next_player_id,
                            payload_json=next_state_payload,
                        )
                    )
                else:
                    next_state_model.from_season = from_season
                    next_state_model.payload_json = next_state_payload

    def get_season_rollover(
        self, *, run_id: str, to_season: int
    ) -> PersistedSeasonRolloverRecord | None:
        with self._session_factory() as session:
            statement = select(SeasonRolloverModel).where(
                SeasonRolloverModel.run_id == run_id,
                SeasonRolloverModel.to_season == to_season,
            )
            model = session.execute(statement).scalar_one_or_none()
            if model is None:
                return None
            return PersistedSeasonRolloverRecord(
                run_id=model.run_id,
                from_season=model.from_season,
                to_season=model.to_season,
                transitioned_players=model.transitioned_players,
                metadata=_from_json(model.metadata_json),
            )

    def get_latest_season_rollover(
        self, *, run_id: str
    ) -> PersistedSeasonRolloverRecord | None:
        with self._session_factory() as session:
            statement = (
                select(SeasonRolloverModel)
                .where(SeasonRolloverModel.run_id == run_id)
                .order_by(
                    SeasonRolloverModel.to_season.desc(), SeasonRolloverModel.id.desc()
                )
                .limit(1)
            )
            model = session.execute(statement).scalar_one_or_none()
            if model is None:
                return None
            return PersistedSeasonRolloverRecord(
                run_id=model.run_id,
                from_season=model.from_season,
                to_season=model.to_season,
                transitioned_players=model.transitioned_players,
                metadata=_from_json(model.metadata_json),
            )

    def list_season_rollovers(
        self, *, run_id: str
    ) -> list[PersistedSeasonRolloverRecord]:
        with self._session_factory() as session:
            statement = (
                select(SeasonRolloverModel)
                .where(SeasonRolloverModel.run_id == run_id)
                .order_by(
                    SeasonRolloverModel.to_season.asc(), SeasonRolloverModel.id.asc()
                )
            )
            return [
                PersistedSeasonRolloverRecord(
                    run_id=model.run_id,
                    from_season=model.from_season,
                    to_season=model.to_season,
                    transitioned_players=model.transitioned_players,
                    metadata=_from_json(model.metadata_json),
                )
                for model in session.execute(statement).scalars().all()
            ]

    def list_player_transitions(
        self, *, run_id: str, to_season: int
    ) -> list[PersistedPlayerTransitionRecord]:
        with self._session_factory() as session:
            statement = (
                select(PlayerSeasonTransitionModel)
                .where(
                    PlayerSeasonTransitionModel.run_id == run_id,
                    PlayerSeasonTransitionModel.to_season == to_season,
                )
                .order_by(
                    PlayerSeasonTransitionModel.player_id.asc(),
                    PlayerSeasonTransitionModel.id.asc(),
                )
            )
            return [
                PersistedPlayerTransitionRecord(
                    run_id=row.run_id,
                    from_season=row.from_season,
                    to_season=row.to_season,
                    player_id=row.player_id,
                    transition=PlayerSeasonTransition.model_validate(
                        _from_json(row.payload_json)
                    ),
                )
                for row in session.execute(statement).scalars().all()
            ]

    def list_next_season_players(
        self, *, run_id: str, to_season: int
    ) -> list[NextSeasonPlayerRecord]:
        with self._session_factory() as session:
            statement = (
                select(NextSeasonPlayerModel)
                .where(
                    NextSeasonPlayerModel.run_id == run_id,
                    NextSeasonPlayerModel.to_season == to_season,
                )
                .order_by(
                    NextSeasonPlayerModel.player_id.asc(),
                    NextSeasonPlayerModel.id.asc(),
                )
            )
            return [
                NextSeasonPlayerRecord(
                    run_id=row.run_id,
                    from_season=row.from_season,
                    to_season=row.to_season,
                    player_id=row.player_id,
                    state=NextSeasonPlayerState.model_validate(
                        _from_json(row.payload_json)
                    ),
                )
                for row in session.execute(statement).scalars().all()
            ]

    def replace_next_season_players(
        self,
        *,
        run_id: str,
        from_season: int,
        to_season: int,
        next_player_states: list[NextSeasonPlayerState],
    ) -> None:
        with self._session_factory.begin() as session:
            session.query(NextSeasonPlayerModel).filter(
                NextSeasonPlayerModel.run_id == run_id,
                NextSeasonPlayerModel.to_season == to_season,
            ).delete()
            for next_state in next_player_states:
                session.add(
                    NextSeasonPlayerModel(
                        run_id=run_id,
                        from_season=from_season,
                        to_season=to_season,
                        player_id=next_state.player.player_id,
                        payload_json=_to_json(next_state.model_dump()),
                    )
                )

    @staticmethod
    def _upsert_completed_events(
        *,
        session: Session,
        run_id: str,
        completed_event_ids: list[str],
        start_sequence: int = 0,
    ) -> None:
        for offset, event_id in enumerate(completed_event_ids):
            event_sequence = start_sequence + offset
            statement = select(CompletedEventModel).where(
                CompletedEventModel.run_id == run_id,
                CompletedEventModel.event_sequence == event_sequence,
            )
            model = session.execute(statement).scalar_one_or_none()
            if model is None:
                session.add(
                    CompletedEventModel(
                        run_id=run_id,
                        event_sequence=event_sequence,
                        event_id=event_id,
                    )
                )
            else:
                model.event_id = event_id

    @staticmethod
    def _upsert_completed_inputs(
        *,
        session: Session,
        run_id: str,
        completed_inputs: list[CompletedTournamentPointsInput],
        start_sequence: int = 0,
    ) -> None:
        for offset, completed_input in enumerate(completed_inputs):
            event_sequence = start_sequence + offset
            statement = select(CompletedTournamentInputModel).where(
                CompletedTournamentInputModel.run_id == run_id,
                CompletedTournamentInputModel.event_id == completed_input.event_id,
            )
            model = session.execute(statement).scalar_one_or_none()
            payload = _to_json(completed_input.model_dump())
            if model is None:
                session.add(
                    CompletedTournamentInputModel(
                        run_id=run_id,
                        event_sequence=event_sequence,
                        event_id=completed_input.event_id,
                        payload_json=payload,
                    )
                )
            else:
                model.event_sequence = event_sequence
                model.payload_json = payload

    @staticmethod
    def _upsert_ranking_snapshot(
        *,
        session: Session,
        run_id: str,
        snapshot_sequence: int,
        snapshot_kind: SnapshotKind,
        source_event_id: str | None,
        snapshot: RankingSnapshot,
    ) -> None:
        statement = select(RankingSnapshotModel).where(
            RankingSnapshotModel.run_id == run_id,
            RankingSnapshotModel.snapshot_sequence == snapshot_sequence,
        )
        model = session.execute(statement).scalar_one_or_none()
        payload = _to_json(snapshot.model_dump())
        if model is None:
            session.add(
                RankingSnapshotModel(
                    run_id=run_id,
                    snapshot_sequence=snapshot_sequence,
                    snapshot_kind=snapshot_kind,
                    source_event_id=source_event_id,
                    as_of_season=snapshot.as_of_season,
                    as_of_week=snapshot.as_of_week,
                    payload_json=payload,
                )
            )
            return
        model.snapshot_kind = snapshot_kind
        model.source_event_id = source_event_id
        model.as_of_season = snapshot.as_of_season
        model.as_of_week = snapshot.as_of_week
        model.payload_json = payload

    @staticmethod
    def _upsert_race_snapshot(
        *,
        session: Session,
        run_id: str,
        snapshot_sequence: int,
        snapshot_kind: SnapshotKind,
        source_event_id: str | None,
        snapshot: RaceSnapshot,
    ) -> None:
        statement = select(RaceSnapshotModel).where(
            RaceSnapshotModel.run_id == run_id,
            RaceSnapshotModel.snapshot_sequence == snapshot_sequence,
        )
        model = session.execute(statement).scalar_one_or_none()
        payload = _to_json(snapshot.model_dump())
        if model is None:
            session.add(
                RaceSnapshotModel(
                    run_id=run_id,
                    snapshot_sequence=snapshot_sequence,
                    snapshot_kind=snapshot_kind,
                    source_event_id=source_event_id,
                    as_of_season=snapshot.as_of_season,
                    as_of_week=snapshot.as_of_week,
                    payload_json=payload,
                )
            )
            return
        model.snapshot_kind = snapshot_kind
        model.source_event_id = source_event_id
        model.as_of_season = snapshot.as_of_season
        model.as_of_week = snapshot.as_of_week
        model.payload_json = payload

    @staticmethod
    def _load_completed_inputs(
        *, session: Session, run_id: str
    ) -> list[CompletedTournamentPointsInput]:
        statement = (
            select(CompletedTournamentInputModel)
            .where(CompletedTournamentInputModel.run_id == run_id)
            .order_by(
                CompletedTournamentInputModel.event_sequence.asc(),
                CompletedTournamentInputModel.id.asc(),
            )
        )
        rows = session.execute(statement).scalars().all()
        return [
            CompletedTournamentPointsInput.model_validate(_from_json(row.payload_json))
            for row in rows
        ]
