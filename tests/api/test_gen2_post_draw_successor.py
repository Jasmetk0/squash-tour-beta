"""Detached two-revision successor proof against a real Saved Q/Main career."""

import json
import subprocess
import sys
from contextlib import closing
from pathlib import Path

import pytest

from tests.api.test_gen2_native_entry_portfolio import entry_career, finish_due
from tests.api.test_gen2_post_draw_withdrawal_review import EDITION, review_url
from tests.support.gen2_http import call


@pytest.mark.parametrize("configured", [False, True])
def test_native_successor_rebuilds_real_frozen_direct_main_revisions_and_rejects_bad_evidence(tmp_path, configured):
    career = entry_career(tmp_path, phase_windows=configured)
    with career.serve() as tour:
        for week in range(1, 9):
            finish_due(tour, week)
            tour.step("transition", f"open-w{week+1}")
            tour.save()
        for ordinal in range(1, 3):
            tour.step("next-slot", f"real-qualification-{ordinal}")
            saved = tour.save()
        edition = next(row for row in saved["state"]["editions"] if row["edition"]["edition_id"] == EDITION)
        slot = next(row["slot_index"] for row in edition["draw"]["main"]["slots"] if row["player_id"])
        old = call("GET", review_url(tour, saved, slot), 200)
        assert old["can_execute"] is False and old["draw_freeze_inferred"] is False
        assert old["availability_evaluated"] is False and old["repair_anchor_fingerprint"]

    # Run the true L5 opener in isolation: the normal in-process suite may have
    # already imported the engine with a different default profile.
    result = subprocess.run(
        [sys.executable, __file__, str(career.database), career.run, career.source, str(slot), str(int(configured))], check=False,
        text=True, capture_output=True, timeout=60,
    )
    assert result.returncode == 0, result.stderr
    witness = json.loads(result.stdout)
    assert witness["anchor"] == old["repair_anchor_fingerprint"]
    assert witness["head"] == saved["saved_head_revision_id"]
    assert bool(witness["signed_freeze"]) == configured
    assert witness["selected"] == old["lucky_loser_order"]["candidates"][1]["player_id"]

    with career.serve() as tour:
        # Working Draft's in-process version starts at zero after reopen; no
        # Saved field or sporting history may change.
        assert tour.view() | {"draft_version": saved["draft_version"]} == saved
        tour.step("next-slot", "real-main-1")
        played = tour.save()
        expired = call("GET", review_url(tour, played, slot), 200)
        assert expired["disposition"] in {"walkover_required", "already_eliminated"}
        assert "repair_anchor_fingerprint" not in expired
        call("GET", review_url(tour, saved, slot), 409)
    audited = career.audit()
    assert audited["anchor"] == "not-used" and audited["head"] == played["saved_head_revision_id"]


