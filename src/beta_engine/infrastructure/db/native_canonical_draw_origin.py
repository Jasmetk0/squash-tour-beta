"""Physical Saved source authentication, separate from mathematical slot replay."""

import json

from beta_engine.application.saved_fax_knockout_feeders import read_saved_fax_draw
from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.run_revisions import (
    CONTENT_HASH_ALGORITHM,
    saved_revision_content_hash,
)
from beta_engine.domain.tournaments.canonical_knockout_feeders import (
    CanonicalKnockoutFeederPlan,
    freeze_knockout_feeder_plan,
)
from beta_engine.infrastructure.db.calendar_tour import (
    _origin_source_row,
    _retain_origin_projection,
)
from beta_engine.infrastructure.db.repositories import (
    _saved_revision_validation_signature,
)


def verify_canonical_draw_origins(session, state, reachable, *, cache=None):
    """Reuse only an immutable projection of identical physical source bytes.

    A W2 Draw may refer to a Save containing every opening match log. Keep
    the small plan JSON in the existing bounded origin map. Always recheck
    ownership, reachability, actual row signature and the embedded plan.
    """
    decoded = {}
    for authority in state.editions:
        binding = authority.canonical_binding
        if binding is None:
            continue
        row = _origin_source_row(session, binding.saved_revision_id)
        if (
            binding.saved_revision_id not in reachable
            or row is None
            or (row.run_id, row.branch_id, row.content_hash_algorithm, row.content_hash)
            != (
                state.run_id,
                state.branch_id,
                CONTENT_HASH_ALGORITHM,
                binding.saved_content_hash,
            )
        ):
            raise ValueError(
                "Canonical Draw Saved origin is missing, foreign or unreachable"
            )
        season = str(binding.source_event.season)
        event_id = authority.edition.edition_id
        key = None
        if cache is not None:
            key = (
                "canonical-draw-plan.v1",
                _saved_revision_validation_signature(row),
                season,
                event_id,
            )
        if key is not None and key in cache:
            size, encoded = cache.pop(key)
            cache[key] = (size, encoded)
            plan = CanonicalKnockoutFeederPlan.model_validate_json(encoded)
        else:
            plan = _read_plan(row, decoded, season, event_id)
        if plan != binding.plan(authority.draw):
            raise ValueError(
                "Canonical Draw differs from its physical authenticated Saved source"
            )
        if key is not None and key not in cache:
            _retain_origin_projection(cache, key, plan.model_dump(mode="json"))


def _read_plan(row, decoded, season, event_id):
    if row.revision_id not in decoded:
        payload = json.loads(row.payload_json)
        actual = saved_revision_content_hash(
            revision_id=row.revision_id,
            run_id=row.run_id,
            branch_id=row.branch_id,
            sequence=row.sequence,
            parent_revision_id=row.parent_revision_id,
            kind=row.kind,
            payload_schema_version=row.payload_schema_version,
            payload=payload,
            change_summary=json.loads(row.change_summary_json),
        )
        if actual != row.content_hash:
            raise ValueError(
                "Canonical Draw Saved origin content hash differs from actual bytes"
            )
        decoded[row.revision_id] = payload
    payload = decoded[row.revision_id]
    source = read_saved_fax_draw(
        payload,
        run_id=row.run_id,
        branch_id=row.branch_id,
        season=season,
        event_id=event_id,
    )
    return freeze_knockout_feeder_plan(
        source=source,
        source_saved_revision_id=row.revision_id,
        source_saved_content_hash=row.content_hash,
        calendar=RunCalendar.from_metadata(payload["run"]["run_calendar"]),
    )
