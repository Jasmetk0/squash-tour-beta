"""Browser-safe round projections require the exact Admin proposal and original Saved Draw."""
from collections import Counter
import json

import pytest

from beta_engine.application.atp_knockout_schedule_preview import ATPKnockoutSchedulePreviewRequest
from beta_engine.application.saved_atp_scheduled_feeders import SavedATPScheduledFeederService
from beta_engine.domain.run_packages import canonical_hash
from tests.api.test_atp_reference_draft_recovery import _command
from tests.api.test_atp_saved_run_week_preview_api import _make_run
from tests.api.test_saved_revision_history_api import ApiServer, _request
from tests.api.viewer_saved_revision_helpers import save_simulation
from tests.support.atp_saved_draw import CASES, stage_saved_draws
from tests.support.atp_scheduled_results import verify_schedule_play

pytestmark = pytest.mark.smoke


def _proposal(tour, eid):
    code, catalog = _request("GET", tour)
    assert code == 200
    entry, = [e for e in catalog["entries"] if e["profile"]["occurrence_id"] == eid]
    clock = catalog["run_calendar"]

    def rounds(source, slots):
        week, = entry[source]["run_weeks"]
        position = {"calendar": clock, "season_index": week["season_index"], "week": week["season_week"]}
        return [{"week": position, "slot": slot} for slot in slots]

    body = {"expected_saved_head": catalog["saved_head_revision_id"],
            "expected_profile_fingerprint": entry["profile_fingerprint"],
            "schedule": {"calendar": clock, "qualification": rounds("qualification_calendar_projection", (2, 4)),
                         "main": rounds("calendar_projection", (1, 3, 5, 7, 9))}}
    path = tour + "/" + eid
    code, response = _request("POST", path + "/schedule-preview", body)
    assert code == 200, response
    return path + "/feeder-preview", body, response


def _check(tour, eid, draw, service):
    path, body, proposal = _proposal(tour, eid)
    query = path + "?schedule_preview="
    url = query + proposal["preview_fingerprint"]
    code, reviewed = _request("POST", url, body)
    assert code == 200, reviewed
    assert _request("POST", url, body) == (code, reviewed)
    assert reviewed["review_fingerprint"] == canonical_hash({k: v for k, v in reviewed.items() if k != "review_fingerprint"})
    assert reviewed["occurrence_id"] == eid and reviewed["saved_head_revision_id"] == body["expected_saved_head"]
    assert reviewed["schema_version"] == "saved_atp_round_review.v1"
    assert reviewed["schedule_preview"] == proposal["preview_fingerprint"]
    assert reviewed["qualification_blocking_main"] and not reviewed["sporting_execution_ready"]
    assert not reviewed["run_mutated"] and reviewed["readiness_scope"] == "scheduled_feeder_only"
    # Keep exactly the Saved binding observed by Admin. The component below
    # consumes that plan with fixture players without changing the source Run.
    prepared = service.prepare(
        run_id=draw.run_id, branch_id=draw.branch_id, occurrence_id=eid,
        request=ATPKnockoutSchedulePreviewRequest.model_validate_json(json.dumps(body)),
        schedule_preview=proposal["preview_fingerprint"],
    )
    assert prepared.fingerprint == reviewed["feeder_plan_fingerprint"]
    assert prepared.source_saved_revision_id == reviewed["saved_head_revision_id"]
    assert prepared.source_saved_content_hash == reviewed["source_content_hash"]
    plan = reviewed["match_plan"]
    assert plan["draw_fingerprint"] == draw.fingerprint
    assert plan["schedule_fingerprint"] == proposal["schedule_fingerprint"]
    assert plan["fingerprint"] == canonical_hash({k: v for k, v in plan.items() if k != "fingerprint"})
    slots = Counter((m["draw_type"], m["round_number"]) for m in plan["matches"])
    main, wc = CASES[eid]
    shape = reviewed["initial_template"]
    assert reviewed["template_projection_fingerprint"] == canonical_hash(shape)
    template = shape["template"]
    assert shape["edition"]["template_fingerprint"] == canonical_hash(template)
    assert shape["edition"]["edition_id"] == eid and shape["initial_draw_input_schema"].endswith(".v3")
    assert not shape["sporting_execution_ready"] and not shape["blockers"]
    assert shape["nominal_played_match_count"] == len(plan["matches"])
    assert template["qualification_sections"] == [4] * 4 and template["qualification_seeds"] == 4
    assert template["qualification_seed_policy"] == "master-classic.v1"
    assert not template["qualification_wild_cards"] and template["main_seeds"] == 8
    assert (template["direct_main_entrants"], template["main_wild_cards"]) == (main-4-wc, wc)
    assert [slots["main", i] for i in range(1, 6)] == [main-16, 8, 4, 2, 1]
    assert [slots["qualification", i] for i in (1, 2)] == [8, 4]
    assert len(plan["bye_match_ids"]) == 32 - main
    actual = set()
    for match in plan["matches"]:
        assert match["position"] == proposal["schedule"][match["draw_type"]][match["round_number"] - 1]
        actual.add(match["match_id"])
    assert actual.isdisjoint(plan["bye_match_ids"]) and len(actual) == main + 11
    pairs = reviewed["opening_pairs"]
    assert len(pairs) == 8 and all(set(pair) == {"match_id", "player_ids"} for pair in pairs)
    assert {pid for pair in pairs for pid in pair["player_ids"]} == {
        seat.player_id for section in draw.qualification_brackets for seat in section.slots
    }
    # The existing response still carries its original exact match inputs.
    code, original = _request("POST", path, body)
    assert code == 200 and original["schema_version"] == "saved_atp_scheduled_feeder_preview.v1"
    assert original["feeder_plan_fingerprint"] == reviewed["feeder_plan_fingerprint"]
    assert pairs == [{k: row[k] for k in ("match_id", "player_ids")} for row in original["initial_round_matches"]]
    assert _request("POST", query + "malformed", body)[0] == 422
    assert _request("POST", query + "a"*64, body)[0] == 409
    body["schedule"]["qualification"][0]["slot"] = 1
    assert _request("POST", url, body)[0] == 409
    return proposal["preview_fingerprint"], prepared


