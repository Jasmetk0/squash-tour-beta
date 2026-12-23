"""Larger full binary fields, with strictly synthetic schedules and awards."""
from collections import Counter

import pytest

from tests.api.test_gen2_ordinary_template_package import EVENT, _create, _entry, _inspect, _play
from tests.api.test_gen2_ordinary_template_wild_cards import OPEN32, _positions, _reviewed

pytestmark = pytest.mark.smoke

# Main, direct, WC, sections, players per section, Main/Q seeds, capacities.
FULL128 = (128, 104, 8, 16, 8, 32, 32, 128, 8)


def _with_reserve(first, count, *, qualification=False):
    # The first nominee already has direct acceptance. An explicit reserve
    # fills the released position, just as in the smaller v7 fixture.
    nominees = (1, *range(first, first + count - 1))
    return _positions(nominees, (first + count - 1,), (1,) if qualification else ())


def _selected(shape, q_wc):
    _, direct, main_wc, sections, width, *_ = shape
    return _reviewed(
        shape,
        main=_with_reserve(direct + 1, main_wc),
        qualification=_with_reserve(sections * width - q_wc + 1, q_wc, qualification=True),
        count=q_wc,
    )


def _allocation(authority, n):
    assert authority["slots"][0]["source"] == "reserve_wc"
    players = {slot["active_player_id"] for slot in authority["slots"]}
    assert len(players) == n and None not in players
    return players


def _draw(tour, shape, q_wc):
    size, direct, main_wc, sections, width, ms, qs, *_ = shape
    due = tour.view()["pending_auto_entry"]
    assert due["stage"] == "draw"
    receipt = tour.step("resolve-live-entry", due["command_id"], data=due["data"])
    assert receipt["entry"]["outcome"] == "drawn"
    main = _allocation(receipt["initial_wild_card_authority"], main_wc)
    qual = _allocation(receipt["initial_qualification_wild_card_authority"], q_wc)
    assert not main & qual
    draw = receipt["draw"]
    assert len(draw["main"]["slots"]) == size and not draw["main"]["bye_slot_indexes"]
    assert len(draw["qualification_sections"]) == sections
    assert sum(s.get("seed_number") is not None for s in draw["main"]["slots"]) == ms
    for part in draw["qualification_sections"]:
        assert len(part["slots"]) == width and not part["bye_slot_indexes"]
        assert sum(s.get("seed_number") is not None for s in part["slots"]) == qs // sections
    row, = tour.save()["state"]["editions"]
    binding = row["canonical_binding"]
    inputs = binding["draw_input"]
    assert inputs["schema_version"] == "tournament_draw_input_authority.v13"
    assert len(inputs["direct_main_player_ids"]) == direct
    assert set(inputs["wild_card_player_ids"]) == main
    assert set(inputs["qualification_wild_card_player_ids"]) == qual
    return binding


def _published(view, shape, played):
    size, _, _, sections, width, *_ = shape
    population = size + sections * (width - 1)
    evidence = view["edition_evidence"][EVENT]
    matches, results = evidence["matches"], evidence["results"]
    ids = {mid for group in played for mid in group}
    assert ids == {m["match_id"] for m in matches}
    assert len(ids) == len(matches) == population - 1
    assert all(m["rally_count"] > 0 for m in matches)
    awards = {r["player_id"]: r["main_points"] + r["qualification_points"] for r in results}
    assert len(awards) == len(results) == population
    # Full binary fields have no BYE adjustments. Count actual finishing
    # places at each stage using only this fixture's synthetic award ladder.
    main = Counter({100: 1, 0: population - size})
    for n in range(1, size.bit_length()):
        main[100 - 10*n] = 2 ** (n - 1)
    assert Counter(r["main_points"] for r in results) == main
    assert Counter(r["qualification_points"] for r in results) == {
        20: sections, 3: sections * (width - 1), 0: size - sections,
    }
    ranking = view["state"]["rankings"][-1]["rows"]
    assert {r["player_id"]: r["points"] for r in ranking if r["points"]} == awards
    return sum(m["rally_count"] for m in matches)


@pytest.mark.parametrize(("shape", "q_wc", "players"), [
    pytest.param(OPEN32, 2, 96, id="M32-Q16"),
    pytest.param(FULL128, 8, 480, id="M128-Q128"),
])
def test_reviewed_full_field_real_matches_and_publication(tmp_path, shape, q_wc, players):
    request = _selected(shape, q_wc)
    schedule = request.editions[0].source.schedule
    career = _create(tmp_path, request, players=players)
    with career.serve() as tour:
        _entry(tour)
        binding = _draw(tour, shape, q_wc)
        tour.step("transition", "open-q")
        tour.save()
        q = _play(tour, schedule.qualification)
        assert [len(r) for r in q] == [shape[3] * (shape[4] >> n) for n in range(1, len(q)+1)]
        tour.step("transition", "open-main")
        middle = tour.save()
    with career.serve() as tour:
        assert tour.view()["saved_head_revision_id"] == middle["saved_head_revision_id"]
        main = _play(tour, schedule.main)
        assert [len(r) for r in main] == [shape[0] >> n for n in range(1, len(main)+1)]
        tour.step("confirm-result", "confirm-open", edition_id=EVENT)
        tour.save()
        tour.step("transition", "publish-open")
        published = tour.save()
    rallies = _published(published, shape, q + main)
    assert career.audit()["head"] == published["saved_head_revision_id"]
    _inspect(career, career.source, request, published, binding)
    matches = sum(map(len, q + main))
    print(f"W52 M{shape[0]} Q{shape[3]*shape[4]} matches={matches} rallies={rallies} replay=1")
