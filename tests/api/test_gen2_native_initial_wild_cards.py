"""Real native initial WC/RWC authorization, play, restart and replay."""

import pytest

from tests.api.test_gen2_native_entry_portfolio import entry_career

EDITION = "synthetic-portfolio-a"
ORDINARY_WC = "P-2030-GER-0005"  # neither directly accepted nor in qualification
RELEASED_NOMINEE = "P-2030-GER-0036"
FIRST_RESERVE = "P-2030-POL-0003"
SECOND_RESERVE = "P-2030-BOG-0009"


def _configuration(nominee, *, nominee_unavailable=False, first_unavailable=False):
    candidates = [nominee, FIRST_RESERVE, SECOND_RESERVE]
    unavailable = ([nominee] if nominee_unavailable else []) + ([FIRST_RESERVE] if first_unavailable else [])
    return {
        "schema_version": "synthetic_initial_wild_cards.v1",
        "nominees": [nominee], "reserve_order": [FIRST_RESERVE, SECOND_RESERVE],
        "explicitly_available": [pid for pid in candidates if pid not in unavailable],
        "explicitly_unavailable": unavailable,
        "operator_label": "Synthetic test reviewer", "audit_reason": "Explicit generated initial WC fixture",
    }


@pytest.mark.parametrize(("nominee", "released", "first_unavailable"), [
    (ORDINARY_WC, False, False), (RELEASED_NOMINEE, True, False), (RELEASED_NOMINEE, True, True),
])
def test_initial_wc_and_real_reserve_release_are_native_and_replayable(tmp_path, nominee, released, first_unavailable):
    career = entry_career(tmp_path, initial_wc=_configuration(nominee, nominee_unavailable=released, first_unavailable=first_unavailable))
    with career.serve() as tour:
        signed_decision = None
        for week in range(1, 9):
            while due := tour.view().get("pending_auto_entry"):
                reviewed = tour.review("resolve-live-entry", due["command_id"], data=due["data"])
                receipt = tour.execute(reviewed)
                if due["command_id"] == f"native-portfolio:draw:{EDITION}":
                    signed_decision = receipt["initial_wild_card_authority"]
                    assert receipt["initial_rwc_available_player_ids"] == (
                        [] if first_unavailable else [SECOND_RESERVE] if released else [FIRST_RESERVE, SECOND_RESERVE]
                    )
                    assert tour.execute(reviewed) == receipt
                tour.save()
            tour.step("transition", f"open-w{week+1}")
            tour.save()
        row = next(item for item in tour.view()["state"]["editions"] if item["edition"]["edition_id"] == EDITION)
        allocation, = signed_decision["slots"]
        assert signed_decision["reserve_wild_card_player_ids"] == [FIRST_RESERVE, SECOND_RESERVE]
        assert signed_decision["unavailable_player_ids"] == sorted(
            ([nominee] if released else []) + ([FIRST_RESERVE] if first_unavailable else [])
        )
        assert allocation["released_because_direct_acceptance"] == (
            nominee in row["canonical_binding"]["draw_input"]["direct_main_player_ids"]
        )
        assert allocation["source"] == ("reserve_wc" if released else "original_wc")
        assert allocation["reserve_ordinal"] == ((2 if first_unavailable else 1) if released else None)
        occupant = (SECOND_RESERVE if first_unavailable else FIRST_RESERVE) if released else ORDINARY_WC
        assert allocation["active_player_id"] == occupant
        physical, = [slot for slot in row["draw"]["main"]["slots"] if slot.get("entry_status") == "wild_card"]
        assert physical["player_id"] == occupant
        if released:
            assert occupant not in row["canonical_binding"]["draw_input"]["qualification_player_ids"]
        inputs = row["canonical_binding"]["draw_input"]
        assert not set(signed_decision["unavailable_player_ids"]) & (
            set(inputs["direct_main_player_ids"]) | set(inputs["qualification_player_ids"]) | {occupant}
        )
        assert len(row["canonical_binding"]["draw_input"]["qualification_player_ids"]) == 4
        for slot in range(1, 5):
            tour.step("next-slot", f"play-wc-slot-{slot}")
            saved = tour.save()
        matches = saved["edition_evidence"][EDITION]["matches"]
        assert len(matches) == 6 and all(item["rally_count"] for item in matches)
        assert any(occupant in (item["player_a_id"], item["player_b_id"]) for item in matches if item["slot"] >= 3)
        tour.step("confirm-result", "confirm-wc-edition", edition_id=EDITION)
        tour.save()
        for slot in range(5, 9):
            tour.step("next-slot", f"play-next-edition-{slot}")
            tour.save()
        tour.step("confirm-result", "confirm-next-edition", edition_id="synthetic-portfolio-b")
        tour.save()
        tour.step("transition", "publish-wc-rankings")
        saved = tour.save()
        contributions = {item["player_id"]: item for item in saved["edition_evidence"][EDITION]["results"]}
        assert contributions[occupant]["main_points"] > 0
        assert contributions[occupant]["qualification_points"] == 0
        ranking = next(row for row in saved["state"]["rankings"][-1]["rows"] if row["player_id"] == occupant)
        assert any(row["edition_id"] == EDITION for row in ranking["counted_results"])
    with career.serve() as tour:
        reopened = tour.view()
        assert reopened["saved_head_revision_id"] == saved["saved_head_revision_id"]
        assert reopened["edition_evidence"][EDITION] == saved["edition_evidence"][EDITION]
    audit = career.audit()
    assert audit["anchor"] == "not-used" and audit["head"] == saved["saved_head_revision_id"]