def test_two_authentic_saved_draws_and_one_missing_after_cold_restart(tmp_path):
    db = f"sqlite:///{tmp_path/'atp-rounds.db'}"
    with ApiServer(database_url=db) as server:
        run, branch = _make_run(server, name="Synthetic Draw review", start=2024, count=3)
        root = f"/admin/runs/{run}/branches/{branch}"
        package = server.base_url + root + "/packages/source-atp-reference-calendar"
        working = f"/run-containers/{run}/branches/{branch}/working-draft"
        editions = root + "/calendar-tour/atp-source-editions"
        code, preview = _request("POST", package + "/preview", {})
        assert code == 200
        code, staged = _request("POST", package + "/confirm", _command(preview, "round-source"))
        assert code == 200
        assert _request("POST", server.base_url + working + "/save", {"expected_draft_version": staged["draft_version"]})[0] == 201
        draws = stage_saved_draws(server.app.state.runtime.repository, run, branch)
        path, body, old = _proposal(server.base_url + editions, "atp_2025_stuttgart")
        code, error = _request("POST", path + "?schedule_preview=" + old["preview_fingerprint"], body)
        assert code == 409 and "Manual Save" in error["detail"]["message"]
        save_simulation(server, run, branch)
    with ApiServer(database_url=db) as server:
        tour = server.base_url + editions
        draft = server.base_url + working
        before = _request("GET", draft)
        assert before[0] == 200
        service = SavedATPScheduledFeederService(server.app.state.runtime.repository)
        checks = {eid: _check(tour, eid, draw, service) for eid, draw in draws.items()}
        path, body, reviewed = _proposal(tour, "atp_2025_stuttgart")
        for stale in (old["preview_fingerprint"], checks["atp_2025_rotterdam"][0]):
            assert _request("POST", path + "?schedule_preview=" + stale, body)[0] == 409
        path, body, missing = _proposal(tour, "atp_2025_dallas")
        code, error = _request("POST", path + "?schedule_preview=" + missing["preview_fingerprint"], body)
        assert code == 409 and "Manual Save" in error["detail"]["message"]
        assert _request("GET", draft) == before
    totals = Counter()
    for _, plan in checks.values():
        totals.update(verify_schedule_play(plan))
    assert (totals["played"], totals["rows"], totals["byes"]) == (82, 84, 4)
    print("Reconciled the two reviewed Saved plans in memory", dict(totals), flush=True)
    with ApiServer(database_url=db) as server:
        assert _request("GET", server.base_url + working) == before
        service = SavedATPScheduledFeederService(server.app.state.runtime.repository)
        for _, plan in checks.values():
            assert service.reload(plan, run_id=run, branch_id=branch,
                                  expected_plan_fingerprint=plan.fingerprint) == plan
