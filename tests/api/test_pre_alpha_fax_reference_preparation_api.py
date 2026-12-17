"""Real copied 1,000-player/80-Edition HTTP/SQLite preparation, stopping at OPEN policy.

The explicit zero and graded awards are disposable test inputs, never FAX canon.
No service, generator, Entry AI, driver response or persistence boundary is mocked.
"""
from pathlib import Path

import pytest

from beta_engine.application.calendar_package_run_adapter import CalendarPackageRunAdapter
from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.calendar.run_week_position import RunWeekPosition
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.infrastructure.db.initial_world_state import load_saved_initial_world
from beta_engine.infrastructure.db.player_lifecycle_state import load_saved_lifecycle
from beta_engine.infrastructure.db.run_entry_decision_slots import load_saved_run_entry_decision_slots
from beta_engine.infrastructure.db.run_package_state import load_saved_run_package_state
from beta_engine.infrastructure.db.saved_revision_rankings import load_saved_ranking_component
from tests.api.fax_reference_points import configure_fax_test_points
from tests.api.test_player_generation_calendar_gate import _dump
from tests.api.test_saved_revision_history_api import ApiServer, _request
from tests.support.fax_reference import (
    FAX_REFERENCE_V1_SOURCE_TREE_HASH,
    compute_source_tree_hash,
    copy_reference_source,
    fax_opening_plan,
)

pytestmark = pytest.mark.smoke


def _configured_server(database_url, source_root, points_path):
    server = ApiServer(database_url=database_url)
    server.app.state.world_packages_root = source_root
    server.app.state.season_category_points_registry_path = points_path
    return server


def _freeze_week_one(pre_alpha):
    ranking_url = pre_alpha + "/fax-current-week/ranking-snapshots"
    code, ranking = _request("GET", ranking_url + "/preview")
    assert code == 200, ranking
    assert ranking["current_week"] == {"season_index": 0, "week": 1}
    assert ranking["event_ids"] == ["FAX-ACCEPT-WT-001", "FAX-ACCEPT-WT-002"]
    ranking_command = {"command_id": "fax-ranking-snapshots", "expected_preview_fingerprint": ranking["preview_fingerprint"]}
    code, adopted = _request("POST", ranking_url + "/apply", ranking_command)
    assert code == 201 and adopted["all_ranking_snapshots_ready"], adopted
    code, retry = _request("POST", ranking_url + "/apply", ranking_command)
    assert code == 201 and retry["exact_retry_event_ids"] == ranking["event_ids"], retry

    entry_url = pre_alpha + "/fax-current-entry"
    code, entry = _request("GET", entry_url + "/preview")
    assert code == 200 and not entry["persisted"], entry
    assert entry["event_ids"] == ranking["event_ids"]
    assert entry["decision_count"] > 0
    entry_command = {"command_id": "fax-entry-slot", "expected_preview_fingerprint": entry["preview_fingerprint"]}
    code, entry_result = _request("POST", entry_url + "/apply", entry_command)
    assert code == 201 and entry_result["adoption"] == "committed", entry_result
    assert entry_result["validation_required"]
    assert entry_result["validation_policy_status"] == "automatic_policy_unresolved"
    return entry


