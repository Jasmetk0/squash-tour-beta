"""Structural SQLite and sporting-policy controls, not a reference FAX replay."""

from contextlib import closing
from types import SimpleNamespace as Record

import pytest

from beta_engine.experiment_gen2 import fax_four_w3_restore as restore
from beta_engine.experiment_gen2 import l5store as ledger
from beta_engine.experiment_gen2.fax_four_w3_completion import logical_w3_sequence
from beta_engine.experiment_gen2.ledger import G2ConflictError, G2IntegrityError
from tests.experiment_gen2.test_fax_w1_pilot_authority import _append


def _prefix(store):
    stages = (
        ledger.FAX_SETUP_CREATION, ledger.FAX_SETUP_SOURCES,
        ledger.FAX_SETUP_PACKAGES, ledger.FAX_SETUP_POPULATION,
        ledger.FAX_SETUP_FOUR_PRESTART_HISTORY, ledger.FAX_SETUP_FOUR_PRESTART_ENTRY,
        ledger.FAX_SETUP_FOUR_PRESTART_DRAW, ledger.FAX_SETUP_FOUR_FRESH_HEALTH,
        ledger.FAX_SETUP_FOUR_OPENING_FRAME, *([ledger.FAX_FOUR_W1_PILOT_SAVE] * 4),
        *([ledger.FAX_FOUR_W1_COMPLETION_SAVE] * 9), ledger.FAX_FOUR_W2_PUBLICATION_SAVE,
        *([ledger.FAX_FOUR_W2_FIRST_PLAY_SAVE] * 2),
        *([ledger.FAX_FOUR_W2_COMPLETION_SAVE] * 7), ledger.FAX_FOUR_W3_PUBLICATION_SAVE,
    )
    head = None
    for sequence, kind in enumerate(stages, 1):
        steps = () if sequence == 1 else ("structural-test",)
        head = _append(store, head, sequence, kind, steps=steps)
    return head


def _row(store, point):
    return (*point, store.read_header("run", *point))


def _write_restore(store, current, publication):
    header = restore.restore_header(
        _row(store, current), _row(store, publication), "retained-future-restore",
    )
    root = store.put_revision(header)
    store.move_branch("run", "branch", header["revision_id"], root, expected=current)
    return header["revision_id"], root


def test_restore_redo_and_old_future_are_separate_reachable_revisions(tmp_path):
    path = tmp_path / "structural-not-sport.sqlite"
    with closing(ledger.L5Store(path, create=True)) as store:
        publication = _prefix(store)
        future = _append(store, publication, 34, ledger.FAX_FOUR_W3_COMPLETION_SAVE, steps=("play-original",))
        future_bytes = store.read_header("run", *future)
        restored = _write_restore(store, future, publication)
        replayed = _append(store, restored, 36, ledger.FAX_FOUR_W3_RESUME_SAVE, steps=("play-redone",))
    with closing(ledger.L5Store(path)) as restarted:
        chain = restarted.authenticated_lineage("run", "branch", expected_head=replayed)
        assert [row[:2] for row in chain[:4]] == [replayed, restored, future, publication]
        assert restarted.read_header("run", *future) == future_bytes
        initial = restarted.read_header("run", *publication)
        rewind = restarted.read_header("run", *restored)
        assert rewind == restore.restore_header(_row(restarted, future), (*publication, initial), restored[0])
        assert rewind["steps"] == [] and rewind["top"] == initial["top"]
        assert rewind["parent_root"] == future[1] and rewind["change_summary"]["target_root"] == publication[1]
        assert logical_w3_sequence(Record(header=rewind, _w3_restore_sequence=35)) == 33
        assert logical_w3_sequence(Record(header=chain[0][2], _w3_restore_sequence=35)) == 34


@pytest.mark.parametrize("kind", [ledger.FAX_FOUR_W3_RESTORE_SAVE, ledger.FAX_FOUR_W3_RESUME_SAVE])
def test_restore_resume_do_not_attach_to_unplayed_publication(tmp_path, kind):
    with closing(ledger.L5Store(tmp_path / "forged.sqlite", create=True)) as store:
        publication = _prefix(store)
        _append(store, publication, 34, kind, steps=() if kind == ledger.FAX_FOUR_W3_RESTORE_SAVE else ("forged",))
        with pytest.raises(G2IntegrityError, match="Four-Edition W3"):
            store.authenticated_lineage("run", "branch")


def test_second_restore_and_foreign_target_refused():
    runtime = Record(
        header={"kind": ledger.FAX_FOUR_W3_COMPLETION_SAVE},
        _frozen_four_w3_completion=Record(source_head=("publication", "a" * 64)),
        _fax_validation_facts={"root_prefix_verified": True},
    )
    assert restore.restore_target(runtime, "publication") == ("publication", "a" * 64)
    with pytest.raises(G2ConflictError, match="exact original"):
        restore.restore_target(runtime, "wrong")
    runtime._w3_restore_sequence = 35
    with pytest.raises(G2ConflictError, match="only once"):
        restore.restore_target(runtime, "publication")


def test_rehashed_restore_receipt_cannot_redirect_its_authenticated_target(tmp_path):
    with closing(ledger.L5Store(tmp_path / "misbound.sqlite", create=True)) as store:
        publication = _prefix(store)
        future = _append(store, publication, 34, ledger.FAX_FOUR_W3_COMPLETION_SAVE, steps=("play-original",))
        header = restore.restore_header(_row(store, future), _row(store, publication), "bad-restore")
        header["change_summary"]["target_root"] = future[1]
        bad = store.put_revision(header)
        store.move_branch("run", "branch", "bad-restore", bad, expected=future)
        with pytest.raises(G2IntegrityError, match="differs from its owned publication"):
            store.authenticated_lineage("run", "branch")


def test_restore_decode_preserves_the_original_audited_w1_validation_facts():
    header = {"sequence": 35}
    target = ("publication", "a" * 64, {})
    facts = {"root_prefix_verified": True, "initial_ranking_ordinal": 0}
    calls = []

    def decode(rid, root, value, *, expected_head):
        assert runtime._fax_validation_facts is facts
        calls.append((rid, root, value, expected_head))

    runtime = Record(
        _frozen_four_w3_completion=Record(source_head=target[:2]),
        _fax_validation_facts=facts,
        _decode=decode,
        _bind_draw_proof=lambda: calls.append("draw proof rebound"),
    )
    restore.apply_verified_restore(runtime, "restore", "e" * 64, header, target, ["previous-command"])
    assert calls == [
        ("restore", "e" * 64, header, ("restore", "e" * 64)),
        "draw proof rebound",
    ]
    assert runtime._w3_restore_sequence == 35
    assert runtime._w3_abandoned_commands == frozenset({"previous-command"})


def test_redo_cannot_reuse_a_command_id_from_the_abandoned_future():
    from beta_engine.experiment_gen2.fax_four_w3_continue import (
        FaxFourW3CompletionRuntime,
    )

    runtime = object.__new__(FaxFourW3CompletionRuntime)
    runtime.header = {"sequence": 35}
    runtime.head_id = "restore"
    runtime._w3_restore_sequence = 35
    runtime._w3_abandoned_commands = frozenset({"original-future-command"})
    runtime._check_head = lambda: None
    runtime._reject_existing_pilot_draft = lambda: None
    runtime.pending = []
    cmd = Record(command_id="original-future-command", expected_saved_head="restore")
    with pytest.raises(G2ConflictError, match="fresh command ID"):
        runtime._pilot_command(cmd)