def _independent_draft(path, run, branch, physical_slot, configured):
    from beta_engine.experiment_gen2.internal import configure_internal_runtime

    configure_internal_runtime()
    from dataclasses import replace
    from types import SimpleNamespace

    from beta_engine.domain.tournaments.draw_process_authority import (
        TournamentDrawProcessAuthorityBuilder,
    )
    from beta_engine.domain.tournaments.native_canonical_knockout import native_progress
    from beta_engine.experiment_gen2.native_post_draw_activation import (
        signed_main_freeze,
    )
    from beta_engine.experiment_gen2.native_post_draw_projection import project_main
    from beta_engine.experiment_gen2.native_post_draw_review import review_with_evidence
    from beta_engine.experiment_gen2.native_post_draw_successor import (
        NativeAvailabilityDecision,
        NativeAvailabilityPrefix,
        NativeFreezeActivation,
        NativePostDrawSuccessor,
        prepare,
    )
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime, L5Store

    with (
        closing(L5Store(Path(path), run_id=run)) as store,
        closing(L5Runtime.open(store, run, branch, recover=False)) as runtime,
        runtime._step_scope(),
    ):
        authority = next(row for row in runtime.signed.editions if row.edition.edition_id == EDITION)
        original = authority.draw
        head = (runtime.head_id, runtime.head_root)
        dto, evidence = review_with_evidence(
            runtime, expected_revision_id=head[0], edition_id=EDITION,
            physical_slot_index=physical_slot, expected_draw_fingerprint=original.fingerprint,
        )
        assert dto["lucky_loser_order"]["candidates"]
        anchor = evidence.anchor
        process = TournamentDrawProcessAuthorityBuilder.build(
            draw=original, command_id="synthetic-freeze-controls", qualification_process_window_count=2,
            main_process_window_count=3,
        )
        # Test witnesses only. No such activation or acceptance is loaded or
        # claimed by the current runtime or Admin review.
        activated = NativeFreezeActivation(
            anchor_fingerprint=anchor.fingerprint, process_authority=process, window_ordinal=3,
            global_slot=anchor.saved_slot_cursor, signed_activation_fingerprint="e" * 64,
        )
        signed = evidence.freeze_activation
        assert bool(signed) == configured
        if signed:
            assert (signed.window_ordinal, signed.global_slot) == (2, 3)
            assert signed.signed_activation_fingerprint != ("e" * 64)
            spec = runtime.native_qmain.editions[0]
            assert signed_main_freeze(runtime, spec, authority, anchor) == signed
            witness_data = {
                "pending": (), "pointer_id": runtime.pointer_id, "branch_id": runtime.branch_id,
                "head_id": runtime.head_id, "head_root": runtime.head_root, "signed": runtime.signed,
            }
            no_boundary = SimpleNamespace(**witness_data, saved=SimpleNamespace(events=()))
            assert signed_main_freeze(no_boundary, spec, authority, anchor) is None
            changed = spec.synthetic_post_draw_windows.model_copy(update={"main": (1, 2)})
            with pytest.raises(ValueError, match="exact signed package"):
                signed_main_freeze(runtime, spec.model_copy(update={"synthetic_post_draw_windows": changed}),
                                   authority, anchor)
            activated = signed
        first, second = evidence.order.ordered_player_ids[:2]
        availability = NativeAvailabilityPrefix(anchor_fingerprint=anchor.fingerprint, decisions=(
            NativeAvailabilityDecision(player_id=first, status="declined", signed_decision_fingerprint="a" * 64),
            NativeAvailabilityDecision(player_id=second, status="accepted_and_available", signed_decision_fingerprint="b" * 64),
        ))
        if signed:
            availability = _verify_candidate_evidence(authority, evidence)
            assert tuple(row.status for row in availability.decisions) == ("declined", "accepted_and_available")
        inputs = {
            "authority": authority, "field": evidence.field, "current": anchor, "expected": anchor, "canonical_order": evidence.order,
            "withdrawn_cutoff": evidence.withdrawn_cutoff, "qualification_start": evidence.qualification_start,
            "authenticated_freeze": activated, "authenticated_availability": availability, "command_id": "detached-check",
        }

        result = prepare(**inputs)
        assert result == prepare(**inputs) == NativePostDrawSuccessor.model_validate_json(result.model_dump_json())
        altered = result.model_dump(mode="json")
        altered["anchor"]["saved_root"] = "0" * 64
        with pytest.raises(ValueError, match="lineage"):
            NativePostDrawSuccessor.model_validate_json(json.dumps(altered))
        future = project_main(authority, evidence, result, expected_successor_fingerprint=result.fingerprint)
        prior = native_progress(authority.canonical_binding.plan(original),
                                tuple(match for _, match in evidence.qualification_receipts))
        assert future.accepted_match_ids == prior.accepted_match_ids
        assert future.accepted_match_ids and future.qualification_winners == prior.qualification_winners
        assert future.source_plan_fingerprint == result.fingerprint != prior.source_plan_fingerprint
        assert len(future.ready_matches) == len(prior.ready_matches)
        changed = []
        for before, after in zip(prior.ready_matches, future.ready_matches, strict=True):
            assert (after.match_id, after.seed, after.round_number) == (before.match_id, before.seed, before.round_number)
            if before.player_ids != after.player_ids:
                changed.append(after.match_id)
                assert after.player_ids == tuple(second if pid == anchor.withdrawn_player_id else pid for pid in before.player_ids)
        assert len(changed) == 1
        with pytest.raises(ValueError, match="exact verified successor"):
            project_main(authority, evidence, result, expected_successor_fingerprint="0" * 64)
        with pytest.raises(ValueError, match="unchanged accepted Qualification"):
            project_main(authority, replace(evidence, qualification_receipts=evidence.qualification_receipts[1:]),
                         result, expected_successor_fingerprint=result.fingerprint)
        # Reordering the accepted physical history is never silently normalized
        # at this projection boundary; re-resolve through the signed anchor.
        with pytest.raises(ValueError, match="unchanged accepted Qualification"):
            project_main(authority, replace(evidence, qualification_receipts=evidence.qualification_receipts[::-1]),
                         result, expected_successor_fingerprint=result.fingerprint)
        assert result.vacancy.sequence == 1 and result.fill.sequence == 2
        assert result.vacancy.predecessor_draw_fingerprint == original.fingerprint
        assert result.fill.predecessor_draw_fingerprint == result.vacancy.successor_draw.fingerprint
        assert result.fill.lucky_loser_fill_authority.skipped_candidate_player_ids == (first,)
        vacancy = result.vacancy.successor_draw
        final = result.fill.successor_draw
        assert vacancy.qualification_brackets == final.qualification_brackets == original.qualification_brackets
        assert vacancy.main.nodes == final.main.nodes == original.main.nodes
        index = physical_slot - 1
        assert original.main.slots[index].player_id == anchor.withdrawn_player_id
        assert vacancy.main.slots[index].placeholder_id == "LL1"
        filled = final.main.slots[index]
        assert filled.player_id == second and filled.seed_number is None and filled.lucky_loser_placeholder_id == "LL1"
        assert all(old == new for old, new in zip(original.main.slots, final.main.slots, strict=True)
                   if old.slot_index != physical_slot)
        assert (runtime.head_id, runtime.head_root) == head and not runtime.pending

        for field, update in (
            ("saved_revision_id", "stale"), ("saved_root", "c" * 64), ("branch_id", "another"),
            ("requested_physical_slot", physical_slot + 1), ("qualification_receipts_fingerprint", "d" * 64),
        ):
            with pytest.raises(ValueError, match="exact current Saved"):
                prepare(**{**inputs, "expected": anchor.model_copy(update={field: update})})
        adjacent = anchor.model_copy(update={"requested_physical_slot": physical_slot + 1})
        with pytest.raises(ValueError, match="exact Direct Main physical slot"):
            prepare(**{**inputs, "current": adjacent, "expected": adjacent,
                       "authenticated_freeze": activated.model_copy(update={"anchor_fingerprint": adjacent.fingerprint}),
                       "authenticated_availability": availability.model_copy(update={"anchor_fingerprint": adjacent.fingerprint})})
        for bad_phase in (
            activated.model_copy(update={"window_ordinal": activated.window_ordinal - 1}),
            activated.model_copy(update={"global_slot": anchor.saved_slot_cursor + 1}),
            activated.model_copy(update={"anchor_fingerprint": "c" * 64}),
            activated.model_copy(update={"process_authority": process.model_copy(update={"branch_id": "elsewhere"})}),
        ):
            with pytest.raises(ValueError, match="activated Main Draw Freeze"):
                prepare(**{**inputs, "authenticated_freeze": bad_phase})
        for update in (
            availability.model_copy(update={"decisions": availability.decisions[1:]}),
            availability.model_copy(update={"decisions": (
                availability.decisions[0].model_copy(update={"status": "accepted_and_available"}), availability.decisions[1],
            )}),
            availability.model_copy(update={"decisions": (
                availability.decisions[0], availability.decisions[1].model_copy(update={
                "signed_decision_fingerprint": availability.decisions[0].signed_decision_fingerprint,
            }),
            )}),
        ):
            with pytest.raises(ValueError, match="availability"):
                prepare(**{**inputs, "authenticated_availability": update})
        with pytest.raises(ValueError, match="frozen Qualification order/start"):
            prepare(**{**inputs, "qualification_start": evidence.qualification_start.model_copy(
                update={"player_id": second})})
        with pytest.raises(ValueError, match="frozen Qualification order/start"):
            prepare(**{**inputs, "canonical_order": evidence.order.model_copy(update={
                "qualification_terminal_result_fingerprints": ("0" * 64,),
            })})
        with pytest.raises(ValueError, match="first real Main match"):
            prepare(**{**inputs, "withdrawn_cutoff": evidence.withdrawn_cutoff.model_copy(update={
                "status": "walkover_required", "played_matches": evidence.qualification_start.played_matches,
            })})
        print(json.dumps({"anchor": anchor.fingerprint, "selected": second, "head": head[0],
                          "signed_freeze": signed.signed_activation_fingerprint if signed else None}))