def test_real_fax_reference_prepares_entry_and_reopens_at_unresolved_policy(tmp_path):
    repository_root = Path(__file__).resolve().parents[2]
    built_in = repository_root / "config/world_packages/official_fax_world"
    assert compute_source_tree_hash(built_in) == FAX_REFERENCE_V1_SOURCE_TREE_HASH
    source = copy_reference_source(
        repository_root=repository_root,
        destination=tmp_path / "world-packages/official_fax_world",
    )
    source_root = source.root.parent
    points_path = tmp_path / "category-points.json"
    database_url = f"sqlite:///{tmp_path / 'fax-reference.db'}"
    with _configured_server(database_url, source_root, points_path) as server:
        points_url = server.base_url + "/admin/seasons/2000/2001/category-points"
        code, points = _request("POST", points_url + "/initialize")
        assert code == 200, points
        tables = {}
        for row in points["categories"]:
            if row["category"] not in {"GOLD", "PLATINUM"}:
                continue
            tables[row["category"]] = {
                **row["ranking_points_table"],
                **{stage: 0 for stage in (
                    "qualification_winner", "qualification_final",
                    "qualification_semifinal", "qualification_round",
                )},
            }
            code, updated = _request("PUT", points_url + "/" + row["category"], {
                "ranking_points_table": tables[row["category"]],
            })
            assert code == 200, updated

        reference_url = server.base_url + "/run-containers/pre-alpha/fax-reference"
        request = {
            "display_name": "Disposable FAX reference integration",
            "world_package_id": "official_fax_world", "target_pool_size": 1000,
            "seed": 200001,
        }
        code, preview = _request("POST", reference_url + "/preview", request)
        assert code == 200 and preview["ready_to_materialize"], preview
        assert preview["world_tour_edition_count"] == 80
        assert preview["incomplete_points_event_ids"] == []
        # A changed authored award invalidates the reviewed source before ANY Run exists.
        changed_table = {**tables["PLATINUM"], "champion": 2501}
        assert _request("PUT", points_url + "/PLATINUM", {"ranking_points_table": changed_table})[0] == 200
        code, stale = _request("POST", reference_url + "/materialize", {
            "request": request, "expected_preview_fingerprint": canonical_hash(preview),
        })
        assert code == 409 and "changed since review" in stale["detail"]["message"], stale
        repo = server.app.state.runtime.repository
        assert repo.list_run_containers() == []

        code, preview = _request("POST", reference_url + "/preview", request)
        assert code == 200, preview
        code, materialized = _request("POST", reference_url + "/materialize", {
            "request": request, "expected_preview_fingerprint": canonical_hash(preview),
        })
        assert code == 201, materialized
        profile = materialized["acceptance_profile"]
        assert profile["ready_for_long_acceptance"]
        assert profile["initial_player_count"] == 1000
        assert profile["world_tour_edition_count"] == 80
        assert profile["timeline_season_count"] == 50
        run_id, branch_id = materialized["run_id"], materialized["branch_id"]
        root = server.base_url + f"/admin/runs/{run_id}/branches/{branch_id}/authoritative-simulation"
        pre_alpha = root + "/pre-alpha"
        saved_id = materialized["saved_revision_id"]
        saved = repo.get_branch_saved_revision(revision_id=saved_id)
        world = load_saved_initial_world(saved.payload, run_id=run_id, branch_id=branch_id)
        player_ids = tuple(player.player_id for player in world.players)
        assert len(set(player_ids)) == len(player_ids) == 1000
        assert repo.verify_branch_saved_revision_hash(revision_id=saved_id)
        # Changing LIVE global input cannot retroactively alter the copied Saved source.
        assert _request("PUT", points_url + "/PLATINUM", {"ranking_points_table": {"champion": 99999}})[0] == 200
        assert _request("GET", pre_alpha + "/fax-acceptance-profile") == (200, profile)

        # Deliberately damaged disposable contexts must never be advertised ready.
        from sqlalchemy import select

        from beta_engine.infrastructure.db.models import (
            BranchWorkingDraftModel,
            RunBranchModel,
        )
        from tests.api.test_player_generation_calendar_gate import _dump
        for damage in ("read_only", "dirty", "stale"):
            with repo._session_factory.begin() as session:
                branch = session.get(RunBranchModel, branch_id)
                draft = session.scalar(select(BranchWorkingDraftModel).where(BranchWorkingDraftModel.branch_id == branch_id))
                if damage == "read_only": branch.read_only = True
                elif damage == "dirty": draft.status = "dirty"
                else: draft.base_revision_id = "stale-reference"
            before = _dump(tmp_path / "fax-reference.db")
            code, blocked = _request("GET", pre_alpha + "/fax-acceptance-profile")
            assert code == 200 and not blocked["ready_for_long_acceptance"], blocked
            assert blocked["initial_player_count"] == 1000 and blocked["world_tour_edition_count"] == 80
            expected = "FAX_ACCEPTANCE_BRANCH_READ_ONLY" if damage == "read_only" else "FAX_ACCEPTANCE_SAVED_DRAFT_REQUIRED"
            assert expected in {issue["code"] for issue in blocked["issues"]}
            code, denied = _request("POST", pre_alpha + "/fax-long-acceptance/probe", {
                "command_id": "blocked-context", "operator_label": "Admin", "audit_reason": "Reject unsaved or protected input.",
            })
            assert code == 409 and expected in denied["detail"]["message"], denied
            assert _dump(tmp_path / "fax-reference.db") == before
            with repo._session_factory.begin() as session:
                session.get(RunBranchModel, branch_id).read_only = False
                draft = session.scalar(select(BranchWorkingDraftModel).where(BranchWorkingDraftModel.branch_id == branch_id))
                draft.status = "clean"
                draft.base_revision_id = saved_id
            assert _request("GET", pre_alpha + "/fax-acceptance-profile") == (200, profile)

        from tests.api.fax_saved_input_proof import verify_saved_inputs
        verify_saved_inputs(repo, run_id, branch_id, saved_id, profile, tmp_path / "fax-reference.db", pre_alpha)

        entry = _freeze_week_one(pre_alpha)
        code, gate = _request("GET", pre_alpha + "/fax-entry-validation-policy-gate")
        assert code == 200, gate
        assert gate["current_entry_slot_frozen"]
        assert gate["current_entry_slot_fingerprint"] == entry["slot_fingerprint"]
        assert gate["current_entry_decision_count"] == entry["decision_count"]
        assert gate["current_blocker_code"] == "application_validation_policy_unresolved"
        assert not gate["current_entry_validation_resolved"]
        code, probe = _request("POST", pre_alpha + "/fax-long-acceptance/probe", {
            "command_id": "fax-real-probe", "operator_label": "Admin",
            "audit_reason": "Find the real OPEN policy boundary without fabricating a validation.",
        })
        assert code == 201, probe
        assert probe["execution_status"] == "blocked"
        assert probe["checkpoint"] == "entry_process_required"
        assert probe["release_policy_blocker"] == "application_validation_policy_unresolved"
        assert probe["release_policy_gate_fingerprint"] == gate["gate_fingerprint"]
        assert probe["completed_season_count"] == 0
        assert probe["execution_fingerprint"] is not None
        assert repo.get_branch_saved_revision(revision_id=saved_id) == saved

    # A fresh server, engine and SQLite connection must report the SAME real authority.
    with _configured_server(database_url, source_root, points_path) as restarted:
        repo = restarted.app.state.runtime.repository
        pre_alpha = restarted.base_url + f"/admin/runs/{run_id}/branches/{branch_id}/authoritative-simulation/pre-alpha"
        assert _request("GET", pre_alpha + "/fax-acceptance-profile") == (200, profile)
        assert _request("GET", pre_alpha + "/fax-entry-validation-policy-gate") == (200, gate)
        assert repo.get_branch_saved_revision(revision_id=saved_id) == saved
        assert repo.verify_branch_saved_revision_hash(revision_id=saved_id)
        reopened = load_saved_initial_world(saved.payload, run_id=run_id, branch_id=branch_id)
        assert tuple(player.player_id for player in reopened.players) == player_ids
    assert compute_source_tree_hash(source.root) == FAX_REFERENCE_V1_SOURCE_TREE_HASH
    assert compute_source_tree_hash(built_in) == FAX_REFERENCE_V1_SOURCE_TREE_HASH


