"""One audited manual lock on one existing provisional application."""

from typing import Literal

from pydantic import Field, StrictInt

from beta_engine.domain.rankings.official import FrozenInput
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.experiment_gen2.ledger import G2IntegrityError, u_text

SCHEMA = "native_entry_portfolio_manual_lock.v1"


class ManualEntryLock(FrozenInput):
    schema_version: Literal["native_entry_portfolio_manual_lock.v1"]
    operation: Literal["lock", "unlock"]
    edition_id: str = Field(min_length=1, max_length=80)
    player_id: str = Field(min_length=1, max_length=128)
    application_id: str = Field(pattern=r"^[0-9a-f]{64}$")
    previous_slot_fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")
    target_decision_id: str = Field(min_length=1, max_length=100)
    ordinal: StrictInt = Field(ge=2, le=8)


def command_id(week, slot, operation):
    return f"native-portfolio:manual-{operation}:{week}:{slot}"


def _entry(applications, request):
    applicant = next((app for app in applications if app.key == (request.player_id, request.edition_id)), None)
    if applicant is None or applicant.application_id != request.application_id or applicant.status != "provisional":
        raise ValueError("Manual Entry lock requires the exact existing provisional application")
    return applicant


def _intent(command):
    return ManualEntryLock.model_validate_json(u_text(command.data))


def _proof(command, request, position, source, application, locked=None):
    return {
        "schema_version": SCHEMA, "provenance": "manual", "run_source": source,
        "position": list(position), "source_saved_head": command.expected_saved_head,
        "operator_label": command.operator_label, "audit_reason": command.audit_reason,
        "request": request.model_dump(mode="json"),
        "application": application.model_dump(mode="json"),
        "bound_lock_fingerprint": locked,
    }


def _verified_receipt(row, applications, position, source, previous, decision_id, operation, locked):
    from beta_engine.application.calendar_tour_contracts import CalendarTourCommand

    try:
        command = CalendarTourCommand.model_validate_json(u_text(row.request["command"]))
        request = _intent(command)
        application = _entry(applications, request)
        evidence = _proof(command, request, position, source, application, locked)
        if (
            command.action == "resolve-live-entry" and command.edition_id is None
            and command.command_id == row.command_id == command_id(*position, operation)
            and request.operation == operation and request.ordinal == position[1]
            and request.previous_slot_fingerprint == canonical_hash(previous["portfolio_result"])
            and request.target_decision_id == decision_id
            and row.request.get("explicit_confirmation") is True
            and row.result.get("manual_entry_lock") == evidence
            and row.result.get("manual_entry_lock_fingerprint") == canonical_hash(evidence)
        ):
            return application, row.result["manual_entry_lock_fingerprint"]
    except (ValueError, KeyError) as exc:
        raise G2IntegrityError("Invalid signed manual Entry lock") from exc
    raise G2IntegrityError("Manual Entry lock is not bound to the exact source and decision position")


def _signed_rows(rt, position):
    # This opt-in path only affects a later slot of the same week. Both receipts
    # are in the active signed week, never in closed history.
    keys = [command_id(*position, op) for op in ("lock", "unlock")]
    active = {row.command_id: row for row in rt.signed.receipts if row.command_id in keys}
    return tuple(active.get(key) for key in keys)


def _records(rt, pilot, position, previous, apps, decision_id):
    lock, unlock = _signed_rows(rt, position)
    if not lock:
        if unlock:
            raise G2IntegrityError("Manual Entry unlock lacks its matching signed lock")
        return None, None, False
    if not previous or (previous["week"], previous["ordinal"]) != (position[0], position[1] - 1):
        raise G2IntegrityError("Manual Entry lock has no exact predecessor decision")
    app, proof = _verified_receipt(lock, apps, position, pilot.fingerprint, previous, decision_id, "lock", None)
    if unlock:
        unlocked, _ = _verified_receipt(unlock, apps, position, pilot.fingerprint, previous, decision_id, "unlock", proof)
        if unlocked != app:
            raise G2IntegrityError("Manual Entry unlock names a different application")
    return app, proof, unlock is not None


def apply_admin(rt, pilot, state, authority, command, due, previous_slot, windows):
    request = _intent(command)
    position = (state.week.ordinal, request.ordinal)
    if (
        command.edition_id is not None or authority is not None or state != rt.signed or rt.pending
        or not due or due["stage"] != "decide" or due["command_id"] != request.target_decision_id
        or due["data"]["ordinal"] != request.ordinal or command.command_id != command_id(*position, request.operation)
    ):
        raise ValueError("Manual Entry lock needs the exact next clean Saved decision slot")
    previous = previous_slot(rt, pilot, position)
    if (
        not previous or (previous["week"], previous["ordinal"]) != (position[0], position[1] - 1)
        or request.previous_slot_fingerprint != canonical_hash(previous["portfolio_result"])
    ):
        raise ValueError("Manual Entry lock requires the exact previous Saved slot in the same week")
    from beta_engine.domain.tournaments.entry_portfolio import EntryPortfolioResult
    from beta_engine.experiment_gen2.edition_promotion import _announced
    from beta_engine.experiment_gen2.native_auto_entry import _eligible

    spec = next((e for e, _ in windows(pilot, state.week) if e.edition_id == request.edition_id), None)
    if (
        not spec or request.ordinal > spec.decision_slots_per_week or not _announced(state, spec)
        or (state.week == spec.dates()["final_commitment"] and request.ordinal == spec.decision_slots_per_week)
        or any(row.edition.edition_id == request.edition_id and row.canonical_binding for row in state.editions)
    ):
        raise ValueError("Manual Entry lock is allowed only for a public provisional window before Final Commitment and Draw")
    life, _ = rt._native_inputs()
    if (
        not life.policy.requires_turn_pro or life.week != state.week
        or (life.run_id, life.branch_id, life.fingerprint) != (state.run_id, state.branch_id, state.lifecycle_fingerprint)
        or request.player_id not in {row.player_id for row, _ in _eligible(rt, life, spec.source_event())}
    ):
        raise ValueError("Manual Entry lock requires the same eligible professional")
    apps = EntryPortfolioResult.model_validate_json(u_text(previous["portfolio_result"])).applications
    app = _entry(apps, request)
    original, proof, released = _records(rt, pilot, position, previous, apps, due["command_id"])
    if (
        (request.operation == "lock" and original is not None)
        or (request.operation == "unlock" and (original != app or released))
    ):
        raise ValueError("Manual Entry unlock needs the exact active lock; one lock per slot")
    evidence = _proof(command, request, position, pilot.fingerprint, app, proof)
    return state, {
        "command_id": command.command_id, "action": command.action,
        "manual_save_required": True, "manual_entry_lock": evidence,
        "manual_entry_lock_fingerprint": canonical_hash(evidence),
    }


def apply_to_slot(rt, pilot, position, previous, applications, decision_id, eligible):
    if position[1] == 1:  # No admissible lock can precede the first slot of a week.
        return applications, None
    app, proof, released = _records(rt, pilot, position, previous, applications, decision_id)
    if not app or released:
        return applications, None
    if app.key not in eligible:
        raise G2IntegrityError("Manual Entry lock no longer owns an eligible applicant")
    return tuple(row.model_copy(update={"locked_through": position}) if row == app else row
                 for row in applications), proof
