"""Actual Player Package HTTP -> Package authority -> SQLite -> Save -> restart.

Every player/country is synthetic. No direct writes install population or match
outcomes. Fault injection verifies the real authority transaction; one deliberate
SQLite marker corruption checks that reads and Save reject forged Draft evidence.
"""
from __future__ import annotations

from copy import deepcopy
import json
from urllib.parse import quote

import pytest
from sqlalchemy import select

from beta_engine.application.run_package_service import RunPackageService
from beta_engine.domain.run_packages import CanonicalPackageDocument, PackageType
from beta_engine.infrastructure.db.initial_world_state import get_initial_world
from beta_engine.infrastructure.db.models import BranchSavedRevisionModel, BranchWorkingDraftModel
from tests.api.test_player_generation_calendar_gate import _dump
from tests.api.test_saved_revision_history_api import ApiServer, _request
from tests.domain.test_player_package_runtime import sources

pytestmark = pytest.mark.pr_critical


def setup_document(width):
    world, players = sources(width)
    return CanonicalPackageDocument(
        package_type=PackageType.SETUP, package_id="synthetic-player-setup", source_version=1,
        provenance={"synthetic": True}, explicit_scope=("countries", "players"),
        children=(world, players),
    )


def new_run(server, *, width, name):
    status, created = _request("POST", server.base_url + "/run-containers", {
        "display_name": name,
        "calendar": {
            "weeks_per_year": width, "season_start_year_week": 1 if width == 52 else 37,
            "start_year": 2000, "season_count": 50,
        },
    })
    assert status == 201, created
    return created["run_id"], created["viewer_branch_id"]


def urls(server, run, branch):
    selected = f"/{quote(run, safe='')}/branches/{quote(branch, safe='')}"
    return {
        "player": server.base_url + "/admin/runs" + selected + "/player-packages",
        "package": server.base_url + "/admin/runs" + selected + "/packages",
        "roster": server.base_url + "/admin/runs" + selected + "/saved-players",
        "identity": server.base_url + "/admin/runs" + selected + "/home-player-identities",
        "draft": server.base_url + "/run-containers" + selected + "/working-draft",
        "match": server.base_url + "/admin/runs" + selected + "/authoritative-simulation/calendar-standalone-match",
    }


def application(command_id, document):
    return {
        "command_id": command_id, "materialize": True,
        "selected_entities": [
            leaf.package_id + "/" + entity.source_entity_id
            for leaf in document.leaf_documents() for entity in leaf.entities
        ], "date_mappings": {}, "conflict_resolutions": {},
    }


def review(server, run, branch, document, *, command="import-synthetic"):
    body = {"document": document.model_dump(mode="json"), "application": application(command, document)}
    status, preview = _request("POST", urls(server, run, branch)["player"] + "/preview", body)
    assert status == 200, preview
    assert preview["player_review"]["can_apply"], preview
    assert preview["player_review"]["runtime"] is not None
    return body, preview


def confirmation(body, preview):
    return {
        **body,
        "expected_head_revision_id": preview["saved_head_revision_id"],
        "expected_draft_version": preview["draft_version"],
        "expected_state_fingerprint": preview["current_state_fingerprint"],
        "expected_preview_fingerprint": preview["preview_fingerprint"],
        "explicit_confirmation": True,
    }


def save(server, run, branch):
    base = urls(server, run, branch)["draft"]
    status, draft = _request("GET", base)
    assert status == 200 and draft["status"] == "dirty" and draft["can_save"], draft
    status, saved = _request("POST", base + "/save", {"expected_draft_version": draft["draft_version"]})
    assert status == 201, saved
    assert saved["working_draft"]["status"] == "clean"
    return saved


def live_world(server, run, branch):
    repo = server.app.state.runtime.repository
    with repo._session_factory() as session:
        return get_initial_world(session, run_id=run, branch_id=branch)


def saved_bytes(repo, revision_id):
    with repo._session_factory() as session:
        return session.get(BranchSavedRevisionModel, revision_id).payload_json


