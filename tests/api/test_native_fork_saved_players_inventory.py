"""The existing Admin roster lists only the selected fork's Saved population."""
from dataclasses import dataclass

import pytest

from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.infrastructure.db.native_fork_runtime_state import load_runtime
from tests.api.test_calendar_native_birth_week_execution import sign_prospects
from tests.api.test_calendar_tour_flow import setup
from tests.api.test_native_fork_public_continuation import Tour, fork
from tests.api.test_saved_players_inventory_api import _read
from tests.api.test_saved_revision_history_api import ApiServer


BORN = "born-native-15"


@dataclass(frozen=True)
class Roster:
    server: ApiServer
    branch: str

    def read(self, **filters):
        body = _read(self.server, "run", self.branch, **filters)
        assert body["run_id"] == "run" and body["branch_id"] == self.branch
        return body


def _check_exact_saved_roster(roster, repo, head):
    runtime = load_runtime(repo.get_branch_saved_revision(revision_id=head).payload)
    saved = roster.read()
    ranking = runtime.tour.rankings[-1]
    expected_ranks = {r.player_id: r.rank for r in ranking.rows}
    assert saved["saved_revision_id"] == head
    assert saved["ranking_week_ordinal"] == runtime.week.calendar.ordinal(
        ranking.week.season_index, ranking.week.week,
    )
    players = {p["player_id"]: p for p in saved["players"]}
    assert players.keys() == {p.player_id for p in runtime.players}
    for life, sporting in zip(runtime.lifecycle.players, runtime.players, strict=True):
        row = players[life.player_id]
        assert (row["status"], row["age"]) == (life.status, life.age)
        assert (row["ovr"], row["potential_ovr"]) == (sporting.ovr, sporting.potential_ovr)
        assert row["rank"] == expected_ranks.get(life.player_id)
        assert row["ranking_status"] == ("ranked" if row["rank"] is not None else "unranked")
    assert roster.read(ranking_status_filter="ranked")["total"] == len(expected_ranks)
    return saved


@pytest.mark.pr_critical
def test_saved_native_fork_roster_filters_exact_snapshot_before_and_after_birth(tmp_path):
    db = f"sqlite:///{tmp_path / 'native-roster.sqlite'}"
    clock = RunCalendar(7, 1, 2030, 3)
    with ApiServer(database_url=db) as server:
        repo, _ = setup(server, clock, 4)
        source = sign_prospects(server, repo, clock)
        child = fork(server, source["revision_id"], name="Roster child")
        branch = child["branch_id"]
        roster = Roster(server, branch)
        before = _check_exact_saved_roster(roster, repo, child["saved_head_revision_id"])
        assert before["total"] == 4
        second = roster.read(limit=1, offset=1)
        assert (second["total"], second["players"], second["has_more"]) == (4, before["players"][1:2], True)
        assert roster.read(search=BORN)["total"] == 0
        prepared = roster.read(search=BORN, include_prepared=1)["players"]
        assert len(prepared) == 1
        assert prepared[0]["player_id"] == BORN and prepared[0]["ovr"] is None
        assert prepared[0]["age"] is None

        tour = Tour(server, branch)
        effect, _ = tour.execute("transition", "roster-birth")
        assert effect["impact"]["admitted_player_ids"] == [BORN]
        assert roster.read() == before
        head = tour.save()["revision_id"]
        saved = _check_exact_saved_roster(roster, repo, head)
        assert saved["total"] == 5
        born = next(p for p in saved["players"] if p["player_id"] == BORN)
        assert born["display_name"] == prepared[0]["display_name"]
        assert born["identity_source"] == "run_prospect" and born["age"] == 15
        matching = roster.read(
            search=born["display_name"], country_code=born["country_code"],
            status_filter=born["status"], ranking_status_filter="unranked", include_prepared=1,
        )
        assert matching["players"] == [born] and matching["total"] == 1

    with ApiServer(database_url=db) as restarted:
        assert Roster(restarted, branch).read() == saved
