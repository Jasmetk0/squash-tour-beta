"""Compile independently reviewed participation into the existing Calendar history package.

This is an import-time check, never a public player view or an authority for Draw.
The caller supplies an authenticated opening lifecycle and the exact reviewed
Calendar. No Turn Pro decisions, applications or ranking rows are generated here.
"""
from typing import Literal

from pydantic import Field

from beta_engine.domain.canonical_records import canonical_bytes
from beta_engine.domain.new_run_package_snapshot import snapshot_new_run_packages
from beta_engine.domain.players.prestart_turn_pro import PrestartTurnPro, historical_professionals
from beta_engine.domain.prestart_history import Digest
from beta_engine.domain.rankings.official import FrozenInput
from beta_engine.domain.run_packages import CanonicalPackageDocument, PackageEntity, canonical_hash
from beta_engine.domain.tournaments.entry_ranking_template import EntryRankingTemplate
from beta_engine.domain.tournaments.entry_timing_template import EntryTimingEditionRef, EntryTimingTemplate
from beta_engine.domain.tournaments.prestart_participation import (
    HistoricalEntryReview, PrestartParticipation, participation_index,
)
from beta_engine.domain.tournaments.prestart_template import confirmed_template_entry


class PrestartSelection(FrozenInput):
    template: EntryTimingTemplate
    edition: EntryTimingEditionRef
    binding_fingerprint: Digest
    ranking_policy_fingerprint: Digest


class PrestartParticipationSource(FrozenInput):
    schema_version: Literal["prestart_participation_source.v1"] = "prestart_participation_source.v1"
    package_id: str
    revision: int = Field(ge=1)
    selections: tuple[PrestartSelection, ...] = Field(min_length=1)
    entry_ranking: EntryRankingTemplate | None = Field(default=None, exclude_if=lambda v: v is None)
    professionals: tuple[PrestartTurnPro, ...] = ()
    actions: tuple[PrestartParticipation, ...] = Field(min_length=1)


def unique_edition_selections(selections):
    """Preserve review order and reject a repeated edition before examining its binding."""
    seen = set()
    for selected in selections:
        event = selected.edition.edition_id
        if event in seen:
            raise ValueError("PRESTART_DUPLICATE_SELECTION")
        seen.add(event)
        yield event, selected


def _checked_history_binding(selected, entry_ranking, state, lifecycle):
    play, binding = confirmed_template_entry(
        state=state, template=selected.template, edition=selected.edition, calendar=lifecycle.week.calendar,
    )
    if entry_ranking is not None:
        entry_ranking.require_publication(binding.publication.effective, binding.publication.policy)
    policy = canonical_hash(binding.publication.policy.model_dump(mode="json"))
    if binding.fingerprint != selected.binding_fingerprint or policy != selected.ranking_policy_fingerprint:
        raise ValueError("PRESTART_PUBLICATION_OR_BINDING_MISMATCH")
    return play, binding


def _reviews(source, state, lifecycle):
    if (state.run_id, state.branch_id) != (lifecycle.run_id, lifecycle.branch_id):
        raise ValueError("PRESTART_OWNER_MISMATCH")
    reviews = {}
    for event, selected in unique_edition_selections(source.selections):
        play, binding = _checked_history_binding(selected, source.entry_ranking, state, lifecycle)
        reviews[event] = HistoricalEntryReview(binding, play, lifecycle)
    if set(reviews) != {row.event_id for row in source.actions}:
        raise ValueError("PRESTART_ACTION_SCOPE_MISMATCH")
    return reviews


def _conflicts_with_history(index, key, record, *, saved):
    # A cold read must find exactly the original fact. Import requires a fresh key.
    if saved:
        return index.get(key) != record
    return key in index


def _professionals(source, state, *, saved):
    pros = historical_professionals(state)
    incoming = set()
    for record in source.professionals:
        pid = record.decision.player_id
        if pid in incoming or _conflicts_with_history(pros, pid, record, saved=saved):
            raise ValueError("PRESTART_PROFESSIONAL_CONFLICT")
        incoming.add(pid)
        pros[pid] = record
    if incoming - {row.player_id for row in source.actions}:
        raise ValueError("PRESTART_UNUSED_PROFESSIONAL")
    return pros


