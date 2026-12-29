"""Manual LL offers must survive native Draft recovery, Save and root Replay."""
import json
import subprocess

import pytest

from tests.api.test_gen2_managed_w52_portable import SNAPSHOT, _import
from tests.support.atp_dense_archive import build
from tests.support.gen2_http import invoke, save_request
from tests.support.gen2_managed import call, route, serve_managed
from tests.support.gen2_portable_support import make_managed_registry
from tools.gen2_managed_auto_runner import command_for

EVENT = "synthetic-centre"
PATH = "/atp-lucky-losers"
pytestmark = pytest.mark.smoke


def _options(client, url, head):
    return call(client, "GET", url + PATH + "?expected_revision_id=" + head, 200)


def _assert_options(run, view, response):
    data = response.json()
    assert data["schema_version"] == "managed_atp_ll_options.v1"
    assert (data["run_id"], data["branch_id"]) == (run["run_id"], run["branch_id"])
    assert data["event_id"] == EVENT and data["saved_head_revision_id"] == view["saved_head_revision_id"]
    assert (data["main_window"], data["qualification_windows"]) == (3, 2)
    assert len(data["field_fingerprint"]) == len(data["order_fingerprint"]) == 64
    occupants, candidates = data["occupants"], data["candidates"]
    assert len({o["physical_slot_index"] for o in occupants}) == len(occupants) == 28
    assert {o["section_id"] for o in occupants} == {None, "Q1", "Q2", "Q3", "Q4"}
    assert len({row["player_id"] for row in occupants + candidates}) == 40
    assert [p["priority_ordinal"] for p in candidates] == list(range(1, 13))
    assert [p["qualification_round_reached"] for p in candidates] == [2] * 4 + [1] * 8
    for group in (candidates[:4], candidates[4:]):
        ranks = [r["tournament_ranking"] for r in group]
        assert sorted(set(ranks)) == ranks
    authority = next(e for e in view["state"]["editions"] if e["edition"]["edition_id"] == EVENT)
    approved = authority["canonical_binding"]["draw_input"]
    assert {r["player_id"] for r in occupants if not r["section_id"]} == set(approved["direct_main_player_ids"])
    assert {r["player_id"] for r in occupants if r["section_id"]} | {
        r["player_id"] for r in candidates} == set(approved["qualification_player_ids"])
    for row in occupants:
        slot = authority["draw"]["main"]["slots"][row["physical_slot_index"] - 1]
        assert slot["seed_number"] == row["seed_number"] and slot["placeholder_id"] == row["section_id"]
        assert slot["player_id"] == (None if row["section_id"] else row["player_id"])


def _offers(data):
    first, = (r["player_id"] for r in data["occupants"] if r["seed_number"] == 1)
    q1, = (r["player_id"] for r in data["occupants"] if r["section_id"] == "Q1")
    return {
        "schema_version": "managed_atp_ll_offers.v1", "event_id": EVENT,
        "expected_saved_head": data["saved_head_revision_id"],
        "order_fingerprint": data["order_fingerprint"], "field_fingerprint": data["field_fingerprint"],
        "withdrawals": [first, q1],
        "responses": [{"player_id": r["player_id"], "status": {0: "declined", 1: "unavailable"}.get(i, "available")}
                      for i, r in enumerate(data["candidates"])],
    }


def _reject_changes(client, url, before, offers):
    snapshot = before.headers[SNAPSHOT]
    path = url + PATH + "/preview"
    call(client, "POST", path, 409, data=offers)
    for extra in ({"event_id": "synthetic-side"}, {"selection": {}}, {"withdrawals": []}):
        call(client, "POST", path, 422, data={**offers, **extra}, snapshot=snapshot)
    nobody = [{**r, "status": "unavailable"} for r in offers["responses"]]
    result = call(client, "POST", path, 409, data={**offers, "responses": nobody}, snapshot=snapshot)
    assert "LL_EXTERNAL_RESERVE_REQUIRED" in result.text
    for extra in ({"order_fingerprint": "a" * 64}, {"expected_saved_head": "stale"},
                  {"withdrawals": ["outside"]}, {"responses": offers["responses"][:-1]},
                  {"withdrawals": [offers["withdrawals"][1]] * 2}):
        call(client, "POST", path, 409, data={**offers, **extra}, snapshot=snapshot)
    raw = {"schema_version": "native_template_seats.v1", "window": {"process": {"event_id": EVENT}}}
    command = command_for(before.json(), ("resolve-live-entry", None, raw, "unchecked"), 231, 0)
    commit = {"command": command, "expected_preview_fingerprint": "e" * 64, "explicit_confirmation": True}
    for suffix, payload in (("/preview", command), ("/execute", commit)):
        rejected = call(client, "POST", url + suffix, 409, data=payload, snapshot=snapshot)
        assert "Managed ATP Lucky Loser review" in rejected.text
    again = call(client, "GET", url, 200)
    assert again.headers[SNAPSHOT] == snapshot and again.json() == before.json()


