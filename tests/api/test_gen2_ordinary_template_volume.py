"""Verify the native compiler at a full synthetic ATP-sized roster."""
from collections import Counter
from time import perf_counter
from urllib.parse import urlencode

import pytest

from beta_engine.domain.run_packages import CanonicalPackageDocument
from beta_engine.domain.tournaments.knockout_run_schedule import KnockoutRunSchedule
from beta_engine.experiment_gen2.native_creation import _read_edition_document
from beta_engine.experiment_gen2.native_entry_portfolio import CONCRETE_AVAILABILITY
from beta_engine.experiment_gen2.ordinary_template_package import (
    compile_native_template_package, verify_native_template_package,
)
from tests.api.test_gen2_ordinary_template_horizon import HORIZON
from tests.api.test_gen2_ordinary_template_package import SMALL, _create, _request, _selection, _source
from tests.api.test_gen2_ordinary_template_best_n import (
    _assert_best_fifteen_by_edition, _play_segment, _replay_from_root,
)
from tests.domain.test_ordinary_edition_template import award_template
from tests.support.gen2_http import call


def _volume_edition(season, week, lane, offset, award):
    eid = f"synthetic-volume-{season:02}-{week:02}-{lane}"
    source = _source(HORIZON, SMALL, event=eid, season=season, week=week)
    season_week = source.schedule.qualification[0].week
    schedule = KnockoutRunSchedule.on_one_week(
        week=season_week, qualification=(offset+1, offset+2), main=(offset+3, offset+4, offset+5),
    )
    return _selection(source.model_copy(update={"schedule": schedule}), award_template=award)


def _volume_roster():
    first = award_template(SMALL)
    champion, *rest = first.main_awards
    revised = first.model_copy(update={
        "revision": 2, "main_awards": (champion.model_copy(update={"points": 111}), *rest),
    })
    items = (
        _volume_edition(season, week, lane, offset, first if season < 14 else revised)
        for season in range(HORIZON.season_count)
        for week in range(9, 39)
        for lane, offset in enumerate((0, 5), 1)
    )
    return _request(*items, clock=HORIZON)


@pytest.mark.smoke
def test_native_template_compiler_roundtrips_1620_synthetic_editions_over_27_seasons():
    request = _volume_roster()
    package = compile_native_template_package(request)
    decoded = CanonicalPackageDocument.model_validate_json(package.model_dump_json())
    trusted = verify_native_template_package(request, decoded)
    assert package == trusted and len(trusted.entities) == 1_620
    portfolio = _read_edition_document(trusted.entities, HORIZON, trusted.explicit_scope)
    assert Counter(row.week.season_index for row in portfolio.editions) == dict.fromkeys(range(27), 60)
    assert Counter(row.point_table["champion"] for row in portfolio.editions) == {100: 840, 111: 780}
    slots = set()
    for spec in portfolio.editions:
        schedule = spec.schedule()
        positions = {(p.week.ordinal, p.slot) for p in (*schedule.qualification, *schedule.main)}
        assert len(positions) == 5 and not positions.intersection(slots)
        slots.update(positions)
    assert len(slots) == 8_100
    print("W52 synthetic volume seasons=27 compiled_and_read_editions=1620 "
          "format_versions=1 award_versions=2 disjoint_round_positions=8100")


def _opening_draw_evidence(view, played, next_pair):
    saved_draws = {row["edition"]["edition_id"] for row in view["state"]["editions"]
                   if row.get("draw") is not None}
    # At W10 the W10 pair already has its scheduled W9 Draw. Only the
    # W9 pair has played and later editions cannot yet carry a Draw.
    assert next_pair <= saved_draws <= played | next_pair
    evidence_by_edition = view["edition_evidence"]
    assert evidence_by_edition.keys() <= played | next_pair
    assert {eid for eid, row in evidence_by_edition.items() if row["matches"]} == played
    return evidence_by_edition


def _published_pair(evidence_by_edition, played, matches):
    published = [{row["player_id"] for row in evidence_by_edition[eid]["results"]} for eid in played]
    shared = len(set.intersection(*published))
    assert shared > 0, "The same-site fixture must exercise shared participants"
    # Both published editions contribute to the same Official snapshot.
    awarded = Counter()
    read_ids = set()
    for eid in played:
        evidence = evidence_by_edition[eid]
        assert len(evidence["matches"]) == 11 and len(evidence["results"]) == 12
        for result in evidence["results"]:
            awarded[result["player_id"]] += result["main_points"] + result["qualification_points"]
        assert all(m["rally_count"] > 0 for m in evidence["matches"])
        read_ids.update(m["match_id"] for m in evidence["matches"])
    assert read_ids == matches
    return shared, awarded


