"""One real reviewed slot, including negative decisions, retry and SQLite rollback."""

from concurrent.futures import ThreadPoolExecutor

import pytest

from beta_engine.application.automatic_entry_plan import plan_historical_entry_slot
from beta_engine.domain.calendar.prestart_week import entry_position
from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.saved_run_package_component import load_saved_run_package_state
from beta_engine.infrastructure.db.application_validation_slots import (
    load_saved_application_validation_slots,
)
from beta_engine.infrastructure.db.tournament_application_submissions import (
    load_saved_application_submissions,
)
from tests.api.test_prestart_eligibility import (
    DecisionWindow,
    action,
    prepare,
    pro_record,
    save_packages,
)
from tests.api.test_prestart_entry import apply_history, dump
from tests.api.test_saved_revision_history_api import ApiServer, _request

pytestmark = pytest.mark.pr_critical
URL = "/admin/runs/run/branches/branch/authoritative-simulation/entry-decision-slot/validation/automatic/"


def _history_records(life, at, notice, damage):
    a, b = [
        p for p in life.players if hasattr(p, "tour_entry_week") and p.age >= 17
    ][:2]
    records = [
        action(a, life, DecisionWindow(at, notice)),
        action(b, life, DecisionWindow(at, notice, "qualification"))
        | {"source_fingerprint": "b" * 64},
    ]
    if damage == "duplicate":
        records.append(records[0] | {"record_id": "copy"})
    if damage == "future":
        records[1]["known_publication_fingerprint"] = "c" * 64
    if damage == "wrong_policy":
        records[1]["policy_fingerprint"] = "d" * 64
    records.extend(
        pro_record(life, p, at).model_dump(mode="json")
        for p in ((a,) if damage == "missing" else (a, b))
    )
    return a, b, records


def _damage_audit(server):
    from beta_engine.application.run_package_service import RunPackageService

    service = RunPackageService(server.app.state.runtime.repository)
    state = service.get(run_id="run", branch_id="branch")
    meta = next(
        e for e in state.entities if e.entity_kind == "calendar.metadata.v1"
    )
    _, draft = _request(
        "GET",
        server.base_url + "/run-containers/run/branches/branch/working-draft",
    )
    service.edit_entity(
        run_id="run",
        branch_id="branch",
        run_local_id=meta.run_local_id,
        payload=meta.payload | {"prestart_validations": "corrupt"},
        expected_draft_version=draft["draft_version"],
        expected_state_fingerprint=state.fingerprint,
    )


def _reject_changed_request(url, commit, path, before):
    for key in (
        "expected_revision_id",
        "expected_entry_slot_fingerprint",
        "expected_position_fingerprint",
        "expected_validation_fingerprint",
    ):
        assert _request("POST", url + "commit", commit | {key: "0" * 64})[0] == 409
        assert dump(path) == before
    assert _request("POST", url + "commit", commit | {"validations": []})[0] == 422
    assert dump(path) == before


def _concurrent_commit(url, commit, path):
    with ThreadPoolExecutor(max_workers=2) as pool:
        replies = list(
            pool.map(lambda _: _request("POST", url + "commit", commit), range(2))
        )
    assert all(code == 200 for code, _ in replies), replies
    assert sorted(r["already_applied"] for _, r in replies) == [False, True]
    for _, r in replies:
        assert (
            r["valid_submission_count"] == 1
            and not r["first_tour_entry_trigger_fingerprints"]
        )
    after = dump(path)
    assert _request("POST", url + "commit", commit)[1]["already_applied"]
    assert dump(path) == after


def _reject_invalid_history(code, view, req, url, path, before):
    assert code == 409, view
    bad = req | {
        "expected_" + k: "0" * 64
        for k in (
            "entry_slot_fingerprint",
            "position_fingerprint",
            "validation_fingerprint",
        )
    }
    assert _request("POST", url + "commit", bad)[0] == 409
    assert dump(path) == before


