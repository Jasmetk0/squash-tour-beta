"""Shared inspection of an eight-player knockout. The Saved FAX entry point is stricter."""

from collections import Counter
from dataclasses import dataclass
import json
from urllib.parse import quote

from beta_engine.application.calendar_continuation_service import CalendarContinuationService
from beta_engine.domain.rankings.calendar_official import CalendarOfficialRankingSnapshot
from tests.api.test_native_fork_public_continuation import Tour
from tests.api.test_saved_revision_history_api import ApiServer, _request


@dataclass(frozen=True)
class Bracket:
    event: str
    width: int
    players: tuple[str, ...]  # ordered physical slots
    ids: tuple[str, ...]  # QF1–4, SF1–2, final in bracket order
    table: dict[str, int]


def _authority(view, event):
    (authority,) = (a for a in view["state"]["editions"] if a["edition"]["edition_id"] == event)
    return authority


def check_notice(view, bracket):
    """The actual public transition must precede play, including on an adopted Draw."""
    event = _authority(view, bracket.event)["edition"]
    announced = event["announcement_week"]
    assert announced["season_index"] == 0 and 1 <= announced["week"] < bracket.width
    assert event["week"]["season_index"] == 0 and event["week"]["week"] == bracket.width
    publications = [
        transition["target_week"] for transition in view["state"]["transitions"]
        for eid in transition["public_event"].get("announced_edition_ids", [])
        if eid == bracket.event
    ]
    assert publications == [announced], "Missing, duplicate or stale tournament announcement"


def finishing_stages(bracket, records, *, id_key, order_key):
    """Derive each finish from actual opponents and winners, independently of awards."""
    assert len(set(bracket.players)) == len(bracket.players) == 8 and all(bracket.players)
    matches = {m[id_key]: m for m in records}
    assert len(records) == len(matches) == len(bracket.ids) == 7
    assert set(matches) == set(bracket.ids)
    field = bracket.players
    stages = {}
    offset = 0
    last_slot = 0
    for stage in ("quarterfinal", "semifinal", "finalist"):
        winners = []
        slots = set()
        for i in range(0, len(field), 2):
            match = matches[bracket.ids[offset]]
            offset += 1
            pair = {match["player_a_id"], match["player_b_id"]}
            assert pair == set(field[i:i + 2]) and len(pair) == 2, match[id_key]
            assert type(match["rally_count"]) is int and match["rally_count"] > 0
            assert match["winner_player_id"] in pair
            winner = match["winner_player_id"]
            (loser,) = pair - {winner}
            stages[loser] = stage
            winners.append(winner)
            slots.add(match[order_key])
        assert len(slots) == 1 and min(slots) > last_slot
        last_slot = min(slots)
        field = winners
    (champion,) = field
    stages[champion] = "champion"
    return stages


def check_played(bracket, evidence):
    stages = finishing_stages(bracket, evidence["matches"], id_key="match_id", order_key="slot")
    results = {r["player_id"]: r for r in evidence["results"]}
    assert len(evidence["results"]) == len(results) == 8 and results.keys() == stages.keys()
    assert len({r["source_fingerprint"] for r in results.values()}) == 8
    for pid, row in results.items():
        assert row["edition_id"] == bracket.event and row["stage"] == stages[pid]
        assert row["ranked"] is True and row["terminal_status"] == "completed"
        assert row["qualification_points"] == 0 and row["main_points"] == bracket.table[stages[pid]]
        assert row["completed_week"] == {"season_index": 0, "week": bracket.width}
        assert row["first_publication_week"] == {"season_index": 1, "week": 1}
        assert row["validity_weeks"] == bracket.width
    return {pid: {k: v for k, v in row.items() if k != "stage"} for pid, row in results.items()}


def check_counted(ranking, bracket, expected):
    counted = {}
    rows = ranking["rows"]
    assert len(rows) == len({row["player_id"] for row in rows})
    for row in rows:
        pid = row["player_id"]
        results = row["counted_results"]
        assert row["points"] == sum(r["main_points"] + r["qualification_points"] for r in results)
        for result in results:
            if result["edition_id"] == bracket.event:
                assert result["player_id"] == pid and pid not in counted
                counted[pid] = result
    assert counted == expected