@pytest.mark.parametrize("width", (52, 61))
def test_player_setup_two_runs_save_restart_and_actual_match(tmp_path, width):
    path = tmp_path / "player-runtime.sqlite"
    database_url = f"sqlite:///{path}"
    document = setup_document(width)
    frozen_source = document.model_dump_json()
    snapshots = []
    with ApiServer(database_url=database_url) as server:
        repo = server.app.state.runtime.repository
        for index in range(2):
            run, branch = new_run(server, width=width, name=f"Synthetic W{width} copy {index}")
            base = urls(server, run, branch)
            assert _request("GET", base["roster"])[1]["total"] == 0
            before = _dump(path)
            body, preview = review(server, run, branch, document)
            # Ages are elapsed weeks in each explicitly declared year width.
            # W52: 20*52 + 1-17 = 1024; W61: 20*61 + 37-17 = 1240.
            expected_age = (19, 1024) if width == 52 else (20, 1240)
            review_rows = preview["player_review"]["runtime"]["players"]
            assert len(review_rows) == 2
            source_payloads = {
                document.children[1].package_id + "/" + entity.source_entity_id: entity.payload
                for entity in document.children[1].entities
            }
            for row in review_rows:
                assert (row["source_age_years"], row["source_age_weeks"]) == expected_age
                assert (row["age_years"], row["age_weeks"]) == expected_age
                assert row["explicit_date_mapping"] is None
                original = source_payloads[row["source_label"]]
                assert row["origin_country_ref"] == original["origin_country_ref"]
                assert row["sporting_representation"] == original["sporting_representation"]
            assert _dump(path) == before
            assert live_world(server, run, branch) is None
            initial_head = preview["saved_head_revision_id"]
            initial_bytes = saved_bytes(repo, initial_head)
            request = confirmation(body, preview)
            code, applied = _request("POST", base["player"] + "/confirm", request)
            assert code == 200, applied
            assert not applied["already_applied"]
            world = live_world(server, run, branch)
            assert world.schema_version == "initial_world_state.v3" and len(world.players) == 2
            assert world.fingerprint == preview["player_review"]["runtime"]["initial_world_fingerprint"]
            assert _request("GET", base["roster"])[1]["total"] == 0
            assert _request("GET", base["draft"])[1]["status"] == "dirty"
            assert saved_bytes(repo, initial_head) == initial_bytes
            retry_code, retry_receipt = _request("POST", base["player"] + "/confirm", request)
            assert retry_code == 200 and retry_receipt["already_applied"], retry_receipt
            assert retry_receipt["state_fingerprint"] == applied["state_fingerprint"]
            assert retry_receipt["draft_version"] == applied["draft_version"]
            saved = save(server, run, branch)
            saved_id = saved["saved_revision"]["revision_id"]
            code, roster = _request("GET", base["roster"])
            assert code == 200 and roster["total"] == 2, roster
            assert {player["player_id"] for player in roster["players"]} == {player.player_id for player in world.players}
            assert all(player["country_code"] == "BBB" for player in roster["players"])
            ids = ",".join(player.player_id for player in world.players)
            code, identity = _request("GET", base["identity"] + "?player_ids=" + quote(ids, safe=""))
            assert code == 200 and identity["status"] == "ready", identity
            assert len(identity["players"]) == 2
            assert repo.verify_branch_saved_revision_hash(revision_id=saved_id)
            assert saved_bytes(repo, initial_head) == initial_bytes
            assert document.model_dump_json() == frozen_source
            # A fresh import command after Save is a no-op, not a population reset.
            replay_body, replay_preview = review(server, run, branch, document, command="repeat-synthetic")
            assert replay_preview["player_review"]["runtime"]["already_materialized"]
            code, repeated = _request("POST", base["player"] + "/confirm", confirmation(replay_body, replay_preview))
            assert code == 200 and repeated["already_applied"], repeated
            assert live_world(server, run, branch).fingerprint == world.fingerprint
            assert _request("GET", base["draft"])[1]["status"] == "clean"
            assert _request("GET", base["roster"])[1] == roster
            snapshots.append((run, branch, world.fingerprint, roster, identity, initial_head, initial_bytes))

        assert {
            player["player_id"] for player in snapshots[0][3]["players"]
        }.isdisjoint(player["player_id"] for player in snapshots[1][3]["players"])

    # A physical app/engine restart must deserialize the authored world and
    # Saved lifecycle before any match is attempted.
    with ApiServer(database_url=database_url) as server:
        repo = server.app.state.runtime.repository
        for run, branch, fingerprint, roster, identity, initial_head, initial_bytes in snapshots:
            base = urls(server, run, branch)
            assert live_world(server, run, branch).fingerprint == fingerprint
            assert _request("GET", base["roster"])[1] == roster
            ids = ",".join(player["player_id"] for player in identity["players"])
            assert _request("GET", base["identity"] + "?player_ids=" + quote(ids, safe=""))[1] == identity
            assert saved_bytes(repo, initial_head) == initial_bytes

        run, branch, fingerprint, _roster, _identity, initial_head, initial_bytes = snapshots[0]
        base = urls(server, run, branch)
        code, inspected = _request("GET", base["match"])
        assert code == 200 and inspected["match"] is None, inspected
        command = {
            "command_id": "play-synthetic", "match_id": "synthetic-exhibition",
            "expected_saved_head": inspected["saved_head_revision_id"],
            "expected_initial_world_fingerprint": fingerprint,
            "player_a_id": inspected["player_ids"][0], "player_b_id": inspected["player_ids"][1],
            "seed": 418, "operator_label": "Synthetic test",
            "audit_reason": "Actual authored57 Run calendar match",
        }
        code, played = _request("POST", base["match"] + "/simulate", command)
        assert code == 201, played
        match = played["match"]
        assert match["schema_version"] == "calendar_standalone_match.v2"
        assert match["week"]["calendar"]["weeks_per_year"] == width
        assert match["canonical_source"]["records"][0]["attributes"] == match["player_projections"][0]["canonical_attributes"]
        assert len(match["result"]["rally_log"]["events"]) > 20
        assert _request("POST", base["match"] + "/simulate", command) == (201, played)
        assert _request("GET", base["match"])[1]["saved"] is False
        if width == 52:
            # The new marker is a capability proof, not a bypass for arbitrary
            # Dirty changes. Corrupt only its hash, preserve the actual match,
            # and require both the read and generic Save to fail closed.
            with repo._session_factory.begin() as session:
                draft = session.scalar(select(BranchWorkingDraftModel).where(
                    BranchWorkingDraftModel.run_id == run,
                    BranchWorkingDraftModel.branch_id == branch,
                ))
                original_changes = draft.changes_json
                version = draft.draft_version
                assert json.loads(original_changes) == [{
                    "kind": "player_package_standalone_match",
                    "fingerprint": played["fingerprint"],
                }]
                draft.changes_json = json.dumps([{
                    "kind": "player_package_standalone_match",
                    "fingerprint": "0" * 64,
                }])
            corrupted = _dump(path)
            assert _request("GET", base["draft"])[0] == 409
            rejected_code, rejected_save = _request("POST", base["draft"] + "/save", {
                "expected_draft_version": version,
            })
            assert rejected_code == 409, rejected_save
            assert _dump(path) == corrupted
            with repo._session_factory.begin() as session:
                draft = session.scalar(select(BranchWorkingDraftModel).where(
                    BranchWorkingDraftModel.run_id == run,
                    BranchWorkingDraftModel.branch_id == branch,
                ))
                draft.changes_json = original_changes
            saved = save(server, run, branch)
        else:
            # The existing match panel exposes its own reviewed explicit Save.
            # Exercise that public path as well as generic whole-Working Save.
            code, match_save_preview = _request("GET", base["match"] + "/save/preview")
            assert code == 200 and match_save_preview["can_save"], match_save_preview
            assert match_save_preview["has_unsaved_changes"]
            assert match_save_preview["calendar_match_fingerprint"] == played["fingerprint"]
            code, saved = _request("POST", base["match"] + "/save", {
                "expected_draft_version": match_save_preview["draft_version"],
                "expected_calendar_match_fingerprint": played["fingerprint"],
            })
            assert code == 201, saved
            assert _request("GET", base["draft"])[1]["status"] == "clean"
        match_head = saved["saved_revision"]["revision_id"]
        stored_match_revision = repo.get_branch_saved_revision(revision_id=match_head)
        assert stored_match_revision.payload["content"]["calendar_standalone_match"]["state"] == match
        assert _request("GET", base["match"])[1]["saved"] is True
        assert saved_bytes(repo, initial_head) == initial_bytes
        assert live_world(server, *snapshots[1][:2]).fingerprint == snapshots[1][2]

    with ApiServer(database_url=database_url) as server:
        base = urls(server, run, branch)
        code, inspected = _request("GET", base["match"])
        assert code == 200 and inspected["saved"] and inspected["match"] == match, inspected
        code, replay = _request("GET", base["match"] + "/synthetic-exhibition/replay")
        assert code == 200 and replay["exact_replay"] and replay["result"] == match["result"], replay
        assert server.app.state.runtime.repository.verify_branch_saved_revision_hash(revision_id=match_head)


