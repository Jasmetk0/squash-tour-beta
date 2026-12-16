"""Read-only Player planning inside the existing Package transaction boundary."""
from __future__ import annotations

from typing import Any
from pydantic import BaseModel, ConfigDict, Field

from beta_engine.domain.run_packages import (
    CanonicalPackageDocument, RunPackageEntity, RunPackageState, entity_content_fingerprint,
)
from beta_engine.infrastructure.db.models import RunPackageIdentityAllocatorModel


class TargetPlayerPosition(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    year: int
    year_week: int = Field(ge=1)


class TargetPlayerDates(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    birth_year: int
    birth_year_week: int = Field(ge=1)
    as_of: TargetPlayerPosition


class PlayerApplicationIntent(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    command_id: str = Field(min_length=1, max_length=128)
    selected_entities: list[str]
    materialize: bool = False
    date_mappings: dict[str, TargetPlayerDates] = Field(default_factory=dict)
    conflict_resolutions: dict[str, str] = Field(default_factory=dict)


def candidate_player_state(session, *, run_id, branch_id, document, old, intent):
    """Project allocation without consuming the Run-wide monotonic allocator.

    This is only a preview input. Confirm still constructs and validates the real
    RunPackageState with all version receipts through RunPackageService.
    """
    selected = set(intent.selected_entities)
    reviewed = {f"{leaf.package_id}/{e.source_entity_id}"
                for leaf in document.leaf_documents() for e in leaf.entities}
    if len(selected) != len(intent.selected_entities) or selected - reviewed:
        raise ValueError("Player selection must contain distinct reviewed entities")
    if set(intent.date_mappings) - selected:
        raise ValueError("Target dates refer to an unselected Player")
    if any(v not in {"keep_run", "use_source"} for v in intent.conflict_resolutions.values()):
        raise ValueError("Unsupported Player conflict resolution")
    entities = {(e.source_package_id, e.source_entity_id): e for e in (old.entities if old else ())}
    allocator = session.get(RunPackageIdentityAllocatorModel, run_id)
    next_id = allocator.next_run_local_id if allocator is not None else 1
    for leaf in document.leaf_documents():
        leaf_fingerprint = None
        for entity in leaf.entities:
            label = f"{leaf.package_id}/{entity.source_entity_id}"
            if label not in selected or intent.conflict_resolutions.get(label) == "keep_run":
                continue
            if leaf_fingerprint is None:
                leaf_fingerprint = leaf.source_fingerprint
            key = (leaf.package_id, entity.source_entity_id)
            prior = entities.get(key)
            entities[key] = RunPackageEntity(
                run_local_id=prior.run_local_id if prior is not None else next_id,
                source_package_id=leaf.package_id,
                source_package_version=leaf.source_version,
                source_package_fingerprint=leaf_fingerprint,
                source_entity_id=entity.source_entity_id,
                entity_kind=entity.entity_kind, entity_schema_version=entity.entity_schema_version,
                scope=entity.scope, payload=entity.payload, references=entity.references,
                source_baseline_fingerprint=entity_content_fingerprint(
                    entity_kind=entity.entity_kind, entity_schema_version=entity.entity_schema_version,
                    scope=entity.scope, payload=entity.payload, references=entity.references,
                ),
            )
            if prior is None:
                next_id += 1
    return RunPackageState.model_construct(
        run_id=run_id, branch_id=branch_id,
        entities=tuple(sorted(entities.values(), key=lambda e: e.run_local_id)),
        package_versions=old.package_versions if old else (),
    )


def prepare_player_application_review(
    session, repository, *, run_id: str, branch_id: str,
    document: CanonicalPackageDocument, old: RunPackageState | None,
    application: dict[str, Any],
):
    from beta_engine.application.player_package_runtime import (
        prepare_player_runtime, reject_replacement_of_materialized_players,
    )

    intent = PlayerApplicationIntent.model_validate(application)
    if not any(leaf.package_type.value == "Player" for leaf in document.leaf_documents()):
        raise ValueError("Player application requires a Player Package")
    candidate = candidate_player_state(
        session, run_id=run_id, branch_id=branch_id, document=document, old=old, intent=intent,
    )
    prepared = None
    review = {"intent": intent.model_dump(mode="json"), "can_apply": True, "errors": []}
    try:
        reject_replacement_of_materialized_players(
            session, run_id=run_id, branch_id=branch_id, old=old, new=candidate,
        )
        if intent.materialize:
            prepared = prepare_player_runtime(
                session, repository, run_id=run_id, branch_id=branch_id,
                document=document, selected_entities=tuple(intent.selected_entities),
                candidate_state=candidate, command_id=intent.command_id,
                request_fingerprint=None,
                date_mappings={key: value.model_dump(mode="json") for key, value in intent.date_mappings.items()},
            )
            review["runtime"] = prepared.review if prepared is not None else {"unchanged": True}
        elif intent.date_mappings:
            raise ValueError("Target dates require explicit Player materialization")
    except ValueError as exc:
        review["can_apply"] = False
        review["errors"] = [str(exc)]
    return review, prepared


def package_application_blockers(*, document, application, invalid, conflicts) -> list[str]:
    """Mirror Package Confirm selection gates in the Player review.

    Soft unresolved dependencies remain reviewable definitions. Materialization
    has its own stronger country/runtime checks in prepare_player_runtime.
    """
    intent = PlayerApplicationIntent.model_validate(application)
    selected = set(intent.selected_entities)
    packages = {label.split("/", 1)[0] for label in selected}
    resolutions = intent.conflict_resolutions
    blockers = [label + ":invalid_definition" for label in invalid if label in selected]
    reviewed_resolutions = set()
    for conflict in conflicts:
        if conflict.endswith(":incompatible_reference"):
            source, target = conflict.split("->", 1)
            if source in selected or target.rsplit(":", 1)[0] in selected:
                blockers.append(conflict)
        elif conflict.endswith((":local_divergence", ":materialized_definition")):
            label, kind = conflict.rsplit(":", 1)
            reviewed_resolutions.add(label)
            if label in selected and (
                resolutions.get(label) not in {"keep_run", "use_source"}
                or kind == "materialized_definition" and resolutions.get(label) != "keep_run"
            ):
                blockers.append(conflict + ":explicit_resolution_required")
        elif conflict.endswith((
            "source_history_divergence", "divergent_ancestry",
            "package_type_changed", "source_version_downgrade",
        )):
            package = conflict.split("@", 1)[0].split(":", 1)[0]
            if package == document.package_id or package in packages:
                blockers.append(conflict)
    blockers.extend(label + ":unreviewed_resolution" for label in resolutions
                    if label not in reviewed_resolutions)
    return sorted(set(blockers))