def test_explicit_synthetic_rwc_rejects_an_implicit_or_duplicated_availability_fact():
    import json

    from beta_engine.experiment_gen2.native_initial_wild_cards import (
        SyntheticInitialWildCards,
    )

    source = _configuration(ORDINARY_WC)
    assert SyntheticInitialWildCards.model_validate_json(json.dumps(source)).reserve_order == (
        FIRST_RESERVE, SECOND_RESERVE,
    )
    for denied in (
        {"explicitly_available": [ORDINARY_WC, SECOND_RESERVE]},  # unknown is not Available
        {"explicitly_unavailable": [FIRST_RESERVE]},  # contradictory
        {"reserve_order": [FIRST_RESERVE, FIRST_RESERVE]},
        {"nominees": [ORDINARY_WC, RELEASED_NOMINEE]},  # only one configured WC slot
        {"audit_reason": " "},
    ):
        with pytest.raises(ValueError):
            SyntheticInitialWildCards.model_validate_json(json.dumps({**source, **denied}))


def test_initial_wc_and_forecast_pilots_do_not_adopt_unreviewed_combined_inputs():
    from beta_engine.domain.calendar.run_calendar import RunCalendar
    from beta_engine.domain.tournaments.public_entry_forecast import (
        PublicEntryForecastPolicy,
    )
    from beta_engine.experiment_gen2.ledger import u_text
    from beta_engine.experiment_gen2.native_entry_portfolio import (
        PortfolioEdition,
        reviewed_package,
    )

    policy = PublicEntryForecastPolicy(
        schema_version="public_entry_forecast_policy.v1", observation_count=2, minimum_observations=1,
        admission_weight=0.25, sporting_gain_weight=0.5, minimum_admission_rate=0,
    )
    package = reviewed_package(RunCalendar(52, 1, 2030, 2), forecast_policy=policy)
    payload = package.model_dump(mode="json")["entities"][0]["payload"]
    with pytest.raises(ValueError, match="require separate package proofs"):
        PortfolioEdition.model_validate_json(u_text({
            **payload, "synthetic_initial_wild_cards": _configuration(ORDINARY_WC),
        }))
