"""Real HTTP/SQLite and reviewed synthetic historical records, no generated results."""

import json
import sqlite3
from copy import deepcopy

import pytest

from beta_engine.application.prestart_entry_timing import (
    HistoricalEntryRecordsMissing,
    historical_entry_timing_payload,
)
from beta_engine.application.run_edition_entry_timing import (
    RunEditionEntryTimingService,
)
from beta_engine.application.run_package_service import RunPackageService
from beta_engine.domain.calendar.prestart_week import entry_position
from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.domain.tournaments.edition_entry_timing import PrestartEntryTiming
from beta_engine.domain.tournaments.prestart_entry import (
    ANNOUNCEMENT,
    BINDING,
    PUBLICATION,
    PrestartBinding,
)
from tests.api.test_run_edition_entry_timing_api import EVENT, reviewed, setup
from tests.api.test_saved_revision_history_api import ApiServer, _request

pytestmark = pytest.mark.pr_critical


def dump(path):
    with sqlite3.connect(path) as db:
        return list(db.iterdump())


def apply_history(root, records, name="history"):
    doc = {
        "package_type": "Calendar",
        "package_id": name,
        "source_version": 1,
        "explicit_scope": ["entry_history"],
        "entities": [
            {
                "source_entity_id": record["record_id"],
                "entity_kind": record["schema_version"],
                "scope": "entry_history",
                "payload": record,
            }
            for record in records
        ],
    }
    code, preview = _request("POST", root + "/preview", {"document": doc})
    assert code == 200, preview
    code, result = _request(
        "POST",
        root + "/confirm",
        {
            "document": doc,
            "command_id": name,
            "expected_head_revision_id": preview["saved_head_revision_id"],
            "expected_draft_version": preview["draft_version"],
            "expected_state_fingerprint": preview["current_state_fingerprint"],
            "expected_preview_fingerprint": preview["preview_fingerprint"],
        },
    )
    assert code == 200, result


def examples(clock, rid, bid, version, event_id=EVENT):
    def at(offset):
        return entry_position(clock, offset)

    timing = PrestartEntryTiming(
        schema_version="prestart_entry_timing.v1",
        announcement=at(-8),
        main_open=at(-7),
        draw=at(-1),
    ).model_dump(mode="json")
    scope = {"run_id": rid, "branch_id": bid, "provenance": "synthetic historical test"}
    notice = dict(
        scope,
        schema_version=ANNOUNCEMENT,
        record_id="public-event",
        source_fingerprint="e" * 64,
        event_id=event_id,
        edition_version=version,
        timing_fingerprint=canonical_hash(timing),
        effective=timing["announcement"],
    )
    publication = dict(
        scope,
        schema_version=PUBLICATION,
        record_id="publication",
        source_fingerprint="f" * 64,
        policy={
            "policy_id": "test-best15",
            "best_n": 15,
            "tie_break_version": "result_profile_age_previous_token.v1",
        },
        effective=at(-6).model_dump(mode="json"),
        completed_through=timing["main_open"],
        rows=[{"player_id": "p1", "rank": 1, "points": 100}],
    )
    return timing, notice, publication


