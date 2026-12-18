"""The local audit wrapper protects the input and verifies the returned pin."""

import hashlib
from pathlib import Path

import pytest

from tools import audit_gen2_fax_saved_pilot as audit

ROOT = "1" * 64
PRIOR = hashlib.sha256(b"closed witness").hexdigest()


def _run(path, **changes):
    defaults = {
        "expected_sha256": PRIOR,
        "run_id": "run",
        "branch_id": "branch",
        "expected_head": ("saved", ROOT),
        "mode": "first-slot",
    }
    return audit.audit_local_saved_pilot(path, **(defaults | changes))


@pytest.fixture
def database(tmp_path):
    p = tmp_path / "source.sqlite"
    p.write_bytes(b"closed witness")
    return p


def test_audit_uses_a_disposable_pin_verified_copy(database, monkeypatch):
    def replay(p, run, branch, expected_head, mode):
        assert p != database and p.read_bytes() == database.read_bytes()
        assert (run, branch, expected_head, mode) == ("run", "branch", ("saved", ROOT), "first-slot")
        Path(str(p) + "-wal").touch()
        return {"head": "saved", "root": ROOT, "anchor": "not-used"}

    monkeypatch.setattr(audit, "_query_only_replay", replay)
    assert _run(database)["input_sha256"] == PRIOR
    assert list(database.parent.iterdir()) == [database]


@pytest.mark.parametrize("suffix", ["-wal", "-shm", "-journal"])
def test_audit_refuses_any_source_sidecar(database, suffix):
    Path(str(database) + suffix).touch()
    with pytest.raises(ValueError, match="closed SQLite"):
        _run(database)


def test_wrong_hash_refuses_without_calling_sqlite(database):
    with pytest.raises(ValueError, match="reviewed SHA"):
        _run(database, expected_sha256="0" * 64)


def test_changed_source_refuses_even_if_replay_succeeds(database, monkeypatch):
    def replay(*_args):
        database.write_bytes(b"changed")
        return {"head": "saved", "root": ROOT, "anchor": "not-used"}

    monkeypatch.setattr(audit, "_query_only_replay", replay)
    with pytest.raises(ValueError, match="source changed"):
        _run(database)


def test_restore_report_must_still_reproduce_exact_head(database, monkeypatch):
    monkeypatch.setattr(
        audit, "_query_only_replay",
        lambda *_args: {"head": "not-the-pin", "root": ROOT, "anchor": "not-used"},
    )
    with pytest.raises(ValueError, match="requested Saved head"):
        _run(database, mode="terminal-restore")
