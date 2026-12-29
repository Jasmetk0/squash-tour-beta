"""Separate early-season template capability from historical approval."""
import json
import subprocess

import pytest

from beta_engine.domain.tournaments.prestart_entry import Standing
from beta_engine.experiment_gen2.native_entry_portfolio import CONCRETE_AVAILABILITY
from beta_engine.experiment_gen2.native_creation import _read_edition_document
from beta_engine.experiment_gen2.ordinary_template_package import compile_native_template_package
from tests.api.test_gen2_bound_main_seeds import _four_dates, _request_with_tiers
from tests.api.test_gen2_concurrent_template_seats import FEATURE, LARGE, _opening, _roster
from tests.api.test_gen2_ordinary_template_concurrent_opening import _member
from tests.api.test_gen2_ordinary_template_full_fields import FULL128, _check_awards
from tests.api.test_gen2_ordinary_template_package import CLOCK, _create, _play, _selection, _source
from tests.api.test_gen2_ordinary_template_w1_draw import _step
from tests.support.gen2_http import invoke
from tests.support.managed_w52_acceptance import _check_format, _check_seats

pytestmark = pytest.mark.smoke


def _sample(count):
    return _request_with_tiers(FULL128, count, revision=2 if count == 16 else 3, explicit=count == 16)


def _early(ids, count):
    assert len(set(ids)) == len(ids) == 240
    table = tuple(Standing(player_id=pid, rank=i, points=241-i)
                  for i, pid in enumerate(reversed(ids), 1))
    base = _member(FEATURE, ids[:60], table)
    opening = _opening(base.editions[0], ids, LARGE, count)
    sample, = _sample(count).editions
    item = _selection(opening.source, FULL128, format_template=sample.components.format_template,
                      timing_template=opening.components.timing_template)
    item = item.model_copy(update={"profile": opening.profile, "nominations": sample.nominations})
    notice = opening.opening_notice.model_copy(update={"selection_fingerprint": item.notice_target})
    return base.model_copy(update={"editions": (item.model_copy(update={"opening_notice": notice}),),
                                   "availability_policy": CONCRETE_AVAILABILITY})


def _split(week, count):
    request = _four_dates(_sample(count), FULL128)
    old, = request.editions
    item = _selection(_source(CLOCK, FULL128, week=week), FULL128,
                      format_template=old.components.format_template, timing_template=old.components.timing_template)
    item = item.model_copy(update={"phase_policy": old.phase_policy, "nominations": old.nominations})
    return request.model_copy(update={"editions": (item,), "entry_ranking": None, "ranking_timeline": None})


@pytest.mark.parametrize("count", [16, 32])
def test_one_prior_publication_and_four_distinct_references_have_different_boundaries(count):
    ids = [f"p{i:03}" for i in range(240)]
    for request, version in ((_early(ids, count), 11), (_split(9, count), 14)):
        doc = compile_native_template_package(request)
        spec, = _read_edition_document(doc.entities, CLOCK, doc.explicit_scope).editions
        assert spec.schema_version == f"native_entry_portfolio_edition.v{version}"
        assert spec.source_event().seeds_count == count and spec.wild_card_slots == 8
    for week in range(1, 8):
        with pytest.raises(ValueError, match="PHASE_RANKING_TIMING"):
            compile_native_template_package(_split(week, count))
    # With all four publications after opening, the W1 announcement
    # itself still needs an earlier scheduling position.
    with pytest.raises(ValueError, match="NATIVE_OPENING_WEEK_ANNOUNCEMENT_REQUIRES_SCHEDULE"):
        compile_native_template_package(_split(8, count))