def _verify_candidate_evidence(authority, evidence):
    from dataclasses import replace

    from beta_engine.experiment_gen2.native_lucky_loser_evidence import (
        CandidateAvailability,
        CandidateFactIdentity,
        CandidatePins,
        CandidateResponse,
        CandidateStatement,
        EvidencePin,
        verified_candidate_prefix,
    )

    def identity(candidate):
        return CandidateFactIdentity(
            anchor_fingerprint=evidence.anchor.fingerprint,
            freeze_activation_fingerprint=evidence.freeze_activation.signed_activation_fingerprint,
            player_id=candidate.player_id, priority_ordinal=candidate.priority_ordinal,
            owned_elimination_result_fingerprint=candidate.elimination_result_fingerprint,
            observed_global_slot=evidence.anchor.saved_slot_cursor,
            first_main_global_slot=authority.canonical_binding.schedule.main[0],
        )

    def pin(payload):
        return EvidencePin(issuer_id=payload.issuer_id, statement_fingerprint=payload.fingerprint,
                           source_receipt_fingerprint=payload.source_receipt_fingerprint)

    first = CandidateResponse(identity=identity(evidence.order.candidates[0]), issuer_id="fixture-player-ai",
                              source_receipt_fingerprint="1" * 64, decision="declined_exact_offer")
    willing = CandidateResponse(identity=identity(evidence.order.candidates[1]), issuer_id="fixture-player-ai",
                                source_receipt_fingerprint="2" * 64, decision="accepted_exact_offer")
    available = CandidateAvailability(identity=willing.identity, issuer_id="fixture-scheduler",
                                      source_receipt_fingerprint="3" * 64, state="available")
    rows = (CandidateStatement(response=first), CandidateStatement(response=willing, availability=available))
    trusted = (CandidatePins(response=pin(first)), CandidatePins(response=pin(willing), availability=pin(available)))

    def verify(statements=rows, pins=trusted, current=evidence):
        return verified_candidate_prefix(authority=authority, current=current, statements=statements,
                                         authenticated_pins=pins)

    proved = verify()
    assert verify() == proved
    for partial, partial_pins in (
        (CandidateStatement(response=willing), CandidatePins(response=pin(willing))),
        (CandidateStatement(availability=available), CandidatePins(availability=pin(available))),
        (CandidateStatement(), CandidatePins()),
    ):
        with pytest.raises(ValueError, match="remain unverified"):
            verify((rows[0], partial), (trusted[0], partial_pins))
    with pytest.raises(ValueError, match="unpin"):
        verify(rows, (trusted[0], CandidatePins(response=pin(willing))))
    with pytest.raises(ValueError, match="same ordered prefix"):
        verify((rows[1],), trusted)
    with pytest.raises(ValueError, match="another exact candidate"):
        verify((rows[1],), (trusted[1],))  # unknown earlier player cannot be skipped
    with pytest.raises(ValueError, match="activated Main Freeze"):
        verify(current=replace(evidence, freeze_activation=None))
    for override in (
        {"observed_global_slot": willing.identity.observed_global_slot + 1},
        {"first_main_global_slot": willing.identity.first_main_global_slot + 1},
        {"freeze_activation_fingerprint": "0" * 64}, {"anchor_fingerprint": "0" * 64},
        {"owned_elimination_result_fingerprint": "0" * 64}, {"priority_ordinal": 1},
    ):
        altered = available.model_copy(update={"identity": available.identity.model_copy(update=override)})
        with pytest.raises(ValueError, match="another exact candidate"):
            verify((rows[0], CandidateStatement(response=willing, availability=altered)),
                   (trusted[0], CandidatePins(response=pin(willing), availability=pin(altered))))
    reuse = available.model_copy(update={"source_receipt_fingerprint": willing.source_receipt_fingerprint})
    with pytest.raises(ValueError, match="reused"):
        verify((rows[0], CandidateStatement(response=willing, availability=reuse)),
               (trusted[0], CandidatePins(response=pin(willing), availability=pin(reuse))))
    changed_issuer = willing.model_copy(update={"issuer_kind": "administrator"})
    with pytest.raises(ValueError, match="player_ai"):
        verify((rows[0], CandidateStatement(response=changed_issuer, availability=available)),
               (trusted[0], CandidatePins(response=pin(changed_issuer), availability=pin(available))))
    top_willing = first.model_copy(update={"decision": "accepted_exact_offer"})
    top_available = available.model_copy(update={"identity": first.identity, "source_receipt_fingerprint": "4" * 64})
    with pytest.raises(ValueError, match="first explicitly accepted"):
        verify((CandidateStatement(response=top_willing, availability=top_available), rows[1]),
               (CandidatePins(response=pin(top_willing), availability=pin(top_available)), trusted[1]))
    return proved


