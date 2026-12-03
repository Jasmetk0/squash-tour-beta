"""04E shadow: compare early dirty-cache-hit continuity with the original late hash."""
from copy import deepcopy
import json

import pytest

pytestmark = pytest.mark.pr_critical


def test_experiment04e_shadow_dirty_inspect(tmp_path, prepared_slots, monkeypatch, capsys):
    from beta_engine.application.calendar_tour_service import CalendarTourService
    from beta_engine.application.calendar_tour_save_projection import (
        _saved_inspection_value_eligible, saved_inspection_value_fingerprint,
    )
    from beta_engine.infrastructure.db.models import StagedCalendarRankingZeroVersionModel
    from tests.api.test_calendar_global_slots import copy_database
    from tests.api.test_calendar_tour_flow import command, execute, inspect, save_tour
    from tests.api.test_saved_revision_history_api import ApiServer

    path = tmp_path / "shadow.db"
    copy_database(prepared_slots, path)
    with ApiServer(database_url=f"sqlite:///{path}") as server:
        repo = server.app.state.runtime.repository
        service = CalendarTourService(repo)
        seen = []
        original = CalendarTourService._project_inspection

        def observe(self, session, run_id, branch_id, loaded, fingerprints, save_values=None):
            result = original(self, session, run_id, branch_id, loaded, fingerprints, save_values)
            if save_values and save_values.get("_experiment04e_inspect"):
                seen.append(("_experiment04e_shadow" in save_values, result.get("save_projection_fingerprint")))
            return result

        monkeypatch.setattr(CalendarTourService, "_project_inspection", observe)
        clean = service.inspect(run_id="run", branch_id="branch")
        assert clean["saved"] and seen[-1][0] is False
        execute(server, command(clean, "next-match", name="experiment04e-shadow"))
        with repo._revision_validation_lock:
            repo._global_working_proofs.clear()
        miss = service.inspect(run_id="run", branch_id="branch")
        assert not miss["saved"] and seen[-1][0] is False
        hit = service.inspect(run_id="run", branch_id="branch")
        assert hit == miss and seen[-1] == (True, hit["save_projection_fingerprint"])
        assert len(hit["save_projection_fingerprint"]) == 64

        # A late mutation cannot be silently hidden by the experimental
        # early hash. The shadow detects it, proving why identity alone
        # would not be a sufficient production reuse contract.
        def mutate(self, session, run_id, branch_id, loaded, fingerprints, save_values=None):
            assert "_experiment04e_shadow" in save_values
            save_values["payload"]["experiment04e_probe"] = True
            return original(self, session, run_id, branch_id, loaded, fingerprints, save_values)

        with monkeypatch.context() as local:
            local.setattr(CalendarTourService, "_project_inspection", mutate)
            with pytest.raises(AssertionError, match="early continuity differs"):
                service.inspect(run_id="run", branch_id="branch")
        assert service.inspect(run_id="run", branch_id="branch") == hit

        # Existing eligibility semantics remain the same for foreign head,
        # unsupported payload metadata, and actual future staging rows.
        record = repo.get_branch_saved_revision(revision_id=hit["saved_head_revision_id"])
        with repo._session_factory.begin() as session:
            assert _saved_inspection_value_eligible(session, record.payload, expected_head=record.revision_id)
            assert not _saved_inspection_value_eligible(session, record.payload, expected_head="foreign")
            changed = deepcopy(record.payload)
            changed["content"]["run_prospect_source"] = {}
            assert not _saved_inspection_value_eligible(session, changed, expected_head=record.revision_id)
            row = StagedCalendarRankingZeroVersionModel(
                run_id="run", branch_id="branch", zero_id="experiment04e-future",
                effective_ordinal=1000000, saved_head_revision_id=record.revision_id,
                fingerprint="0" * 64, payload_json="{}",
            )
            session.add(row)
            session.flush()
            assert not _saved_inspection_value_eligible(session, record.payload, expected_head=record.revision_id)
            assert saved_inspection_value_fingerprint(session, record.payload, expected_head=record.revision_id) is None
            session.delete(row)
        save_tour(server)
        final = service.inspect(run_id="run", branch_id="branch")
        assert final["saved"] and seen[-1][0] is False
        # Compare the same HTTP representation before and after reopening.
        # Service returns tuples; JSON transport represents them as arrays.
        wire = inspect(server)
        assert wire == json.loads(json.dumps(final))
    with ApiServer(database_url=f"sqlite:///{path}") as reopened:
        assert inspect(reopened) == wire
    with capsys.disabled():
        print("EXPERIMENT04E_SHADOW " + json.dumps({
            "clean_fallback": True, "cold_proof_fallback": True,
            "dirty_hit_equal": True, "late_mutation_detected": True,
            "ineligible_guards": True, "save_reopen_equal": True,
            "observed_shadow_hits": sum(flag for flag, _ in seen),
        }, sort_keys=True), flush=True)
