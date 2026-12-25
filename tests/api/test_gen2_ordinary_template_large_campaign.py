"""Eight generated large-field editions played in one native W52 career."""
from collections import defaultdict
import json
from time import perf_counter

import pytest

from beta_engine.experiment_gen2.native_entry_portfolio import CONCRETE_AVAILABILITY
from beta_engine.experiment_gen2.ordinary_template_package import NativeNominationReview
from beta_engine.domain.rankings.calendar_official import CalendarOfficialRankingSnapshot
from tests.api.test_gen2_ordinary_template_best_n import (
    _assert_best_fifteen, _entry_for_week, _play_segment, _replay_from_root,
)
from tests.api.test_gen2_ordinary_template_full_fields import FULL128, _with_reserve
from tests.api.test_gen2_ordinary_template_package import (
    PADDED, _create, _request, _selection, _source, award_template, format_template,
)
from tests.api.test_gen2_ordinary_template_two_seasons import HORIZON

pytestmark = pytest.mark.smoke
LARGE_Q = (128, 96, 8, 24, 8, 32, 48, 128, 8)


def _large(season, number, week, shape):
    _, direct, main_wc, sections, width, *_ = shape
    source = _source(HORIZON, shape, event=f"synthetic-large-{season}-{number}", season=season, week=week)
    if week == 50:
        # Keep the first four Main rounds in W51 and finish in W52.
        plan = source.schedule
        final_week = plan.main[-1].week.model_copy(update={"week": 52})
        tail = tuple(pos.model_copy(update={"week": final_week, "slot": i})
                     for i, pos in enumerate(plan.main[4:], 1))
        source = source.model_copy(update={"schedule": plan.model_copy(update={"main": plan.main[:4] + tail})})
    fmt = format_template(shape, template_id=f"synthetic:large-{sections}", qualification_wild_cards=8)
    award = award_template(shape, distinct=True).model_copy(update={"template_id": "synthetic:large-awards"})
    if season == 1:
        champion, *rest = award.main_awards
        award = award.model_copy(update={
            "revision": 2, "main_awards": (champion.model_copy(update={"points": 111}), *rest),
        })
    item = _selection(source, shape, format_template=fmt, award_template=award)
    review = NativeNominationReview(
        main=_with_reserve(direct + 1, main_wc),
        qualification=_with_reserve(sections * width - 7, 8, qualification=True),
    )
    return item.model_copy(update={"nominations": review})


def _campaign():
    items = []
    for season in range(2):
        for number, week in enumerate((9 if season == 0 else 4, 20, 33, 50), 1):
            shape = LARGE_Q if (season, number) == (1, 4) else FULL128
            items.append(_large(season, number, week, shape))
        source = _source(HORIZON, PADDED, event=f"synthetic-padded-{season}", season=season, week=15)
        items.append(_selection(source, PADDED))
    ordered = tuple(sorted(items, key=lambda item: item.source.edition_id))
    return _request(*ordered, clock=HORIZON).model_copy(update={"availability_policy": CONCRETE_AVAILABILITY})


def _at(record):
    return record["week"]["season_index"], record["week"]["week"], record["slot"]


def _planned(position):
    return position.week.season_index, position.week.week, position.slot


def _players(matches):
    return {match[key] for match in matches for key in ("player_a_id", "player_b_id")}


def _verify_awards(item, evidence):
    fmt = item.components.format_template
    award = item.components.award_template
    plan = item.source.schedule
    by_round = defaultdict(list)
    for match in evidence["matches"]:
        assert match["rally_count"] > 0
        by_round[_at(match)].append(match)
    assert set(by_round) == {_planned(pos) for pos in (*plan.qualification, *plan.main)}
    main = _main_points(plan, award, by_round)
    qualification, qualifiers, qualifier_points = _qualification_points(plan, award, by_round)
    assert main.keys() & qualification.keys() == set()
    assert qualifiers <= main.keys()
    assert len(qualifiers) == len(fmt.qualification_sections)
    qualification.update(dict.fromkeys(qualifiers, qualifier_points))
    expected = {pid: (main.get(pid, 0), qualification.get(pid, 0)) for pid in main.keys() | qualification.keys()}
    rows = evidence["results"]
    assert len(rows) == len(expected) == fmt.main_entrants + sum(fmt.qualification_sections) - len(qualifiers)
    assert len(evidence["matches"]) == len(expected) - 1
    assert {row["player_id"]: (row["main_points"], row["qualification_points"]) for row in rows} == expected
    return expected