if __name__ == "__main__":
    _independent_draft(*sys.argv[1:4], int(sys.argv[4]), bool(int(sys.argv[5])))


def test_synthetic_window_config_has_no_default_and_rejects_noncanonical_phases():
    from beta_engine.domain.calendar.run_calendar import RunCalendar
    from beta_engine.experiment_gen2.native_entry_portfolio import (
        PortfolioEdition,
        reviewed_package,
    )
    from tests.support.gen2_native import NativeScenario

    baseline = reviewed_package(RunCalendar.from_metadata(NativeScenario().calendar)).entities[0].payload
    old = PortfolioEdition.model_validate_json(json.dumps(baseline))
    assert old.synthetic_post_draw_windows is None
    assert "synthetic_post_draw_windows" not in old.model_dump(mode="json")
    assert old.fingerprint == PortfolioEdition.model_validate_json(old.model_dump_json()).fingerprint
    phase = {"schema_version": "synthetic_post_draw_windows.v1", "qualification": [1, 2], "main": [2, 3]}
    good = {**baseline, "qualification_slots": [2, 3], "main_slots": [4, 5], "synthetic_post_draw_windows": phase}
    enabled = PortfolioEdition.model_validate_json(json.dumps(good))
    assert enabled.fingerprint != old.fingerprint
    assert enabled.source_event().calendar_fingerprint == enabled.fingerprint
    for bad_phase in (
        {**phase, "main": [1, 4]}, {**phase, "main": [2, 2]}, {**phase, "main": [3, 2]},
        {**phase, "qualification": [1, 3]}, {**phase, "qualification": [1]},
        {**phase, "main": [1, 2.0]},
    ):
        with pytest.raises(ValueError):
            PortfolioEdition.model_validate_json(json.dumps({**good, "synthetic_post_draw_windows": bad_phase}))
    with pytest.raises(ValueError):
        PortfolioEdition.model_validate_json(json.dumps({**good, "edition_id": "unreviewed-edition"}))
