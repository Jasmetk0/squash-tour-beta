"""Paged Entry lists of finished Editions: same content as before, bound to one Saved revision."""

import json
import os
import shutil
import subprocess
import sys

import pytest

from tests.api.test_gen2_native_entry_portfolio import entry_career, finish_due
from tests.support.gen2_http import call
from tests.support.gen2_managed import call as managed_call, create, route, serve_managed
from tools.gen2_managed_auto_runner import past_underfilled_editions

pytestmark = pytest.mark.smoke
A, B = "synthetic-portfolio-a", "synthetic-portfolio-b"


def _read(tour, view, path="", expected=200, **query):
    query = {"expected_revision_id": view["saved_head_revision_id"], **query}
    return call("GET", f"{tour.url}/entry-lists{path}?" + "&".join(f"{k}={v}" for k, v in query.items()), expected)


def _applications(tour, view, edition, limit):
    rows, offset = [], 0
    while offset is not None:
        page = _read(tour, view, f"/{edition}", offset=offset, limit=limit)
        assert page["schema_version"] == "gen2_entry_list.v1" and page["offset"] == offset
        assert len(page["applications"]) <= limit
        rows += page["applications"]
        assert page["next_offset"] == (len(rows) if len(rows) < page["total_count"] else None)
        offset = page["next_offset"]
    assert len({row["player_id"] for row in rows}) == len(rows) == page["total_count"]
    assert all(set(row) == {"player_id", "display_name", "origin", "status"} for row in rows)
    assert rows == sorted(rows, key=lambda row: ((row["display_name"] or "").casefold(), row["player_id"]))
    return page["edition"], sorted(({k: row[k] for k in ("player_id", "origin", "status")} for row in rows),
                                   key=lambda row: row["player_id"])


@pytest.mark.parametrize("entry_result", (None, "entry_portfolio_result.v2"))
def test_finished_editions_move_from_the_view_to_pages_without_losing_a_row(tmp_path, entry_result):
    career = entry_career(tmp_path, entry_result=entry_result)
    with career.serve() as tour:
        for week in range(1, 9):
            finish_due(tour, week)
            tour.step("transition", f"open-w{week + 1}")
            tour.save()
        finish_due(tour, 9)
        while (slot := tour.view().get("next_slot")) is not None:
            tour.step("next-slot", f"slot-{slot['number']}")
            tour.save()
        for edition in (A, B):
            tour.step("confirm-result", f"confirm-{edition}", edition_id=edition)
            tour.save()
        current = tour.view()
        lists = {row["edition_id"]: row["applications"] for row in current["entry_portfolio"]["edition_lists"]}
        # Both Editions belong to the current week, so the view still carries them in full.
        assert set(lists) == {A, B} and all(lists.values())
        assert "past_editions" not in current["entry_portfolio"]
        assert _read(tour, current)["editions"] == []
        assert _applications(tour, current, A, 200)[1] == lists[A]

        tour.step("transition", "open-w10")
        unsaved = tour.view()  # A Working Draft does not change Saved lists.
        assert not unsaved["saved"] and unsaved["entry_portfolio"] == current["entry_portfolio"]
        assert _read(tour, unsaved)["total_count"] == 0
        tour.save()
        after = tour.view()
        assert after["entry_portfolio"] == {
            **current["entry_portfolio"], "edition_lists": [], "past_editions": 2}

        first = _read(tour, after, limit=1)
        assert first["schema_version"] == "gen2_entry_lists.v1" and first["total_count"] == 2
        assert (first["run_id"], first["branch_id"], first["saved_head_revision_id"]) == (
            after["run_id"], after["branch_id"], after["saved_head_revision_id"])
        assert first["next_before_edition_id"] == B
        second = _read(tour, after, limit=1, before_edition_id=B)
        assert second["next_before_edition_id"] is None and second["offset"] == 1
        rows = [*first["editions"], *second["editions"]]
        assert rows == _read(tour, after, season_index=0)["editions"]
        assert _read(tour, after, season_index=1)["editions"] == []
        assert [row["edition_id"] for row in rows] == [B, A]
        for row in rows:
            edition, applications = _applications(tour, after, row["edition_id"], 7)
            assert edition == row and applications == lists[row["edition_id"]]
            assert (row["season_index"], row["week"], row["draw_outcome"]) == (0, 9, "drawn")
            assert (row["main"], row["qualification"]) == tuple(
                sum(app["origin"] == origin for app in applications) for origin in ("main", "qualification"))

        # A page belongs to exactly one Saved revision.
        _read(tour, current, expected=409)
        _read(tour, current, f"/{A}", expected=409)
        _read(tour, after, before_edition_id="synthetic-foreign", expected=409)
        _read(tour, after, "/synthetic-foreign", expected=409)
        _read(tour, after, f"/{A}", offset=len(lists[A]), expected=409)
        for bad in ({"limit": 0}, {"limit": 51}, {"season_index": -1}):
            _read(tour, after, expected=422, **bad)
        _read(tour, after, f"/{A}", limit=201, expected=422)

    career.fork(branch="child", revision="child-r1")
    with career.serve(branch="child") as child:
        forked = child.view()
        assert forked["entry_portfolio"] == after["entry_portfolio"]
        page = _read(child, forked)
        assert page["editions"] == rows and page["branch_id"] == "child"
        child.restore(current["saved_head_revision_id"])
        restored = child.view()
        assert restored["entry_portfolio"] == current["entry_portfolio"]
        assert _read(child, restored)["total_count"] == 0


