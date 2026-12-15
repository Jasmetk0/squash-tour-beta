"""Independent publication checks for the two inherited draws of the W6 parity test."""

import hashlib
import json

from tests.api.gen2_season_awards import EDITIONS, player_token

POLICY = {
    "policy_id": "native-tour.initial.v1",
    "best_n": 15,
    "tie_break_version": "result_profile_age_previous_token.v1",
}


def _encode(value, *, ascii_only=True):
    # JSON numbers and booleans must remain distinct even if Python considers them equal.
    return json.dumps(
        value, sort_keys=True, separators=(",", ":"), ensure_ascii=ascii_only, allow_nan=False
    ).encode()


def _sporting_fingerprint(value):
    # Played events and their authority use canonical UTF-8.
    return hashlib.sha256(_encode(value, ascii_only=False)).hexdigest()


def fingerprint(value):
    # calendar_official._hash uses the JSON default of escaping non-ASCII characters.
    return hashlib.sha256(_encode(value)).hexdigest()


def _same(actual, expected, field):
    assert _encode(actual) == _encode(expected), field


def _require_award(row):
    assert row["ranked"] is True
    assert type(row["main_points"]) is int
    assert type(row["qualification_points"]) is int
    assert type(row["validity_weeks"]) is int
    _same(row["completed_week"], {"season_index": 0, "week": 4}, "completion")
    _same(row["first_publication_week"], {"season_index": 0, "week": 5}, "first publication")


def _results(view, edition):
    evidence = view["edition_evidence"][edition]["results"]
    assert len(evidence) == 4 and len({row["player_id"] for row in evidence}) == 4
    assert all(row["edition_id"] == edition for row in evidence)
    for row in evidence:
        _require_award(row)
    return [{key: value for key, value in row.items() if key != "stage"} for row in evidence]


def _check_sources(event, authority, rows):
    # Rebuild the input of the ranking source hash from the played event,
    # including matches and prepared awards. Do not copy it from the ranking.
    source = {key: _sporting_fingerprint(authority[key]) for key in ("edition", "field", "draw")}
    source["played"] = _sporting_fingerprint(event)
    assert source["played"] == authority["tournament_fingerprint"]
    awards = {award["player_id"]: award for award in event["prepared_awards"]}
    assert len(awards) == len(event["prepared_awards"]) == len(rows) == 4
    assert set(awards) == {row["player_id"] for row in rows}
    for row in rows:
        award = awards[row["player_id"]]
        assert row["stage"] == award["reached_stage"]
        assert row["main_points"] == award["main_points"]
        assert row["source_fingerprint"] == _sporting_fingerprint(dict(source, award=award))


def check_award_sources(events, editions, evidence):
    """Use the sporting projection of the two Saved slots, before the ranking calculation."""
    from beta_engine.domain.tournaments.calendar_global_slots import (
        GlobalSlot,
        completed_tournaments,
    )

    slots = [event for event in events if event["schema_version"] == "calendar_global_slot.v1"]
    assert [slot["number"] for slot in slots] == [4, 5]
    played = completed_tournaments(tuple(GlobalSlot.model_validate_json(_encode(slot)) for slot in slots))
    assert tuple(event.tournament_id for event in played) == EDITIONS
    saved = {item["edition"]["edition_id"]: item for item in editions}
    for event in played:
        name = event.tournament_id
        _check_sources(event.model_dump(mode="json"), saved[name], evidence[name]["results"])


def _contributions(results, status):
    contributions = {row["player_id"]: [dict(row, status=status)] for row in results}
    assert len(contributions) == len(results)
    return contributions


def _entries(view, confirmed):
    entrants = {}
    editions = view["state"]["editions"]
    assert len(editions) == 2 and {row["edition"]["edition_id"] for row in editions} == set(EDITIONS)
    for row in editions:
        edition = row["edition"]["edition_id"]
        assert row["result_confirmed"] is (edition in confirmed)
        assert len(row["submissions"]) == 4
        for submission in row["submissions"]:
            player = submission["player_id"]
            assert submission["event_id"] == edition and player not in entrants
            assert submission["nr_tie_break_token"] == player_token(view, player)
            _same(submission["submission_week"], view["state"]["week"], "W4 application week")
            entrants[player] = edition
    return entrants


