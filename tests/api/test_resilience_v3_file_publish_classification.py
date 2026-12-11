"""V3: a fault after a JSON configuration file was published is not "rolled back".

Legacy JSON configuration (manual player overrides, World Package datasets)
is not SQLite: it is published by an atomic rename. V2's commit tracking only
saw SQLite commits, so a fault after the rename (a directory fsync error or
a memory error while answering) was answered "not committed, rolled back,
repeat" although the new file was already in place.

Synthetic (labelled): the fault is raised by the directory fsync that
follows the rename; the rename itself is real and the file on disk proves
the change took effect.

Since the owner's rule merged with #2040 (95d7180b), a raw OS error or
MemoryError never promises rollback anyway (``unknown_verify_after_restart``).
The recorded publish point still matters for a transaction-scoped SQLite
fault raised after the rename, which would otherwise read "rolled back".
"""

from __future__ import annotations

import errno
import json
import sqlite3

import pytest

from tests.api.test_manual_player_overrides_api import (
    COUNTRIES_FIXTURE,
    ApiServer,
    _request,
    _write_fixture,
)

pytestmark = [pytest.mark.pr_critical]

OVERRIDE = {
    "override_id": "aaa-resilience-2027", "season": 2027, "country_code": "AAA",
    "player_name": "Published Talent", "age": 18, "profile_tier": "elite",
    "is_exceptional": False, "enabled": True, "notes": "v3",
}


def _busy():
    exc = sqlite3.OperationalError("database is locked")
    exc.sqlite_errorcode, exc.sqlite_errorname = 5, "SQLITE_BUSY"
    return exc


@pytest.mark.parametrize(("fault", "outcome"), [
    ("enospc", "unknown_verify_after_restart"),
    ("memory", "unknown_verify_after_restart"),
    ("sqlite_busy", "committed_before_failure_verify_state"),
])
def test_fault_after_the_file_was_published_never_promises_rollback(tmp_path, monkeypatch, fault, outcome):
    import beta_engine.infrastructure.atomic_json_file as atomic

    countries, overrides = tmp_path / "countries.json", tmp_path / "manual_overrides.json"
    _write_fixture(countries, COUNTRIES_FIXTURE)
    _write_fixture(overrides, {"overrides": []})

    def failing_fsync(_directory):
        if fault == "enospc":
            raise OSError(errno.ENOSPC, "No space left on device")
        if fault == "sqlite_busy":
            raise _busy()
        raise MemoryError()

    with ApiServer(database_url=f"sqlite:///{tmp_path / 'engine.db'}",
                   countries_config_path=str(countries),
                   manual_overrides_config_path=str(overrides)) as server:
        monkeypatch.setattr(atomic, "fsync_directory", failing_fsync)
        status, body = _request("POST", f"{server.base_url}/world/manual-player-overrides", OVERRIDE)
        monkeypatch.undo()
        assert status in (503, 507), body
        detail = body["detail"]
        assert detail["failed_operation"] == outcome, detail
        assert detail["retryable"] is False
        # The change did take effect: the published file holds the new override.
        published = json.loads(overrides.read_text(encoding="utf-8"))
        assert [item["override_id"] for item in published["overrides"]] == [OVERRIDE["override_id"]]
        status, again = _request("POST", f"{server.base_url}/world/manual-player-overrides", OVERRIDE)
        assert status == 409, again  # a blind repeat is refused as a duplicate, never applied twice


def test_fault_before_the_file_was_published_changes_nothing(tmp_path, monkeypatch):
    """Owner rule: a raw ENOSPC asks for verification; the file proves nothing changed."""
    import beta_engine.infrastructure.atomic_json_file as atomic

    countries, overrides = tmp_path / "countries.json", tmp_path / "manual_overrides.json"
    _write_fixture(countries, COUNTRIES_FIXTURE)
    _write_fixture(overrides, {"overrides": []})
    before = overrides.read_bytes()
    real_fsync = atomic.os.fsync

    def full_while_staging(descriptor):
        raise OSError(errno.ENOSPC, "No space left on device")

    with ApiServer(database_url=f"sqlite:///{tmp_path / 'engine.db'}",
                   countries_config_path=str(countries),
                   manual_overrides_config_path=str(overrides)) as server:
        monkeypatch.setattr(atomic.os, "fsync", full_while_staging)
        status, body = _request("POST", f"{server.base_url}/world/manual-player-overrides", OVERRIDE)
        monkeypatch.setattr(atomic.os, "fsync", real_fsync)
        assert status == 507, body
        assert body["detail"]["failed_operation"] == "unknown_verify_after_restart"
        assert body["detail"]["retryable"] is False
        assert overrides.read_bytes() == before
        status, created = _request("POST", f"{server.base_url}/world/manual-player-overrides", OVERRIDE)
        assert status == 201, created