def _check_opening_timing(branch_url, package_id, calendar, event_ids):
    # Owner-approved dates are inputs, not evidence that these events happened.
    plan = fax_opening_plan()
    assert plan["schema_version"] == "fax_reference_opening.v1"
    assert plan["edition_ids"] == event_ids
    assert package_id == CalendarPackageRunAdapter.package_id_for_season(plan["season"])
    year = plan["calendar_year"]
    play = calendar.season_to_calendar(0, 1)
    assert (play.calendar_year, play.year_week) == (year, plan["play_year_week"])
    main_open, main_close = plan["main_entry_year_weeks"]
    (q_week,) = plan["qualification_entry_year_weeks"]
    assert plan["announcement_year_week"] < main_open < main_close < q_week
    assert plan["initial_ranking_publication_year_week"] == main_close
    assert q_week < plan["draw_year_week"] < play.year_week
    assert plan["requires_historical_ranking_evidence"] is True
    assert plan["requires_turn_pro_before_application_or_wild_card"] is True
    for week in (plan["announcement_year_week"], main_open, main_close, q_week, plan["draw_year_week"]):
        assert calendar.calendar_to_season(year, week) is None

    # The earliest representable Main opening still cannot precede W1 play.
    opening = RunWeekPosition(calendar=calendar, season_index=0, week=1)
    for event_id in event_ids:
        timing = f"{branch_url}/packages/calendar/{package_id}/editions/{event_id}/entry-timing"
        code, current = _request("GET", timing)
        assert code == 200 and current["timing"] is None, current
        assert current["blockers"][0]["code"] == "entry_timing_missing"
        assert current["automatic_eligibility_status"] == "not_implemented"
        code, rejected = _request("POST", timing + "/preview", {
            "timing": {"main_open": opening.model_dump(mode="json")},
        })
        assert code == 409 and "Entry windows must finish before Edition play" in rejected["detail"], rejected
        assert _request("GET", timing) == (200, current)