def _unchanged_week4(before, saved):
    expected = {"season_index": 0, "week": 4, "calendar": before["run_calendar"]}
    _same(before["state"]["week"], expected, "W4 source")
    _same(saved["state"]["week"], expected, "W4 destination")
    _same(saved["state"]["rankings"], before["state"]["rankings"], "premature publication")
    assert saved["state"]["rankings"][-1]["rows"] == []


def check_unconfirmed(before, steps):
    for view, step in zip(before, steps, strict=True):
        assert view["contributions"] == step.saved["contributions"] == {}
        _unchanged_week4(view, step.saved)
        assert _entries(view, ()) == _entries(step.saved, ())


def check_confirmation(before, steps, edition):
    confirmed = EDITIONS[: EDITIONS.index(edition) + 1]
    for view, step in zip(before, steps, strict=True):
        _unchanged_week4(view, step.saved)
        _same(step.saved["edition_evidence"], view["edition_evidence"], "changed awards")
        entrants = _entries(view, confirmed[:-1])
        assert entrants == _entries(step.saved, confirmed)
        awards = _results(view, edition)
        assert all(entrants[row["player_id"]] == edition for row in awards)
        assert step.preview["command"]["edition_id"] == edition
        _same(step.preview["impact"]["results"], awards, "confirmation preview")
        _same(step.result["results"], awards, "confirmed results")
        pending = [row for eid in confirmed for row in _results(view, eid)]
        _same(step.saved["contributions"], _contributions(pending, "awaiting_activation"), "pending results")


def _players(source, results):
    ids = sorted(row["player_id"] for row in results)
    assert len(set(ids)) == len(ids) == 8
    assert sorted(player["player_id"] for player in source["players"]) == ids
    return [
        {
            "player_id": player,
            "tie_break_token": player_token(source, player),
            "tour_entry_week": {"season_index": 0, "week": 4},
            "retired": False,
        }
        for player in ids
    ]


def _rows(players, results):
    # All eight players keep just one result of the same age, without zeros.
    # After first publication previous rank preserves the same order within each tie.
    by_id = {row["player_id"]: row for row in results}
    tokens = {row["player_id"]: row["tie_break_token"] for row in players}
    order = sorted(tokens, key=lambda player: (-by_id[player]["main_points"], tokens[player]))
    return [
        {
            "player_id": player,
            "rank": rank,
            "points": by_id[player]["main_points"],
            "counted_results": [by_id[player]],
            "disciplinary_zeros": [],
        }
        for rank, player in enumerate(order, 1)
    ]


def _snapshot(source, week, players, results):
    inputs = {
        "players": players,
        "results": sorted(results, key=lambda row: (row["edition_id"], row["player_id"])),
        "run_calendar": source["run_calendar"],
    }
    return {
        "schema_version": "calendar_official_ranking_candidate.v1",
        "run_id": "run",
        "branch_id": "branch",
        "run_calendar": source["run_calendar"],
        "week": week,
        "policy": POLICY,
        "previous_fingerprint": fingerprint(source["state"]["rankings"][-1]),
        "input_fingerprint": fingerprint(inputs),
        "rows": _rows(players, results),
    }


def _check_eligibility(lifecycle, players, target):
    _same(lifecycle["week"], target, "lifecycle week")
    entered = {"season_index": 0, "week": 4, "calendar": target["calendar"]}
    ordered = sorted(lifecycle["players"], key=lambda player: player["player_id"])
    for person, expected in zip(ordered, players, strict=True):
        assert person["player_id"] == expected["player_id"]
        assert person["tie_break_token"] == expected["tie_break_token"]
        _same(person["tour_entry_week"], entered, "entry week")
        assert person["status"] == "active" and person["retirement_effective_week"] is None


