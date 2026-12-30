"""Observe the real strict decoder, including retained errors at branch boundaries."""

import gc
import sqlite3
import weakref
from contextlib import closing

import pytest

from beta_engine.experiment_gen2 import native_encoding, strict_events
from beta_engine.experiment_gen2.portable import (
    PortableArchiveError,
    export_custom_archive,
    import_standalone_archive,
    preview_custom_export,
    staging,
    validate_archive_file,
)
from beta_engine.experiment_gen2.runtime_l5 import L5Runtime
from tests.experiment_gen2 import test_gen2_portable_handover_integrity as cases

cup = cases.cup

pytestmark = pytest.mark.pr_critical


def _native():
    try:
        native_encoding._load()
    except (ImportError, AttributeError, OSError):
        return False
    return True


@pytest.fixture
def observed(monkeypatch):
    """Record identities only, never retain a live runtime or skip a check."""
    opens, loans, audits = [], [], []
    load, lend, audit = L5Runtime._load_head, strict_events.events_of, staging.audit_checkpoint

    def observe_load(rt, **kwargs):
        received = {key: id(event) for key, event in rt.decoded_before[0].items()} if rt.decoded_before else {}
        load(rt, **kwargs)
        window = rt.windows["cp.events"]
        actual = dict(zip(window.digests, window.objs, strict=True))
        reused = {key for key, identity in received.items() if id(actual[key]) == identity}
        opens.append((rt.pointer_id, reused))

    def observe_lend(rt):
        value = lend(rt)
        if value:
            loans.append(weakref.ref(next(iter(value[0].values()))))
        return value

    def observe_audit(*args):
        proof = audit(*args)
        audits.append(proof["revision_id"])
        return proof

    monkeypatch.setattr(L5Runtime, "_load_head", observe_load)
    monkeypatch.setattr(strict_events, "events_of", observe_lend)
    monkeypatch.setattr(staging, "audit_checkpoint", observe_audit)
    monkeypatch.setenv("SQUASH_GEN2_PROFILE", "fast")
    return opens, loans, audits


@pytest.mark.parametrize("profile,writer", [
    ("fast", "on"), ("fast", "off"), ("off", "on"), ("fast-verify", "verify"),
])
def test_each_head_verified_and_only_fast_lends(cup, observed, monkeypatch, profile, writer):
    if writer == "verify" and not _native():
        pytest.skip("fast-verify requires the compiled writer")
    monkeypatch.setenv("SQUASH_GEN2_PROFILE", profile)
    monkeypatch.setenv("SQUASH_GEN2_CPP_CANONICAL", writer)
    raw, shared, preview = cup
    assert validate_archive_file(raw) == preview
    opens, loans, audits = observed
    branches = preview["branches"]
    assert [pointer for pointer, _ in opens] == [b["branch_id"] for b in branches]
    assert audits == [b["head_revision_id"] for b in branches]
    enabled = profile == "fast" and writer == "on" and _native()
    assert [shared in reused for _, reused in opens] == [False, enabled, enabled]
    assert len(loans) == (2 if enabled else 0)
    gc.collect()
    assert all(ref() is None for ref in loans)


@pytest.mark.parametrize("count", [1, 2])
def test_custom_subset_and_final_branch_release(cup, tmp_path, observed, count):
    raw, shared, preview = cup
    source = tmp_path / "source.sqlite"
    import_standalone_archive(raw, source)
    selected = [b["branch_id"] for b in preview["branches"][:count]]
    plan = preview_custom_export(source, selected_branch_ids=selected)
    _, custom = export_custom_archive(
        source, selected_branch_ids=selected, expected_branch_heads=plan["expected_branch_heads"],
        expected_archive_digest=plan["archive_digest"],
    )
    opens, loans, audits = observed
    for records in observed:
        records.clear()
    assert validate_archive_file(custom) == plan
    assert len(opens) == len(audits) == count
    assert len(loans) == (count - 1 if _native() else 0)
    assert opens[0][1] == set()
    if count == 2 and _native():
        assert shared in opens[1][1]


@pytest.mark.parametrize("failure", ["cancel", "interrupt", "corrupt", "last"])
def test_failed_operation_drops_loans_even_with_retained_error(cup, observed, tmp_path, failure):
    raw, shared, preview = cup
    target = tmp_path / "installed.sqlite"
    cancelled = False

    def progress(stage, current, total):
        nonlocal cancelled
        if stage != "verifying_runtime" or current != (total if failure == "last" else 1):
            return
        if failure == "interrupt":
            raise KeyboardInterrupt
        if failure == "corrupt":
            db_path, = tmp_path.glob(".gen2-import-*/staged.sqlite")
            with closing(sqlite3.connect(db_path, isolation_level=None)) as db:
                assert db.execute("UPDATE l5_blobs SET body=x'00' WHERE digest=?", (shared,)).rowcount == 1
        else:
            cancelled = True

    expected = KeyboardInterrupt if failure == "interrupt" else PortableArchiveError
    with pytest.raises(expected) as caught:
        import_standalone_archive(raw, target, progress=progress, cancel_check=lambda: cancelled)
    if expected is PortableArchiveError:
        assert caught.value.code == ("corrupt_archive" if failure == "corrupt" else "operation_cancelled")
    assert not list(tmp_path.iterdir())
    gc.collect()
    assert all(ref() is None for ref in observed[1])
    assert validate_archive_file(raw) == preview


def test_wrong_lent_model_must_be_decoded_again(cup, observed, monkeypatch):
    if not _native():
        pytest.skip("Only the native writer enables a loan")
    raw, shared, preview = cup
    take = staging._BranchEvents.take
    substituted = []

    def mismatch(loan, scope, window):
        value = take(loan, scope, window)
        if value and not substituted:
            events, _ = value
            events[shared] = next(e for key, e in events.items() if key != shared)
            substituted.append(shared)
        return value

    monkeypatch.setattr(staging._BranchEvents, "take", mismatch)
    assert validate_archive_file(raw) == preview
    assert substituted == [shared]
    opens, _, audits = observed
    assert shared not in opens[1][1] and shared in opens[2][1]
    assert len(audits) == 3