def _prior_field(item, original, ids, count):
    # The 112 named Main applicants and 128 named Q applicants share
    # one reversed prior table. The highest-ranked players entered Q.
    draw, inputs = original["draw"], original["draw_input"]
    _check_format(draw, inputs, item.components.format_template)
    _check_seats(draw, inputs)
    assert inputs["direct_main_player_ids"] == ids[8:112][::-1]
    assert inputs["wild_card_player_ids"] == [ids[232], *ids[233:][::-1]]
    assert inputs["qualification_player_ids"] == ids[112:232][::-1] + ids[:8][::-1]
    assert inputs["qualification_wild_card_player_ids"] == [ids[0], *ids[1:8][::-1]]
    # All eight Main WC have higher prior ranks than any direct
    # entrant, including the reserve that filled WC slot 1.
    expected = ids[232:][::-1] + ids[8:112][::-1]
    assert inputs["main_seed_player_ids"] == expected[:count]
    assert inputs["qualification_seed_player_ids"] == ids[200:232][::-1]
    assert inputs["qualifier_placeholder_ids"] == [f"Q{i}" for i in range(1, 17)]


def _check_publication(view, binding, q, main, *, week=3):
    evidence = view["edition_evidence"][FEATURE]
    matches, results = evidence["matches"], evidence["results"]
    ids = {mid for group in q + main for mid in group}
    assert ids == {m["match_id"] for m in matches} and len(matches) == len(ids) == 239
    assert len(results) == 240 and all(m["rally_count"] > 0 for m in matches)
    _check_awards(binding, q, main, matches, results)
    ranking = view["state"]["rankings"][-1]
    assert ranking["week"] == {"season_index": 0, "week": week}
    awards = {r["player_id"]: r["main_points"] + r["qualification_points"] for r in results}
    assert {r["player_id"]: r["points"] for r in ranking["rows"] if r["points"]} == awards
    return sum(m["rally_count"] for m in matches)


@pytest.mark.parametrize("count", [16, 32])
def test_w1_large_opening_seeds_all_eight_main_wild_cards(tmp_path, count):
    ids = _roster(896)[:240]
    request = _early(ids, count)
    item, = request.editions
    career = _create(tmp_path, request, players=896)
    original = career.opening["prestart_draws"][FEATURE]
    _prior_field(item, original, ids, count)
    with career.serve(startup_timeout=600) as tour:
        scheduled = _step(tour, "schedule")
        adopted = _step(tour, "adopt-draw")
        assert adopted["original_draw_fingerprint"] == scheduled["prestart_draws"][FEATURE]
        row, = tour.view()["state"]["editions"]
        binding = row["canonical_binding"]
        assert binding["draw_input"] == original["draw_input"] and row["draw"] == original["draw"]
        q = _play(tour, item.source.schedule.qualification)
        assert list(map(len, q)) == [64, 32, 16]
        frozen = tour.view()
    with career.serve(startup_timeout=600) as tour:
        assert tour.view()["saved_head_revision_id"] == frozen["saved_head_revision_id"]
        tour.step("transition", "after-q")
        tour.save()
        main = _play(tour, item.source.schedule.main)
        assert list(map(len, main)) == [64, 32, 16, 8, 4, 2, 1]
        tour.step("confirm-result", "confirm-w1", edition_id=FEATURE)
        tour.save()
        tour.step("transition", "publish-w3")
        published = tour.save()
    rallies = _check_publication(published, binding, q, main)
    with career.serve(startup_timeout=600) as tour:
        cold = tour.view()
        assert cold["saved_head_revision_id"] == published["saved_head_revision_id"]
        assert cold["tour_fingerprint"] == published["tour_fingerprint"]
        assert cold["edition_evidence"] == published["edition_evidence"]
        assert _check_publication(cold, binding, q, main) == rallies
    audit = subprocess.run(invoke("audit", career.database, *career.owner()),
                           check=True, stdout=subprocess.PIPE, text=True)
    proof = json.loads(audit.stdout)
    assert proof["started_at"] == career.root and proof["anchor"] == "not-used"
    assert proof["head"] == published["saved_head_revision_id"] and proof["steps"] == proof["revisions"] == 15
    print("W1 seed count", count, "Q 112 Main 127 results 240 rallies", rallies, "Replay 15", flush=True)