def test_runtime_failure_rolls_back_package_ids_population_lifecycle_draft_and_receipt(tmp_path):
    path = tmp_path / "atomic-player.sqlite"
    with ApiServer(database_url=f"sqlite:///{path}") as server:
        run, branch = new_run(server, width=52, name="Synthetic rollback")
        repo = server.app.state.runtime.repository
        service = RunPackageService(repo)
        document = setup_document(52)
        options = application("fault-import", document)
        preview = service.preview(
            run_id=run, branch_id=branch, document=document, player_application=options,
        )
        before = _dump(path)
        with pytest.raises(RuntimeError):
            service.confirm(
                run_id=run, branch_id=branch, document=document, command_id=options["command_id"],
                expected_head_revision_id=preview.saved_head_revision_id,
                expected_draft_version=preview.draft_version,
                expected_state_fingerprint=preview.current_state_fingerprint,
                expected_preview_fingerprint=preview.preview_fingerprint,
                player_application=options, fault_at="after_player_runtime",
            )
        assert _dump(path) == before
        assert live_world(server, run, branch) is None
        body, preview = review(server, run, branch, document)
        status, result = _request("POST", urls(server, run, branch)["player"] + "/confirm", confirmation(body, preview))
        assert status == 200, result
        assert len(live_world(server, run, branch).players) == 2