@pytest.mark.parametrize("entry_result", (None, "entry_portfolio_result.v2"))
def test_kept_saved_entries_equal_a_reading_of_every_page(tmp_path, monkeypatch, entry_result):
    """The Saved parts of each page, with the switch that keeps them and without it."""
    seen = {}
    for name, flag in (("read", "0"), ("kept", "1")):
        monkeypatch.setenv("SQUASH_GEN2_HISTORY_ON_DEMAND", flag)
        (tmp_path / name).mkdir()
        career = entry_career(tmp_path / name, entry_result=entry_result)
        pages = seen[name] = []

        def look(tour):
            view = tour.view()
            pages.append((view["saved"], view["state"]["week"], view["entry_portfolio"],
                          view.get("entry_commitment_attention")))
            return view

        def step(tour, *args, **kwargs):
            tour.step(*args, **kwargs)
            look(tour)  # an unsaved step: still the Saved lists
            tour.save()
            return look(tour)

        with career.serve() as tour:
            for week in range(1, 9):
                while entry := look(tour).get("pending_auto_entry"):
                    step(tour, "resolve-live-entry", entry["command_id"], data=entry["data"])
                last = step(tour, "transition", f"open-w{week + 1}")
        with career.serve() as tour:  # the same page after a restart, then an older revision
            look(tour)
            tour.step("next-slot", "slot-1")
            look(tour)
            tour.save()
            look(tour)
            tour.restore(last["saved_head_revision_id"])
            look(tour)
    assert len(seen["read"]) > 40 and seen["kept"] == seen["read"]
    lists = [page[2]["edition_lists"] for page in seen["read"]]
    assert sum(a != b for a, b in zip(lists, lists[1:])) > 5


# How many Entry decisions each page parses, in the real Admin, on a week transition and its Save.
_COUNT = """
import json, sys
from beta_engine.experiment_gen2.internal import configure_internal_runtime
configure_internal_runtime()
from tests.support.gen2_admin_loopback import serve_admin
from beta_engine.api.gen2_admin import create_gen2_admin_app
from beta_engine.experiment_gen2 import entry_evidence
from tools.gen2_phase2.player_season import Player

parsed, read, pages, real = [], entry_evidence.read_result, [], Player.call
entry_evidence.read_result = lambda rt, entry: parsed.append(1) or read(rt, entry)

def call(self, method, path="", **kwargs):
    before = len(parsed)
    answer = real(self, method, path, **kwargs)
    if method == "get":
        pages.append(len(parsed) - before)
    return answer

Player.call = call
path, run, branch = sys.argv[1:]
app = create_gen2_admin_app(path, run, branch)
with serve_admin(app) as (client, _):
    player = Player(client, app, f"/admin/runs/{run}/branches/{branch}/calendar-tour")
    player.call("get")
    player.step({"action": "transition", "command_id": "counted"})
print(json.dumps(pages))
"""


