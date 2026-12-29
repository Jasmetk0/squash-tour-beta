"""Synthetic package import through Calendar preview, confirmation, Save and cold read."""
import json

import pytest

from beta_engine.application.run_edition_entry_timing import RunEditionEntryTimingService
from beta_engine.application.run_package_service import RunPackageService
from beta_engine.domain.calendar.prestart_week import entry_position
from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.rankings.official import OfficialRankingPolicy
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.domain.tournaments.prestart_participation import PrestartParticipation
from beta_engine.domain.tournaments.prestart_template import confirmed_template_entry
from beta_engine.domain.tournaments.prestart_template_package import (
    PrestartParticipationSource, PrestartSelection,
    compile_prestart_participation, verify_saved_prestart_participation,
)
from tests.api.test_gen2_ordinary_template_prestart import _ref
from tests.api.test_gen2_ordinary_template_ranking_periods import period, timeline
from tests.api.test_prestart_eligibility import DecisionWindow, action, prepare, pro_record, save_packages
from tests.api.test_prestart_entry import apply_history, dump
from tests.api.test_run_edition_entry_timing_api import EVENT, PACKAGE
from tests.api.test_saved_revision_history_api import ApiServer, _request
from tests.domain.test_ordinary_edition_template import timing_template

pytestmark = pytest.mark.pr_critical


def _state(server):
    repo = server.app.state.runtime.repository
    service = RunEditionEntryTimingService(RunPackageService(repo))
    with repo._session_factory() as session:
        return service._context(session, "run", "branch", PACKAGE, EVENT)[3]


def _selection(state, clock, notice, publication, play_week):
    anchor = play_week - 1
    template = timing_template(
        announcement_before_play_weeks=anchor + 8, first_operation_before_play_weeks=anchor + 7,
        main_open_before_play_weeks=anchor + 7, final_commitment_before_play_weeks=anchor + 5,
        draw_before_play_weeks=anchor + 1,
    )
    ref = _ref(template, notice["edition_version"])
    _, binding = confirmed_template_entry(state=state, template=template, edition=ref, calendar=clock)
    return PrestartSelection(
        template=template, edition=ref, binding_fingerprint=binding.fingerprint,
        ranking_policy_fingerprint=canonical_hash(publication["policy"]),
    )


def _row(player, life, when):
    return PrestartParticipation.model_validate_json(json.dumps(action(player, life, when)))


def _source(life, state, notice, publication):
    clock = life.week.calendar
    a, b = [p for p in life.players if hasattr(p, "tour_entry_week") and p.age >= 17][:2]
    at = entry_position(clock, -7)
    return PrestartParticipationSource(
        package_id="synthetic-entry", revision=1,
        entry_ranking=timeline(period(clock, -6, -6, OfficialRankingPolicy.model_validate(publication["policy"]))),
        selections=(_selection(state, clock, notice, publication, 20),),
        professionals=tuple(pro_record(life, p, at) for p in (a, b)),
        actions=(
            _row(a, life, DecisionWindow(at, notice)),
            _row(b, life, DecisionWindow(entry_position(clock, -5), notice, "qualification", publication)),
            _row(a, life, DecisionWindow(entry_position(clock, -4), notice, "definitive_wc", publication)),
        ),
    )


def _adopt(package, document):
    payload = {"document": document.model_dump(mode="json")}
    code, preview = _request("POST", package + "/preview", payload)
    assert code == 200, preview
    code, result = _request("POST", package + "/confirm", payload | {
        "command_id": document.package_id,
        "expected_head_revision_id": preview["saved_head_revision_id"],
        "expected_draft_version": preview["draft_version"],
        "expected_state_fingerprint": preview["current_state_fingerprint"],
        "expected_preview_fingerprint": preview["preview_fingerprint"],
    })
    assert code == 200, result


