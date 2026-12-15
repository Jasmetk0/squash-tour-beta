"""Two real closed seasons on fixed Run clocks: archive, both-direction comparison, extension.

Reuses the global-slot preparation (two overlapping Editions in each season, every actual
week and both Season Transitions executed over HTTP/SQLite, real MatchEngine matches,
confirmed results and an explicit Save after every operation). Each Run keeps one fixed
clock: W6, Earth W52, FAX W61 (Season Week 1 = Year Week 37) and W80. Season 2 uses
another point table, so the comparison must show different awards and explicitly flag
the changed point tables. The Saved clock is recorded after every week executed by this
module; the test fails unless both complete seasons and both Season Transitions ran.

W6 is the fast scenario. The W52/W61/W80 variants are long (``long_season`` marker);
CI runs each in its own job by exact node id, never through a ``-k`` substring.
"""

import json

import pytest

from tests.api.test_calendar_global_slots import ready
from tests.api.test_calendar_sporting_horizon_extension import extend, extension
from tests.api.test_calendar_tour_flow import (
    command,
    execute,
    inspect,
    save_tour_and_inspect,
    tour_url,
)
from tests.api.test_saved_revision_history_api import ApiServer

pytestmark = pytest.mark.smoke

TABLES = {0: {"champion": 100, "finalist": 60, "semifinal": 30},
          1: {"champion": 200, "finalist": 120, "semifinal": 60}}


def _assert_same_json(actual, expected, message="Repeated projections differ"):
    # Equality alone would admit True for 1 and False for 0 in nested projections.
    assert actual == expected, message
    assert json.dumps(actual, sort_keys=True, allow_nan=False) == json.dumps(
        expected, sort_keys=True, allow_nan=False
    ), "A repeated read changed the JSON type of a field"


def _read_again(server, saved):
    """Independent HTTP read, including the complete post-Save state and HEAD."""
    view = inspect(server)
    if saved is not None:
        _assert_same_json(view, saved, "Tour changed between post-Save inspections")
    return view


def _record_clock(server, saved, visited):
    """Record the actual Saved position independently of the receipt read."""
    if visited is None:
        return
    view = _read_again(server, saved)
    assert view["saved"], "every step must end in an explicit Save"
    week = view["state"]["week"]
    visited.append((week["season_index"], week["week"]))


def play_season_editions(server, ids, *, saved=None):
    """Two global slots, then confirm both Editions (real matches, explicit Saves)."""
    for index in (1, 2):
        execute(server, command(_read_again(server, saved), "next-slot", name=f"{ids[0]}-slot-{index}"))
        _, saved = save_tour_and_inspect(server)
    for eid in ids:
        execute(server, command(_read_again(server, saved), "confirm-result", name=eid + ":confirm", edition_id=eid))
        _, saved = save_tour_and_inspect(server)
    return saved


def run_to_season_end(server, width, visited=None, *, saved=None):
    for week in range(5, width + 1):
        view = _read_again(server, saved)
        season = view["state"]["week"]["season_index"]
        execute(server, command(view, "transition", name=f"s-{season}-w{week}"))
        _, saved = save_tour_and_inspect(server)
        _record_clock(server, saved, visited)
    view = _read_again(server, saved)
    season = view["state"]["week"]["season_index"]
    execute(server, command(view, "season-transition", name=f"season-end-{season}"))
    _, saved = save_tour_and_inspect(server)
    # Also retain the independent boundary read for diagnostics without a clock list.
    if visited is None:
        _read_again(server, saved)
    else:
        _record_clock(server, saved, visited)
    return saved


def plan_second_season(server, width, visited=None):
    """Keep the original return value for the native archive profiling script."""
    ids, _ = _plan_second_season(server, width, visited, None)
    return ids


