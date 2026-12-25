"""Admin and the verified transition must hash the same native ranking inputs."""
import pytest

from tests.api.test_gen2_native_entry_portfolio import finish_due
from tests.api.test_gen2_ordinary_template_package import CLOCK, SMALL, _create, _request, _selection, _source
from tests.api.test_gen2_publication_timeline import change, plan, publication
from tests.api.test_gen2_ranking_amendment import _proposal
from tests.support.gen2_http import call


@pytest.mark.pr_critical
def test_turn_pro_in_target_week_is_an_input_but_not_yet_a_ranked_row(tmp_path):
    request = _request(_selection(_source(CLOCK, SMALL))).model_copy(update={
        "ranking_timeline": plan(change(CLOCK, 8, 2)),
    })
    career = _create(tmp_path, request, players=128)
    week = 3
    with career.serve() as tour:
        for current in range(1, week):
            finish_due(tour, current)
            if current < week - 1:
                tour.step("transition", f"to-{current+1}")
                tour.save()
        before = tour.view()
        reviewed = tour.review("transition", f"to-{week}")
        preview = call("POST", tour.url + "/preview", 200, reviewed["command"])["impact"]
        first_entries = {
            p["player_id"] for p in preview["lifecycle"]["players"] if p.get("tour_entry_week") == preview["target_week"]
        }
        assert first_entries
        body = _proposal(tour, week, 1)
        assert tour.view() == before
        command = tour.review("policy", "reviewed-one", data=body)
        amendment = tour.execute(command)["amendment"]
        assert tour.save()["state"]["rankings"] == before["state"]["rankings"]
        tour.step("transition", f"to-{week}")
        saved = tour.save()
        actual = publication(saved, 1)
        assert actual["input_fingerprint"] == preview["ranking"]["input_fingerprint"]
        assert first_entries.isdisjoint(row["player_id"] for row in actual["rows"])
        assert saved["state"]["transitions"][-1]["ranking_fingerprint"] == amendment["proposed_fingerprint"]
    with career.serve() as tour:
        assert publication(tour.view(), 1) == actual
    assert career.audit()["head"] == saved["saved_head_revision_id"]