def _assert_pure_evidence_matches_saved(server, life, at, clock, view):
    scope = {"run_id": "run", "branch_id": "branch"}
    state = server.app.state.runtime.repository.get_branch_revision_state(branch_id="branch")
    packages = load_saved_run_package_state(state.saved_revision.payload, **scope)
    assert packages is not None
    args = scope | {"week": at, "clock": clock, "decision_slot_ordinal": 1}
    resolved = plan_historical_entry_slot(packages, life, **args)
    assert resolved.fingerprint == view["validation_fingerprint"]
    assert resolved.slot.fingerprint == view["entry_slot_fingerprint"]
    assert [row.model_dump(mode="json") for row in resolved.validations] == view["validations"]

    with pytest.raises(ValueError, match="scope mismatch"):
        plan_historical_entry_slot(packages, life, **(args | {"branch_id": "other"}))
    foreign_clock = RunCalendar(61, 11, 1999, 3)
    with pytest.raises(ValueError, match="exact native v87 clock"):
        plan_historical_entry_slot(
            packages, life, **(args | {"week": entry_position(foreign_clock, -7)})
        )
    with pytest.raises(ValueError, match="exact native v87 clock"):
        plan_historical_entry_slot(
            packages,
            life.model_copy(update={"week": entry_position(clock, 1)}),
            **args,
        )
    with pytest.raises(ValueError, match="Missing or duplicate historical Entry"):
        plan_historical_entry_slot(
            packages, life, **(args | {"decision_slot_ordinal": 2})
        )
    return resolved


@pytest.mark.parametrize(
    "width,offset,damage",
    [
        (52, 1, None),
        (61, 37, None),
        (80, 4, None),
        *(
            (52, 35, case)
            for case in (
                "missing",
                "duplicate",
                "future",
                "wrong_policy",
                "corrupt_audit",
            )
        ),
    ],
)
def test_complete_frozen_slot_validation(tmp_path, width, offset, damage):
    path = tmp_path / "slot.db"
    db = f"sqlite:///{path}"
    clock = RunCalendar(width, offset, 2000, 3)
    with ApiServer(database_url=db) as server:
        life, package, _entry, notice, _publication = prepare(server, clock)
        at = entry_position(clock, -7)
        a, b, records = _history_records(life, at, notice, damage)
        apply_history(package, records, "actions")
        if damage == "corrupt_audit":
            _damage_audit(server)
        saved = save_packages(server)
        url = server.base_url + URL
        req = {
            "expected_week": at.model_dump(mode="json"),
            "expected_revision_id": saved["revision_id"],
            "decision_slot_ordinal": 1,
        }
        before = dump(path)
        code, view = _request("POST", url + "preview", req)
        assert dump(path) == before
        if damage and damage != "corrupt_audit":
            _reject_invalid_history(code, view, req, url, path, before)
            return
        assert code == 200, view
        rows = view["validations"]
        assert [(r["player_id"], r["outcome"], r["reasons"]) for r in rows] == [
            (a.player_id, "valid", []),
            (b.player_id, "invalid", ["outside_entry_window"]),
        ]
        commit = req | {
            "expected_" + k: view[k]
            for k in (
                "entry_slot_fingerprint",
                "position_fingerprint",
                "validation_fingerprint",
            )
        }
        _reject_changed_request(url, commit, path, before)
        if damage == "corrupt_audit":
            # Fails after slot, validation and submission inserts. All must roll back.
            code, error = _request("POST", url + "commit", commit)
            assert code == 409 and "audit" in error["detail"]["message"], error
            assert dump(path) == before
            return
        pure = _assert_pure_evidence_matches_saved(server, life, at, clock, view)
        _concurrent_commit(url, commit, path)
        revision = save_packages(server)
    with ApiServer(database_url=db) as fresh:
        before = dump(path)
        assert _request("POST", fresh.base_url + URL + "commit", commit)[0] == 409
        repo = fresh.app.state.runtime.repository
        state = repo.get_branch_revision_state(branch_id="branch")
        assert state.saved_head_revision_id == revision["revision_id"]
        scope = {"run_id": "run", "branch_id": "branch"}
        (validation,) = load_saved_application_validation_slots(
            state.saved_revision.payload, **scope
        )
        assert validation.fingerprint == view["validation_fingerprint"]
        assert validation.model_dump_json() == pure.model_dump_json()
        (submission,) = load_saved_application_submissions(
            state.saved_revision.payload, **scope
        )
        assert submission.player_id == a.player_id and submission.submission_week == at
        assert submission.application_id == rows[0]["application_id"]
        expected = pure.to_validated_entry_slot().to_submission_batch()
        assert expected is not None
        assert [row.model_dump_json() for row in expected.submissions] == [
            submission.model_dump_json()
        ]
        assert dump(path) == before
