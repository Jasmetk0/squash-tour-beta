"""Read intact, owner-scoped prestart imports from reviewed Run Packages."""

import json
from typing import Annotated

from pydantic import Field

from beta_engine.domain.calendar.prestart_week import PrestartWeek
from beta_engine.domain.rankings.official import FrozenInput
from beta_engine.domain.run_packages import canonical_hash

Digest = Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]


class HistoricalRecord(FrozenInput):
    run_id: str = Field(min_length=1)
    branch_id: str = Field(min_length=1)
    record_id: str = Field(min_length=1)
    effective: PrestartWeek
    provenance: str = Field(pattern=r"\S")
    source_fingerprint: Digest

    @property
    def fingerprint(self):
        return canonical_hash(self.model_dump(mode="json"))


def _read_original_record(entity, model):
    error = "Historical record differs from its reviewed Package"
    if entity.provenance != "package":
        raise ValueError(error)
    if entity.content_fingerprint != entity.source_baseline_fingerprint:
        raise ValueError(error)
    if entity.entity_schema_version != 1:
        raise ValueError(error)
    record = model.model_validate_json(json.dumps(entity.payload))
    if record.record_id != entity.source_entity_id:
        raise ValueError("Historical record identity mismatch")
    return record


def historical_records(state, kind, model):
    """Only intact, separately applied Package records. No manual override payloads."""
    for entity in state.entities:
        if entity.entity_kind != kind:
            continue
        record = _read_original_record(entity, model)
        if (record.run_id, record.branch_id) == (state.run_id, state.branch_id):
            yield record
