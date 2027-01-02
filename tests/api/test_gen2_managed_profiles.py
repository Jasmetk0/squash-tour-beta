"""Existing approved geometry adapted through a versioned local profile."""

import json
import platform
import subprocess
import sys
from pathlib import Path

from tests.support.gen2_http import run_cli, save_request
from tests.support.gen2_managed import call, create, played_evidence, route, serve_managed
from tests.support.gen2_native_qmain import published_professionals

SNAPSHOT = "X-Gen2-Managed-Snapshot"
# Creation reviews of the same input with checkpoint.v1 and logical-week.v2 development.
PINNED_REVIEWS = {
    "3.11.16": ("13b59b2bf62818dfcb1b65ca80d78b004d545fbe1a7b80279f10ab3552b807a5",
                "34ad46a04ee5b94dd2ab5435a09af69da92a8a8b48f264754844e2835ee5f5fb"),
    "3.12.10": ("de33754c3bf6640e648b6ef5cb90aa301e7451f8ca33357c96cf53960a1e1452",
                "9eb0765a2630aff2171c36783b9ba688681af50e743981bbb48d87b33f11acf2"),
}


def _operate(client, url, key, action, *, data=None, edition_id=None):
    state = call(client, "GET", url, 200)
    raw = state.json()
    cmd = {"action": action, "command_id": key, "expected_saved_head": raw["saved_head_revision_id"],
           "expected_checkpoint_fingerprint": raw["checkpoint_fingerprint"],
           "expected_tour_fingerprint": raw["tour_fingerprint"], "operator_label": "Admin",
           "audit_reason": "Play reviewed second managed synthetic draw", "data": data or {},
           "edition_id": edition_id, "seed": 231}
    proof = call(client, "POST", url + "/preview", 200, data=cmd, snapshot=state.headers[SNAPSHOT]).json()
    response = call(client, "POST", url + "/execute", 201, snapshot=state.headers[SNAPSHOT], data={
        "command": proof["command"], "expected_preview_fingerprint": proof["preview_fingerprint"],
        "explicit_confirmation": True,
    })
    return response.json()


def _save(client, url):
    draft = call(client, "GET", url, 200)
    call(client, "POST", url + "/save", 201, data=save_request(draft.json()), snapshot=draft.headers[SNAPSHOT])
    return call(client, "GET", url, 200).json()


def test_preserves_previous_admission_hash_and_plays_second_managed_draw(tmp_path):
    with serve_managed(tmp_path / "owned") as (client, _, __):
        capabilities = call(client, "GET", "/admin/gen2/capabilities", 200).json()["profiles"]
        versions = {row["id"]: row for row in capabilities}
        old = versions["synthetic-w52-w4-v1"]
        assert old["source_fingerprint"] == "bbc1c3386bcf423afc6d120c7aa20925fd861f448d77674b28a83f6c0a3a3f2c"
        initial = call(client, "POST", "/admin/gen2/runs/preview", 200,
                       data={"display_name": "Přesný předchozí profil", "profile_id": old["id"]}).json()
        # Reconstruct the approved v1 input independently of the managed default.
        # Paired witness against f932444a, including the previous historical review.
        # The review names the exact Python version that generated the population.
        legacy, current = json.loads(subprocess.run(
            [sys.executable, "-m", "tests.api.test_gen2_managed_profiles", str(tmp_path / "review.sqlite")],
            check=True, timeout=60, capture_output=True, text=True,
        ).stdout)
        assert (legacy, current) == PINNED_REVIEWS.get(platform.python_version(), (legacy, current))
        historical = "da8e2d39be738c92257d033fee3c0036706829e89c324d79e6ee29b0bf420682"
        assert len({legacy, historical, current}) == 3
        assert initial["preview_fingerprint"] == current
        for previous in (legacy, historical):
            call(client, "POST", "/admin/gen2/runs/confirm", 409,
                 data={**initial, "preview_fingerprint": previous, "command_id": "obsolete-review"})
        assert call(client, "GET", "/admin/gen2/runs/pending", 200).json() == {"pending": []}
        new = versions["synthetic-w52-two-round-q-v1"]
        assert new["profile_schema"] == "managed_tour_profile.v1" and new["source_fingerprint"] != old["source_fingerprint"]
        run = create(client, "Dvoukolová kvalifikace", new["id"], "versioned-profile")
        url = route(run, "calendar-tour")
        _operate(client, url, "w2", "transition")
        saved = _save(client, url)
        entrants = published_professionals(saved)[:new["entry_count"]]
        assert len(entrants) == 7
        edition = new["edition_id"]
        _operate(client, url, "draw-review", "create-edition", data={
            "schema_version": new["adoption_schema"], "edition_id": edition, "player_ids": entrants,
        })
        _save(client, url)
        for week in (3, 4):
            _operate(client, url, f"w{week}", "transition")
            _save(client, url)
        for slot, expected in enumerate((2, 1, 2, 1), 1):
            result = _operate(client, url, f"slot-{slot}", "next-slot")
            assert result["slot"] == slot and len(result["match_ids"]) == expected
        _save(client, url)
        _operate(client, url, "confirmed-result", "confirm-result", edition_id=edition)
        _save(client, url)
        _operate(client, url, "w5", "transition")
        published = _save(client, url)
        evidence = played_evidence(client, url, published, edition)
        assert len(evidence["matches"]) == 6 and len(evidence["results"]) == 7
        assert all(m["rally_count"] > 0 for m in evidence["matches"])
        winner = next(m["winner_player_id"] for m in evidence["matches"] if m["slot"] == 2)
        assert any(winner in {m["player_a_id"], m["player_b_id"]} for m in evidence["matches"] if m["slot"] == 3)
        read = url + "/saved-revisions/" + published["saved_head_revision_id"] + "/ranking"
        ranking = call(client, "GET", read, 200).json()
        expected = published["state"]["rankings"][-1]
        assert ranking["ranking_week"] == expected["week"]
        assert [(r["player_id"], r["rank"], r["points"]) for r in ranking["rows"]] == [
            (r["player_id"], r["rank"], r["points"]) for r in expected["rows"]
        ]
        call(client, "GET", url + "/saved-revisions/unknown/ranking", 409)
    with serve_managed(tmp_path / "owned") as (client, _, __):
        cold = call(client, "GET", url, 200).json()
        assert cold == {**published, "draft_version": 0}
    (database,) = Path(tmp_path / "owned").rglob("career.sqlite")
    result = run_cli("audit", database, "--run", run["run_id"], "--branch", run["branch_id"])
    assert result["anchor"] == "not-used" and result["steps"] == 10
    assert result["head"] == published["saved_head_revision_id"]