def _plan_second_season(server, width, visited, saved):
    ids = ("s2-a", "s2-b")
    for eid in ids:
        view = _read_again(server, saved)
        week = view["state"]["week"]
        assert (week["season_index"], week["week"]) == (1, 1)
        execute(server, command(view, "create-edition", name=eid + ":create", data={
            "schema_version": "calendar_tournament_edition.v2", "simulation_seed": 905,
            "edition_id": eid, "name": eid,
            "week": {**week, "week": 4}, "announcement_week": {**week, "week": 3},
            "start_slot": 1, "main_entrant_count": 4, "ranked": True, "validity_weeks": width,
            "point_table": TABLES[1],
        }))
        _, saved = save_tour_and_inspect(server)
    for target in (2, 3, 4):
        execute(server, command(_read_again(server, saved), "transition", name=f"s2-week-{target}"))
        _, saved = save_tour_and_inspect(server)
        _record_clock(server, saved, visited)
    players = [p["player_id"] for p in _read_again(server, saved)["players"]]
    for i, eid in enumerate(ids):
        execute(server, command(_read_again(server, saved), "submit", name=eid + ":submit", edition_id=eid,
                                data={"player_ids": players[i * 4:i * 4 + 4]}))
        for action in ("approve", "draw"):
            execute(server, command(inspect(server), action, name=eid + ":" + action, edition_id=eid))
        _, saved = save_tour_and_inspect(server)
    return ids, saved


def raw(server, path):
    """GET with the shared acceptance timeout; slow reads must remain visible."""
    from urllib import error, request

    try:
        with request.urlopen(tour_url(server) + path, timeout=120) as response:
            return response.status, json.loads(response.read().decode() or "{}")
    except error.HTTPError as exc:
        return int(exc.code), json.loads(exc.read().decode() or "{}")


def get(server, path):
    code, body = raw(server, path)
    assert code == 200, body
    return body


def without_head(value):
    """The Saved HEAD identifier legitimately changes with each new Save."""
    return {k: v for k, v in value.items() if k != "saved_head_revision_id"}


def _read_at_head(server, path, head):
    """Check the response identity before normalizing a legitimate extension."""
    response = get(server, path)
    assert isinstance(head, str) and head
    assert response["saved_head_revision_id"] == head
    expected = "native_tour_season_archive.v1" if path == "/seasons" else "calendar_tour_season_comparison.v1"
    assert response["schema_version"] == expected
    assert (response["run_id"], response["branch_id"]) == ("run", "branch")
    return response


def closed_season_reads(server, head):
    first = _read_at_head(server, "/seasons/0", head)
    second = _read_at_head(server, "/seasons/1", head)
    forward = _read_at_head(server, "/seasons/1?compare_to=0", head)
    backward = _read_at_head(server, "/seasons/0?compare_to=1", head)
    for single in (first, second):
        assert single["comparison"] is None
        assert single["country_deltas"] == []
    _check_comparison(forward, second, first)
    _check_comparison(backward, first, second)
    return {
        "s0": first["selected"], "s1": second["selected"],
        "s1_vs_0": without_head(forward), "s0_vs_1": without_head(backward),
    }


def tour_fingerprint_free(value):
    """An explicit extension re-signs the Tour clock; sporting values must stay equal."""
    if isinstance(value, dict):
        return {k: tour_fingerprint_free(v) for k, v in value.items() if k != "source_tour_fingerprint"}
    if isinstance(value, list):
        return [tour_fingerprint_free(v) for v in value]
    return value


def _check_rules_and_ranking(archive, width):
    _assert_same_json([s["season_index"] for s in archive["seasons"]], [0, 1])
    first, second = archive["seasons"]
    assert first["rules"]["weeks_per_season"] == second["rules"]["weeks_per_season"] == width
    assert first["overview"]["completed_edition_count"] == second["overview"]["completed_edition_count"] == 2
    for season in (first, second):
        rankings = season["overview"]["rankings"]
        assert rankings["next_season_week_1_fingerprint"] not in (
            None, rankings["week_w_published_fingerprint"])


def _check_country_mirror(forward, backward):
    fw = {r["country_code"]: r for r in forward["countries"]}
    for row in backward["countries"]:
        assert row["presence"] == fw[row["country_code"]]["presence"].replace("selected", "X").replace("comparison", "selected").replace("X", "comparison")
        if row["delta"] is not None:
            assert row["delta"] == {k: -v for k, v in fw[row["country_code"]]["delta"].items()}
    assert any(r["delta"] and r["delta"]["awarded_points"] > 0 for r in forward["countries"])


def _standings(summary, group, field):
    rows = summary[group]
    result = {row[field]: {name: row[name] for name in ("titles", "finals", "awarded_points")} for row in rows}
    assert len(result) == len(rows) > 0, f"Empty or duplicate {field} in {group}"
    return result


