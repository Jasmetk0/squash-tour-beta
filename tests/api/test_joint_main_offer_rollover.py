"""Cross-stack W61 trial with prior-season Main, an unused offer and amended Best N."""
from contextlib import closing
import json

import pytest

from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.rankings.calendar_official import CalendarOfficialRankingSnapshot
from tests.api.test_gen2_native_entry_portfolio import finish_due
from tests.api.test_gen2_ordinary_main_offer import _offered
from tests.api.test_gen2_ordinary_template_best_n import _play_segment, _replay_from_root
from tests.api.test_gen2_ordinary_template_package import EVENT, SMALL, _create, _request, _selection, _source
from tests.api.test_gen2_publication_timeline import change, plan, publication
from tests.support.gen2_http import call


def _selection_w61():
    clock = RunCalendar(61, 37, 2030, 3)
    offered = _offered("synthetic-nominee-not-in-the-field")
    source = _source(clock, SMALL, season=1, week=4)
    item = _selection(source, format_template=offered.components.format_template)
    item = item.model_copy(update={"main_offer": offered.main_offer})
    return _request(item, clock=clock).model_copy(update={
        "availability_policy": "concrete-same-venue-slots.v1",
        "ranking_timeline": plan(change(clock, 58, 4), change(clock, 62, 2)),
    })


def _change(tour):
    reviewed = tour.review("season-transition", "year-two")
    witness = {k:v for k,v in reviewed.items() if k != "explicit_confirmation"}
    review = dict(expected_revision=tour.view()["saved_head_revision_id"], season_index=1,
                  week=1, best_n=12, transition=witness)
    report = call("POST", tour.url + "/ranking-policy/impact", 200, review)
    assert not report["warnings"] and report["publications_in_scope"] == 1
    assert report["entry_references"] == []
    data = dict(schema_version="native_best_n_change.v1", review=review,
                review_fingerprint=report["review_fingerprint"])
    tour.step("policy", "as-of-season-two", data=data)
    tour.save()


def _cut(rows, name, request, frozen):
    cut, = [e[name][EVENT] for e in rows if EVENT in e.get(name,{})]
    assert cut["ranking"] == frozen and len(cut["selected_main"]) == 4
    proof = cut["main_offer"]
    assert proof["assigned"] == [] and len(proof["projection"]) == 64
    assert proof["offer"] == request.editions[0].main_offer.fingerprint
    return cut


@pytest.mark.smoke
def test_previous_season_close_unused_offer_and_new_policy(tmp_path):
    request = _selection_w61()
    career = _create(tmp_path, request)
    first = _play_segment(career, request, 1, 61, career.root)
    assert not first["matches"]
    assert first["prior_season_main_applications"][EVENT]["60"] > 0
    with career.serve() as tour:
        original = publication(tour.view(), 4)
        frozen = CalendarOfficialRankingSnapshot.model_validate_json(json.dumps(original)).fingerprint
        close = _cut(finish_due(tour, 61), "main_cutoff", request, frozen)
        _change(tour)
        assert publication(tour.view(), 4) == original
    with career.serve() as tour:
        tour.step("season-transition", "year-two")
        assert publication(tour.save(), 12)["week"] == {"season_index":1,"week":1}
        final = _cut(finish_due(tour, 62), "final_commitment_fields", request, frozen)
        assert final["main_offer"]["projection"] != close["main_offer"]["projection"]
        tour.step("transition", "open-w63")
        second = tour.save()
        publication(second, 2)
    played = _play_segment(career, request, 63, 67, second["saved_head_revision_id"])
    assert played["draw_rankings"] == {EVENT:frozen} and len(played["matches"]) == 11
    with career.serve() as tour:
        result = tour.view()
        ranking = publication(result, 2)
        counted = [r for row in ranking["rows"] for r in row["counted_results"]]
        assert counted and all(r["validity_weeks"] == 61 for r in counted)
        matches = result["edition_evidence"][EVENT]["matches"]
        assert {m["match_id"] for m in matches} == set(played["matches"])
        print("W61 results",len(counted),"rallies",sum(m["rally_count"] for m in matches),flush=True)
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime, L5Store

    with (
        closing(L5Store(career.database, run_id=career.run)) as store,
        closing(L5Runtime.open(store, career.run, career.source, pointer=career.source)) as runtime,
    ):
        assert runtime.head_id == result["saved_head_revision_id"]
        snapshot = runtime.ranking_at(60)
        assert snapshot == CalendarOfficialRankingSnapshot.model_validate_json(json.dumps(original))
        assert snapshot.fingerprint == frozen
    _replay_from_root(career, played)