def test_generic_definitions_only_cannot_replace_materialized_source(tmp_path):
    path = tmp_path / "protected-player.sqlite"
    with ApiServer(database_url=f"sqlite:///{path}") as server:
        run, branch = new_run(server, width=52, name="Protected synthetic source")
        document = setup_document(52)
        body, preview = review(server, run, branch, document)
        base = urls(server, run, branch)
        status, applied = _request("POST", base["player"] + "/confirm", confirmation(body, preview))
        assert status == 200, applied
        saved = save(server, run, branch)
        old_world = live_world(server, run, branch)
        players = document.children[1]
        replacement = deepcopy(players.entities[0].payload)
        replacement["given_name"] = "Changed synthetic identity"
        changed = players.model_copy(update={
            "source_version": 2, "parent_source_fingerprint": players.source_fingerprint,
            "entities": (players.entities[0].model_copy(update={"payload": replacement}),),
        })
        status, generic = _request("POST", base["package"] + "/preview", {"document": changed.model_dump(mode="json")})
        assert status == 200, generic
        assert "synthetic-players/player-0:materialized_definition" in generic["conflicts"]
        before = _dump(path)
        status, rejected = _request("POST", base["package"] + "/confirm", {
            "document": changed.model_dump(mode="json"), "command_id": "cannot-reset",
            "expected_head_revision_id": generic["saved_head_revision_id"],
            "expected_draft_version": generic["draft_version"],
            "expected_state_fingerprint": generic["current_state_fingerprint"],
            "expected_preview_fingerprint": generic["preview_fingerprint"],
            "selected_entities": ["synthetic-players/player-0"], "conflict_resolutions": {},
        })
        assert status == 409, rejected
        assert _dump(path) == before
        assert live_world(server, run, branch).fingerprint == old_world.fingerprint
        assert server.app.state.runtime.repository.verify_branch_saved_revision_hash(
            revision_id=saved["saved_revision"]["revision_id"]
        )
        # The reviewed conflict offers keep_run, while use_source must never
        # reset the runtime snapshot or rewrite its original source baseline.
        keep_request = {
            "document": changed.model_dump(mode="json"), "command_id": "explicit-keep",
            "expected_head_revision_id": generic["saved_head_revision_id"],
            "expected_draft_version": generic["draft_version"],
            "expected_state_fingerprint": generic["current_state_fingerprint"],
            "expected_preview_fingerprint": generic["preview_fingerprint"],
            "selected_entities": ["synthetic-players/player-0"],
            "conflict_resolutions": {"synthetic-players/player-0": "use_source"},
        }
        code, use_source = _request("POST", base["package"] + "/confirm", keep_request)
        assert code == 409, use_source
        assert _dump(path) == before
        keep_request["conflict_resolutions"]["synthetic-players/player-0"] = "keep_run"
        code, kept = _request("POST", base["package"] + "/confirm", keep_request)
        assert code == 200, kept
        copied = next(
            entity for entity in kept["state"]["entities"]
            if entity["source_package_id"] == players.package_id
            and entity["source_entity_id"] == "player-0"
        )
        assert copied["payload"] == players.entities[0].payload
        assert copied["source_package_version"] == 1
        assert live_world(server, run, branch).fingerprint == old_world.fingerprint
        save(server, run, branch)
        assert live_world(server, run, branch).fingerprint == old_world.fingerprint