def _check_values(actual, expected):
    # JSON booleans must not stand in for a single win, a zero or a delta.
    if expected is None:
        assert actual is None
        return
    assert actual == expected
    assert all(type(value) is int for value in actual.values())
    assert all(type(value) is int for value in expected.values())


def _check_pair(row, selected, comparison):
    _check_values(row["selected"], selected)
    _check_values(row["comparison"], comparison)
    if selected is None:
        assert row["presence"] == "only_comparison"
        _check_values(row["delta"], None)
    elif comparison is None:
        assert row["presence"] == "only_selected"
        _check_values(row["delta"], None)
    else:
        assert row["presence"] == "both"
        _check_values(row["delta"], {k: value - comparison[k] for k, value in selected.items()})


def _check_direction(detail, selected, comparison):
    assert type(selected["season_index"]) is type(comparison["season_index"]) is int
    assert type(detail["selected_season_index"]) is int
    assert type(detail["comparison_season_index"]) is int
    assert detail["selected_season_index"] == selected["season_index"]
    assert detail["comparison_season_index"] == comparison["season_index"]
    assert detail["comparability"]["comparable"] is False
    assert "edition_point_tables_fingerprint" in {d["field"] for d in detail["comparability"]["differences"]}
    # Compare each direction with the independently read single-season summaries.
    # Two projections that drop the same row or both change a value can agree.
    for group, key in (("countries", "country_code"), ("players", "player_id")):
        left = _standings(selected, group, key)
        right = _standings(comparison, group, key)
        rows = detail[group]
        assert len(rows) == len(left.keys() | right.keys())
        assert {row[key] for row in rows} == left.keys() | right.keys()
        for row in rows:
            _check_pair(row, left.get(row[key]), right.get(row[key]))


def _check_single(response, entry):
    assert response["comparison"] is None
    assert response["country_deltas"] == []
    selected = response["selected"]
    assert (selected["run_id"], selected["branch_id"]) == ("run", "branch")
    for key in ("season_index", "season_label", "boundary_command_id", "source_tour_fingerprint"):
        _assert_same_json(selected[key], entry[key])
    _assert_same_json(response["overview"], entry["overview"])
    return selected


def _compact_delta(row):
    # The compact projection treats a missing side as zero. In the detailed
    # comparison the distinction between absent and zero must remain explicit.
    values = {"country_code": row["country_code"]}
    for name in ("titles", "finals", "awarded_points"):
        left = (row["selected"] or {}).get(name, 0)
        right = (row["comparison"] or {}).get(name, 0)
        values[name + "_delta"] = left - right
    return values


def _check_comparison(response, first, second):
    _check_direction(response["detail"], first["selected"], second["selected"])
    _assert_same_json(response["selected"], first["selected"])
    _assert_same_json(response["comparison"], second["selected"])
    _assert_same_json(response["overview"], first["overview"])
    _assert_same_json(response["detail"]["selected_overview"], first["overview"])
    _assert_same_json(response["detail"]["comparison_overview"], second["overview"])
    expected = [_compact_delta(row) for row in response["detail"]["countries"]]
    _assert_same_json(response["country_deltas"], sorted(expected, key=lambda row: row["country_code"]))


def _check_closed_seasons(server, width, head):
    """Check ranking, both point tables, country deltas and both archive directions."""
    archive = _read_at_head(server, "/seasons", head)
    _check_rules_and_ranking(archive, width)
    # Season 2 awards are exactly double (same field, doubled point table).
    first = _read_at_head(server, "/seasons/0", head)
    second = _read_at_head(server, "/seasons/1", head)
    s0 = _check_single(first, archive["seasons"][0])
    s1 = _check_single(second, archive["seasons"][1])
    assert (s0["season_index"], s1["season_index"]) == (0, 1)
    assert sum(p["awarded_points"] for p in s0["players"]) > 0
    assert sum(p["awarded_points"] for p in s1["players"]) == 2 * sum(p["awarded_points"] for p in s0["players"])

    forward = _read_at_head(server, "/seasons/1?compare_to=0", head)
    backward = _read_at_head(server, "/seasons/0?compare_to=1", head)
    _check_comparison(forward, second, first)
    _check_comparison(backward, first, second)
    _check_country_mirror(forward["detail"], backward["detail"])
    before = closed_season_reads(server, head)
    _assert_same_json(before, {
        "s0": s0, "s1": s1,
        "s1_vs_0": without_head(forward), "s0_vs_1": without_head(backward),
    })
    return archive, before