def test_a_transition_and_its_save_do_not_parse_the_same_decision_again(tmp_path):
    career = entry_career(tmp_path)
    with career.serve() as tour:
        for week in range(1, 7):
            finish_due(tour, week)
            if week < 6:
                tour.step("transition", f"open-w{week + 1}")
                tour.save()
    counts = {}
    for flag in ("0", "1"):
        copy = tmp_path / f"copy-{flag}.sqlite"
        shutil.copyfile(career.database, copy)
        done = subprocess.run(
            [sys.executable, "-c", _COUNT, str(copy), career.run, career.source], text=True, capture_output=True,
            timeout=120, env={**os.environ, "SQUASH_GEN2_HISTORY_ON_DEMAND": flag})
        assert done.returncode == 0, done.stderr[-2000:]
        counts[flag] = json.loads(done.stdout)
    assert counts == {"0": [1, 1, 1], "1": [1, 0, 0]}


def test_managed_origin_serves_entry_lists_with_its_position(tmp_path):
    with serve_managed(tmp_path / "owned") as (client, _, _):
        career = create(client, "Entry list pages", "synthetic-w52-entry-portfolio-v1", "entry-list-pages")
        url = route(career, "calendar-tour")
        view = managed_call(client, "GET", url, 200)
        query = f"?expected_revision_id={view.json()['saved_head_revision_id']}"
        page = managed_call(client, "GET", f"{url}/entry-lists{query}", 200)
        header = "X-Gen2-Managed-Snapshot"
        assert page.headers[header] == view.headers[header]
        assert page.json()["total_count"] == 0 and page.json()["editions"] == []
        # Not announced yet, so there is no public list and no hint about it.
        managed_call(client, "GET", f"{url}/entry-lists/{A}{query}", 409)
        managed_call(client, "GET", f"{url}/entry-lists/{A}/private{query}", 404)


class _PagedTour:
    """The runner reads past outcomes through the pages, because the view only counts them."""

    run_id, branch_id = "run", "branch"

    def __init__(self, outcomes):
        self.rows = [{"edition_id": f"e{i}", "draw_outcome": outcome} for i, outcome in enumerate(outcomes)]
        self.asked = []

    def request(self, operation="", payload=None, *, snapshot=None):
        self.asked.append(operation)
        start = next((i for i, row in enumerate(self.rows, 1)
                      if operation.endswith(f"&before_edition_id={row['edition_id']}")), 0)
        part = self.rows[start:start + 2]
        return {"editions": part, "next_before_edition_id":
                part[-1]["edition_id"] if start + 2 < len(self.rows) else None}, "position"


def test_runner_still_sees_an_underfilled_edition_of_an_earlier_week():
    view = {"saved_head_revision_id": "head", "entry_portfolio": {"edition_lists": [], "past_editions": 5}}
    tour = _PagedTour(["drawn", "drawn", "drawn", "insufficient_applications", "drawn"])
    assert past_underfilled_editions(tour, view) == ["e3"]
    base = "/entry-lists?expected_revision_id=head&limit=50"
    assert tour.asked == [base, base + "&before_edition_id=e1", base + "&before_edition_id=e3"]
    tour.asked.clear()
    assert past_underfilled_editions(tour, {**view, "entry_portfolio": {"edition_lists": []}}) == []
    assert past_underfilled_editions(tour, {}) == [] and not tour.asked
