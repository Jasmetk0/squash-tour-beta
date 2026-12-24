"""Calendar metadata proof for a historical Entry validation slot."""


def _calendar_metadata(saved, event):
    entity = next(
        e
        for e in saved.entities
        if e.entity_kind == "calendar.event.v1" and e.source_entity_id == event
    )
    metadata = [
        e
        for e in saved.entities
        if e.source_package_id == entity.source_package_id
        and e.entity_kind == "calendar.metadata.v1"
    ]
    if len(metadata) != 1:
        raise ValueError("Historical Entry needs its Calendar metadata")
    return metadata[0]


def _audited_row(saved, resolved, *, retry):
    row = _calendar_metadata(saved, resolved.slot.decisions[0].event_id)
    audit = row.payload.get("prestart_validations", {})
    if not isinstance(audit, dict):
        raise ValueError("Inconsistent historical slot audit")  # noqa: TRY004 - stock conflict contract
    key = resolved.slot.fingerprint
    if key in audit:
        if retry and audit[key] == resolved.fingerprint:
            return row
        raise ValueError("Inconsistent historical slot audit")
    payload = {
        **row.payload,
        "prestart_validations": {**audit, key: resolved.fingerprint},
    }
    return row.model_copy(update={"payload": payload, "provenance": "manual"})


def audited_prestart_packages(saved, resolved, *, retry):
    """Apply the exact Calendar metadata edit to a detached Package state."""
    updated = _audited_row(saved, resolved, retry=retry)
    entities = tuple(
        updated if row.run_local_id == updated.run_local_id else row
        for row in saved.entities
    )
    return saved.model_copy(update={"entities": entities})