def _main_points(plan, award, by_round):
    main = {}
    points = tuple(reversed(award.main_awards))
    for n, pos in enumerate(plan.main, 1):
        matches = by_round[_planned(pos)]
        main.update((pid, main.get(pid, points[0].points)) for pid in _players(matches))
        main.update((match["winner_player_id"], points[n].points) for match in matches)
    return main


def _qualification_points(plan, award, by_round):
    qualification = {}
    q_points = {row.stage: row.points for row in award.qualification_awards}
    for n, pos in enumerate(plan.qualification, 1):
        for match in by_round[_planned(pos)]:
            winner = match["winner_player_id"]
            loser, = _players((match,)) - {winner}
            assert loser not in qualification
            qualification[loser] = q_points[f"round_{n}_loss"]
    qualifiers = {match["winner_player_id"] for match in by_round[_planned(plan.qualification[-1])]}
    return qualification, qualifiers, q_points["qualifier"]


def _record_active_awards(expected, awards, edition_id, end, position):
    if position - (end + 1) >= 52:
        return
    for player_id, score in awards.items():
        expected[player_id][edition_id] = (end, score)


def _expected_points(items, evidence, position, matches):
    read_matches, expected = set(), defaultdict(dict)
    for item in items:
        eid, end = item.source.edition_id, item.source.schedule.main[-1].week.ordinal
        current = evidence[eid]
        ids = {match["match_id"] for match in current["matches"]}
        assert len(ids) == len(current["matches"]) and ids.isdisjoint(read_matches)
        read_matches.update(ids)
        awards = _verify_awards(item, current)
        _record_active_awards(expected, awards, eid, end, position)
    assert read_matches == matches
    return expected


def _check_ranked_points(ranking, expected):
    for row in ranking["rows"]:
        counted = {}
        for result in row["counted_results"]:
            end = HORIZON.ordinal(result["completed_week"]["season_index"], result["completed_week"]["week"])
            first = result["first_publication_week"]
            assert HORIZON.ordinal(first["season_index"], first["week"]) == end + 1
            assert result["validity_weeks"] == 52
            assert result["edition_id"] not in counted
            counted[result["edition_id"]] = (end, (result["main_points"], result["qualification_points"]))
        assert counted == expected.get(row["player_id"], {})
        assert row["points"] == sum(sum(score) for _, score in counted.values())