def _reviewed_history():
    from beta_engine.domain.new_run_package_snapshot import snapshot_new_run_packages
    from beta_engine.domain.run_packages import CanonicalPackageDocument, PackageEntity

    record = PackageEntity(
        source_entity_id="decision-one", entity_kind="prestart_participation.v1", scope="entry_history",
        payload={"decision_slot_ordinal": 1, "effective": {"season_index": 0}},
    )
    document = CanonicalPackageDocument(
        package_type="Calendar", package_id="synthetic-entry", source_version=1, explicit_scope=("entry_history",),
        provenance={"selections": [{"revision": 1}], "existing_professionals": {}}, entities=(record,),
    )
    return document, snapshot_new_run_packages((document,), "run", "branch")


@pytest.mark.parametrize("value", [True, 1.0])
def test_saved_prestart_requires_original_provenance_types(value):
    from beta_engine.domain.tournaments.prestart_template_package import require_saved_history_document

    document, state = _reviewed_history()
    version, = state.package_versions
    metadata = version.provenance | {"selections": [{"revision": value}]}
    altered = version.model_copy(update={"provenance": metadata})
    with pytest.raises(ValueError, match="PRESTART_SAVED_VERSION_MISMATCH"):
        require_saved_history_document(document, state.model_copy(update={"package_versions": (altered,)}))
    require_saved_history_document(document, state)


@pytest.mark.parametrize("duplicate_first", [False, True])
def test_saved_prestart_rejects_duplicate_source_even_with_distinct_local_ids(duplicate_first):
    from beta_engine.domain.tournaments.prestart_template_package import require_saved_history_document

    document, state = _reviewed_history()
    entity, = state.entities
    duplicate = entity.model_copy(update={"run_local_id": 271})
    rows = (duplicate, entity) if duplicate_first else (entity, duplicate)
    with pytest.raises(ValueError, match="PRESTART_SAVED_ROSTER_MISMATCH"):
        require_saved_history_document(document, state.model_copy(update={"entities": rows}))
    require_saved_history_document(document, state)


@pytest.mark.parametrize("value", [False, 0.0, -0.0])
def test_saved_prestart_checks_nested_content_but_allows_remapped_local_ids(value):
    from beta_engine.domain.tournaments.prestart_template_package import require_saved_history_document

    document, state = _reviewed_history()
    entity, = state.entities
    remapped = entity.model_copy(update={"run_local_id": 271, "payload": dict(reversed(entity.payload.items()))})
    require_saved_history_document(document, state.model_copy(update={"entities": (remapped,)}))
    payload = remapped.payload | {"effective": {"season_index": value}}
    altered = remapped.model_copy(update={"payload": payload})
    assert altered.source_baseline_fingerprint == entity.source_baseline_fingerprint
    assert altered.content_fingerprint != entity.content_fingerprint
    with pytest.raises(ValueError, match="PRESTART_SAVED_RECORD_MISMATCH"):
        require_saved_history_document(document, state.model_copy(update={"entities": (altered,)}))
    require_saved_history_document(document, state)