@pytest.mark.pr_critical
def test_fax_graded_points_save_and_reopen_before_w1_application_review(tmp_path):
    source = copy_reference_source(
        repository_root=Path(__file__).resolve().parents[2],
        destination=tmp_path / "world-packages/official_fax_world",
    )
    assert source.source_tree_hash == FAX_REFERENCE_V1_SOURCE_TREE_HASH
    db = f"sqlite:///{tmp_path / 'fax-graded.db'}"
    points = tmp_path / "fax-test-points-v1.json"
    with _configured_server(db, source.root.parent, points) as server:
        tables = configure_fax_test_points(server, tmp_path)
        url = server.base_url + "/run-containers/pre-alpha/fax-reference"
        code, preview = _request("POST", url + "/preview", {
            "display_name": "FAX graded Q awards v1", "world_package_id": source.world_id,
            "seed": 200001, "target_pool_size": 1000,
        })
        assert code == 200 and preview["ready_to_materialize"], preview
        assert preview["point_blockers"] == []
        code, copy = _request("POST", url + "/materialize", {
            "request": preview["request"], "expected_preview_fingerprint": canonical_hash(preview),
        })
        assert code == 201, copy
        profile = copy["acceptance_profile"]
        assert profile["ready_for_long_acceptance"] and profile["editable_run"]
        assert profile["initial_player_count"] == 1000 and profile["world_tour_edition_count"] == 80
        scope = {"run_id": copy["run_id"], "branch_id": copy["branch_id"]}
        branch = f"/admin/runs/{copy['run_id']}/branches/{copy['branch_id']}"
        sim = branch + "/authoritative-simulation"
        entry = _freeze_week_one(server.base_url + sim + "/pre-alpha")
        assert entry["decision_slot_ordinal"] == 1
        # The published ranking and both newly adopted snapshots are saveable.
        # Save explicitly before creating a Full Simulation parent.
        save = server.base_url + branch + "/ranking-candidates/save"
        code, review = _request("GET", save + "/preview")
        assert code == 200 and review["can_save"], review
        assert review["saved_head_revision_id"] == copy["saved_revision_id"]
        code, receipt = _request("POST", save, {
            "expected_draft_version": review["draft_version"],
            "expected_ranking_fingerprint": review["ranking_fingerprint"],
        })
        assert code == 201, receipt
        saved_id = receipt["saved_revision"]["revision_id"]
        assert saved_id != copy["saved_revision_id"]

    with _configured_server(db, source.root.parent, points) as restarted:
        repo = restarted.app.state.runtime.repository
        assert repo.get_branch_revision_state(branch_id=copy["branch_id"]).saved_head_revision_id == saved_id
        assert repo.verify_branch_saved_revision_hash(revision_id=saved_id)
        saved = repo.get_branch_saved_revision(revision_id=saved_id)
        clock = RunCalendar.from_metadata(saved.payload["run"]["run_calendar"])
        assert clock == RunCalendar.fax_default()
        initial = load_saved_initial_world(saved.payload, **scope)
        (lifecycle,) = load_saved_lifecycle(saved.payload, **scope)
        active = {player.player_id for player in lifecycle.players if player.status == "active"}
        assert len(active) == 1000 and active == {player.player_id for player in initial.players}
        (slot,) = load_saved_run_entry_decision_slots(saved.payload, **scope)
        assert slot.fingerprint == entry["slot_fingerprint"]
        assert len(slot.decisions) == entry["decision_count"]
        assert {decision.player_id for decision in slot.decisions} <= active
        assert {decision.event_id for decision in slot.decisions} == set(entry["event_ids"])
        ranking = load_saved_ranking_component(saved.payload, **scope)
        snapshots = ranking.tournament_ranking_snapshot_authorities
        assert len(snapshots) == 2 and {s.event_id for s in snapshots} == set(entry["event_ids"])
        assert {s.ranking_snapshot_fingerprint for s in snapshots} == {copy["initial_ranking_fingerprint"]}
        packages = load_saved_run_package_state(saved.payload, **scope)
        events = CalendarPackageRunAdapter.project_calendar(
            packages, package_id=profile["calendar_package_id"],
        ).calendar.events
        assert {e.event_id for e in events} == {f"FAX-ACCEPT-WT-{i:03d}" for i in range(1, 81)}
        assert all(e.ranking_points_table == tables[e.category] for e in events)
        opening = [e for e in events if e.season_week == 1]
        assert {e.event_id for e in opening} == set(entry["event_ids"])
        assert all("native_announcement_week" not in e.event_level_overrides for e in opening)
        _check_opening_timing(
            restarted.base_url + branch, profile["calendar_package_id"], clock, entry["event_ids"],
        )
        code, position = _request("GET", restarted.base_url + sim + "/position")
        assert code == 200 and position["current_slot_kind"] == "entry", position
        assert position["eligible_match_ids"] == []
        pre_alpha = restarted.base_url + sim + "/pre-alpha"
        code, gate = _request("GET", pre_alpha + "/fax-entry-validation-policy-gate")
        assert code == 200 and gate["current_entry_slot_fingerprint"] == slot.fingerprint, gate
        assert not gate["current_entry_validation_resolved"]
        code, probe = _request("POST", pre_alpha + "/fax-long-acceptance/probe", {
            "command_id": "graded-w1", "operator_label": "Admin",
            "audit_reason": "Inspect the first blocker after Saved Entry decisions.",
        })
        assert code == 201 and probe["execution_status"] == "blocked", probe
        assert probe["checkpoint"] == "entry_process_required"
        assert probe["release_policy_blocker"] == "application_validation_policy_unresolved"
        assert probe["release_policy_gate_fingerprint"] == gate["gate_fingerprint"]
        assert probe["completed_season_count"] == 0
        assert repo.get_branch_saved_revision(revision_id=saved_id) == saved
    assert compute_source_tree_hash(source.root) == FAX_REFERENCE_V1_SOURCE_TREE_HASH


