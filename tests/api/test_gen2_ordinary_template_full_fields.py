"""Full binary Q sections with synthetic Main capacities, schedules and awards."""
from itertools import groupby
import json
import os
import subprocess
from time import perf_counter

import pytest

from tests.api.test_gen2_ordinary_template_package import EVENT, _create, _entry, _inspect, _play, binding
from tests.api.test_gen2_ordinary_template_wild_cards import OPEN32, _positions, _reviewed
from tests.support.gen2_http import invoke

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
    request = _reviewed(
        shape,
        main=_with_reserve(direct + 1, main_wc),
        qualification=_with_reserve(sections * width - q_wc + 1, q_wc, qualification=True),
        count=q_wc,
    )
    if sections * width != 192:
        return request
    # Extra size probe, outside the nine modern pilot shapes. Spread seven
    # Main rounds across two weeks and rebind before native preview.
    item, = request.editions
    plan = item.source.schedule
    tail = tuple(pos.model_copy(update={
        "week": pos.week.model_copy(update={"week": 11}), "slot": i,
    }) for i, pos in enumerate(plan.main[4:], 1))
    updated = plan.model_copy(update={"main": plan.main[:4] + tail})
    source = item.source.model_copy(update={"schedule": updated})
    bound = item.model_copy(update={"source": source, "binding": binding(item.components, source.witness)})
    return request.model_copy(update={"editions": (bound,)})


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
    assert len(draw["main"]["slots"]) == shape[-2]
    assert len(draw["main"]["bye_slot_indexes"]) == shape[-2] - size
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


def _check_awards(binding, q, main, matches, results):
    # All stages below use only the synthetic table. An unplayed BYE alone
    # never earns a higher award. Check every player, including qualifiers.
    winners = {m["match_id"]: m["winner_player_id"] for m in matches}
    inputs = binding["draw_input"]
    qualified = {winners[mid] for mid in q[-1]}
    accepted = set(inputs["direct_main_player_ids"]) | set(inputs.get("wild_card_player_ids", ()))
    assert qualified.isdisjoint(accepted)
    main_points = dict.fromkeys(accepted | qualified, 100 - 10*len(main))
    for stage, group in enumerate(main, 1):
        for mid in group:
            assert winners[mid] in main_points
            main_points[winners[mid]] = 100 - 10*(len(main) - stage)
    q_points = dict.fromkeys(inputs["qualification_player_ids"], 3)
    q_points.update(dict.fromkeys(qualified, 20))
    assert {r["player_id"] for r in results} == main_points.keys() | q_points.keys()
    for row in results:
        pid = row["player_id"]
        assert row["main_points"] == main_points.get(pid, 0)
        assert row["qualification_points"] == q_points.get(pid, 0)


def _published(view, shape, q, main, binding):
    size, _, _, sections, width, *_ = shape
    population = size + sections * (width - 1)
    evidence = view["edition_evidence"][EVENT]
    matches, results = evidence["matches"], evidence["results"]
    ids = {mid for group in q + main for mid in group}
    assert ids == {m["match_id"] for m in matches}
    assert len(ids) == len(matches) == population - 1
    assert all(m["rally_count"] > 0 for m in matches)
    awards = {r["player_id"]: r["main_points"] + r["qualification_points"] for r in results}
    assert len(awards) == len(results) == population
    _check_awards(binding, q, main, matches, results)
    ranking = view["state"]["rankings"][-1]["rows"]
    assert {r["player_id"]: r["points"] for r in ranking if r["points"]} == awards
    return sum(m["rally_count"] for m in matches)


def _play_qualification(tour, shape, q_wc, schedule):
    _entry(tour)
    binding = _draw(tour, shape, q_wc)
    tour.step("transition", "open-q")
    tour.save()
    q = _play(tour, schedule.qualification)
    assert [len(r) for r in q] == [shape[3] * (shape[4] >> n) for n in range(1, len(q)+1)]
    tour.step("transition", "open-main")
    middle = tour.save()
    return binding, q, middle


def _publish_main(tour, schedule, shape):
    main = []
    for week, rounds in groupby(schedule.main, key=lambda p: p.week.week):
        if main:
            tour.step("transition", f"open-w{week}")
            tour.save()
        main.extend(_play(tour, rounds))
    counts = [shape[-2] >> n for n in range(1, len(main)+1)]
    counts[0] -= shape[-2] - shape[0]
    assert [len(r) for r in main] == counts
    tour.step("confirm-result", "confirm-open", edition_id=EVENT)
    tour.save()
    tour.step("transition", "publish-open")
    published = tour.save()
    return main, published


def _replay_publication(career, shape, published):
    started = perf_counter()
    print("W52 capacity root replay started", flush=True)
    if shape[3] * shape[4] == 192 and os.environ.get("SQUASH_ATP_MEASURE_Q192_REPLAY") == "1":
        # Separate timing probe with the existing long-season audit budget.
        # The default test retains its 120 s process deadline.
        measurement = subprocess.run(
            invoke("audit", career.database, *career.owner()), check=True, capture_output=True, text=True, timeout=600,
        )
        audit = json.loads(measurement.stdout)
        assert audit["anchor"] == "not-used" and audit["started_at"] == career.root
        elapsed = perf_counter() - started
        print(f"W52 Q192 replay diagnostic elapsed={elapsed:.3f}s over_120s={int(elapsed > 120)}", flush=True)
    else:
        audit = career.audit()
    assert audit["head"] == published["saved_head_revision_id"]
    print(f"W52 capacity root replay elapsed={perf_counter()-started:.3f}s", flush=True)


@pytest.mark.parametrize(("shape", "q_wc", "players"), [
    pytest.param(OPEN32, 2, 96, id="M32-Q16"),
    pytest.param(FULL128, 8, 480, id="M128-Q128"),
    pytest.param((32, 24, 2, 6, 4, 8, 6, 32, 4), 2, 112, id="M32-Q24"),
    pytest.param((48, 40, 4, 4, 4, 16, 4, 64, 4), 2, 128, id="M48-Q16"),
    pytest.param((48, 38, 4, 6, 4, 16, 6, 64, 4), 2, 144, id="M48-Q24"),
    pytest.param((56, 44, 5, 7, 4, 16, 7, 64, 4), 3, 160, id="M56-Q28"),
    pytest.param((96, 72, 8, 16, 2, 32, 16, 128, 2), 4, 240, id="M96-Q32"),
    pytest.param((96, 76, 8, 12, 4, 32, 12, 128, 4), 4, 288, id="M96-Q48"),
    pytest.param((128, 96, 8, 24, 8, 32, 48, 128, 8), 8, 592, id="M128-Q192"),
])
def test_reviewed_full_field_real_matches_and_publication(tmp_path, shape, q_wc, players):
    request = _selected(shape, q_wc)
    schedule = request.editions[0].source.schedule
    career = _create(tmp_path, request, players=players)
    with career.serve() as tour:
        binding, q, middle = _play_qualification(tour, shape, q_wc, schedule)
    with career.serve() as tour:
        assert tour.view()["saved_head_revision_id"] == middle["saved_head_revision_id"]
        main, published = _publish_main(tour, schedule, shape)
    rallies = _published(published, shape, q, main, binding)
    matches = sum(map(len, q + main))
    print(f"W52 capacity publication verified matches={matches} rallies={rallies}", flush=True)
    _inspect(career, career.source, request, published, binding)
    _replay_publication(career, shape, published)
    print(f"W52 M{shape[0]} Q{shape[3]*shape[4]} matches={matches} rallies={rallies} replay=1")
