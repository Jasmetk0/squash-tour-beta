"""Exercise the prototype across real requests on a private migrated SQLite Run."""
from concurrent.futures import ThreadPoolExecutor
import json
import urllib.error
import urllib.request
import subprocess

import pytest
import time

from tests.api.test_calendar_global_slots import copy_database
from tests.api.test_calendar_tour_flow import inspect, command
from tests.api.test_gen2_closed_editions import _publish, _corrupt_closed_edition
from tests.api.test_gen2_internal import TOUR, call, gen2_save, invoke, serve
from tests.api.test_saved_revision_history_api import ApiServer


def _read(url):
    start = time.perf_counter()
    first = call("GET", url + "/v2/active", 200)
    print("SMALL_ACTIVE", time.perf_counter() - start)
    assert first["verification"] == "active_window_only"
    assert not first["complete_edition_history"] and not first["full_replay_performed"]
    return first


def _page(url, active, saved):
    token = active["snapshot"]
    index = url + "/v2/history?snapshot=" + token
    first = call("GET", index + "&size=1", 200)
    second = call("GET", index + "&start=1&size=1", 200)
    assert first["data"]["next"] == 1 and second["data"]["next"] is None
    ids = {x["data"]["items"][0]["edition_id"] for x in (first, second)}
    assert ids == set(saved["edition_evidence"])
    assert not first["data"]["items"][0]["played_evidence_verified"]
    call("GET", index + "&size=51", 422)
    call("GET", url + "/v2/history/-1?snapshot=" + token, 404)
    call("GET", url + "/v2/history/2?snapshot=" + token, 404)
    # Noncanonical synthetic events cannot be located via the canonical match plan.
    call("GET", url + "/v2/history/0?snapshot=" + token, 409)
    verified = call("GET", url + "/v2/verified?snapshot=" + token, 200)
    assert verified["complete_edition_history"] and verified["data"] == saved
    assert call("GET", url, 200) == saved
    detail = call("GET", url + "/v2/history/0?snapshot=" + token, 200)["data"]
    assert detail["evidence"] == saved["edition_evidence"][detail["edition_id"]]
    for player in saved["contributions"]:
        contributions = url + "/v2/players/" + player + "/contributions?snapshot=" + token
        assert call("GET", contributions + "&size=2", 200)["data"]["items"] == saved["contributions"][player]


def _stale_write(url, action, body, snapshot):
    request = urllib.request.Request(url + "/" + action, json.dumps(body).encode(),
        {"Content-Type": "application/json", "X-Gen2-Snapshot": snapshot})
    with pytest.raises(urllib.error.HTTPError) as caught:
        urllib.request.urlopen(request, timeout=10)
    assert caught.value.code == 409
    assert "Stale Admin snapshot" in str(caught.value.read())


def _change(url, active, saved):
    token = active["snapshot"]
    proposal = command(saved, "transition", name="v2-next-week")
    _stale_write(url, "preview", proposal, "stale")
    preview = call("POST", url + "/preview", 200, proposal)
    _stale_write(url, "execute", dict(command=proposal,
        expected_preview_fingerprint=preview["preview_fingerprint"], explicit_confirmation=True), "stale")
    assert _read(url)["snapshot"] == token
    call("POST", url + "/execute", 201, dict(command=proposal,
         expected_preview_fingerprint=preview["preview_fingerprint"], explicit_confirmation=True))
    draft = _read(url)
    assert draft["snapshot"] != token and not draft["data"]["saved"]
    call("GET", url + "/v2/history?snapshot=" + token, 409)
    _stale_write(url, "save", {
        "expected_draft_version": draft["draft_version"],
        "expected_calendar_tour_fingerprint": draft["tour_fingerprint"],
    }, token)
    assert _read(url)["snapshot"] == draft["snapshot"]
    new = gen2_save(url, draft)
    assert _read(url)["saved_head_revision_id"] == new
    call("GET", url + "/v2/verified?snapshot=" + draft["snapshot"], 409)
    return new


def test_private_admin_v2(prepared_slots, tmp_path, monkeypatch):
    # The experimental v2 reader is independent of the normal Admin profiles.
    monkeypatch.delenv("SQUASH_GEN2_PROFILE", raising=False)
    source, db = tmp_path / "source.db", tmp_path / "l5.db"
    copy_database(prepared_slots, source)
    with ApiServer(database_url=f"sqlite:///{source}") as admin:
        head = inspect(admin)["saved_head_revision_id"]
    subprocess.run(invoke("migrate", source, db, "--run", "run", "--branch", "branch",
                          "--saved-head", head), check=True, timeout=120)
    saved = _publish(db)
    with serve(db, "--run", "run", "--branch", "branch") as (base, _):
        call("GET", base + TOUR + "/v2/active", 404)
        reopened = call("GET", base + TOUR, 200)
        assert reopened == dict(saved, draft_version=0)
    monkeypatch.setenv("SQUASH_GEN2_READ_V2", "1")
    start = time.perf_counter()
    with serve(db, "--run", "run", "--branch", "branch") as (base, _):
        print("SMALL_START", time.perf_counter() - start)
        url = base + TOUR
        for outside in (url.replace("/run/", "/other/"), url.replace("/branch/", "/other/"),
                        url.replace("/admin/", "/viewer/")):
            call("GET", outside + "/v2/active", 404)
        first = _read(url)
        assert first["data"]["history_mode"] == "serial"
        assert first["data"]["week"] == saved["state"]["week"]
        assert first["data"]["players"] == saved["players"]
        assert first["data"]["closed_edition_count"] == 2
        _page(url, first, reopened)
        with ThreadPoolExecutor(4) as threads:
            values = list(threads.map(_read, [url]*4))
        assert all(x == first for x in values)
        new = _change(url, first, reopened)
    with serve(db, "--run", "run", "--branch", "branch") as (base, _):
        url = base + TOUR
        assert _read(url)["saved_head_revision_id"] == new
        _corrupt_closed_edition(db)
        call("GET", url + "/v2/active", 409)
        call("GET", url, 409)

    # Corruption predates the new connection. An active-only response is not a
    # health certificate for the closed prefix. Even a catalog page that
    # needs the first authority must refuse those bytes.
    with serve(db, "--run", "run", "--branch", "branch") as (base, _):
        url = base + TOUR
        active = _read(url)
        assert not active["complete_edition_history"]
        suffix = "?snapshot=" + active["snapshot"]
        for path in ("/history", "/history/0", "/verified", "/players/p/contributions"):
            call("GET", url + "/v2" + path + suffix, 409)
        call("GET", url, 409)