def _expected_historical_edit(server, preview, request, publication):
    repo = server.app.state.runtime.repository
    service = RunEditionEntryTimingService(RunPackageService(repo))
    with repo._session_factory() as session:
        _, _, _, state, entity, _, play = service._context(
            session, preview["run_id"], preview["branch_id"],
            preview["package_id"], preview["event_id"],
        )
    timing = PrestartEntryTiming.model_validate_json(json.dumps(request["timing"]))
    review = {k: request[k] for k in ("command_id", "operator_label", "audit_reason")}
    before = deepcopy(entity.payload)
    payload, binding = historical_entry_timing_payload(
        state, entity, play, timing, **review
    )
    assert binding.publication.fingerprint == canonical_hash(publication)
    overrides = before.setdefault("event_level_overrides", {})
    assert payload == before | {"event_level_overrides": overrides | {
        "entry_timing": request["timing"],
        "entry_timing_review": review,
        BINDING: binding.model_dump(mode="json"),
    }}
    original = deepcopy(entity.payload)
    entity_with_notice = entity.model_copy(update={"payload": original | {
        "event_level_overrides": overrides | {"native_announcement_week": {}},
    }})
    with pytest.raises(ValueError, match="Cannot replace existing Entry history"):
        historical_entry_timing_payload(state, entity_with_notice, play, timing, **review)
    no_publication = state.model_copy(update={
        "entities": tuple(e for e in state.entities if e.entity_kind != PUBLICATION),
    })
    with pytest.raises(HistoricalEntryRecordsMissing):
        historical_entry_timing_payload(no_publication, entity, play, timing, **review)
    assert entity.payload == original
    return entity.run_local_id, payload, binding


@pytest.mark.parametrize("width,offset", [(52, 1), (61, 37), (80, 4)])
def test_reviewed_exact_history_save_restart_and_fork(tmp_path, width, offset):
    path = tmp_path / "entry.db"
    db = f"sqlite:///{path}"
    clock = RunCalendar(width, offset, 2000, 3)
    with ApiServer(database_url=db) as server:
        rid, bid, root, entry, save = setup(server, clock=clock)
        version = _request("GET", entry)[1]["edition_version"]
        config, notice, publication = examples(clock, rid, bid, version)
        before = dump(path)
        preview, request = reviewed(server, entry, config)
        assert [x["code"] for x in preview["blockers"]] == [
            "announcement_missing",
            "ranking_publication_missing",
        ]
        assert _request("POST", entry + "/confirm", request)[0] == 409
        assert dump(path) == before
        apply_history(root, [notice])
        assert [x["code"] for x in reviewed(server, entry, config)[0]["blockers"]] == [
            "ranking_publication_missing"
        ]
        apply_history(root, [publication], "official")
        before = dump(path)
        assert _request("POST", entry + "/confirm", request)[0] == 409
        assert dump(path) == before
        preview, request = reviewed(server, entry, config)
        assert preview["ranking_will_be_bound"]
        local_id, expected_payload, binding = _expected_historical_edit(
            server, preview, request, publication
        )
        code, result = _request("POST", entry + "/confirm", request)
        assert code == 200, result
        actual = next(e for e in result["state"]["entities"] if e["run_local_id"] == local_id)
        assert actual["payload"] == expected_payload
        assert result["ranking_authority_fingerprint"] == binding.fingerprint
        assert _request("POST", entry + "/confirm", request)[1]["already_applied"]
        assert result["ranking_authority_fingerprint"]
        code, saved = _request(
            "POST", save, {"expected_draft_version": result["draft_version"]}
        )
        assert code == 201, saved
        route = entry.removeprefix(server.base_url)
    with ApiServer(database_url=db) as fresh:
        before = dump(path)
        code, view = _request("GET", fresh.base_url + route)
        assert code == 200 and view["timing_and_ranking_ready"], view
        assert view["ranking_snapshot_fingerprint"] == canonical_hash(publication)
        assert (
            view["ranking_authority_fingerprint"]
            == result["ranking_authority_fingerprint"]
        )
        assert dump(path) == before
        code, fork = _request(
            "POST",
            f"{fresh.base_url}/run-containers/{rid}/branches",
            {
                "source_branch_id": bid,
                "source_saved_revision_id": saved["saved_revision"]["revision_id"],
            },
        )
        assert code == 201, fork
        before = dump(path)
        assert (
            _request("GET", fresh.base_url + route.replace(bid, fork["branch_id"]))[0]
            == 409
        )
        assert _request("GET", fresh.base_url + route) == (200, view)
        assert dump(path) == before


