"""One explicit LL offer window on the synthetic Managed ATP opening.

The UI supplies facts only. Re-open the Saved inputs and let the existing
ordinary template determine eligibility, order, physical places and Replay.
"""
from typing import Annotated, Literal

from pydantic import Field, StrictBool

from beta_engine.application.calendar_tour_contracts import CalendarTourCommand, CalendarTourCommit
from beta_engine.domain.rankings.official import FrozenInput
from beta_engine.domain.run_packages import PackageType, canonical_hash
from beta_engine.domain.saved_run_package_component import load_saved_run_package_state
from beta_engine.domain.tournaments.draw_input_authority import TEMPLATE_DRAW
from beta_engine.domain.tournaments.draw_process_authority import TournamentDrawProcessAuthorityBuilder
from beta_engine.experiment_gen2 import native_entry_portfolio
from beta_engine.experiment_gen2.ledger import u_text
from beta_engine.experiment_gen2.managed_atp_templates import DENSE_OPENING, DENSE_PROFILE, DENSE_SOURCE
from beta_engine.experiment_gen2.managed_profiles import imported_w52_binding
from beta_engine.experiment_gen2.ordinary_replacement_window import (
    CandidateResponse, FrozenWindow, MainWithdrawal, _qualifiers, require_future_main,
)
from beta_engine.experiment_gen2.ordinary_template_lucky_losers import _saved_qualification
from beta_engine.experiment_gen2.ordinary_template_package import NativeTemplatePackage
from beta_engine.experiment_gen2.ordinary_template_publication import saved_review_position
from beta_engine.experiment_gen2.template_seat_command import SeatCommand
from beta_engine.experiment_gen2.template_seat_preview import preview_template_seats

EVENT = DENSE_OPENING
_SELECTION = "e25db1ece7bff584406bee49537c0b6383961d83f6543d4c2169b2a8c530cc5f"
_BINDING = {
    "schema_version": "managed_w52_template_binding.v1", "profile_id": DENSE_PROFILE,
    "source_fingerprint": DENSE_SOURCE, "status": "ready",
}
Digest = Annotated[str, Field(pattern=r"^[a-f0-9]{64}$")]


class Offers(FrozenInput):
    schema_version: Literal["managed_atp_ll_offers.v1"]
    event_id: Literal["synthetic-centre"]
    expected_saved_head: str = Field(min_length=1, max_length=128)
    field_fingerprint: Digest
    order_fingerprint: Digest
    withdrawals: tuple[Annotated[str, Field(min_length=1, max_length=128)], ...] = Field(min_length=1, max_length=12)
    responses: tuple[CandidateResponse, ...] = Field(min_length=1, max_length=12)


class Confirmation(FrozenInput):
    offers: Offers
    expected_preview_fingerprint: Digest
    explicit_confirmation: StrictBool


def _selection(runtime):
    saved = load_saved_run_package_state(runtime.payload, run_id=runtime.run_id, branch_id=runtime.branch_id)
    versions = [v for v in saved.package_versions if v.source_fingerprint == DENSE_SOURCE]
    if len(versions) != 1:
        raise ValueError("LL_REQUIRES_SAVED_TEMPLATE")
    source = versions[0]
    if (source.package_type, source.package_id, source.source_version) != (PackageType.CATEGORY, "synthetic-dense-two", 1):
        raise ValueError("LL_REQUIRES_SAVED_TEMPLATE")
    selection = NativeTemplatePackage.model_validate_json(u_text(source.provenance["synthetic_ordinary_input"]))
    if canonical_hash(selection.model_dump(mode="json")) != _SELECTION:
        raise ValueError("LL_CHANGED_SELECTION")
    opening, = (item.opening_notice for item in selection.editions if item.source.edition_id == EVENT)
    return selection, canonical_hash(opening.prior.policy.model_dump(mode="json"))


def _target(runtime, binding, local_id, head):
    if not local_id or binding != _BINDING or imported_w52_binding(runtime) != _BINDING:
        raise ValueError("LL_REQUIRES_MANAGED_ATP_FIXTURE")
    saved_review_position(runtime, "LL")
    if runtime.head_id != head or runtime.state != runtime.signed:
        raise ValueError("LL_STALE_REVISION")
    if runtime.signed.week.ordinal != 0 or native_entry_portfolio.pending(runtime) is not None:
        raise ValueError("LL_REQUIRES_COMPLETED_W1_ENTRY")
    target = next((e for e in runtime.signed.editions if e.edition.edition_id == EVENT), None)
    if target is None or target.result_confirmed or target.draw is None or target.canonical_binding is None:
        raise ValueError("LL_REQUIRES_ACTIVE_EDITION")
    observed = target.canonical_binding
    if (observed.draw_input.schema_version != TEMPLATE_DRAW or observed.main_repair is not None
            or observed.post_draw_revision_fingerprints or observed.schedule.main[0].week.ordinal != 1):
        raise ValueError("LL_REQUIRES_ORIGINAL_DRAW")
    require_future_main(runtime, observed)
    return target


def _identity(runtime, local_id, draw, order):
    # Even an independent copy at the same sporting head needs its own review.
    field = canonical_hash(["managed_atp_ll_field.v1", local_id, runtime.pointer_id, runtime.head_id,
                            runtime.head_root, runtime.draft_version, draw.fingerprint, order, _SELECTION])
    return {"run_id": runtime.run_id, "branch_id": runtime.pointer_id, "saved_head_revision_id": runtime.head_id,
            "event_id": EVENT, "field_fingerprint": field, "order_fingerprint": order}


