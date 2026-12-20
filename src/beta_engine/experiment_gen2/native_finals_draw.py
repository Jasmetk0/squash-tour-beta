"""Bind the immutable native Finals admission to the shared group Draw."""

from __future__ import annotations

import json

from beta_engine.domain.tournaments.calendar_tour import (
    CalendarEditionAuthority, CalendarFinalsDrawEvidence, build_draw,
)
from beta_engine.domain.tournaments.entry_field import TournamentEntryFieldResolver
from beta_engine.experiment_gen2.ledger import G2IntegrityError
from beta_engine.experiment_gen2.native_finals_admission import NativeFinalsAdmission

STAGE = "finals-draw"


def planned_part(authority):
    return authority.model_copy(update={
        "field": None, "draw": None, "draw_seed": None, "draw_command_id": None,
        "finals_draw_evidence": None, "played_saved_head": None,
        "tournament_fingerprint": None, "result_confirmed": False,
    })


def _draw_part(authority):
    return authority.model_copy(update={
        "played_saved_head": None, "tournament_fingerprint": None, "result_confirmed": False,
    })


def read_admission(row, pilot, admission_id, *, spec=None):
    spec = spec if spec is not None else pilot.finals
    info = row.result.get("entry", {}) if row else {}
    if (row is None or row.command_id != admission_id
            or info.get("portfolio") != pilot.fingerprint or info.get("stage") != "finals-admission"):
        raise ValueError("Finals Draw requires the exact Saved admission")
    admission = NativeFinalsAdmission.model_validate_json(json.dumps(info["admission"]))
    if (admission.fingerprint != info.get("admission_fingerprint")
            or spec is None or admission.reservation_fingerprint != spec.fingerprint
            or admission.portfolio_fingerprint != pilot.fingerprint
            or admission.configuration.adopted_by_command_id != admission_id):
        raise ValueError("Finals Draw requires the immutable owned Race selection")
    return admission


def build(planned, spec, admission, *, admission_id, command_id, source_saved_head):
    if admission.reservation_fingerprint != spec.fingerprint:
        raise ValueError("Finals Draw admission has a foreign reservation")
    selection = admission.selection
    evidence = CalendarFinalsDrawEvidence(
        admission_command_id=admission_id, admission_fingerprint=admission.fingerprint,
        source_saved_head=source_saved_head, selection=selection,
    )
    field = TournamentEntryFieldResolver.build_from_finals_participant_selection(selection=selection)
    with_field = planned.model_copy(update={"field": field})
    draw = build_draw(with_field, command_id, spec.topology_seed)
    candidate = with_field.model_copy(update={
        "draw": draw, "draw_seed": spec.topology_seed, "draw_command_id": command_id,
        "finals_draw_evidence": evidence,
    })
    return CalendarEditionAuthority.model_validate_json(candidate.model_dump_json())


def result_info(admission, authority):
    return {
        "admission_fingerprint": admission.fingerprint,
        "draw_fingerprint": authority.draw.fingerprint,
        "field_fingerprint": authority.field.fingerprint,
        "execution_fingerprint": authority.execution_fingerprint,
        "source_saved_head": authority.finals_draw_evidence.source_saved_head,
    }


def verify_saved(rt, pilot, chain, signed, authority, admission, *, admission_id, command_id, expected_data, spec=None):
    spec = spec if spec is not None else pilot.finals
    request = signed.request.get("command", {})
    source = request.get("expected_saved_head")
    info = signed.result.get("entry", {})
    if (
        not source or not any(rid == source for rid, _, _ in chain)
        or request.get("action") != "resolve-live-entry" or request.get("command_id") != command_id
        or request.get("edition_id") is not None or request.get("data") != expected_data
        or not signed.request.get("explicit_confirmation")
        or info.get("portfolio") != pilot.fingerprint or info.get("stage") != STAGE
        or info.get("week") != spec.cutoff_week.ordinal or info.get("ordinal") != 1
        or not any(header.get("parent_revision_id") == source
                   and any(rt.store.get_json(d) == signed.request for d in header.get("steps", ()))
                   for _, _, header in chain)
    ):
        raise G2IntegrityError("Finals Draw lacks its authenticated Saved step")
    from beta_engine.experiment_gen2.runtime_l5 import TOUR_KEY

    parent = next(header for rid, _, header in chain if rid == source)
    frame = rt.store.get_json(parent["components"][TOUR_KEY])["frame"]
    # authenticated_lineage is newest-to-oldest. The Draw source must be a
    # later revision than the admission's base, never a pre-admission head.
    ids = tuple(rid for rid, _, _ in chain)
    if ((frame["run_id"], frame["branch_id"]) != (rt.run_id, rt.branch_id)
            or frame["week"] != spec.cutoff_week.model_dump(mode="json")
            or admission.source_saved_head not in ids or ids.index(source) >= ids.index(admission.source_saved_head)):
        raise G2IntegrityError("Finals Draw parent must follow the exact owned Saved cutoff admission")
    try:
        expected = build(planned_part(authority), spec, admission, admission_id=admission_id,
                         command_id=command_id, source_saved_head=source)
        if _draw_part(authority) != expected or any(info.get(k) != v for k, v in result_info(admission, expected).items()):
            raise ValueError("Finals Draw differs from its owned selection")
        if (authority.played_saved_head is not None
                and (rt.state.week.ordinal < spec.week.ordinal
                     or not any(rid == authority.played_saved_head for rid, _, _ in chain))):
            raise ValueError("Finals result has a foreign or future played source")
    except (ValueError, KeyError) as exc:
        raise G2IntegrityError("Finals Draw differs from the exact Saved admission") from exc
