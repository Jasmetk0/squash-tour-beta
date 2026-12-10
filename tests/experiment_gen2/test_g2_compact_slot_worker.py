"""Compare both experimental transports on a real frozen multi-edition slot."""

import pytest
from sqlalchemy import text

from beta_engine.application.calendar_global_slot_service import prepare_global_slot
from beta_engine.application.calendar_tour_service import CalendarTourCommand, CalendarTourService
from beta_engine.experiment_gen2.parallel_slots import SlotPool, SlotWorkerInput, _work
from tests.api.test_calendar_global_slots import ready
from tests.api.test_calendar_tour_flow import command, inspect
from tests.api.test_saved_revision_history_api import ApiServer

pytestmark = [pytest.mark.pr_critical, pytest.mark.smoke]


def test_compact_slot_worker_preserves_every_match_byte(tmp_path, monkeypatch):
    database = tmp_path / "gen2-worker-input.sqlite"
    with ApiServer(database_url=f"sqlite:///{database}") as server:
        repository = ready(server)
        request = CalendarTourCommand.model_validate(command(inspect(server), "next-slot"))
        with repository._session_factory() as session:
            session.execute(text("BEGIN"))
            context, state, signed = CalendarTourService(repository)._context(session, "run", "branch")
            slot, _ = prepare_global_slot(session, context, state, request, signed=signed)

        assert len(slot.authorities) == 2
        assert all(authority.ranking_authority is not None for authority in slot.authorities)
        items = slot.remaining
        assert len(items) > 1
        match_ids = [item.match_id for item in items]

        monkeypatch.setenv("G2_PARALLEL_INPUT", "full")
        full = SlotPool(2)._slot_json(slot, items)
        monkeypatch.setenv("G2_PARALLEL_INPUT", "compact")
        compact = SlotPool(2)._slot_json(slot, items)
        assert len(compact.encode("utf-8")) < len(full.encode("utf-8"))
        assert SlotWorkerInput.model_validate_json(compact).snapshot_fingerprint == slot.snapshot_fingerprint
        assert _work(compact, match_ids, compact=True) == _work(full, match_ids)