def _ranked_players(view, awarded):
    ranking = view["state"]["rankings"][-1]
    assert ranking["week"] == {"season_index": 0, "week": 10}
    ranked = {row["player_id"]: row for row in ranking["rows"] if row["points"] > 0}
    retired = {r["player_id"] for r in view["players"] if r["status"] == "retired"}
    assert {pid: row["points"] for pid, row in ranked.items()} == {
        pid: points for pid, points in awarded.items() if pid not in retired
    }
    return ranked


def _check_counted_results(ranked, played, evidence_by_edition):
    for pid in ranked:
        expected_results = {
            eid: r["main_points"] + r["qualification_points"]
            for eid in played for r in evidence_by_edition[eid]["results"] if r["player_id"] == pid
        }
        counted = ranked[pid]["counted_results"]
        assert len(counted) == len(expected_results)
        assert {
            r["edition_id"]: r["main_points"] + r["qualification_points"] for r in counted
        } == expected_results


def _past_entry_lists(tour, request, view, played):
    """Reconcile every historical Entry list with its scheduled ID, date and Saved head."""
    portfolio = view["entry_portfolio"]
    assert portfolio["past_editions"] == len(played)
    weeks = {item.source.edition_id: item.source.schedule.main[-1].week for item in request.editions
             if item.source.edition_id in played}
    assert weeks.keys() == played
    expected = sorted(weeks, key=lambda eid: (weeks[eid].ordinal, eid), reverse=True)
    params = {"expected_revision_id": view["saved_head_revision_id"], "limit": 50}
    pages = []
    for offset in range(0, len(expected), 50):
        page = call("GET", tour.url + "/entry-lists?" + urlencode(params), 200)
        assert page["schema_version"] == "gen2_entry_lists.v1"
        for key in ("run_id", "branch_id", "saved_head_revision_id"):
            assert page[key] == view[key]
        assert page["season_index"] is None
        assert page["offset"] == offset and page["total_count"] == len(expected)
        assert [row["edition_id"] for row in page["editions"]] == expected[offset:offset + 50]
        for row in page["editions"]:
            assert set(row) == {"edition_id", "name", "season_index", "week", "main", "qualification", "draw_outcome"}
            week = weeks[row["edition_id"]]
            assert row["draw_outcome"] == "drawn"
            assert (row["season_index"], row["week"]) == (week.season_index, week.week)
        cursor = page["next_before_edition_id"]
        if offset + 50 < len(expected):
            assert cursor == expected[offset + 49]
            params["before_edition_id"] = cursor
        else:
            assert cursor is None
        pages.append(page)
    return pages


def _assert_entry_conflict(url, query, message):
    response = call("GET", url + "?" + urlencode(query), 409)
    assert response == {"detail": {"code": "calendar_tour_conflict", "message": message}}


def _check_season_boundary(tour, career, request, view, played):
    assert (view["run_id"], view["branch_id"]) == (career.run, career.source)
    assert view["entry_portfolio"]["edition_lists"] == []
    pages = _past_entry_lists(tour, request, view, played)
    assert [len(page["editions"]) for page in pages] == [50, 10]

    # A real cursor for page two cannot be used with an older Saved revision.
    url = tour.url + "/entry-lists"
    cursor = pages[0]["next_before_edition_id"]
    stale = {"expected_revision_id": career.root, "before_edition_id": cursor, "limit": 50}
    _assert_entry_conflict(url, stale, "Entry lists require the current Saved revision")

    # The next scheduled edition is still unannounced at S2 W1.
    upcoming = request.editions[60].source.edition_id
    current = {"expected_revision_id": view["saved_head_revision_id"]}
    _assert_entry_conflict(url, {**current, "before_edition_id": upcoming},
                           "Entry list cursor is outside these past Editions")
    _assert_entry_conflict(f"{url}/{upcoming}", current, "This Edition has no published Entry list")


def _check_entry_window(tour, request, view, played, next_pair):
    allowed = {e.source.edition_id for e in request.editions
               if e.source.schedule.qualification[0].week.ordinal - 7 <= 9}
    entry_lists = view["entry_portfolio"]["edition_lists"]
    _past_entry_lists(tour, request, view, played)
    assert played <= allowed and len(entry_lists) == len(allowed - played)
    assert {e["edition_id"] for e in entry_lists} == allowed - played
    assert {e["edition_id"] for e in entry_lists if e["draw_outcome"] == "drawn"} == next_pair
    assert all(e["draw_outcome"] is None for e in entry_lists if e["edition_id"] not in next_pair)


