"""Join independently hashed Entry components from a real automatic HTTP/SQLite commit."""

from copy import deepcopy

import pytest

from beta_engine.application.fax_opening_draw import _applications
from beta_engine.domain.calendar.prestart_week import entry_position
from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.infrastructure.db import run_entry_decision_slots as decisions
from beta_engine.infrastructure.db import tournament_application_submissions as applications
from beta_engine.infrastructure.db.run_package_state import load_saved_run_package_state
from tests.api.test_automatic_prestart_validation import URL
from tests.api.test_prestart_eligibility import (
    DecisionWindow,
    action,
    prepare,
    pro_record,
    save_packages,
)
from tests.api.test_prestart_entry import apply_history
from tests.api.test_saved_revision_history_api import ApiServer, _request

pytestmark = pytest.mark.pr_critical
SCOPE = {"run_id": "run", "branch_id": "branch"}


@pytest.fixture(scope="module")
def saved_entry(tmp_path_factory):
    path = tmp_path_factory.mktemp("opening") / "entry.db"
    clock = RunCalendar(61, 37, 2000, 3)
    with ApiServer(database_url=f"sqlite:///{path}") as server:
        life, root, _, notice, _ = prepare(server, clock)
        player = next(p for p in life.players if hasattr(p, "tour_entry_week") and p.age >= 17)
        week = entry_position(clock, -7)
        records = [
            action(player, life, DecisionWindow(week, notice)),
            pro_record(life, player, week).model_dump(mode="json"),
        ]
        apply_history(root, records, "actions")
        saved = save_packages(server)
        _commit_slot(server, week, saved["revision_id"])
    with ApiServer(database_url=f"sqlite:///{path}") as fresh:
        repo = fresh.app.state.runtime.repository
        state = repo.get_branch_revision_state(branch_id=SCOPE["branch_id"])
        return state.saved_revision.payload, life


def _commit_slot(server, week, head):
    request = {
        "expected_week": week.model_dump(mode="json"),
        "expected_revision_id": head,
        "decision_slot_ordinal": 1,
    }
    url = server.base_url + URL
    code, view = _request("POST", url + "preview", request)
    assert code == 200, view
    for key in ("entry_slot_fingerprint", "position_fingerprint", "validation_fingerprint"):
        request["expected_" + key] = view[key]
    code, result = _request("POST", url + "commit", request)
    assert code == 200 and result["valid_submission_count"] == 1, result
    save_packages(server)


def _read(saved):
    payload, life = saved
    packages = load_saved_run_package_state(payload, **SCOPE)
    return _applications(payload, packages, life)


def test_same_original_submission_after_reopen(saved_entry):
    assert _read(saved_entry) == applications.load_saved_application_submissions(
        saved_entry[0], **SCOPE
    )
    assert len(_read(saved_entry)) == 1


@pytest.mark.parametrize("key", ["validation_authority_id", "provenance"])
def test_rehashed_submission_must_match_exact_verdict(saved_entry, key):
    payload, life = deepcopy(saved_entry)
    original, = applications.load_saved_application_submissions(payload, **SCOPE)
    changed = original.model_copy(update={key: "different"})
    payload["content"][applications.TOURNAMENT_APPLICATION_SUBMISSION_COMPONENT_KEY] = {
        "submissions": [changed.model_dump(mode="json")],
        "fingerprint": applications._component_fingerprint((changed,)),
    }
    # This is a valid standalone component. Its cross-reference is wrong.
    assert applications.load_saved_application_submissions(payload, **SCOPE) == (changed,)
    with pytest.raises(ValueError, match="original validation outcomes"):
        _read((payload, life))
    assert _read(saved_entry) == (original,)


def test_saved_decision_slot_must_match_its_resolved_copy(saved_entry):
    payload, life = deepcopy(saved_entry)
    source, = decisions.load_saved_run_entry_decision_slots(payload, **SCOPE)
    changed = source.model_copy(update={"source_entry_batch_fingerprint": "0" * 64})
    payload["content"][decisions.RUN_ENTRY_DECISION_SLOT_COMPONENT_KEY] = {
        "slots": [changed.model_dump(mode="json")],
        "fingerprint": decisions._component_fingerprint((changed,)),
    }
    assert decisions.load_saved_run_entry_decision_slots(payload, **SCOPE) == (changed,)
    with pytest.raises(ValueError, match="original Saved Entry slots"):
        _read((payload, life))


def test_changed_calendar_audit_after_a_successful_read(saved_entry):
    payload, life = deepcopy(saved_entry)
    packages = load_saved_run_package_state(payload, **SCOPE)
    assert _applications(payload, packages, life)
    metadata, = (e for e in packages.entities if e.entity_kind == "calendar.metadata.v1")
    metadata.payload["prestart_validations"].clear()
    with pytest.raises(ValueError, match="Saved audit"):
        _applications(payload, packages, life)


@pytest.mark.parametrize("key", ["run_id", "branch_id"])
def test_foreign_package_cannot_bind_by_same_player_and_source(saved_entry, key):
    payload, life = saved_entry
    packages = load_saved_run_package_state(payload, **SCOPE)
    foreign = packages.model_copy(update={key: "other"})
    with pytest.raises(ValueError):
        _applications(payload, foreign, life)