def check_publication(view, bracket, expected, *, week):
    """Check all rows, including nonparticipants, and all unfiltered contributions."""
    position = {"season_index": 1, "week": week} if week else {"season_index": 0, "week": bracket.width}
    ranking = view["state"]["rankings"][-1]
    assert ranking["week"] == position
    assert all(view["state"]["week"][key] == value for key, value in position.items())
    check_counted(ranking, bracket, expected if week else {})
    actual = {}
    for pid, contributions in view["contributions"].items():
        for result in contributions:
            if result["edition_id"] == bracket.event:
                assert result["player_id"] == pid and pid not in actual
                assert result["status"] == ("counted" if week else "awaiting_activation")
                actual[pid] = {k: v for k, v in result.items() if k != "status"}
    assert actual == expected


class EvidenceTour(Tour):
    def __init__(self, server, run, branch):
        super().__init__(server, branch)
        self.run = run
        self.url = (server.base_url + "/admin/runs/" + quote(run, safe="")
                    + "/branches/" + quote(branch, safe="") + "/calendar-tour")
        self.repo = server.app.state.runtime.repository

    def saved(self, head):
        view = self.view()
        assert (view["run_id"], view["branch_id"]) == (self.run, self.branch)
        assert view["saved"] and view["saved_head_revision_id"] == head
        assert self.repo.verify_branch_saved_revision_hash(revision_id=head)
        return view

    def step(self, action, name, *, event=None):
        receipt, request = self.execute(action, name, edition_id=event)
        assert receipt["manual_save_required"]
        if action == "confirm-result":
            assert _request("POST", self.url + "/execute", request) == (201, receipt)
        return self.saved(self.save()["revision_id"])


def check_season_awards(view, signed):
    """Season awards include uncounted results and Q points. Reconcile each player separately."""
    expected = Counter()
    appearances = Counter()
    confirmed = {}
    for authority in view["state"]["editions"]:
        edition = authority["edition"]
        if edition["week"]["season_index"] != 0 or not authority["result_confirmed"]:
            continue
        event = edition["edition_id"]
        assert event not in confirmed and authority["tournament_fingerprint"]
        confirmed[event] = authority["tournament_fingerprint"]
        seen = set()
        for result in view["edition_evidence"][event]["results"]:
            pid = result["player_id"]
            assert result["edition_id"] == event and pid not in seen
            seen.add(pid)
            expected[pid] += result["main_points"] + result["qualification_points"]
            appearances[pid] += 1
    assert len(signed["editions"]) == signed["completed_edition_count"] == len(confirmed)
    assert {e["edition_id"]: e["source_tournament_fingerprint"] for e in signed["editions"]} == confirmed
    players = signed["players"]
    assert len(players) == len(expected)
    assert {p["player_id"]: p["awarded_points"] for p in players} == dict(expected)
    assert {p["player_id"]: p["edition_appearances"] for p in players} == dict(appearances)


def _signed(tour, view, event, width):
    status, summary = _request("GET", tour.url + "/seasons/0")
    assert status == 200 and summary["saved_head_revision_id"] == view["saved_head_revision_id"]
    signed = summary["selected"]
    assert signed["weeks_per_season"] == width and signed["season_index"] == 0
    assert signed["source_tour_fingerprint"] == view["tour_fingerprint"]
    check_season_awards(view, signed)
    closing, = (r for r in view["state"]["rankings"] if r["week"] == {"season_index": 0, "week": width})
    snapshot = CalendarOfficialRankingSnapshot.model_validate_json(json.dumps(closing))
    assert signed["last_week_published_ranking"] == {
        "week": width, "source_fingerprint": snapshot.fingerprint,
        "top_players": [
            {"player_id": r.player_id, "rank": r.rank, "points": r.points} for r in snapshot.rows[:10]
        ],
    }
    (record,) = (row for row in signed["editions"] if row["edition_id"] == event)
    assert record["week"] == width
    assert record["source_tournament_fingerprint"] == _authority(view, event)["tournament_fingerprint"]
    stages = {r["stage"]: r["player_id"] for r in view["edition_evidence"][event]["results"]}
    for stage in ("champion", "finalist"):
        assert record[stage + "_player_id"] == stages[stage]
    return record