def _check_saved_points(view, items, matches, position):
    ranking = view["state"]["rankings"][-1]
    assert ranking["week"] == {"season_index": position // 52, "week": position % 52 + 1}
    evidence = view["edition_evidence"]
    assert evidence.keys() == {item.source.edition_id for item in items}
    expected = _expected_points(items, evidence, position, matches)
    retired = {row["player_id"] for row in view["players"] if row["status"] == "retired"}
    positive = {row["player_id"] for row in ranking["rows"] if row["points"] > 0}
    assert positive == expected.keys() - retired
    _check_ranked_points(ranking, expected)


def _check_publication(career, items, played, matches, position):
    started = perf_counter()
    with career.serve(startup_timeout=120) as tour:
        view = tour.view()
    assert view["saved_head_revision_id"] == played["saved_head_revision_id"]
    assert view["tour_fingerprint"] == played["tour_fingerprint"]
    _check_saved_points(view, items, matches, position)
    ranking = CalendarOfficialRankingSnapshot.model_validate_json(json.dumps(view["state"]["rankings"][-1]))
    evidence = view["edition_evidence"].values()
    rallies = sum(m["rally_count"] for item in evidence for m in item["matches"])
    print(f"W52 large-field S{position//52+1}W{position%52+1} cold tournament/ranking check "
          f"editions={len(items)} matches={len(matches)} rallies={rallies} "
          f"elapsed={perf_counter()-started:.3f}s", flush=True)
    return dict(ranking=ranking.fingerprint, editions=len(items), matches=len(matches), rallies=rallies,
                result_rows=sum(len(item["results"]) for item in evidence))


def _before_rollover(result, edition_id):
    applications = result["prior_season_main_applications"][edition_id]
    assert applications["51"] > 0
    references = result["prior_season_refs"][edition_id]
    assert set(references) == {"52"}
    return references["52"]


def test_native_w52_entry_opens_before_its_signed_ranking_and_uses_it_after_rollover(tmp_path):
    last = _entry_for_week(HORIZON, 0, 0, 52)
    early = _entry_for_week(HORIZON, 1, 1, 4)
    request = _request(last, early, clock=HORIZON)
    career = _create(tmp_path, request)
    first = _play_segment(career, request, 1, 53, career.root)
    assert len(first["matches"]) == 11
    eid = early.source.edition_id
    ranking = _before_rollover(first, eid)
    with career.serve() as tour:
        view = tour.view()
        assert view["saved_head_revision_id"] == first["saved_head_revision_id"]
        latest = CalendarOfficialRankingSnapshot.model_validate_json(json.dumps(view["state"]["rankings"][-1]))
        assert (latest.week.season_index, latest.week.week) == (1, 1)
        _check_saved_points(view, (last,), set(first["matches"]), 52)
        assert any(row.points > 0 for row in latest.rows) and latest.fingerprint != ranking

    second = _play_segment(career, request, 53, 57, first["saved_head_revision_id"])
    assert second["draw_rankings"][eid] == ranking
    matches = set(first["matches"]) | set(second["matches"])
    assert len(second["matches"]) == 11 and len(matches) == 22
    with career.serve() as tour:
        view = tour.view()
        assert view["saved_head_revision_id"] == second["saved_head_revision_id"]
        _assert_best_fifteen(view, {52: last, 56: early}, matches, clock=HORIZON, target=56)
    _replay_from_root(career, second)
    print("W52 rollover Main applications=W51 binding publication=W52 used_at=S2W3 "
          "native_matches=22 cold_ranking=verified root_replay=1", flush=True)


def _play_first_large_season(directory):
    request = _campaign()
    first = tuple(item for item in request.editions if item.source.schedule.main[-1].week.season_index == 0)
    second = tuple(item for item in request.editions if item.source.schedule.main[-1].week.season_index == 1)
    assert len(first) == len(second) == 5
    assert first[0].components.format_template == second[0].components.format_template
    assert first[0].binding.schedule.schedule_fingerprint != second[0].binding.schedule.schedule_fingerprint
    career = _create(directory, request, players=592)
    opening = _play_segment(career, request, 1, 26, career.root)
    later = _play_segment(career, request, 26, 53, opening["saved_head_revision_id"])
    matches = set(opening["matches"]) | set(later["matches"])
    assert len(opening["matches"]) == 487 and len(later["matches"]) == 478 and len(matches) == 965
    print("W52 large-field campaign reached linear_week=53 matches=965", flush=True)
    return career, request, later, matches, first, second[0].source.edition_id


@pytest.fixture(scope="module")
def confirmed_first_large_season(tmp_path_factory):
    return _play_first_large_season(tmp_path_factory.mktemp("template-large-first-season"))


def test_native_w52_four_large_fields_confirm_on_first_season_restart(confirmed_first_large_season):
    career, _, result, matches, first, early = confirmed_first_large_season
    _check_publication(career, first, result, matches, 52)
    _before_rollover(result, early)


def test_native_w52_four_large_fields_replay_the_same_first_season(confirmed_first_large_season):
    career, _, result, _, _, _ = confirmed_first_large_season
    started = perf_counter()
    _replay_from_root(career, result, timeout=1_200)
    print(f"W52 four large fields original root Replay verified elapsed={perf_counter()-started:.3f}s", flush=True)


@pytest.fixture(scope="module")
def played_large_campaign(tmp_path_factory):
    career, request, result, matches, first, early = _play_first_large_season(
        tmp_path_factory.mktemp("template-large-campaign"),
    )
    _check_publication(career, first, result, matches, 52)
    early_ranking = _before_rollover(result, early)
    head = result["saved_head_revision_id"]
    for start, end in ((53, 78), (78, 105)):
        result = _play_segment(career, request, start, end, head)
        assert matches.isdisjoint(result["matches"])
        matches.update(result["matches"])
        head = result["saved_head_revision_id"]
        print(f"W52 large-field campaign reached linear_week={end} matches={len(matches)}", flush=True)
        if start == 53:
            assert result["draw_rankings"][early] == early_ranking
    assert len(matches) == 1986
    return career, request, result, matches


def test_native_w52_eight_large_fields_play_through_two_seasons(played_large_campaign):
    career, request, result, matches = played_large_campaign
    _check_publication(career, request.editions, result, matches, 104)


def test_native_w52_eight_large_fields_replay_from_original_root(played_large_campaign):
    career, _, result, _ = played_large_campaign
    started = perf_counter()
    _replay_from_root(career, result, timeout=1_200)
    print(f"W52 large-field original root Replay verified elapsed={perf_counter()-started:.3f}s", flush=True)