@pytest.mark.smoke
def test_full_volume_native_career_plays_the_first_pair_of_template_editions(tmp_path):
    request = _volume_roster().model_copy(update={"availability_policy": CONCRETE_AVAILABILITY})
    career = _create(tmp_path, request, players=96)
    assert career.opening["calendar"] == HORIZON.to_metadata()
    compiled = career.opening["edition_package"]["editions"]
    assert [row["edition_id"] for row in compiled] == [e.source.edition_id for e in request.editions]
    assert len(compiled) == 1_620
    print("W52 full-volume parentless root opened with 1620 editions", flush=True)

    midpoint = _play_segment(career, request, 1, 9, career.root)
    assert not midpoint["matches"]
    final = _play_segment(career, request, 9, 10, midpoint["saved_head_revision_id"])
    matches = set(final["matches"])
    assert len(matches) == len(final["matches"]) == 22

    with career.serve() as tour:
        view = tour.view()
        assert view["saved_head_revision_id"] == final["saved_head_revision_id"]
        assert view["tour_fingerprint"] == final["tour_fingerprint"]
        played = {e.source.edition_id for e in request.editions[:2]}
        next_pair = {e.source.edition_id for e in request.editions[2:4]}
        evidence_by_edition = _opening_draw_evidence(view, played, next_pair)
        shared, awarded = _published_pair(evidence_by_edition, played, matches)
        ranked = _ranked_players(view, awarded)
        _check_counted_results(ranked, played, evidence_by_edition)
        _check_entry_window(tour, request, view, played, next_pair)
    print(f"W52 full-volume opening played_editions=2 matches=22 shared_participants={shared} "
          "saved_selection=1620", flush=True)
    _replay_from_root(career, final)
    print("W52 full-volume opening replay=1", flush=True)
    _verify_full_volume_fork(career, request, midpoint, final, view, played)


def _verify_full_volume_fork(career, request, midpoint, final, original_view, played):
    branch = "full-volume-recovery"
    career.fork(branch=branch, revision="full-volume-fork-root")
    with career.serve(branch=branch) as tour:
        receipt = tour.restore(midpoint["saved_head_revision_id"])
    restored_head = receipt["saved_revision"]["revision_id"]
    with career.serve(branch=branch) as tour:
        restored = tour.view()
        assert restored["saved_head_revision_id"] == restored_head
        assert restored["tour_fingerprint"] == midpoint["tour_fingerprint"]
        assert not any(e["matches"] for e in restored["edition_evidence"].values())

    resumed = _play_segment(career, request, 9, 10, restored_head, branch=branch)
    assert resumed["matches"] == final["matches"]
    with career.serve(branch=branch) as tour:
        replayed = tour.view()
        assert (replayed["run_id"], replayed["branch_id"]) == (career.run, branch)
        assert replayed["saved_head_revision_id"] == resumed["saved_head_revision_id"]
        # The W10 Draws were committed on the new lineage. Compare the exact
        # previously committed W9 results and the resulting Official ranking.
        assert {eid: replayed["edition_evidence"][eid] for eid in played} == {
            eid: original_view["edition_evidence"][eid] for eid in played
        }
        assert replayed["state"]["rankings"][-1] == original_view["state"]["rankings"][-1]
        next_pair = {e.source.edition_id for e in request.editions[2:4]}
        _check_entry_window(tour, request, replayed, played, next_pair)
    _replay_from_root(career, resumed, branch=branch)
    with career.serve() as tour:
        assert tour.view()["saved_head_revision_id"] == final["saved_head_revision_id"]
    print("W52 full-volume fork restored W9 and resumed identical matches and ranking; root replay=1", flush=True)


