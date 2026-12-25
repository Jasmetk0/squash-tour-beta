"""Opt-in synthetic nomination through real Gen II Entry, Draw, play and recovery."""
import pytest

from beta_engine.domain.tournaments.main_reservation_offer import MainReservationOffer
from beta_engine.experiment_gen2.ordinary_template_package import (
    NativeTemplateUnsupported, compile_native_template_package, verify_native_template_package,
)
from tests.api.test_gen2_native_entry_portfolio import finish_due
from tests.api.test_gen2_ordinary_main_release import _live, _released
from tests.api.test_gen2_ordinary_template_package import EVENT, _play_template_career, _request

pytestmark = pytest.mark.pr_critical
NOMINEE = "P-2030-BOG-0001"  # Synthetic seed 802. Ordinary control admitted this applicant to Q.


def _offered(pid=NOMINEE):
    item = _released()
    release = item.main_release
    nominee = release.uses[0].model_copy(update={
        "assigned": (pid,), "released_to_direct": 0, "evidence_fingerprint": "c" * 64,
    })
    offer = MainReservationOffer(
        schema_version="main_reservation_offer.v1", condition="eligible-main-outside-direct-at-each-cut.v1",
        nomination=nominee, otherwise=release,
    )
    return item.model_copy(update={"main_offer": offer, "main_release": None})


def test_offer_has_one_authority_and_requires_cut_receipts():
    item = _offered()
    with pytest.raises(NativeTemplateUnsupported, match="MAIN_RELEASE_CUTOFF_POLICY"):
        compile_native_template_package(_request(item))
    with pytest.raises(ValueError, match="MAIN_OFFER_AMBIGUOUS"):
        compile_native_template_package(_live(item.model_copy(update={"main_release": item.main_offer.otherwise})))
    package = compile_native_template_package(_live(item))
    assert package.entities[0].payload["main_offer"] == item.main_offer.model_dump(mode="json")
    assert "main_release" not in package.entities[0].payload
    assert "main_offer" not in compile_native_template_package(_live(_released())).entities[0].payload
    with pytest.raises(ValueError):
        verify_native_template_package(_live(_offered("different")), package)


@pytest.mark.parametrize("change", [
    {"assigned": ()}, {"assigned": ("one", "two")}, {"released_to_direct": 1},
    {"evidence_fingerprint": "a" * 64}, {"kind": "other"},
])
def test_compiler_rejects_malformed_or_ambiguous_offers(change):
    item = _offered()
    offer = item.main_offer
    invalid = offer.model_copy(update={"nomination": offer.nomination.model_copy(update=change)})
    with pytest.raises(ValueError, match="MAIN_OFFER"):
        compile_native_template_package(_live(item.model_copy(update={"main_offer": invalid})))


def test_named_main_seat_survives_both_cuts_draw_and_saved_lineages(tmp_path):
    item = _offered()
    cuts = {}

    def enter(tour):
        for week in range(1, 8):
            for receipt in finish_due(tour, week):
                for key in ("main_cutoff", "final_commitment_fields"):
                    if EVENT in receipt.get(key, {}):
                        cut = receipt[key][EVENT]
                        proof = cut["main_offer"]
                        assert proof["offer"] == item.main_offer.fingerprint
                        assert proof["assigned"] == [NOMINEE]
                        assert len(proof["projection"]) == 64
                        assert cut["selected_main"][-1] == NOMINEE
                        assert NOMINEE not in cut.get("selected_qualification", [])
                        cuts[key] = cut
            tour.step("transition", f"open-w{week+1}")
            tour.save()
        first, final = cuts["main_cutoff"], cuts["final_commitment_fields"]
        assert first["main_offer"]["projection"] != final["main_offer"]["projection"]
        assert len(final["selected_qualification"]) == 8

    def check(draw):
        assert len(draw["entry_field_fingerprint"]) == 64
        assert set(draw["direct_main_player_ids"]) == set(cuts["final_commitment_fields"]["selected_main"])
        assert NOMINEE in draw["direct_main_player_ids"]

    _play_template_career(tmp_path, _live(item), entry=enter, check_draw=check)


def test_review_shares_the_rule_and_keeps_each_nominee_in_its_edition():
    from tests.api.test_gen2_ordinary_template_review import ReviewEdition, ReviewScope, _fixture, _metadata

    _, _, (review, _) = _fixture(1)
    scope = ReviewScope(
        id="synthetic-main-offer", first_year=2030, last_year=2030,
        expected_editions=(ReviewEdition(id=EVENT, year=2030),),
    )

    def proposal(item):
        return _metadata(_live(item), scope, (review.model_copy(update={"edition_id": EVENT}),))

    offered = proposal(_offered())
    changed = proposal(_offered("different"))
    assert offered["templates"] == changed["templates"]
    assert offered["bindings"] != changed["bindings"]
    assert NOMINEE not in str(offered)
    released = proposal(_released())
    revised = proposal(_released(revision=2))
    assert released["templates"] == proposal(_released(evidence="e"))["templates"]
    for first, second in ((offered, released), (released, revised)):
        before = first["templates"][0]["components"]
        after = second["templates"][0]["components"]
        assert {k for k in before if before[k] != after[k]} == {"entry"}
