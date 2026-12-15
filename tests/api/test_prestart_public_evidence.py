"""Public evidence is per command, Edition and week. Eligibility is per application."""

import json

import pytest

from beta_engine.domain.calendar.prestart_week import entry_position
from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.tournaments.prestart_entry import PrestartBinding
from beta_engine.domain.tournaments.prestart_participation import (
    HistoricalEntryReview,
    OutsideEntryWindow,
    PrestartParticipation,
)
from tests.api.test_automatic_prestart_validation import URL
from tests.api.test_prestart_eligibility import (
    DecisionWindow,
    action,
    prepare,
    pro_record,
    save_packages,
)
from tests.api.test_prestart_entry import apply_history, dump, examples
from tests.api.test_saved_revision_history_api import ApiServer, _request
from tests.domain.test_turn_pro_opening import opening

pytestmark = pytest.mark.pr_critical


def _track_publication(monkeypatch):
    calls = []
    original = PrestartBinding.public_at

    def counted(binding, at, *, play):
        calls.append((binding.announcement.event_id, at.ordinal))
        return original(binding, at, play=play)

    monkeypatch.setattr(PrestartBinding, "public_at", counted)
    return calls


def _qualification(life, notice, publication, week):
    records = []
    players = [p for p in life.players if hasattr(p, "tour_entry_week") and p.age >= 17]
    for i, player in enumerate(players[:2]):
        window = DecisionWindow(week, notice, "qualification", publication)
        records.append(action(player, life, window) | {"source_fingerprint": str(i) * 64})
        records.append(pro_record(life, player, week).model_dump(mode="json"))
    return records


def test_two_applicants_share_publication_only_inside_one_request(tmp_path, monkeypatch):
    clock = RunCalendar(61, 37, 2000, 3)
    path = tmp_path / "slot.db"
    with ApiServer(database_url=f"sqlite:///{path}") as server:
        life, root, _, notice, publication = prepare(server, clock)
        week = entry_position(clock, -5)
        apply_history(root, _qualification(life, notice, publication, week), "actions")
        request = {
            "expected_week": week.model_dump(mode="json"),
            "expected_revision_id": save_packages(server)["revision_id"],
            "decision_slot_ordinal": 1,
        }
        url = server.base_url + URL
        calls = _track_publication(monkeypatch)
        before = dump(path)
        code, view = _request("POST", url + "preview", request)
        assert code == 200 and len(view["validations"]) == 2, view
        assert _request("POST", url + "preview", request) == (200, view)
        assert dump(path) == before
        for key in ("entry_slot_fingerprint", "position_fingerprint", "validation_fingerprint"):
            request["expected_" + key] = view[key]
        code, reply = _request("POST", url + "commit", request)
        assert code == 200 and reply["valid_submission_count"] == 2, reply
        assert reply["validations"] == view["validations"]
        assert calls == [(notice["event_id"], -5)] * 3


@pytest.fixture
def history():
    life = opening()
    timing, notice, publication = examples(life.week.calendar, life.run_id, life.branch_id, "a" * 64)
    binding = PrestartBinding.model_validate_json(
        json.dumps({"timing": timing, "announcement": notice, "publication": publication})
    )

    def at(offset):
        position = entry_position(life.week.calendar, offset)
        kind = "qualification" if offset == -5 else "main"
        known = publication if offset >= -6 else None
        record = action(life.players[0], life, DecisionWindow(position, notice, kind, known))
        return PrestartParticipation.model_validate_json(json.dumps(record))

    pro = pro_record(life, life.players[0], at(-7).effective)
    return life, binding, at, pro


def test_publication_cutoff_is_independent_of_draw_iteration_order(history, monkeypatch):
    life, binding, at, pro = history
    calls = _track_publication(monkeypatch)
    review = HistoricalEntryReview(binding, life.week, life)
    for offset in (-5, -7, -6, -7, -5):
        review.verify(at(offset), pro)
    assert [ordinal for _, ordinal in calls] == [-5, -7, -6]
    with pytest.raises(ValueError, match="different ranking"):
        review.verify(at(-7).model_copy(update={"known_publication_fingerprint": binding.publication.fingerprint}), pro)
    with pytest.raises(OutsideEntryWindow):
        review.verify(at(-5).model_copy(update={"action": "main"}), pro)


def test_same_ordinal_requires_exact_clock_and_original_turn_pro(history):
    life, binding, at, pro = history
    review = HistoricalEntryReview(binding, life.week, life)
    original = at(-7)
    review.verify(original, pro)
    foreign = entry_position(RunCalendar.fax_default(), -7)
    with pytest.raises(ValueError, match="clock"):
        review.verify(original.model_copy(update={"effective": foreign}), pro)
    late = pro_record(life, life.players[0], at(-5).effective)
    with pytest.raises(ValueError, match="Turn Pro"):
        review.verify(original, late)
    with pytest.raises(ValueError, match="identity"):
        review.verify(original, None)


@pytest.mark.parametrize("key", ["run_id", "branch_id"])
def test_foreign_notice_and_action_cannot_borrow_valid_professional(history, key):
    life, binding, at, pro = history
    notice = binding.announcement.model_copy(update={key: "different"})
    foreign = binding.model_copy(update={"announcement": notice})
    record = at(-7).model_copy(update={key: "different", "announcement_fingerprint": notice.fingerprint})
    with pytest.raises(ValueError, match="another Run or Branch"):
        record.verify(binding=foreign, play=life.week, lifecycle=life, professional=pro)


def test_changed_publication_is_read_again_after_success(history):
    life, binding, at, pro = history
    record = at(-5)
    record.verify(binding=binding, play=life.week, lifecycle=life, professional=pro)
    new = binding.publication.model_copy(update={"provenance": "different"})
    changed = binding.model_copy(update={"publication": new})
    with pytest.raises(ValueError, match="different ranking"):
        record.verify(binding=changed, play=life.week, lifecycle=life, professional=pro)
