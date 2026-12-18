"""The local audit wrapper protects the input and verifies the returned pin."""

import hashlib
from pathlib import Path

import pytest

from tools import audit_gen2_fax_saved_pilot as audit

pytestmark = pytest.mark.pr_critical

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
        assert (run, branch, expected_head, mode) == (
            "run",
            "branch",
            ("saved", ROOT),
            "first-slot",
        )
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
        audit,
        "_query_only_replay",
        lambda *_args: {"head": "not-the-pin", "root": ROOT, "anchor": "not-used"},
    )
    with pytest.raises(ValueError, match="requested Saved head"):
        _run(database, mode="terminal-restore")


@pytest.mark.parametrize(
    ("mode", "sequence", "kind", "method"),
    [
        (
            "four-w1-first-slot",
            13,
            "FAX_FOUR_W1_PILOT_SAVE",
            "audit_fax_four_w1_first_slot",
        ),
        (
            "four-w1-completion",
            22,
            "FAX_FOUR_W1_COMPLETION_SAVE",
            "audit_fax_four_w1_completion",
        ),
        (
            "four-w2-publication",
            23,
            "FAX_FOUR_W2_PUBLICATION_SAVE",
            "audit_fax_four_w2_publication",
        ),
        (
            "four-w2-first-slot",
            25,
            "FAX_FOUR_W2_FIRST_PLAY_SAVE",
            "audit_fax_four_w2_first_slot",
        ),
        (
            "four-w2-completion",
            32,
            "FAX_FOUR_W2_COMPLETION_SAVE",
            "audit_fax_four_w2_completion",
        ),
        (
            "four-w3-publication",
            33,
            "FAX_FOUR_W3_PUBLICATION_SAVE",
            "audit_fax_four_w3_publication",
        ),
        (
            "four-w3-completion",
            42,
            "FAX_FOUR_W3_COMPLETION_SAVE",
            "audit_fax_four_w3_completion",
        ),
    ],
)
def test_four_milestones_dispatch_the_existing_exact_audit(
    mode, sequence, kind, method
):
    from beta_engine.experiment_gen2 import l5audit, l5store

    header = {
        "payload_schema_version": l5store.FAX_SETUP_SCHEMA,
        "kind": getattr(l5store, kind),
        "sequence": sequence,
    }
    assert audit._select_replay(mode, header) is getattr(l5audit, method)
    for wrong in (
        {**header, "sequence": sequence - 1},
        {**header, "kind": l5store.FAX_W2_PUBLICATION_SAVE},
        {**header, "payload_schema_version": l5store.NATIVE_SCHEMA},
    ):
        with pytest.raises(ValueError, match="exact .* audit checkpoint"):
            audit._select_replay(mode, wrong)
    with pytest.raises(ValueError, match="cannot use paired"):
        audit._select_replay("w2", header)


def test_four_setup_accepts_only_its_real_distinct_setup_kinds():
    from beta_engine.experiment_gen2 import l5store
    from beta_engine.experiment_gen2.fax_neutral_setup import audit_setup

    kinds = (
        l5store.FAX_SETUP_FOUR_PRESTART_HISTORY,
        l5store.FAX_SETUP_FOUR_PRESTART_ENTRY,
        l5store.FAX_SETUP_FOUR_PRESTART_DRAW,
        l5store.FAX_SETUP_FOUR_FRESH_HEALTH,
        l5store.FAX_SETUP_FOUR_OPENING_FRAME,
    )
    for seq, kind in enumerate(kinds, start=5):
        header = {
            "payload_schema_version": l5store.FAX_SETUP_SCHEMA,
            "kind": kind,
            "sequence": seq,
        }
        assert audit._select_replay("four-setup", header) is audit_setup
    with pytest.raises(ValueError, match="exact four-setup"):
        audit._select_replay(
            "four-setup", {**header, "kind": l5store.FAX_SETUP_OPENING_FRAME}
        )


def test_pair_dispatch_preserved_without_eager_terminal_restore_import():
    from beta_engine.experiment_gen2 import l5audit, l5store

    header = {
        "payload_schema_version": l5store.FAX_SETUP_SCHEMA,
        "kind": l5store.FAX_W2_PUBLICATION_SAVE,
    }
    assert audit._select_replay("w2", header) is l5audit.audit_fax_w2_publication


def test_missing_terminal_restore_support_is_explicit(monkeypatch):
    import importlib

    real = importlib.import_module

    def selective_missing(name, *args, **kwargs):
        if name == "beta_engine.experiment_gen2.fax_w2_terminal_restore":
            raise ModuleNotFoundError(name, name=name)
        return real(name, *args, **kwargs)

    monkeypatch.setattr(importlib, "import_module", selective_missing)
    with pytest.raises(ValueError, match="does not support paired terminal Restore"):
        audit._select_replay("terminal-restore", {})


