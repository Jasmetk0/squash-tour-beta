"""Freeze fully self-contained Packages without a persistence adapter."""

from collections.abc import Iterable

from beta_engine.domain.run_packages import (
    AppliedPackageVersion,
    CanonicalPackageDocument,
    RunPackageState,
    package_entity_snapshot,
)


def snapshot_new_run_packages(
    documents: Iterable[CanonicalPackageDocument],
    run_id: str,
    branch_id: str,
    *,
    sort_versions: bool = False,
) -> RunPackageState:
    """Freeze complete self-contained documents under one local identity allocator.

    IDs always follow the supplied documents/entity order. The stock layout
    sorts only version rows; existing configured native v1 preserves both
    original orders, including its established content fingerprints.
    """
    versions, entities = [], []
    for document in documents:
        if (
            document.children
            or not document.entities
            or any(
                not entity.valid or entity.references for entity in document.entities
            )
        ):
            raise ValueError(
                "Native creation requires complete self-contained Packages"
            )
        fingerprint = document.source_fingerprint
        versions.append(
            AppliedPackageVersion(
                package_type=document.package_type,
                package_id=document.package_id,
                source_version=document.source_version,
                source_fingerprint=fingerprint,
                parent_source_fingerprint=document.parent_source_fingerprint,
                document_explicit_scope=document.explicit_scope,
                provenance=document.provenance,
                applied_entity_ids=tuple(
                    sorted(e.source_entity_id for e in document.entities)
                ),
            )
        )
        for entity in document.entities:
            entities.append(
                package_entity_snapshot(
                    document, entity, fingerprint, len(entities) + 1
                )
            )
    if sort_versions:
        versions.sort(key=lambda version: (version.package_id, version.source_version))
    return RunPackageState(
        run_id=run_id,
        branch_id=branch_id,
        package_versions=tuple(versions),
        entities=tuple(entities),
    )