def _occupants(draw, inputs, qualifiers):
    by_section = {q.section_id: pid for pid, q in qualifiers.items()}
    for place in draw.main.slots:
        section = place.placeholder_id
        if section in by_section:
            player = by_section[section]
        elif place.player_id in inputs.direct_main_player_ids:
            player = place.player_id
        else:
            continue
        yield {"player_id": player, "physical_slot_index": place.slot_index,
               "seed_number": place.seed_number, "section_id": section}


def options(runtime, binding, local_id, head):
    target = _target(runtime, binding, local_id, head)
    selection, policy = _selection(runtime)
    observed = target.canonical_binding
    verified, order, records = _saved_qualification(runtime, selection, observed, ranking_policy_sha256=policy)
    draw = verified.draw
    qualifiers = _qualifiers(draw, records, order)
    places = list(_occupants(draw, observed.draw_input, qualifiers))
    if len(places) != 28 or not order.candidates:
        raise ValueError("LL_NO_ELIGIBLE_FIELD")
    return {"schema_version": "managed_atp_ll_options.v1", **_identity(runtime, local_id, draw, order.fingerprint),
            "main_window": 3, "qualification_windows": 2, "occupants": places,
            "candidates": [p.model_dump(mode="json") for p in order.candidates]}


def _window(draw, offers):
    # This fixture defines a single exercise in the frozen third Main window.
    process = TournamentDrawProcessAuthorityBuilder.build(
        draw=draw, command_id="windows", main_process_window_count=3, qualification_process_window_count=2,
    )
    return FrozenWindow(
        schema_version="frozen-main-ll.v1", revision_id=offers.expected_saved_head,
        process=process, main_window=3, order_fingerprint=offers.order_fingerprint,
        withdrawals=tuple(MainWithdrawal(player_id=player, vacancy_ordinal=i)
                          for i, player in enumerate(offers.withdrawals, 1)),
        responses=offers.responses,
    )


def _seat(row):
    return {"withdrawn_player_id": row.vacancy.withdrawn_player_id,
            "placeholder_id": row.vacancy.placeholder_id,
            "physical_slot_index": row.vacancy.physical_slot_index,
            "vacated_seed_number": row.vacancy.vacated_main_seed_number,
            "replacement_player_id": row.candidate.player_id, "priority_ordinal": row.candidate.priority_ordinal,
            "skipped": list(row.skipped)}


def _command(runtime, selection, policy, seats):
    intent = SeatCommand(schema_version=native_entry_portfolio.SEAT_COMMAND, selection=selection,
                         ranking_policy_sha256=policy, window=seats.window, preview_fingerprint=seats.fingerprint)
    return CalendarTourCommand(
        action="resolve-live-entry", command_id="atp-ll-" + seats.fingerprint,
        expected_saved_head=runtime.head_id, expected_checkpoint_fingerprint=runtime.cp_fp,
        expected_tour_fingerprint=runtime.tour_fingerprint, operator_label="Admin",
        audit_reason="Synthetic ATP W1 confirmed Lucky Loser offers", data=intent.model_dump(mode="json"),
    )


def _review(runtime, binding, local_id, offers):
    target = _target(runtime, binding, local_id, offers.expected_saved_head)
    identity = _identity(runtime, local_id, target.draw, offers.order_fingerprint)
    if offers.field_fingerprint != identity["field_fingerprint"]:
        raise ValueError("LL_STALE_FIELD")
    if sum(r.status == "available" for r in offers.responses) < len(offers.withdrawals):
        raise ValueError("LL_EXTERNAL_RESERVE_REQUIRED")
    selection, policy = _selection(runtime)
    seats = preview_template_seats(runtime, selection, target.canonical_binding, ranking_policy_sha256=policy,
                                   window=_window(target.draw, offers))
    command = _command(runtime, selection, policy, seats)
    reviewed = runtime.preview_payload(command)
    if (reviewed["run_id"], reviewed["branch_id"]) != (runtime.run_id, runtime.branch_id):
        raise ValueError("LL_REVIEW_OWNER")
    impact = reviewed["impact"]
    response = {"schema_version": "managed_atp_ll_preview.v1", **identity, "command_id": command.command_id,
                "seats": [_seat(s) for s in seats.seats], "effective_draw": impact["effective_draw"],
                "offers": offers.model_dump(mode="json")}
    tour_fingerprint = reviewed["preview_fingerprint"]
    response["preview_fingerprint"] = canonical_hash([response, tour_fingerprint, seats.fingerprint])
    return response, command, tour_fingerprint, impact


def preview(runtime, binding, local_id, offers):
    return _review(runtime, binding, local_id, offers)[0]


def execute(runtime, binding, local_id, confirmation, history):
    if confirmation.explicit_confirmation is not True:
        raise ValueError("LL_CONFIRMATION_REQUIRED")
    response, command, fingerprint, expected = _review(runtime, binding, local_id, confirmation.offers)
    if confirmation.expected_preview_fingerprint != response["preview_fingerprint"]:
        raise ValueError("LL_PREVIEW_CHANGED")
    commit = CalendarTourCommit(command=command, expected_preview_fingerprint=fingerprint, explicit_confirmation=True)
    with history.append_scope(runtime):
        actual = runtime.execute(commit.model_dump(mode="json"))
    if canonical_hash(actual) != canonical_hash(expected) or actual.get("manual_save_required") is not True:
        raise ValueError("LL_CHECK_CURRENT_DRAFT")
    return {**response, "schema_version": "managed_atp_ll_receipt.v1", "manual_save_required": True}