@pytest.mark.smoke
def test_full_volume_cold_read_scaling_during_native_w52_play(tmp_path):
    """Measure cold reads before play and after two and ten completed Editions."""
    request = _volume_roster().model_copy(update={"availability_policy": CONCRETE_AVAILABILITY})
    career = _create(tmp_path, request, players=96)
    assert len(career.opening["edition_package"]["editions"]) == 1_620

    def inspect_saved_week(expected_head, completed, week):
        started = perf_counter()
        with career.serve(startup_timeout=120) as tour:
            ready = perf_counter() - started
            read_started = perf_counter()
            view = tour.view()
            read = perf_counter() - read_started
            assert view["saved_head_revision_id"] == expected_head
            ranking = view["state"]["rankings"][-1]
            assert ranking["week"] == {"season_index": 0, "week": week}
            assert {eid for eid, row in view["edition_evidence"].items() if row["matches"]} == completed
        print(f"W52 full-volume cold diagnostic week={week} completed={len(completed)} "
              f"startup={ready:.3f}s first_tour_read={read:.3f}s", flush=True)
        return view

    inspect_saved_week(career.root, set(), 1)
    first = _play_segment(career, request, 1, 10, career.root)
    assert len(first["matches"]) == 22
    first_ids = {item.source.edition_id for item in request.editions[:2]}
    inspect_saved_week(first["saved_head_revision_id"], first_ids, 10)
    latest = _play_segment(career, request, 10, 14, first["saved_head_revision_id"])
    matches = set(first["matches"]) | set(latest["matches"])
    assert len(latest["matches"]) == 88 and len(matches) == 110

    played = request.editions[:10]
    final = inspect_saved_week(latest["saved_head_revision_id"], {item.source.edition_id for item in played}, 14)
    weeks = tuple((item.source.schedule.main[-1].week.ordinal + 1, item) for item in played)
    _assert_best_fifteen_by_edition(final, weeks, matches, clock=HORIZON, target=13)


@pytest.fixture(scope="module")
def completed_full_volume_season(tmp_path_factory):
    request = _volume_roster().model_copy(update={"availability_policy": CONCRETE_AVAILABILITY})
    directory = tmp_path_factory.mktemp("native-1620-first-season")
    career = _create(directory, request, players=96)
    assert len(career.opening["edition_package"]["editions"]) == 1_620
    matches, head = set(), career.root
    for start, end, expected in ((1, 21, 264), (21, 39, 396), (39, 53, 0)):
        result = _play_segment(career, request, start, end, head)
        assert len(result["matches"]) == expected
        assert not matches.intersection(result["matches"])
        matches.update(result["matches"])
        head = result["saved_head_revision_id"]
        print(f"W52 full-volume segment end={end} total_matches={len(matches)}", flush=True)
    assert len(matches) == 660
    return career, request, result, matches


@pytest.mark.smoke
def test_full_volume_native_calendar_completes_the_first_w52_season(completed_full_volume_season):
    career, request, result, matches = completed_full_volume_season
    first_year = request.editions[:60]
    season_schedule = tuple((item.source.schedule.main[-1].week.ordinal + 1, item) for item in first_year)
    first_year_ids = {item.source.edition_id for item in first_year}
    started = perf_counter()
    with career.serve(startup_timeout=120) as tour:
        print(f"W52 full-volume S2W1 server ready elapsed={perf_counter()-started:.3f}s", flush=True)
        started = perf_counter()
        view = tour.view()
        print(f"W52 full-volume S2W1 first Calendar Tour read elapsed={perf_counter()-started:.3f}s", flush=True)
        assert view["saved_head_revision_id"] == result["saved_head_revision_id"]
        assert view["tour_fingerprint"] == result["tour_fingerprint"]
        assert view["edition_evidence"].keys() == first_year_ids
        cut, _ = _assert_best_fifteen_by_edition(view, season_schedule, matches, clock=HORIZON, target=52)
        assert cut > 0
        _check_season_boundary(tour, career, request, view, first_year_ids)
        future_rows = [row for row in view["state"]["editions"] if row["edition"]["edition_id"] not in first_year_ids]
        future = {row["edition"]["edition_id"]: row for row in future_rows}
        assert len(future) == len(future_rows) == 1_560
        assert future.keys() == {item.source.edition_id for item in request.editions[60:]}
        assert all(row.get("canonical_binding") is None for row in future.values())
        assert all(row.get("draw") is None for row in future.values())
        last = future[request.editions[-1].source.edition_id]["edition"]
        assert last["week"]["season_index"] == 26 and last["point_table"]["champion"] == 111
    print(f"W52 full-volume season completed_editions=60 matches=660 players_over_Best15={cut} "
          "future_editions=1560 reached=S2W1 cold_ranking=verified", flush=True)


@pytest.mark.smoke
def test_full_volume_native_calendar_replays_the_first_w52_season(completed_full_volume_season):
    career, _, result, _ = completed_full_volume_season
    audit_started = perf_counter()
    print("W52 full-volume season anchor-free replay started", flush=True)
    _replay_from_root(career, result, timeout=1_200)
    print(f"W52 full-volume season anchor-free replay verified "
          f"elapsed={perf_counter()-audit_started:.3f}s", flush=True)
