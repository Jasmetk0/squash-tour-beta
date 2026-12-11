"""The restarted native Working Inspect reuses the checked checkpoint hash."""

import pytest

from beta_engine.application import calendar_native_tour_context as working
from beta_engine.domain.run_packages import canonical_hash
from tests.api.test_calendar_global_slots import copy_database
from tests.api.test_calendar_tour_flow import command, execute, inspect
from tests.api.test_saved_revision_history_api import ApiServer


@pytest.mark.pr_critical
def test_reopened_working_inspect_uses_the_same_v13_checkpoint_hash(
    tmp_path, prepared_slots, monkeypatch,
):
    path = tmp_path / "working-checkpoint.db"
    copy_database(prepared_slots, path)
    database_url = f"sqlite:///{path}"
    with ApiServer(database_url=database_url) as server:
        saved = inspect(server)
        execute(server, command(saved, "next-match", name="working-fingerprint-match"))
        dirty = inspect(server)
    assert not dirty["saved"]
    assert dirty["saved_head_revision_id"] == saved["saved_head_revision_id"]
    assert dirty["checkpoint_fingerprint"] != saved["checkpoint_fingerprint"]

    duplicate_hashes = []
    captured_hashes = []
    signature = working.working_proof_signature

    def count_direct_hash(value):
        if value.get("schema_version") == "calendar_sporting_checkpoint.v13":
            duplicate_hashes.append(1)
        return canonical_hash(value)

    def check_captured_checkpoint(revision, payload):
        component = payload["content"][working.SPORTING_KEY]
        captured_hashes.append((component["fingerprint"], canonical_hash(component["state"])))
        return signature(revision, payload)

    monkeypatch.setattr(working, "canonical_hash", count_direct_hash)
    monkeypatch.setattr(working, "working_proof_signature", check_captured_checkpoint)
    with ApiServer(database_url=database_url) as restarted:
        assert inspect(restarted) == dirty

    fingerprint = dirty["checkpoint_fingerprint"]
    assert captured_hashes == [(fingerprint, fingerprint)]
    assert duplicate_hashes == []