def test_ai_sees_announcement_then_only_published_rows():
    clock = RunCalendar.fax_default()
    timing, notice, publication = examples(clock, "run", "branch", "a" * 64)
    binding = PrestartBinding.model_validate_json(
        json.dumps(
            {"announcement": notice, "timing": timing, "publication": publication}
        )
    )
    play = entry_position(clock, 0)
    binding.verify(
        run_id="run", branch_id="branch", event_id=EVENT, version="a" * 64, play=play
    )
    assert binding.public_at(entry_position(clock, -9), play=play) is None
    assert binding.public_at(entry_position(clock, -7), play=play) == {
        "event_id": EVENT,
        "window": "main",
        "ranking": None,
    }
    assert (
        binding.public_at(entry_position(clock, -6), play=play)["ranking"]["rows"]
        == publication["rows"]
    )


def test_wrong_or_ambiguous_evidence_is_never_a_fallback(tmp_path):
    path = tmp_path / "bad.db"
    with ApiServer(database_url=f"sqlite:///{path}") as server:
        clock = RunCalendar.fax_default()
        rid, bid, root, entry, _ = setup(server, clock=clock)
        config, notice, publication = examples(clock, rid, bid, "a" * 64)
        apply_history(
            root,
            [
                notice,
                publication
                | {
                    "effective": entry_position(clock, -5).model_dump(mode="json"),
                    "completed_through": publication["effective"],
                },
            ],
        )
        before = dump(path)
        view, request = reviewed(server, entry, config)
        assert [x["code"] for x in view["blockers"]] == [
            "announcement_missing",
            "ranking_publication_missing",
        ]
        assert _request("POST", entry + "/confirm", request)[0] == 409
        for bad in (
            {"announcement": config["main_open"]},
            {"first_operation": config["announcement"]},
        ):
            assert (
                _request("POST", entry + "/preview", {"timing": config | bad})[0] == 409
            )
        assert dump(path) == before
        apply_history(
            root, [publication, publication | {"record_id": "other"}], "ambiguous"
        )
        before = dump(path)
        assert _request("POST", entry + "/preview", {"timing": config})[0] == 409
        assert dump(path) == before


def test_native_draw_requires_exact_notice_and_bound_publication():
    import json
    from types import SimpleNamespace

    from beta_engine.domain.tournaments.prestart_entry import (
        BINDING,
        canonical_announcement_week,
    )

    clock = RunCalendar.fax_default()
    timing, notice, publication = examples(clock, "run", "branch", "a" * 64)
    binding = PrestartBinding.model_validate_json(
        json.dumps(
            {"announcement": notice, "timing": timing, "publication": publication}
        )
    )
    event = SimpleNamespace(
        event_id=EVENT,
        season="2000/2001",
        start_season_week=1,
        event_level_overrides={
            "entry_timing": timing,
            BINDING: binding.model_dump(mode="json"),
        },
    )
    draw = SimpleNamespace(
        run_id="run",
        branch_id="branch",
        ranking_snapshot_fingerprint=binding.publication.fingerprint,
        tournament_ranking_authority_fingerprint=binding.fingerprint,
    )
    source = SimpleNamespace(source_event=event, draw_input=draw, calendar=clock)
    assert canonical_announcement_week(source).year_week == 29
    draw.ranking_snapshot_fingerprint = "b" * 64
    with pytest.raises(ValueError):
        canonical_announcement_week(source)
    event.event_level_overrides.pop(BINDING)
    with pytest.raises(ValueError):
        canonical_announcement_week(source)


# Exact schedule from #2080. No materializer dependency.
PLAN = {
    "schema_version": "fax_reference_opening.v1",
    "source": "Owner approval 2026-12-11, copied FAX test season only",
    "season": "2000/2001",
    "edition_ids": ["FAX-ACCEPT-WT-001", "FAX-ACCEPT-WT-002"],
    "calendar_year": 2000,
    "announcement_year_week": 29,
    "main_entry_year_weeks": [30, 31],
    "qualification_entry_year_weeks": [32],
    "initial_ranking_publication_year_week": 31,
    "draw_year_week": 36,
    "play_year_week": 37,
    "requires_historical_ranking_evidence": True,
    "requires_turn_pro_before_application_or_wild_card": True,
}


