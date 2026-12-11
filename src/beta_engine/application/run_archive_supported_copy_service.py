"""Select an explicitly supported archive transform before any target access."""

from __future__ import annotations

from dataclasses import dataclass

from beta_engine.application.run_archive_metadata_copy_service import validate_metadata_copy
from beta_engine.domain.run_archive_copy_identity import (
    ArchiveCopyIdentityPlan, plan_archive_copy_identities,
)
from beta_engine.domain.run_archive_copy_metadata import (
    ArchiveCopyCandidate, build_metadata_only_archive_copy,
)
from beta_engine.domain.run_archive_copy_metadata_source import validate_metadata_copy_source
from beta_engine.domain.run_archive_copy_origin import (
    ADAPTER_VERSION, STANDALONE_ADAPTER_VERSION, STANDALONE_HISTORY_ADAPTER_VERSION,
)
from beta_engine.domain.run_archive_copy_standalone import build_standalone_archive_copy
from beta_engine.domain.run_archive_copy_standalone_history import (
    build_standalone_history_archive_copy,
)
from beta_engine.domain.run_archive_copy_standalone_history_source import (
    validate_standalone_history_copy_source,
)
from beta_engine.domain.run_archive_copy_standalone_source import (
    STANDALONE_SAVED_KIND, validate_standalone_copy_source,
)
from beta_engine.domain.run_branch_archive import Archive


@dataclass(frozen=True)
class SupportedArchiveCopy:
    plan: ArchiveCopyIdentityPlan
    candidate: ArchiveCopyCandidate
    adapter_version: str


def _standalone_copy_adapter(source):
    # Keep the original one-Branch/two-revision profile on its exact v1 path.
    # An invalid v1-shaped source does not fall back to a broader validator.
    if len(source.branches) == 1 and len(source.revisions) == 2:
        validate_standalone_copy_source(source)
        return STANDALONE_ADAPTER_VERSION
    validate_standalone_history_copy_source(source)
    return STANDALONE_HISTORY_ADAPTER_VERSION


def supported_copy_adapter(source):
    if any(row.kind == STANDALONE_SAVED_KIND for row in source.revisions):
        return _standalone_copy_adapter(source)
    validate_metadata_copy_source(source)
    return ADAPTER_VERSION


_BUILDERS = {
    ADAPTER_VERSION: build_metadata_only_archive_copy,
    STANDALONE_ADAPTER_VERSION: build_standalone_archive_copy,
    STANDALONE_HISTORY_ADAPTER_VERSION: build_standalone_history_archive_copy,
}


def build_supported_archive_copy(raw, *, command_id, target_display_name, created_at):
    source = Archive(raw)
    adapter = supported_copy_adapter(source)
    plan = plan_archive_copy_identities(
        raw, command_id=command_id, target_display_name=target_display_name,
    )
    builder = _BUILDERS[adapter]
    return SupportedArchiveCopy(plan, builder(plan, created_at=created_at), adapter)


def validate_supported_archive_copy(copy):
    # All profiles use the existing complete source AND candidate production
    # installer. The historical metadata preparation API keeps its own scope.
    validate_metadata_copy(copy)