def _check_impact(impact, expected, players, target):
    _same(impact["target_week"], target, "ranking target")
    _same(impact["target_ranking_policy"], POLICY, "ranking policy")
    _same(impact["ranking"], expected, "ranking calculation")
    assert impact["ranking_fingerprint"] == fingerprint(expected)
    assert impact["retired_player_ids"] == impact["admitted_player_ids"] == []
    _check_eligibility(impact["lifecycle"], players, target)


def _check_event(saved, target, command_id, digest):
    transition = saved["state"]["transitions"][-1]
    event = transition["public_event"]
    assert transition["command_id"] == event["source_command_id"] == command_id
    _same(transition["target_week"], target, "transition target")
    _same(event["week"], target, "event week")
    kind = "season_transition_completed" if target["week"] == 1 else "week_transition_completed"
    assert event["kind"] == kind
    assert transition["ranking_fingerprint"] == event["ranking_fingerprint"] == digest


def _check_source_week(source, step, week):
    previous = {(0, 5): 4, (0, 6): 5, (1, 1): 6}
    prior = {"season_index": 0, "week": previous[week["season_index"], week["week"]]}
    expected = dict(prior, calendar=source["run_calendar"])
    _same(source["state"]["week"], expected, "source week")
    _same(source["state"]["rankings"][-1]["week"], prior, "previous ranking week")
    _same(step.preview["week"], expected, "preview week")
    _same(step.preview["impact"]["completed_week"], expected, "preview completion")
    _same(step.result["impact"]["completed_week"], expected, "result completion")
    transition = step.saved["state"]["transitions"][-1]
    _same(transition["completed_week"], expected, "Saved completion")


def check_publication(before, steps, command_id, week):
    """Use the verified earlier awards even after L5 prunes the active editions."""
    for source, step in zip(before, steps, strict=True):
        _check_source_week(source, step, week)
        _same(step.saved["edition_evidence"], source["edition_evidence"], "publication awards")
        results = [row for eid in EDITIONS for row in _results(source, eid)]
        players = _players(source, results)
        expected = _snapshot(source, week, players, results)
        target = dict(week, calendar=source["run_calendar"])
        assert step.preview["command"]["command_id"] == step.result["command_id"] == command_id
        _check_impact(step.preview["impact"], expected, players, target)
        _check_impact(step.result["impact"], expected, players, target)
        saved = step.saved
        _same(saved["state"]["week"], target, "Saved week")
        _same(saved["contributions"], _contributions(results, "counted"), "counted results")
        rankings = saved["state"]["rankings"]
        _same(rankings[-2], source["state"]["rankings"][-1], "prior snapshot")
        _same(rankings[-1], expected, "Saved ranking")
        _check_event(saved, target, command_id, fingerprint(expected))


def check_saved_evidence(draft, saved):
    _same(saved["contributions"], draft["contributions"], "Saved contributions")
    _same(saved["edition_evidence"], draft["edition_evidence"], "Saved awards")
    for field in ("week", "rankings", "transitions"):
        _same(saved["state"][field], draft["state"][field], "Saved " + field)


def check_republished(week5, week6, boundary):
    for source, restored, completed in zip(week5, week6, boundary, strict=True):
        earlier = completed["state"]["rankings"][-1]["previous_fingerprint"]
        published = restored["state"]["rankings"][-1]
        assert fingerprint(published) == earlier
        assert published["previous_fingerprint"] == fingerprint(source["state"]["rankings"][-1])


def ranking_chain(week5, boundary, final):
    return [
        {
            "week5": fingerprint(source["state"]["rankings"][-1]),
            "week6": completed["state"]["rankings"][-1]["previous_fingerprint"],
            "rollover": fingerprint(completed["state"]["rankings"][-1]),
            "republished_week6": fingerprint(restored["state"]["rankings"][-1]),
        }
        for source, completed, restored in zip(week5, boundary, final, strict=True)
    ]