def _confirmation(client, url, before, offers):
    path = url + PATH
    snapshot = before.headers[SNAPSHOT]
    response = call(client, "POST", path + "/preview", 200, data=offers, snapshot=snapshot)
    assert response.headers[SNAPSHOT] == snapshot
    review = response.json()
    assert review["offers"] == offers and review["schema_version"] == "managed_atp_ll_preview.v1"
    assert review["run_id"] == before.json()["run_id"]
    ids = [r["player_id"] for r in offers["responses"]]
    assert review["seats"] == [
        {"placeholder_id": "LL" + str(i + 1), "physical_slot_index": [1, 5][i],
         "withdrawn_player_id": offers["withdrawals"][i], "vacated_seed_number": [1, None][i],
         "priority_ordinal": i + 3, "replacement_player_id": ids[i+2], "skipped": ids[:i+2]}
        for i in range(2)]
    confirmed = {"offers": offers, "expected_preview_fingerprint": review["preview_fingerprint"],
                 "explicit_confirmation": True}
    for invalid in ("true", 1, 1.0, False):
        call(client, "POST", path + "/execute", 409 if invalid is False else 422,
             data={**confirmed, "explicit_confirmation": invalid}, snapshot=snapshot)
    for altered in ({"expected_preview_fingerprint": "d" * 64},
                    {"offers": {**offers, "withdrawals": offers["withdrawals"][::-1]}}):
        failure = call(client, "POST", path + "/execute", 409, data={**confirmed, **altered}, snapshot=snapshot)
        assert "LL_PREVIEW_CHANGED" in failure.text
    assert call(client, "GET", url, 200).json() == before.json()
    receipt = call(client, "POST", path + "/execute", 201, data=confirmed, snapshot=snapshot).json()
    assert receipt == {**review, "schema_version": "managed_atp_ll_receipt.v1", "manual_save_required": True}
    actual = call(client, "GET", url, 200)
    assert actual.headers[SNAPSHOT] != snapshot and not actual.json()["saved"]
    for token in (snapshot, actual.headers[SNAPSHOT]):
        call(client, "POST", path + "/execute", 409, data=confirmed, snapshot=token)
    return actual.json()


def _first(client, archive):
    parent = _import(client, archive, target_display_name="Unchanged source")
    url = route(parent, "calendar-tour")
    original = call(client, "GET", url, 200)
    head = original.json()["saved_head_revision_id"]
    assert original.json()["next_slot"]["remaining"] == 4
    a = _options(client, url, head)
    _assert_options(parent, original.json(), a)
    call(client, "GET", url + PATH + "?expected_revision_id=old", 409)
    _reject_changes(client, url, original, _offers(a.json()))
    return url, original.json(), a.json()


def _independent(client, archive, predecessor):
    second = _import(client, archive, command_id="confirm-copy", mode="independent_copy",
                     target_display_name="Confirm replacements")
    url = route(second, "calendar-tour")
    before = call(client, "GET", url, 200)
    head = before.json()["saved_head_revision_id"]
    assert head == predecessor["saved_head_revision_id"]
    b = _options(client, url, head)
    _assert_options(second, before.json(), b)
    assert b.headers[SNAPSHOT] == before.headers[SNAPSHOT]
    assert b.json()["field_fingerprint"] != predecessor["field_fingerprint"]
    assert b.json() == {**predecessor, "run_id": second["run_id"], "sporting_run_id": predecessor["run_id"],
                        "field_fingerprint": b.json()["field_fingerprint"]}
    denied = call(client, "POST", url + PATH + "/preview", 409,
                  data=_offers(predecessor), snapshot=b.headers[SNAPSHOT])
    assert "LL_STALE_FIELD" in denied.text
    draft = _confirmation(client, url, before, _offers(b.json()))
    call(client, "GET", url + PATH + "?expected_revision_id=" + head, 409)
    return second, url, draft


def _save_recovered(client, url, draft):
    response = call(client, "GET", url, 200)
    restored = response.json()
    assert not restored["saved"] and restored["tour_fingerprint"] == draft["tour_fingerprint"]
    assert restored["state"]["editions"] == draft["state"]["editions"]
    call(client, "POST", url + "/save", 201, data=save_request(restored), snapshot=response.headers[SNAPSHOT])
    saved = call(client, "GET", url, 200).json()
    head = saved["saved_head_revision_id"]
    assert saved["saved"] and head != draft["saved_head_revision_id"]
    assert saved["next_slot"]["remaining"] == 4 and saved["next_slot"]["number"] == 3
    assert len(saved["state"]["editions"][0]["canonical_binding"]["main_repair"]["seats"]) == 2
    call(client, "GET", url + PATH + "?expected_revision_id=" + head, 409)
    return head


def test_confirm_manual_offers_on_independent_copy_only(tmp_path):
    source, managed = tmp_path / "source", tmp_path / "managed"
    assert build(source, offers_only=True)["revisions"] == 8
    verify_offer_archive(source, managed)


def verify_offer_archive(source, managed):
    opening = json.loads((source / "opening.json").read_bytes())
    archive = (source / "dense-offers.sqg2").read_bytes()
    with serve_managed(managed) as (client, _, __):
        first_url, original, predecessor = _first(client, archive)
        copied, url, draft = _independent(client, archive, predecessor)
    with serve_managed(managed) as (client, _, __):
        head = _save_recovered(client, url, draft)
        assert call(client, "GET", first_url, 200).json() == original
    db = make_managed_registry(managed).open(copied["run_id"], copied["branch_id"]).path
    args = invoke("audit", db, "--run", original["run_id"], "--branch", original["branch_id"])
    proof = json.loads(subprocess.run(args, check=True, text=True, stdout=subprocess.PIPE).stdout)
    assert proof["anchor"] == "not-used" and proof["started_at"] == opening["revision_id"]
    assert proof["head"] == head and proof["steps"] == proof["revisions"] == 8
