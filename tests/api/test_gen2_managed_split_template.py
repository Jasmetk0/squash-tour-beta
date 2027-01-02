"""Managed HTTP creation, real play and cold Replay of an allowlisted compiled template."""
from tests.api.test_gen2_managed_auto_runner import invoke
from tests.support.gen2_http import run_cli
from tests.support.gen2_managed import call, create, played_evidence, route, serve_managed

PROFILE = "synthetic-w52-phase-entry-v1"
EVENT = "synthetic-managed-phase"
FLAGS = ("--execute-reviewed", "--confirm-results")


def _admit(client):
    listed = call(client, "GET", "/admin/gen2/capabilities", 200).json()["profiles"]
    assert PROFILE not in {row["id"] for row in listed}
    capability = call(client, "GET", f"/admin/gen2/profiles/{PROFILE}", 200).json()
    assert capability["edition_portfolio"] == [{"edition_id": EVENT, "label": "Synthetic W52 split dates"}]
    assert capability["source_fingerprint"] == "61a1713e88d1c0e3a9b11b9da54c05f0aaa156a860d78ddb80a8b547eb215826"
    name = "Managed split publications"
    initial = {"display_name": name, "profile_id": PROFILE}
    call(client, "POST", "/admin/gen2/runs/preview", 422, data=dict(initial, package_path="foreign.json"))
    call(client, "POST", "/admin/gen2/runs/preview", 422, data=dict(initial, profile_id=PROFILE+"-other"))
    stale = dict(initial, preview_fingerprint="e"*64, command_id="different-preview")
    call(client, "POST", "/admin/gen2/runs/confirm", 409, data=stale)
    return create(client, name, PROFILE, "managed-split-publications")


def _check_saved_ranking(client, url, finale, view):
    history = f"{url}/saved-revisions/{finale['saved_head']}/ranking"
    ranking = call(client, "GET", history, 200).json()
    expected = view["state"]["rankings"][-1]
    assert ranking["ranking_week"] == expected["week"]
    assert max(row["points"] for row in ranking["rows"]) >= 100
    assert [(r["player_id"], r["points"]) for r in ranking["rows"]] == [
        (r["player_id"], r["points"]) for r in expected["rows"][:len(ranking["rows"])]
    ]


def test_managed_split_template_reopens_after_draw_and_replays(tmp_path):
    root = tmp_path / "owned"
    with serve_managed(root) as (client, base, _):
        career = _admit(client)
        url = route(career, "calendar-tour")
        birth = call(client, "GET", url, 200).json()
        first = invoke(base, career, birth["saved_head_revision_id"], budget=50, target=8, flags=FLAGS)
        assert first["reason"] == "target_reached"
        saved = call(client, "GET", url, 200).json()
        row, = saved["state"]["editions"]
        assert row["canonical_binding"]["draw_input"]["event_id"] == EVENT
    with serve_managed(root) as (client, base, _):
        reopened = call(client, "GET", url, 200).json()
        assert reopened["tour_fingerprint"] == saved["tour_fingerprint"]
        finale = invoke(base, career, first["saved_head"], budget=25, target=10, flags=FLAGS)
        assert finale["reason"] == "target_reached"
        view = call(client, "GET", url, 200).json()
        assert view["saved"] and view["saved_head_revision_id"] == finale["saved_head"]
        evidence = played_evidence(client, url, view, EVENT)
        matches = evidence["matches"]
        assert len(matches) == 11 and all(item["rally_count"] for item in matches)
        assert len(evidence["results"]) == 12
        _check_saved_ranking(client, url, finale, view)
        print("managed matches", len(matches), "rallies", sum(m["rally_count"] for m in matches), flush=True)
    (database,) = root.rglob("career.sqlite")
    replay = run_cli("audit", database, "--run", career["run_id"], "--branch", career["branch_id"])
    steps = first["steps"] + finale["steps"]
    assert replay["anchor"] == "not-used" and replay["steps"] == len(steps)
    assert replay["head"] == finale["saved_head"]