def _check_archive_owner(archive, snapshot, fingerprint):
    assert isinstance(fingerprint, str) and fingerprint
    assert archive["source_tour_fingerprint"] == fingerprint
    pairs = (("s0", "s0_vs_1"), ("s1", "s1_vs_0"))
    for (key, projection), entry in zip(pairs, archive["seasons"], strict=True):
        summary = snapshot[key]
        assert entry["source_tour_fingerprint"] == summary["source_tour_fingerprint"] == fingerprint
        for field in ("season_label", "season_index", "boundary_command_id"):
            _assert_same_json(entry[field], summary[field])
        _assert_same_json(entry["overview"], snapshot[projection]["overview"])


def _only_branch(response):
    assert response["run_id"] == "run"
    _assert_same_json(response["branch_count"], 1)
    branch, = response["branches"]
    assert branch["branch_id"] == "branch"
    return branch


def _check_saved_inspection(view, head, calendar):
    assert view["saved"] is True
    assert (view["run_id"], view["branch_id"]) == ("run", "branch")
    assert view["saved_head_revision_id"] == head
    _assert_same_json(view["run_calendar"], calendar)
    _assert_same_json(view["saved_completed_seasons"], [0, 1])


def _check_review(review, previous):
    assert review["can_save"] is True
    assert review["read_only"] is True and review["save_performed"] is False
    assert review["simulation_started"] is False
    assert _only_branch(review)["saved_head_revision_id"] == previous["saved_head_revision_id"]
    _assert_same_json(review["original_calendar"], previous["run_calendar"])
    _assert_same_json(review["proposed_calendar"], previous["run_calendar"] | {"season_count": 4})


def _extension_head(review, receipt):
    # A command ID can generate the same new revision ID on different input
    # databases. Require its predecessor, reviewed inputs and actual calendar.
    assert receipt["command_id"] == "extend-wide-archive"
    assert receipt["saved"] is True
    assert receipt["simulation_started"] is False
    assert receipt["sporting_execution_unlocked"] is False
    assert receipt["review_fingerprint"] == review["review_fingerprint"]
    _assert_same_json(receipt["previous_calendar"], review["original_calendar"])
    _assert_same_json(receipt["current_calendar"], review["proposed_calendar"])
    branch = _only_branch(receipt)
    prior_head = _only_branch(review)["saved_head_revision_id"]
    assert branch["previous_saved_head_revision_id"] == prior_head
    head = branch["saved_revision_id"]
    assert isinstance(head, str) and head and head != prior_head
    return head


def _check_extension(server, before, previous):
    # Continuing (explicit extension) leaves both closed seasons untouched.
    status, review = extension(server, 4)
    assert status == 200, review
    _check_review(review, previous)
    status, receipt = extend(server, review, "extend-wide-archive")
    assert status == 200, receipt
    head = _extension_head(review, receipt)
    extended = closed_season_reads(server, head)
    _assert_same_json(tour_fingerprint_free(extended), tour_fingerprint_free(before))
    extended_archive = _read_at_head(server, "/seasons", head)
    _assert_same_json([s["season_index"] for s in extended_archive["seasons"]], [0, 1])
    return extended, extended_archive


@pytest.mark.pr_critical
def test_same_extension_id_does_not_prove_the_same_review_or_input():
    calendar = {"season_count": 3, "weeks_per_year": 6}
    proposed = calendar | {"season_count": 4}
    previous = {"saved_head_revision_id": "prior", "run_calendar": calendar}
    branch = {"branch_id": "branch", "previous_saved_head_revision_id": "prior", "saved_revision_id": "new"}
    common = {"run_id": "run", "branch_count": 1, "review_fingerprint": "review", "simulation_started": False}
    review = common | {
        "branches": [{"branch_id": "branch", "saved_head_revision_id": "prior"}],
        "can_save": True, "read_only": True, "save_performed": False,
        "original_calendar": calendar, "proposed_calendar": proposed,
    }
    receipt = common | {
        "command_id": "extend-wide-archive", "sporting_execution_unlocked": False, "saved": True,
        "previous_calendar": calendar, "current_calendar": proposed, "branches": [branch],
    }
    _check_review(review, previous)
    assert _extension_head(review, receipt) == "new"
    with pytest.raises(AssertionError):
        _check_review(review, previous | {"saved_head_revision_id": "other"})
    for change in (
        {"review_fingerprint": "other"}, {"current_calendar": proposed | {"weeks_per_year": 52}},
        {"branches": [branch | {"previous_saved_head_revision_id": "other"}]},
        {"run_id": "other"}, {"command_id": "other"}, {"saved": False}, {"simulation_started": True},
        {"branch_count": True}, {"branch_count": 1.0},
    ):
        with pytest.raises(AssertionError):
            _extension_head(review, receipt | change)


