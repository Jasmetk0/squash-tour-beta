"""04C: private committed-row handoff; exact scope, mutation and rollback contracts."""
from copy import deepcopy
from dataclasses import replace
import json

import pytest

pytestmark = pytest.mark.pr_critical


def test_private_written_row_handoff_experiment04c(tmp_path, prepared_slots, monkeypatch, capsys):
    from beta_engine.domain.run_revisions import canonical_json
    from beta_engine.infrastructure.db import native_fork_source_projection as projection
    from beta_engine.infrastructure.db import native_fork_runtime_state as runtime
    from beta_engine.infrastructure.db.calendar_standalone_match_state import decode_prevalidated_calendar_sources
    from tests.api.test_calendar_global_slots import copy_database
    from tests.api.test_calendar_tour_flow import command, execute, inspect, save_tour, tour_url
    from tests.api.test_saved_revision_history_api import ApiServer, _request

    db = tmp_path / "source.db"
    copy_database(prepared_slots, db)
    original = projection._remember_committed_global_sources_from_written_row
    observed = []

    def handoff(repository, source, captured, *, canonical_payload_text):
        assert canonical_json(source.payload) == canonical_payload_text
        # The coordinator's own committed canonical text is still correct.
        # Deliberately change a separate receipt copy passed to the private
        # path: neither its metadata values nor components may set the key.
        changed = deepcopy(source.payload)
        changed["run"]["display_name"] = "mutated receipt only"
        changed["content"]["calendar_player_sporting_checkpoint"]["fingerprint"] = "0" * 64
        stale = replace(source, payload=changed)
        expected = projection._value_identity(source.run_id, source.branch_id, source.payload)
        original(repository, stale, captured, canonical_payload_text=canonical_payload_text)
        cache = repository._global_tour_projection_cache
        assert expected[1] in cache
        assert projection._value_identity(source.run_id, source.branch_id, changed)[1] not in cache
        # Foreign scope must not bind a key or alter a retained cache.
        snapshot = list(cache.items())
        original(repository, replace(source, run_id="foreign-run"), captured,
                 canonical_payload_text=canonical_payload_text)
        original(repository, replace(source, branch_id="foreign-branch"), captured,
                 canonical_payload_text=canonical_payload_text)
        assert list(cache.items()) == snapshot
        observed.append(source.revision_id)

    with ApiServer(database_url=f"sqlite:///{db}") as server:
        execute(server, command(inspect(server), "next-match", name="experiment04c-private"))
        pending = inspect(server)
        repo = server.app.state.runtime.repository
        def fail_before_install(*args, **kwargs):
            raise ValueError("experiment04c injected pre-commit rollback")
        with monkeypatch.context() as local:
            local.setattr(projection, "_remember_committed_global_sources_from_written_row",
                          lambda *args, **kwargs: pytest.fail("uncommitted handoff"))
            local.setattr(runtime, "install_verified_global_save_head", fail_before_install)
            code, result = _request("POST", tour_url(server) + "/save", {
                "expected_draft_version": pending["draft_version"],
                "expected_calendar_tour_fingerprint": pending["tour_fingerprint"],
            })
            assert code >= 400, result
        assert inspect(server) == pending
        with monkeypatch.context() as local:
            local.setattr(projection, "_remember_committed_global_sources_from_written_row", handoff)
            receipt = save_tour(server)
        assert observed == [receipt["revision_id"]]
        record = repo.get_branch_saved_revision(revision_id=receipt["revision_id"])
        expected = decode_prevalidated_calendar_sources(record.payload, run_id="run", branch_id="branch")
        def unexpected_decode(_source):
            pytest.fail("same committed payload must hit cache")
        actual = projection.decoded_global_tour_source(repo, record, unexpected_decode)
        assert actual == expected
        actual[1].week.__dict__["week"] = -1
        assert projection.decoded_global_tour_source(repo, record, unexpected_decode) == expected
        view = inspect(server)
    with ApiServer(database_url=f"sqlite:///{db}") as reopened:
        assert inspect(reopened) == view
    with capsys.disabled():
        print("EXPERIMENT04C_PRIVATE_HANDOFF " + json.dumps({
            "rollback_preserved": True, "foreign_scope_rejected": True,
            "stale_receipt_ignored": True, "cache_hit": True, "reopen_equal": True,
            "handoffs": len(observed),
        }, sort_keys=True), flush=True)