def _check_no_w1_substitution(base_url, branch, profile, db_path):
    api = base_url + branch + "/authoritative-simulation/pre-alpha"
    before = _dump(db_path)
    assert _request("GET", api + "/fax-acceptance-profile") == (200, profile)
    for path in ("/fax-current-week/ranking-snapshots", "/fax-current-entry"):
        for method, suffix, args in (
            ("GET", "/preview", ()),
            ("POST", "/apply", ({"command_id": "no-w1", "expected_preview_fingerprint": "a" * 64},)),
        ):
            code, result = _request(method, api + path + suffix, *args)
            assert code == 409, result
            detail = result["detail"]["message"]
            assert "FAX_PRESTART_EVIDENCE_REQUIRED" in detail and "YW31" in detail, result
    code, probe = _request("POST", api + "/fax-long-acceptance/probe", {
        "command_id": "opening-plan-probe", "operator_label": "Admin",
        "audit_reason": "Check the approved historical opening before starting a parent.",
    })
    assert code == 409 and "FAX_PRESTART_EVIDENCE_REQUIRED" in probe["detail"]["message"], probe
    assert _dump(db_path) == before


def _check_next_entry_windows(branch_url, packages, package_id, clock, db_path):
    # Sensitivity check only. No announcement is inferred or persisted. Even
    # allowing notice in W1, the earliest Main opening would be W2 (§13.9).
    events = CalendarPackageRunAdapter.project_calendar(packages, package_id=package_id).calendar.events
    early = {e.event_id: e.start_season_week for e in events if 1 < e.start_season_week <= 5}
    assert early == {
        "FAX-ACCEPT-WT-003": 2, "FAX-ACCEPT-WT-004": 3,
        "FAX-ACCEPT-WT-005": 4, "FAX-ACCEPT-WT-006": 4, "FAX-ACCEPT-WT-007": 5,
    }
    opening = RunWeekPosition(calendar=clock, season_index=0, week=2)
    before = _dump(db_path)
    for event_id, play in early.items():
        timing = f"{branch_url}/packages/calendar/{package_id}/editions/{event_id}/entry-timing"
        code, result = _request("POST", timing + "/preview", {
            "timing": {"main_open": opening.model_dump(mode="json")},
        })
        if play < 5:
            assert code == 409 and "Entry windows must finish before Edition play" in result["detail"], result
            continue
        assert code == 200 and result["can_confirm_configuration"], result
        assert result["resolved"]["main_close"]["week"] == 3
        assert result["resolved"]["qualification_close"]["week"] == 4
        assert result["resolved"]["ranking_publication_week"]["week"] == 3
        assert not result["ranking_will_be_bound"] and not result["timing_and_ranking_ready"]
        assert {b["code"] for b in result["blockers"]} == {"ranking_publication_missing"}
    assert _dump(db_path) == before


