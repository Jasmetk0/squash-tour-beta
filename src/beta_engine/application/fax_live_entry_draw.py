"""Consume an authenticated opening receipt only at the reviewed Draw boundary."""

import json

from beta_engine.application.fax_opening_draw import HistoricalCut, draw_from_field
from beta_engine.application.fax_opening_history import FIRST_LIVE
from beta_engine.application.native_entry_validation import NativeEntryResolution, opening_wild_cards
from beta_engine.domain.tournaments.entry_field import TournamentEntryField
from beta_engine.domain.tournaments.wild_card_authority import TournamentWildCardAuthority


_INVALID_FIELD = "Live field differs from its opening validation or ranking"


def _require_draw_position(binding, week, slot_cursor, error):
    if binding.announcement.event_id != FIRST_LIVE:
        raise ValueError(error)
    if week != binding.timing.draw or slot_cursor != 0:
        raise ValueError(error)


def _opening_receipt(receipt, binding, week, slot_cursor):
    command = receipt["request"]["command"]
    result = receipt["result"]
    error = "Missing opening Entry receipt or wrong Draw position"
    _require_draw_position(binding, week, slot_cursor, error)
    if command["action"] != "resolve-live-entry" or result["action"] != command["action"]:
        raise ValueError(error)
    if receipt["command_id"] != command["command_id"]:
        raise ValueError(error)
    if result["command_id"] != command["command_id"]:
        raise ValueError(error)
    return command, result["entry"]


def _check_concurrent_main(entry, other):
    opening = entry["main_opening"]
    error = "Invalid concurrent opening decisions"
    if opening["event_id"] != "FAX-ACCEPT-WT-011":
        raise ValueError(error)
    if opening["application_count"] != len(other):
        raise ValueError(error)
    for verdict in other:
        if verdict.event_id != opening["event_id"] or verdict.entry_window != "main":
            raise ValueError(error)


def _require_qualification_receipt(command, entry, other):
    joint = command.get("data") == {"scope": "fax-opening-week.v1"}
    if joint:
        _check_concurrent_main(entry, other)
    expected = "fax_opening_week.v1" if joint else "fax_live_qualification.v1"
    if entry["schema_version"] != expected:
        raise ValueError(_INVALID_FIELD)
    if not joint and other:
        raise ValueError(_INVALID_FIELD)


def _split_validations(resolution):
    qualification, other = [], []
    for row in resolution.validations:
        target = qualification if row.event_id == FIRST_LIVE else other
        target.append(row)
    return qualification, other


def _qualification_count(command, entry, resolution):
    q, other = _split_validations(resolution)
    _require_qualification_receipt(command, entry, other)
    if any(v.entry_window != "qualification" for v in q):
        raise ValueError(_INVALID_FIELD)
    if entry["event_id"] != FIRST_LIVE:
        raise ValueError(_INVALID_FIELD)
    return len(q)


def _require_draw_owner(entry, slot, week, field, cut):
    if entry["draw_week"] != week.model_dump(mode="json"):
        raise ValueError(_INVALID_FIELD)
    if entry["week"] != slot.week.model_dump(mode="json"):
        raise ValueError(_INVALID_FIELD)
    if slot.week.ordinal != 0 or slot.week.calendar != week.calendar:
        raise ValueError(_INVALID_FIELD)
    if (slot.run_id, slot.branch_id) != (cut.run_id, cut.branch_id):
        raise ValueError(_INVALID_FIELD)
    if (field.run_id, field.branch_id, field.event_id) != (cut.run_id, cut.branch_id, cut.event_id):
        raise ValueError(_INVALID_FIELD)


def _check_frozen_ranking(entry, cut, field):
    if (
        entry["entry_ranking_fingerprint"] != cut.ranking_snapshot_fingerprint
        or field.tournament_ranking_authority_fingerprint != cut.fingerprint
        or field.ranking_snapshot_fingerprint != cut.ranking_snapshot_fingerprint
    ):
        raise ValueError(_INVALID_FIELD)


def _check_cut(entry, count, batch, wc, field, cut):
    if entry["qualification_count"] != count:
        raise ValueError(_INVALID_FIELD)
    if entry["submission_batch_fingerprint"] != (batch.fingerprint if batch else None):
        raise ValueError(_INVALID_FIELD)
    if entry["wc_policy"] != "fax-next-below-cut.v1":
        raise ValueError(_INVALID_FIELD)
    if wc != opening_wild_cards(field, cut.event_id):
        raise ValueError(_INVALID_FIELD)


def live_draw_at_cutoff(receipt, *, binding, week, slot_cursor):
    """Both the physical Saved origin and chronological replay use this same field.

    The native replay independently regenerates the first receipt from W1. Never
    select a receipt from a later position or derive a new list from W5 rank.
    """
    command, entry = _opening_receipt(receipt, binding, week, slot_cursor)
    resolution = NativeEntryResolution.model_validate_json(json.dumps(entry["validation"]))
    slot = resolution.slot
    batch = resolution.to_validated_entry_slot().to_submission_batch()
    field = TournamentEntryField.model_validate_json(json.dumps(entry["field"]))
    wc = TournamentWildCardAuthority.model_validate_json(json.dumps(entry["wild_cards"]))
    cut = HistoricalCut(binding)
    count = _qualification_count(command, entry, resolution)
    _require_draw_owner(entry, slot, week, field, cut)
    _check_frozen_ranking(entry, cut, field)
    _check_cut(entry, count, batch, wc, field, cut)
    return draw_from_field(cut, field, wc, entry["seed"])