@pytest.mark.pr_critical
@pytest.mark.parametrize("field", ["saved_head_revision_id", "run_id", "branch_id", "schema_version"])
def test_archive_checks_identity_before_ignoring_a_legitimate_head_change(monkeypatch, field):
    body = {"run_id": "run", "branch_id": "branch", "saved_head_revision_id": "head",
            "schema_version": "native_tour_season_archive.v1"}
    monkeypatch.setattr(__name__ + ".get", lambda server, path: body.copy())
    assert _read_at_head(None, "/seasons", "head") == body
    body[field] = "other"
    with pytest.raises(AssertionError):
        _read_at_head(None, "/seasons", "head")


def _check_open_season_rejection(status, error):
    assert status == 409
    assert error["detail"]["code"] == "calendar_tour_conflict"
    assert error["detail"]["message"] == "Season has no signed terminal Season Transition"


@pytest.mark.pr_critical
def test_a_different_conflict_cannot_prove_the_open_season_is_excluded():
    message = "Season has no signed terminal Season Transition"
    detail = {"code": "calendar_tour_conflict", "message": message}
    _check_open_season_rejection(409, {"detail": detail})
    with pytest.raises(AssertionError):
        _check_open_season_rejection(200, {"detail": detail})
    with pytest.raises(AssertionError):
        _check_open_season_rejection(409, {"detail": detail | {"message": "Season is outside this Run horizon"}})


@pytest.mark.pr_critical
def test_reopened_view_must_belong_to_the_same_saved_calendar():
    clock = {"weeks_per_year": 61, "season_count": 4, "season_start_year_week": 37}
    view = {
        "run_id": "run", "branch_id": "branch", "saved": True, "saved_head_revision_id": "head",
        "saved_completed_seasons": [0, 1], "run_calendar": clock,
    }
    _check_saved_inspection(view, "head", clock)
    for damage in (
        {"run_id": "other"}, {"branch_id": "other"}, {"saved": 1}, {"saved_head_revision_id": "other"},
        {"saved_completed_seasons": [False, True]}, {"run_calendar": clock | {"season_start_year_week": 1}},
    ):
        with pytest.raises(AssertionError):
            _check_saved_inspection(view | damage, "head", clock)


@pytest.mark.pr_critical
def test_cold_projection_cannot_change_a_json_type():
    expected = {"rows": [{"titles": 1, "awarded_points": 0}]}
    _assert_same_json({"rows": [{"awarded_points": 0, "titles": 1}]}, expected)
    for change in ({"titles": True}, {"awarded_points": False}, {"titles": 1.0}):
        with pytest.raises(AssertionError, match="JSON type"):
            _assert_same_json({"rows": [expected["rows"][0] | change]}, expected)


@pytest.mark.pr_critical
@pytest.mark.parametrize("missing", ["selected", "comparison"])
def test_absent_is_not_a_zero_in_the_comparison(missing):
    remaining = {"titles": 0, "finals": 0, "awarded_points": 0}
    row = {"selected": remaining, "comparison": remaining, missing: None, "delta": None,
           "presence": "only_comparison" if missing == "selected" else "only_selected"}
    selected, other = row["selected"], row["comparison"]
    _check_pair(row, selected, other)
    for bad in ({missing: remaining}, {"delta": remaining}, {"presence": "both"}):
        with pytest.raises(AssertionError):
            _check_pair(row | bad, selected, other)


