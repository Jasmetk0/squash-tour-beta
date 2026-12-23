"""Managed historical public Entry lists reference only their selected Saved prefix."""

import json
import os
import subprocess

import pytest

from beta_engine.experiment_gen2 import saved_reader
from tests.api.test_gen2_managed_auto_runner import invoke
from tests.api.test_gen2_managed_browser import PROJECT
from tests.support.gen2_managed import call, create, route, serve_managed
from tools.gen2_managed_auto_runner import command_for

TOKEN = "X-Gen2-Managed-Snapshot"
A = "synthetic-portfolio-a"
B = "synthetic-portfolio-b"
FLAGS = ("--execute-reviewed",)


def history(client, tour, revision, kind="entry-editions", *, edition=None, expected=200, **query):
    selectors = "&".join(f"{key}={value}" for key, value in query.items())
    path = f"{tour}/saved-revisions/{revision}/sport-history?kind={kind}"
    if edition:
        path += f"&edition_id={edition}"
    return call(client, "GET", path + ("&" + selectors if selectors else ""), expected).json()


def build_case(root, *, web=False):
    with serve_managed(root, web=web) as (client, base, _):
        run = create(client, "Browser generated tour", "synthetic-w52-entry-portfolio-v1", "saved-entry-history")
        tour = route(run, "calendar-tour")
        birth = call(client, "GET", tour, 200).json()
        opening = birth["saved_head_revision_id"]
        assert history(client, tour, opening)["rows"] == []

        report = invoke(base, run, opening, budget=3, target=9, flags=FLAGS)
        at_w3 = report["saved_head"]
        before = call(client, "GET", tour, 200)
        saved = before.json()
        assert saved["state"]["week"]["week"] == 3
        assert history(client, tour, at_w3)["rows"] == []
        assert history(client, tour, at_w3, "entry-applications", edition=A)["entry_publication"] is None

        due = saved["pending_auto_entry"]
        command = command_for(saved, ("resolve-live-entry", None, due["data"], due["command_id"]), 231, 2)
        reviewed = call(client, "POST", tour + "/preview", 200, data=command, snapshot=before.headers[TOKEN]).json()
        executed = call(client, "POST", tour + "/execute", 201, snapshot=before.headers[TOKEN], data={
            "command": command, "expected_preview_fingerprint": reviewed["preview_fingerprint"],
            "explicit_confirmation": True,
        })
        draft = call(client, "GET", tour, 200).json()
        assert not draft["saved"] and draft["draft_version"] == saved["draft_version"] + 1
        assert history(client, tour, at_w3)["rows"] == []  # Executed but not Saved is not public.
        saved = call(client, "POST", tour + "/save", 201, snapshot=executed.headers[TOKEN], data={
            "expected_draft_version": draft["draft_version"],
            "expected_calendar_tour_fingerprint": draft["tour_fingerprint"],
        }).json()
        first = saved["saved_revision"]["revision_id"]
        first_page = history(client, tour, first)
        assert first_page["root"] == saved["saved_revision"]["content_hash"]
        assert first_page["rows"] == [{
            "edition_id": A, "name": "Generated native portfolio A", "season_index": 0, "week": 3, "slot": 1,
            "draw_outcome": None,
        }]
        apps = history(client, tour, first, "entry-applications", edition=A, limit=1)
        assert apps["entry_publication"] == {"season_index": 0, "week": 3, "slot": 1, "draw_outcome": None}
        assert apps["total_rows"] > 1 and apps["next_offset"] == 1
        assert {k for k in apps["rows"][0]} == {"player_id", "display_name", "origin", "status"}
        assert apps["rows"][0]["origin"] == "main" and apps["rows"][0]["status"] == "provisional"
        unopened = history(client, tour, first, "entry-applications", edition=B)
        assert unopened["rows"] == [] and unopened["entry_publication"] is None
        history(client, tour, first, "entry-applications", expected=422)
        history(client, tour, first, "entry-editions", edition=A, expected=422)
        history(client, tour, "not-a-Saved-revision", expected=409)

        progressed = invoke(base, run, first, budget=30, target=8, flags=FLAGS)
        assert progressed["reason"] == "target_reached"
        latest = progressed["saved_head"]
        revisions = {step["command_id"]: step["revision_id"] for step in progressed["steps"]}
        a_closed = revisions["native-portfolio:decide:4:2"]
        b_advanced = revisions["native-portfolio:decide:5:1"]
        at_close = history(client, tour, a_closed, "entry-applications", edition=A)
        after = history(client, tour, b_advanced, "entry-applications", edition=A)
        assert at_close["rows"] and after["rows"] == at_close["rows"]
        assert after["entry_publication"] == at_close["entry_publication"] == {
            "season_index": 0, "week": 5, "slot": 2, "draw_outcome": None,
        }
        assert {row["edition_id"]: (row["week"], row["slot"])
                for row in history(client, tour, b_advanced)["rows"]} == {A: (5, 2), B: (6, 1)}
        later = history(client, tour, latest)
        assert {row["edition_id"] for row in later["rows"]} == {A,B}
        assert {row["draw_outcome"] for row in later["rows"]} == {"drawn"}
        assert {row["edition_id"]: (row["week"], row["slot"]) for row in later["rows"]} == {A: (5, 2), B: (6, 2)}
        assert history(client, tour, first) == first_page
        assert history(client, tour, opening)["rows"] == []
    return run, tour, first, latest, first_page, apps


@pytest.mark.smoke
@pytest.mark.parametrize("kept_reader", [False, True], ids=["reopened", "kept-reader"])
def test_saved_entry_lists_ignore_future_and_working_state(tmp_path, monkeypatch, kept_reader):
    monkeypatch.setenv(saved_reader.FLAG, str(int(kept_reader)))
    root = tmp_path / "owned"
    _, tour, first, _, expected, apps = build_case(root)
    with serve_managed(root) as (client, _, _):
        assert history(client, tour, first) == expected
        assert history(client, tour, first, "entry-applications", edition=A, limit=1) == apps
        assert history(client, tour, first, "entry-applications", edition=A, limit=1, offset=1)["rows"] != apps["rows"]


@pytest.mark.smoke
@pytest.mark.skipif(os.environ.get("SQUASH_MANAGED_BROWSER") != "1", reason="Explicit real local Chromium smoke")
def test_managed_browser_reads_old_published_entry_data_without_a_write(tmp_path):
    root = tmp_path / "browser-owned"
    _, tour, first, latest, _, _ = build_case(root, web=True)
    with serve_managed(root, web=True) as (client, base, _):
        completed = subprocess.run(
            ["node", str(PROJECT / "web/scripts/gen2-managed-browser.mjs"), base, "tour-entry-history", first],
            text=True, stdout=subprocess.PIPE, check=True, timeout=100,
        )
        result = json.loads(completed.stdout)
        assert result["writes"] == 0 and result["saved"] == latest
        assert call(client, "GET", tour, 200).json()["saved_head_revision_id"] == latest