def test_wrong_four_mode_refused_before_any_file_lookup(tmp_path):
    with pytest.raises(ValueError, match="bounded audit mode"):
        _run(tmp_path / "does-not-exist", mode="four-live")


def test_actual_sqlite_checks_owner_root_and_kind_before_dispatch(
    tmp_path, monkeypatch
):
    import sqlite3
    from contextlib import closing

    from beta_engine.experiment_gen2 import internal, l5audit, l5store
    from beta_engine.experiment_gen2.fax_neutral_setup import create_neutral_setup

    path = tmp_path / "source.sqlite"
    created = create_neutral_setup(path, display_name="Pinned CLI checks")
    run_id, branch_id = created["origin"]["run_id"], created["origin"]["branch_id"]
    head = (created["head"], created["root"])
    with closing(l5store.L5Store(path, run_id=run_id)) as store:
        origin = store.read_header(run_id, *head)
        # A tiny structural witness isolates the CLI's read-only preflight.
        # The real audit is replaced below and no sporting claim follows.
        child = {
            **origin,
            "sequence": 33,
            "revision_id": "w3-publication",
            "kind": l5store.FAX_FOUR_W3_PUBLICATION_SAVE,
            "parent_revision_id": head[0],
            "parent_root": head[1],
        }
        root = store.put_revision(child)
        store.move_branch(run_id, branch_id, child["revision_id"], root, expected=head)
    pin = child["revision_id"], root
    sha = hashlib.sha256(path.read_bytes()).hexdigest()
    opts = {
        "expected_sha256": sha,
        "run_id": run_id,
        "branch_id": branch_id,
        "expected_head": pin,
        "mode": "four-w3-publication",
    }
    calls = []

    def spy(store, run, branch, *, expected_head):
        assert Path(store.path) != path
        assert (run, branch, expected_head) == (run_id, branch_id, pin)
        assert store.db.execute("PRAGMA query_only").fetchone() == (1,)
        with pytest.raises(sqlite3.OperationalError, match="readonly database"):
            store.db.execute("CREATE TABLE must_not_write (v TEXT)")
        calls.append(expected_head)
        return {"head": pin[0], "root": pin[1], "anchor": "not-used"}

    monkeypatch.setattr(internal, "configure_internal_runtime", lambda: None)
    monkeypatch.setattr(l5audit, "audit_fax_four_w3_publication", spy)
    for changes, error in (
        ({"run_id": "wrong"}, "another Run"),
        ({"branch_id": "wrong"}, "no HEAD"),
        ({"expected_head": (pin[0], "0" * 64)}, "root does not match"),
        ({"mode": "four-w3-completion"}, "exact four-w3-completion"),
        ({"mode": "w2"}, "cannot use paired"),
    ):
        with pytest.raises(ValueError, match=error):
            audit.audit_local_saved_pilot(path, **(opts | changes))
    assert not calls
    assert audit.audit_local_saved_pilot(path, **opts)["mode"] == "four-w3-publication"
    assert calls == [pin]
    assert hashlib.sha256(path.read_bytes()).hexdigest() == sha
    assert list(tmp_path.iterdir()) == [path]


@pytest.mark.parametrize("suffix", ["-wal", "-shm", "-journal"])
def test_audit_refuses_dangling_sidecar_symlink(database, suffix):
    Path(str(database) + suffix).symlink_to(database.parent / "missing")
    with pytest.raises(ValueError, match="closed SQLite"):
        _run(database)


def test_same_bytes_source_replacement_is_still_refused(database, monkeypatch):
    def replay(*_args):
        substitute = database.with_name("substitute.sqlite")
        substitute.write_bytes(database.read_bytes())
        substitute.replace(database)
        return {"head": "saved", "root": ROOT, "anchor": "not-used"}

    monkeypatch.setattr(audit, "_query_only_replay", replay)
    with pytest.raises(ValueError, match="source was replaced"):
        _run(database, mode="four-w3-completion")


def test_audit_refuses_mutated_temporary_primary_and_anchors(database, monkeypatch):
    def replay(p, *_args):
        p.write_bytes(b"should never write")
        return {"head": "saved", "root": ROOT, "anchor": "not-used"}

    monkeypatch.setattr(audit, "_query_only_replay", replay)
    with pytest.raises(ValueError, match="changed the temporary primary"):
        _run(database, mode="four-setup")
    assert database.read_bytes() == b"closed witness"

    monkeypatch.setattr(
        audit,
        "_query_only_replay",
        lambda *_args: {"head": "saved", "root": ROOT, "anchor": "used"},
    )
    with pytest.raises(ValueError, match="requested Saved head"):
        _run(database, mode="four-w3-completion")