def test_history_calendar_import_and_restart(tmp_path):
    path = tmp_path / "calendar.db"
    db = f"sqlite:///{path}"
    with ApiServer(database_url=db) as server:
        life, package, entry, notice, publication = prepare(server, RunCalendar(52, 35, 2000, 3))
        state = _state(server)
        source = _source(life, state, notice, publication)
        document = compile_prestart_participation(source, state=state, lifecycle=life)
        shuffled = source.model_copy(update={
            "actions": source.actions[::-1], "professionals": source.professionals[::-1],
        })
        assert document == compile_prestart_participation(shuffled, state=state, lifecycle=life)
        _adopt(package, document)
        saved = save_packages(server)
        package_route = package.removeprefix(server.base_url)
        route = entry.removeprefix(server.base_url) + "/participation/"
    with ApiServer(database_url=db) as fresh:
        before = dump(path)
        state = _state(fresh)
        assert verify_saved_prestart_participation(
            shuffled, state=state, lifecycle=life,
        ) == document.source_fingerprint
        for row in source.actions:
            code, result = _request("GET", fresh.base_url + route + row.player_id + "/" + row.action)
            assert code == 200 and result["eligible"] and result["revision_id"] == saved["revision_id"], result
        with pytest.raises(ValueError, match="ALREADY_BOUND"):
            compile_prestart_participation(source, state=state, lifecycle=life)
        with pytest.raises(ValueError, match="SAVED_VERSION_MISMATCH"):
            verify_saved_prestart_participation(source.model_copy(update={"revision": 2}), state=state, lifecycle=life)
        altered = tuple(
            e.model_copy(update={"payload": e.payload | {"decision_slot_ordinal": 2}})
            if e.source_entity_id == source.actions[0].record_id else e for e in state.entities
        )
        with pytest.raises(ValueError, match="SAVED_RECORD_MISMATCH"):
            verify_saved_prestart_participation(
                source, state=state.model_copy(update={"entities": altered}), lifecycle=life,
            )
        assert dump(path) == before
        # A later import cannot retroactively turn a Q-only applicant into
        # a Main applicant for this exact review scope.
        q = source.actions[1]
        shadow = source.actions[0].model_copy(update={
            "record_id": "shadow", "player_id": q.player_id,
            "generation_fingerprint": q.generation_fingerprint,
        })
        apply_history(fresh.base_url + package_route,
                      [shadow.model_dump(mode="json")], "other-history")
        save_packages(fresh)
        with pytest.raises(ValueError, match="UNREVIEWED_APPLICATION"):
            verify_saved_prestart_participation(source, state=_state(fresh), lifecycle=life)


def test_history_compiler_rejects_bad_evidence_before_preview(tmp_path):
    path = tmp_path / "evidence.db"
    with ApiServer(database_url=f"sqlite:///{path}") as server:
        life, _, _, notice, publication = prepare(server, RunCalendar(52, 35, 2000, 3))
        state = _state(server)
        source = _source(life, state, notice, publication)
        main, qual, wc = source.actions
        selected, = source.selections
        before = dump(path)

        def reject(reason, **changes):
            with pytest.raises(ValueError, match=reason):
                compile_prestart_participation(source.model_copy(update=changes), state=state, lifecycle=life)

        policy = OfficialRankingPolicy.model_validate(publication["policy"])
        reject("PERIOD_MISSING", entry_ranking=timeline(period(life.week.calendar, -5, -4, policy)))
        reject("PUBLICATION_MISMATCH", entry_ranking=timeline(period(
            life.week.calendar, -6, -6, policy.model_copy(update={"best_n": 5}),
        )))
        reject("DUPLICATE_SELECTION", selections=(selected, selected))
        reject("APPLICATION_CONFLICT", actions=source.actions + (main,))
        reject("PROFESSIONAL_CONFLICT", professionals=source.professionals * 2)
        reject("UNUSED_PROFESSIONAL", actions=(main, wc))
        reject("identity or policy", professionals=source.professionals[:1])
        reject("ACTION_SCOPE", actions=(main.model_copy(update={"event_id": "foreign"}), qual))
        for key in ("ranking_policy_fingerprint", "binding_fingerprint"):
            reject("PUBLICATION_OR_BINDING", selections=(selected.model_copy(update={key: "0" * 64}),))
        for reason, updates in (
            ("future or different ranking", {"known_publication_fingerprint": canonical_hash(publication)}),
            ("identity or policy", {"generation_fingerprint": "0" * 64}),
            ("identity or policy", {"branch_id": "elsewhere"}),
            ("Foreign public Entry clock", {"effective": entry_position(RunCalendar.fax_default(), -7)}),
            ("outside its Entry window", {"action": "qualification"}),
        ):
            reject(reason, actions=(main.model_copy(update=updates), qual, wc))
        assert dump(path) == before