def check_history_actions(source, state, lifecycle, reviews, *, saved):
    pros = _professionals(source, state, saved=saved)
    existing = participation_index(state)
    keys = set()
    for row in source.actions:
        key = row.event_id, row.player_id, row.action
        if key in keys or _conflicts_with_history(existing, key, row, saved=saved):
            raise ValueError("PRESTART_APPLICATION_CONFLICT")
        keys.add(key)
        reviews[row.event_id].verify(row, pros.get(row.player_id))
    # A second package must not redirect a Q decision to a newly supplied Main.
    if any(key[0] in reviews and key not in keys for key in existing):
        raise ValueError("PRESTART_UNREVIEWED_APPLICATION")


def history_document(source, state, *, notices=()):
    # Reuse previously imported Turn Pro records without copying or silently
    # switching the evidence on a later read.
    imported = historical_professionals(state)
    local = {record.decision.player_id for record in source.professionals}
    external = {row.player_id for row in source.actions} - local
    references = {pid: imported[pid].fingerprint for pid in sorted(external) if pid in imported}
    records = sorted((*notices, *source.professionals, *source.actions), key=lambda row: row.record_id)
    selections = sorted(source.selections, key=lambda row: row.edition.edition_id)
    return CanonicalPackageDocument(
        package_type="Calendar", package_id=source.package_id, source_version=source.revision,
        explicit_scope=("entry_history",),
        provenance={
            "schema": source.schema_version, "existing_professionals": references,
            **({"entry_ranking": source.entry_ranking.model_dump(mode="json")} if source.entry_ranking else {}),
            "selections": [row.model_dump(mode="json") for row in selections],
        },
        entities=tuple(PackageEntity(
            source_entity_id=row.record_id, entity_kind=row.schema_version, scope="entry_history",
            payload=row.model_dump(mode="json"),
        ) for row in records),
    )


def compile_prestart_participation(source, *, state, lifecycle):
    """Return a complete document for the standard preview/confirm flow."""
    source = PrestartParticipationSource.model_validate_json(source.model_dump_json())
    if any(v.package_id == source.package_id for v in state.package_versions):
        raise ValueError("PRESTART_HISTORY_ALREADY_BOUND")
    check_history_actions(source, state, lifecycle, _reviews(source, state, lifecycle), saved=False)
    return history_document(source, state)


def verify_saved_prestart_participation(source, *, state, lifecycle):
    """Rebuild from the independent selection, including its exact record roster."""
    source = PrestartParticipationSource.model_validate_json(source.model_dump_json())
    document = history_document(source, state)
    require_saved_history_document(document, state)
    check_history_actions(source, state, lifecycle, _reviews(source, state, lifecycle), saved=True)
    return document.source_fingerprint


def _require_saved_version(document, state, expected):
    versions = tuple(v for v in state.package_versions if v.package_id == document.package_id)
    if versions != expected.package_versions:
        raise ValueError("PRESTART_SAVED_VERSION_MISMATCH")
    # Pydantic equality of untyped provenance inherits True == 1 == 1.0.
    saved, = versions
    reviewed, = expected.package_versions
    if canonical_bytes(saved.provenance) != canonical_bytes(reviewed.provenance):
        raise ValueError("PRESTART_SAVED_VERSION_MISMATCH")


def _require_saved_record(actual, wanted):
    if actual is None or actual != wanted.model_copy(update={"run_local_id": actual.run_local_id}):
        raise ValueError("PRESTART_SAVED_RECORD_MISMATCH")
    # The snapshot has already computed the reviewed baseline. Recompute the
    # Saved content against it, including the JSON types inside the payload.
    if actual.content_fingerprint != wanted.source_baseline_fingerprint:
        raise ValueError("PRESTART_SAVED_RECORD_MISMATCH")


def require_saved_history_document(document, state):
    expected = snapshot_new_run_packages((document,), state.run_id, state.branch_id)
    _require_saved_version(document, state, expected)
    # Callers can pass a copied state without re-running the package validator.
    # A dict comprehension would silently discard an earlier duplicate record.
    rows = {}
    for entity in state.entities:
        if entity.source_package_id != document.package_id:
            continue
        if entity.source_entity_id in rows:
            raise ValueError("PRESTART_SAVED_ROSTER_MISMATCH")
        rows[entity.source_entity_id] = entity
    if len(rows) != len(expected.entities):
        raise ValueError("PRESTART_SAVED_ROSTER_MISMATCH")
    for wanted in expected.entities:
        _require_saved_record(rows.get(wanted.source_entity_id), wanted)