def test_player_preview_blocks_same_version_source_divergence_before_save(tmp_path):
    path = tmp_path / "source-divergence-player.sqlite"
    with ApiServer(database_url=f"sqlite:///{path}") as server:
        run, branch = new_run(server, width=52, name="Synthetic source divergence")
        base = urls(server, run, branch)
        document = setup_document(52)
        first_options = application("stage-original-definitions", document)
        first_options["materialize"] = False
        first_body = {
            "document": document.model_dump(mode="json"),
            "application": first_options,
        }
        code, first_preview = _request("POST", base["player"] + "/preview", first_body)
        assert code == 200 and first_preview["player_review"]["can_apply"], first_preview
        repo = server.app.state.runtime.repository
        original_head = first_preview["saved_head_revision_id"]
        original_saved = saved_bytes(repo, original_head)
        code, applied = _request(
            "POST", base["player"] + "/confirm", confirmation(first_body, first_preview)
        )
        assert code == 200, applied
        assert _request("GET", base["draft"])[1]["status"] == "dirty"
        assert live_world(server, run, branch) is None

        # A distinct source body cannot reuse v1, even while the first import
        # only exists in Working. This is a package-history conflict independent
        # of runtime materialization and its frozen-player guard.
        players = document.children[1]
        changed_payload = deepcopy(players.entities[0].payload)
        changed_payload["given_name"] = "Divergent synthetic identity"
        changed = players.model_copy(update={
            "entities": (
                players.entities[0].model_copy(update={"payload": changed_payload}),
                *players.entities[1:],
            ),
        })
        assert changed.source_version == players.source_version == 1
        assert changed.source_fingerprint != players.source_fingerprint
        blocked_options = application("reject-divergent-v1", changed)
        blocked_options["materialize"] = False
        blocked_body = {
            "document": changed.model_dump(mode="json"),
            "application": blocked_options,
        }
        before = _dump(path)
        code, blocked = _request("POST", base["player"] + "/preview", blocked_body)
        assert code == 200, blocked
        assert "synthetic-players@1:source_history_divergence" in blocked["conflicts"]
        assert blocked["player_review"]["can_apply"] is False
        assert blocked["player_review"]["errors"]
        assert _dump(path) == before
        code, rejected = _request(
            "POST", base["player"] + "/confirm", confirmation(blocked_body, blocked)
        )
        assert code == 409, rejected
        assert _dump(path) == before
        assert saved_bytes(repo, original_head) == original_saved
        assert live_world(server, run, branch) is None
        assert _request("GET", base["roster"])[1]["total"] == 0


def test_player_candidate_hashes_each_selected_source_once_per_preview(tmp_path):
    from beta_engine.application.player_package_run_review import (
        PlayerApplicationIntent, candidate_player_state,
    )
    from beta_engine.infrastructure.db.models import RunPackageIdentityAllocatorModel

    calls = []

    class CountedDocument(CanonicalPackageDocument):
        @property
        def source_fingerprint(self):
            calls.append(self.package_id)
            return super().source_fingerprint

    _, source = sources()
    assert len(source.entities) > 1
    document = CountedDocument.model_validate(source.model_dump())
    intent = PlayerApplicationIntent.model_validate(application("preview-only", document))
    with ApiServer(database_url=f"sqlite:///{tmp_path / 'preview.db'}") as server:
        run, branch = new_run(server, width=52, name="Synthetic preview")
        with server.app.state.runtime.repository._session_factory() as session:
            def preview():
                return candidate_player_state(
                    session, run_id=run, branch_id=branch, document=document, old=None, intent=intent,
                )

            first = preview()
            assert calls == [source.package_id]
            assert len(first.entities) == len(source.entities)
            assert {e.source_package_fingerprint for e in first.entities} == {source.source_fingerprint}
            document.provenance["review"] = "changed"
            changed = CanonicalPackageDocument.model_validate(document.model_dump())
            second = preview()
            assert calls == [source.package_id] * 2
            assert changed.source_fingerprint != source.source_fingerprint
            assert {e.source_package_fingerprint for e in second.entities} == {changed.source_fingerprint}
            assert [e.run_local_id for e in second.entities] == [e.run_local_id for e in first.entities]
            assert session.get(RunPackageIdentityAllocatorModel, run) is None
            intent = intent.model_copy(update={"selected_entities": []})
            assert not preview().entities
            assert calls == [source.package_id] * 2