@pytest.mark.pr_critical
def test_fax_opening_plan_survives_restart_without_using_the_w1_ranking(tmp_path):
    source = copy_reference_source(
        repository_root=Path(__file__).resolve().parents[2],
        destination=tmp_path / "world-packages/official_fax_world",
    )
    path = tmp_path / "fax-opening.db"
    db = f"sqlite:///{path}"
    points = tmp_path / "fax-test-points-v1.json"
    plan = fax_opening_plan()
    with _configured_server(db, source.root.parent, points) as server:
        configure_fax_test_points(server, tmp_path)
        url = server.base_url + "/run-containers/pre-alpha/fax-reference"
        request = {
            "display_name": "FAX approved opening v1", "world_package_id": source.world_id,
            "seed": 200001, "target_pool_size": 1000, "opening_plan": plan,
        }
        code, preview = _request("POST", url + "/preview", request)
        assert code == 200 and preview["ready_to_materialize"], preview
        assert preview["request"]["opening_plan"] == plan
        code, copy = _request("POST", url + "/materialize", {
            "request": preview["request"], "expected_preview_fingerprint": canonical_hash(preview),
        })
        assert code == 201 and copy["authoritative_world_initialized"], copy
        profile = copy["acceptance_profile"]
        assert profile["editable_run"] and not profile["ready_for_long_acceptance"]
        assert profile["initial_player_count"] == 1000 and profile["world_tour_edition_count"] == 80
        assert [i["code"] for i in profile["issues"] if i["severity"] == "error"] == [
            "FAX_PRESTART_EVIDENCE_REQUIRED"
        ]
        branch = f"/admin/runs/{copy['run_id']}/branches/{copy['branch_id']}"
        _check_no_w1_substitution(server.base_url, branch, profile, path)

    with _configured_server(db, source.root.parent, points) as reopened:
        repo = reopened.app.state.runtime.repository
        scope = {"run_id": copy["run_id"], "branch_id": copy["branch_id"]}
        saved_id = copy["saved_revision_id"]
        assert repo.get_branch_revision_state(branch_id=copy["branch_id"]).saved_head_revision_id == saved_id
        assert repo.verify_branch_saved_revision_hash(revision_id=saved_id)
        saved = repo.get_branch_saved_revision(revision_id=saved_id)
        packages = load_saved_run_package_state(saved.payload, **scope)
        (version,) = [v for v in packages.package_versions if v.package_id == profile["calendar_package_id"]]
        assert version.provenance["fax_reference_opening"] == plan
        assert version.source_fingerprint == preview["calendar_source_fingerprint"] == copy["calendar_source_fingerprint"]
        ranking = load_saved_ranking_component(saved.payload, **scope)
        assert not ranking.tournament_ranking_snapshot_authorities
        assert not load_saved_run_entry_decision_slots(saved.payload, **scope)
        (lifecycle,) = load_saved_lifecycle(saved.payload, **scope)
        assert not lifecycle.policy.requires_turn_pro
        assert len({p.player_id for p in lifecycle.players if p.status == "active"}) == 1000
        events = CalendarPackageRunAdapter.project_calendar(packages, package_id=version.package_id).calendar.events
        assert len(events) == 80
        for event in events:
            assert not {"native_announcement_week", "entry_timing"} & event.event_level_overrides.keys()
        clock = RunCalendar.from_metadata(saved.payload["run"]["run_calendar"])
        _check_opening_timing(reopened.base_url + branch, version.package_id, clock, plan["edition_ids"])
        _check_no_w1_substitution(reopened.base_url, branch, profile, path)
        _check_next_entry_windows(reopened.base_url + branch, packages, version.package_id, clock, path)
    assert compute_source_tree_hash(source.root) == FAX_REFERENCE_V1_SOURCE_TREE_HASH