def play_and_confirm(tour, view, bracket):
    """Use only the already adopted native schedule, never inject a match or a winner."""
    event = bracket.event
    check_notice(view, bracket)
    initial = _authority(view, event)
    assert not initial["result_confirmed"] and not initial["tournament_fingerprint"]
    prior = view["state"]["rankings"][-1]
    assert prior["week"] == {"season_index": 0, "week": bracket.width}
    assert not any(r["edition_id"] == event for row in prior["rows"] for r in row["counted_results"])
    for index, ids in enumerate((bracket.ids[:4], bracket.ids[4:6], bracket.ids[6:]), 1):
        slot = view["next_slot"]
        assert slot and not slot["conflicts"] and not slot["blockers"]
        if initial.get("canonical_binding"):
            assert slot["number"] == initial["canonical_binding"]["schedule"]["main"][index - 1]
        assert slot["remaining"] == len(ids) == len(slot["matches"])
        assert {m["match_id"] for m in slot["matches"]} == set(ids)
        assert all(m["edition_id"] == event and not m["completed"] for m in slot["matches"])
        view = tour.step("next-slot", f"fax-check-round-{index}")
        assert view["state"]["rankings"][-1] == prior
    assert view["next_slot"] is None
    authority = _authority(view, event)
    assert authority["draw"] == initial["draw"]
    assert authority["tournament_fingerprint"] and not authority["result_confirmed"]
    expected = check_played(bracket, view["edition_evidence"][event])
    saved = tour.step("confirm-result", "fax-check-confirm", event=event)
    assert _authority(saved, event)["result_confirmed"]
    assert saved["edition_evidence"][event] == view["edition_evidence"][event]
    assert _authority(saved, event)["tournament_fingerprint"] == authority["tournament_fingerprint"]
    assert saved["state"]["rankings"][-1] == prior
    check_publication(saved, bracket, expected, week=0)
    return saved


def publish_and_reopen(database_url, bracket, confirmed):
    """Cold restart on both sides of publication, then check one further transition."""
    run, branch = confirmed["run_id"], confirmed["branch_id"]
    event = bracket.event
    evidence = confirmed["edition_evidence"][event]
    expected = check_played(bracket, evidence)

    def reopen(server, saved, week):
        tour = EvidenceTour(server, run, branch)
        view = tour.saved(saved["saved_head_revision_id"])
        for key in ("checkpoint_fingerprint", "tour_fingerprint", "state"):
            assert view[key] == saved[key]
        assert view["edition_evidence"][event] == evidence
        assert _authority(view, event) == _authority(confirmed, event)
        check_publication(view, bracket, expected, week=week)
        return tour, view

    with ApiServer(database_url=database_url) as server:
        tour, _ = reopen(server, confirmed, 0)
        published = tour.step("season-transition", "fax-check-publish")
        check_publication(published, bracket, expected, week=1)
        assert 0 in published["saved_completed_seasons"]
        assert published["edition_evidence"][event] == evidence

    with ApiServer(database_url=database_url) as server:
        tour, view = reopen(server, published, 1)
        assert 0 in view["saved_completed_seasons"]
        service = CalendarContinuationService(tour.repo)
        for match in evidence["matches"]:
            replay = service.replay(run_id=run, branch_id=branch, match_id=match["match_id"])
            assert replay["exact_replay"] is True
            for key in ("match_id", "winner_player_id", "rally_count"):
                assert replay[key] == match[key]
        later = tour.step("transition", "fax-check-follow-up")
        check_publication(later, bracket, expected, week=2)
        assert later["edition_evidence"][event] == evidence
        assert _authority(later, event) == _authority(confirmed, event)
        # Query the separate seasonal read model only after the ranking and replays.
        _signed(tour, later, event, bracket.width)
    return published, later