def test_padded_profile_is_a_managed_playable_career_with_paginated_official_history(tmp_path):
    root = tmp_path / "owned"
    with serve_managed(root) as (client, _, __):
        cap = call(client, "GET", "/admin/gen2/capabilities", 200).json()
        profile = next(p for p in cap["profiles"] if p["id"] == "synthetic-w52-padded-qmain-v1")
        assert profile["entry_count"] == 21 and profile["adoption_schema"] == "native_qmain_adoption.v4"
        run = create(client, "Čtyři kvalifikační sekce", profile["id"], "versioned-padded-profile")
        url = route(run, "calendar-tour")
        event = profile["edition_id"]
        _operate(client, url, "w2", "transition")
        saved = _save(client, url)
        entrants = published_professionals(saved)[:profile["entry_count"]]
        assert len(entrants) == 21
        _operate(client, url, "padded-draw-review", "create-edition", data={
            "schema_version": profile["adoption_schema"], "edition_id": event, "player_ids": entrants,
        })
        _save(client, url)
        for week in (3, 4):
            _operate(client, url, f"w{week}", "transition")
            _save(client, url)
        for slot, expected in enumerate((4, 4), 1):
            played = _operate(client, url, f"slot-{slot}", "next-slot")
            assert played["slot"] == slot and len(played["match_ids"]) == expected
        q_saved = _save(client, url)
        assert q_saved["next_slot"]["number"] == 3

    with serve_managed(root) as (client, _, __):
        same = call(client, "GET", url, 200).json()
        assert same == {**q_saved, "draft_version": 0}
        for slot, expected in enumerate((5, 4, 2, 1), 3):
            played = _operate(client, url, f"slot-{slot}", "next-slot")
            assert played["slot"] == slot and len(played["match_ids"]) == expected
        _save(client, url)
        _operate(client, url, "confirmed-padded-result", "confirm-result", edition_id=event)
        _save(client, url)
        _operate(client, url, "w5", "transition")
        state = _save(client, url)
        evidence = played_evidence(client, url, state, event)
        assert len(evidence["matches"]) == 20
        assert all(m["rally_count"] for m in evidence["matches"])
        qualifiers = {m["winner_player_id"] for m in evidence["matches"] if m["slot"] == 2}
        main = {m[key] for m in evidence["matches"] if m["slot"] > 2 for key in ("player_a_id", "player_b_id")}
        assert len(qualifiers) == 4 and len(main) == 13 and qualifiers <= main
        history = f"{url}/saved-revisions/{state['saved_head_revision_id']}/ranking"
        first = call(client, "GET", history, 200).json()
        second = call(client, "GET", history + "?offset=30", 200).json()
        actual = state["state"]["rankings"][-1]
        assert first["next_offset"] == 30 and first["total_rows"] == second["total_rows"] == len(actual["rows"]) > 30
        assert second["next_offset"] is None and first["ranking_fingerprint"] == second["ranking_fingerprint"]
        assert [(r["player_id"], r["points"]) for r in (*first["rows"], *second["rows"])] == [
            (r["player_id"], r["points"]) for r in actual["rows"]
        ]
    (database,) = root.rglob("career.sqlite")
    receipt = run_cli("audit", database, "--run", run["run_id"], "--branch", run["branch_id"])
    assert receipt["anchor"] == "not-used" and receipt["head"] == state["saved_head_revision_id"]


if __name__ == "__main__":
    from beta_engine.experiment_gen2.internal import configure_internal_runtime

    configure_internal_runtime()
    from beta_engine.experiment_gen2.managed_profiles import package, resolve_profile
    from beta_engine.experiment_gen2.native_creation import create as preview

    path = sys.argv[1]
    profile = resolve_profile("synthetic-w52-w4-v1")
    reviews = []
    for mode in (None, "logical-week.v2"):
        result = preview(
            Path(path), name="Přesný předchozí profil", clock=profile.clock,
            generation=profile.generation, edition_package=package(profile), weekly_rng=mode,
        )
        reviews.append(result["preview_fingerprint"])
        assert not Path(path).exists()
    print(json.dumps(reviews))
