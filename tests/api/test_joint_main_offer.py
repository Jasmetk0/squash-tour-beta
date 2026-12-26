"""Independent cold proof of Entry after an Admin change, including the restored lineage."""
import pytest

from beta_engine.domain.rankings.publication_timeline import INITIAL
from beta_engine.domain.run_packages import canonical_hash
from tests.api.test_gen2_ordinary_main_offer import NOMINEE, _check_offer, _offered
from tests.api.test_gen2_ordinary_main_release import _entry_cuts, _live
from tests.api.test_gen2_ordinary_template_package import CLOCK, EVENT, _play_template_career
from tests.api.test_gen2_publication_timeline import change, plan, publication
from tests.api.test_gen2_ranking_amendment import _proposal


def _amend(tour, expected):
    before = tour.view()["state"]["rankings"][-1]
    body = _proposal(tour, 5, 1)
    result = tour.execute(tour.review("policy", "reviewed-best-one", data=body))
    assert result["amendment"]["ranking"] == expected.model_dump(mode="json")
    assert tour.save()["state"]["rankings"][-1] == before


@pytest.mark.smoke
def test_cold_entry_uses_the_reviewed_publication_even_after_the_next_policy(tmp_path):
    item = _offered()
    cuts = {}
    request = _live(item).model_copy(update={"ranking_timeline": plan(change(CLOCK, 6, 2))})
    # Deliberately independent of the Saved receipt and the current policy when reopening.
    key = dict(season_index=0, week=5, best_n=1, tie_break_version=INITIAL.tie_break_version)
    expected = INITIAL.model_copy(update={"policy_id": "best-n-" + canonical_hash(key), "best_n": 1})

    def enter(tour):
        for week in range(1, 8):
            for name, cut in _entry_cuts(tour, week):
                _check_offer(cut, item.main_offer)
                cuts[name] = cut
            if week == 4:
                _amend(tour, expected)
            tour.step("transition", f"open-w{week+1}")
            saved = tour.save()
            if week in (4, 5):
                assert publication(saved, 1)["policy"] == expected.model_dump(mode="json")
            if week in (6, 7):
                publication(saved, 2)

    def check(draw):
        assert len(cuts) == 2
        close, final = cuts["main_cutoff"], cuts["final_commitment_fields"]
        assert close["ranking"] == final["ranking"]
        assert close["main_offer"]["projection"] != final["main_offer"]["projection"]
        assert NOMINEE in draw["direct_main_player_ids"]
        print("frozen", close["ranking"], "nominee", NOMINEE)

    _play_template_career(tmp_path, request, entry=enter, check_draw=check,
                          expected_entry_policies={EVENT: expected.model_dump(mode="json")})