@pytest.mark.pr_critical
def test_consistent_but_incomplete_comparisons_cannot_cover_for_each_other():
    value = {"titles": 1, "finals": 1, "awarded_points": 80}
    delta = {k: 0 for k in value}
    entry = {"selected": value, "comparison": value, "delta": delta, "presence": "both"}
    summary = {"season_index": 0}
    detail = {
        "selected_season_index": 0,
        "comparison_season_index": 1,
        "comparability": {"comparable": False, "differences": [{"field": "edition_point_tables_fingerprint"}]},
    }
    fields = (("countries", "country_code"), ("players", "player_id"))
    for group, key in fields:
        summary[group] = [value | {key: identity} for identity in ("A", "B")]
        detail[group] = [entry | {key: identity} for identity in ("A", "B")]
    other = summary | {"season_index": 1}
    _check_direction(detail, summary, other)
    with pytest.raises(AssertionError):
        _check_direction(detail, other, summary)
    with pytest.raises(AssertionError):
        _check_direction(detail, summary | {"season_index": False}, other)
    with pytest.raises(AssertionError):
        _check_direction(detail, summary, other | {"season_index": True})
    for group, key in fields:
        a, b = summary[group]
        with pytest.raises(AssertionError):
            _check_direction(detail, summary | {group: [a | {"titles": True}, b]}, other)
        first, second = detail[group]
        wrong_delta = first | {"delta": delta | {"finals": False}}
        wrong_award = first | {"selected": value | {"awarded_points": 0}}
        for bad in ([first], [first, first], [first, second | {key: "C"}],
                    [wrong_delta, second], [wrong_award, second]):
            with pytest.raises(AssertionError):
                _check_direction(detail | {group: bad}, summary, other)


@pytest.mark.parametrize("width", [
    pytest.param(6, id="w6"),
    pytest.param(52, id="w52", marks=pytest.mark.long_season),
    pytest.param(61, id="w61", marks=pytest.mark.long_season),
    pytest.param(80, id="w80", marks=pytest.mark.long_season),
])
def test_two_closed_seasons_archive_compare_extend_and_restart(tmp_path, width):
    db = f"sqlite:///{tmp_path / 'wide-archive.sqlite'}"
    with ApiServer(database_url=db) as server:
        ready(server, width, seasons=3)
        # ready() plays the opening Week 1 knockout, the Week 2 sporting command,
        # then executes and Saves Week Transitions to Weeks 3 and 4.
        view = inspect(server)
        assert view["saved"] and view["run_calendar"]["weeks_per_year"] == width
        assert (view["state"]["week"]["season_index"], view["state"]["week"]["week"]) == (0, 4)
        visited = [(0, 1), (0, 2), (0, 3), (0, 4)]
        saved = play_season_editions(server, ("parallel-a", "parallel-b"), saved=view)
        saved = run_to_season_end(server, width, visited, saved=saved)
        ids, saved = _plan_second_season(server, width, visited, saved)
        assert ids == ("s2-a", "s2-b")
        saved = play_season_editions(server, ids, saved=saved)
        saved = run_to_season_end(server, width, visited, saved=saved)
        # Every week of both seasons in order, both W -> Week 1 Season Transitions.
        assert visited == [(s, w) for s in (0, 1) for w in range(1, width + 1)] + [(2, 1)]
        head = saved["saved_head_revision_id"]
        _check_saved_inspection(_read_again(server, saved), head, view["run_calendar"])
        run_clock = _read_again(server, saved)["run_calendar"]
        assert run_clock["weeks_per_year"] == width

        archive, before = _check_closed_seasons(server, width, head)
        _check_archive_owner(archive, before, saved["tour_fingerprint"])
        extended, extended_archive = _check_extension(server, before, saved)

    with ApiServer(database_url=db) as restarted:
        reopened = inspect(restarted)
        head = extended_archive["saved_head_revision_id"]
        _check_saved_inspection(reopened, head, run_clock | {"season_count": 4})
        again = _read_at_head(restarted, "/seasons", head)
        for old, new in zip(archive["seasons"], again["seasons"], strict=True):
            for key in ("rules", "leading_player", "leading_country", "boundary_command_id"):
                _assert_same_json(old[key], new[key])
        # The new application instance reads exactly the same Saved history as before the restart.
        _assert_same_json(again, extended_archive)
        snapshot = closed_season_reads(restarted, head)
        _assert_same_json(snapshot, extended)
        _check_archive_owner(again, snapshot, reopened["tour_fingerprint"])
        status, error = raw(restarted, "/seasons/2")
        _check_open_season_rejection(status, error)