def _opening_fixture():
    from tests.api.test_run_edition_entry_timing_api import document

    doc = document()
    doc["provenance"]["fax_reference_opening"] = PLAN
    template = doc["entities"].pop()
    for index, week in enumerate([1, 1, 2, 3, 4, 4, 5], 1):
        event_id = f"FAX-ACCEPT-WT-{index:03d}"
        payload = template["payload"] | {
            "event_id": event_id,
            "week": week,
            "season_week": week,
            "start_season_week": week,
            "end_season_week": week,
            "calendar_year": 2000,
            "year_week": 36 + week,
            "tour_level": "WORLD_TOUR",
            "main_draw_size": 24 if index == 1 else 32,
            "qualification_draw_size": 16 if index == 1 else 24,
            "category": "GOLD" if index == 1 else "PLATINUM",
            "qualifier_spots": 4,
        }
        doc["entities"].append(
            template | {"source_entity_id": event_id, "payload": payload}
        )
    return doc


def _confirm_fixture(root, doc):
    code, preview = _request("POST", root + "/preview", {"document": doc})
    assert code == 200, preview
    code, result = _request(
        "POST",
        root + "/confirm",
        {
            "document": doc,
            "command_id": "pair",
            "expected_head_revision_id": preview["saved_head_revision_id"],
            "expected_draft_version": preview["draft_version"],
            "expected_state_fingerprint": preview["current_state_fingerprint"],
            "expected_preview_fingerprint": preview["preview_fingerprint"],
        },
    )
    assert code == 200, result


def _check_approved_pair(server, entry, view):
    config = view["planned_timing"]
    assert [
        config[k]["year_week"]
        for k in ("announcement", "main_open", "draw")
    ] == [29, 30, 36]
    example, _ = reviewed(server, entry, config)
    assert [
        example["resolved"][k]["year_week"]
        for k in (
            "main_close",
            "qualification_close",
            "ranking_publication_week",
        )
    ] == [31, 32, 31]
    assert not example["can_confirm_configuration"]
    assert (
        _request(
            "POST",
            entry + "/preview",
            {"timing": config | {"main_duration_weeks": 1}},
        )[0]
        == 409
    )


def _check_future_timing(clock, entry, view, i):
    assert "planned_timing" not in view
    code, diagnostic = _request(
        "POST",
        entry + "/preview",
        {
            "timing": {
                "main_open": entry_position(clock, 1).model_dump(
                    mode="json"
                )
            }
        },
    )
    if i < 7:
        assert (
            code == 409
            and view["blockers"][1]["code"]
            == "earlier_preparation_required"
        )
    else:
        assert (
            code == 200
            and diagnostic["resolved"]["ranking_publication_week"]["week"]
            == 3
        )
        assert (
            diagnostic["blockers"][0]["code"]
            == "ranking_publication_missing"
        )


def test_only_the_reviewed_pair_has_dates_and_w5_demands_w3(tmp_path):
    from tests.api.test_run_edition_entry_timing_api import PACKAGE
    from tests.api.test_saved_revision_history_api import _create_run

    clock = RunCalendar.fax_default()
    path = tmp_path / "pair.db"
    with ApiServer(database_url=f"sqlite:///{path}") as server:
        rid, bid, _ = _create_run(server, display_name="Diagnostic Run")
        root = f"{server.base_url}/admin/runs/{rid}/branches/{bid}/packages"
        _confirm_fixture(root, _opening_fixture())
        before = dump(path)
        for i in range(1, 8):
            entry = (
                root
                + f"/calendar/{PACKAGE}/editions/FAX-ACCEPT-WT-{i:03d}/entry-timing"
            )
            code, view = _request("GET", entry)
            assert code == 200, view
            if i < 3:
                _check_approved_pair(server, entry, view)
            else:
                _check_future_timing(clock, entry, view, i)
        assert dump(path) == before
