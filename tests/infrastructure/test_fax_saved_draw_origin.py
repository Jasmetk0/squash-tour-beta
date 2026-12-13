"""Authenticated Draw projection on the same Saved bytes only."""

from types import SimpleNamespace

import pytest

from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.tournaments.native_canonical_knockout import (
    NativeCanonicalDrawBinding,
    NativeCanonicalRoundSchedule,
)
from beta_engine.infrastructure.db import native_canonical_draw_origin as origins
from beta_engine.infrastructure.db.models import BranchSavedRevisionModel
from tests.api.test_calendar_tour_flow import setup
from tests.api.test_native_canonical_knockout import authored_source
from tests.api.test_saved_revision_history_api import ApiServer
from tests.infrastructure import test_fax_reference_player_draw as fax

pytestmark = pytest.mark.smoke


def test_repeated_draw_origin_reads_rebind_each_physical_input(
    tmp_path, tmp_path_factory, monkeypatch
):
    source = fax.fax_source.__wrapped__(tmp_path_factory)
    with ApiServer(database_url=f"sqlite:///{tmp_path / 'draw.db'}") as server:
        repo, _ = setup(server, RunCalendar(61, 37, 2000, 3), count=40)
        plan = authored_source(server, repo, source, 24)
        binding = NativeCanonicalDrawBinding.from_plan(
            plan,
            NativeCanonicalRoundSchedule(qualification=(1, 2), main=(4, 5, 6, 7, 8)),
        )
        authority = SimpleNamespace(
            edition=SimpleNamespace(edition_id=plan.source.draw.event_id),
            draw=plan.source.draw,
            canonical_binding=binding,
        )
        state = SimpleNamespace(run_id="run", branch_id="branch", editions=[authority])
        cache = {}
        reachable = {binding.saved_revision_id}
        with repo._session_factory() as session:

            def check(ids=reachable):
                origins.verify_canonical_draw_origins(session, state, ids, cache=cache)

            check()
            assert len(cache) == 1
            with monkeypatch.context() as patch:
                patch.setattr(origins, "_read_plan", lambda *a: pytest.fail("miss"))
                check()
                with pytest.raises(ValueError, match="unreachable"):
                    check(set())
                authority.canonical_binding = binding.model_copy(
                    update={"source_plan_fingerprint": "0" * 64}
                )
                with pytest.raises(ValueError, match="exact Saved feeder"):
                    check()
                authority.canonical_binding = binding
            row = session.get(BranchSavedRevisionModel, binding.saved_revision_id)
            with session.no_autoflush:
                for column, changed in (
                    ("sequence", row.sequence + 1),
                    ("change_summary_json", '{"damaged":true}'),
                    ("payload_json", '{"damaged":true}'),
                ):
                    original = getattr(row, column)
                    setattr(row, column, changed)
                    with pytest.raises(ValueError, match="actual bytes"):
                        check()
                    setattr(row, column, original)
                    check()
                    assert len(cache) == 1
