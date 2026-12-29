"""Portable import name reservations and competing command ownership."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest

from beta_engine.experiment_gen2.portable_archive import (
    ManagedPortableArchiveService,
    PortableArchiveError,
)
from tests.support.gen2_portable_support import make_managed_registry
from tests.experiment_gen2.gen2_portable_managed_recovery_checks import _ImportInterrupted, _interrupt_on


@pytest.mark.parametrize(("mode", "label"), [("new", "Imported"), ("independent_copy", "Copy")])
def test_preview_respects_unpublished_names_until_cancel(tmp_path, manual_archive, mode, label):
    _, raw, _ = manual_archive
    root = tmp_path / "reserved-names"
    registry = make_managed_registry(root)
    service = ManagedPortableArchiveService(registry, root)
    initial = service.import_preview(raw, mode=mode)
    assert initial["can_import"]
    for key, name, review in (("held", "Portable Manual", None),
                              ("alternate", f"Portable Manual ({label} 1)", "a" * 64)):
        registry.reserve_imported_storage(command_id=key, name=name, package_key=None, review_fingerprint=review)
    assert registry.list_runs() == ()
    blocked = service.import_preview(raw, mode=mode)
    assert not blocked["can_import"]
    assert [c["code"] for c in blocked["conflicts"]] == ["display_name_conflict"]
    assert blocked["suggested_display_name"] == f"Portable Manual ({label} 2)"
    with pytest.raises(PortableArchiveError) as error:
        service.import_confirm(
            raw, command_id="stale", mode=mode, explicit_confirmation=True,
            expected_preview_fingerprint=initial["preview_fingerprint"],
        )
    assert error.value.code == "stale_import_preview"
    assert service.journal.get_by_command("stale") is None
    registry.cancel("held")
    allowed = service.import_preview(raw, mode=mode)
    assert allowed["can_import"] and allowed["suggested_display_name"] is None
    assert allowed["preview_fingerprint"] == initial["preview_fingerprint"]
    assert registry.list_runs() == ()


def test_same_command_resumes_a_reservation_before_journal_write(tmp_path, manual_archive, monkeypatch):
    _, raw, _ = manual_archive
    root = tmp_path / "pre-journal"
    registry = make_managed_registry(root)
    service = ManagedPortableArchiveService(registry, root)
    preview = service.import_preview(raw)
    options = dict(command_id="resume", expected_preview_fingerprint=preview["preview_fingerprint"],
                   explicit_confirmation=True)

    def interrupted(**kwargs):
        raise _ImportInterrupted()

    with monkeypatch.context() as patch:
        patch.setattr(service.journal, "begin_commit", interrupted)
        with pytest.raises(_ImportInterrupted):
            service.import_confirm(raw, **options)
    assert service.journal.get_by_command("resume") is None
    assert not service.import_preview(raw)["can_import"]
    receipt = service.import_confirm(raw, **options)
    assert [run.run_id for run in registry.list_runs()] == [receipt["run_id"]]
    assert service.import_confirm(raw, **options) == receipt


def test_concurrent_new_import_accepts_same_identity_only_once(tmp_path, manual_archive):
    source, raw, preview = manual_archive
    before = source.read_bytes()
    root = tmp_path / "racing-install"
    registry = make_managed_registry(root)
    service = ManagedPortableArchiveService(registry, root)
    at_commit = Barrier(2, timeout=30)

    def wait_on_commit(stage, current, _total):
        if stage == "committing" and current == 0:
            at_commit.wait()

    def confirm(name):
        reviewed = service.import_preview(raw, target_display_name=name)
        try:
            return service.import_confirm(
                raw, command_id=name, target_display_name=name,
                expected_preview_fingerprint=reviewed["preview_fingerprint"],
                explicit_confirmation=True, progress=wait_on_commit,
            )["run_id"]
        except PortableArchiveError as exc:
            return exc.code

    with ThreadPoolExecutor(max_workers=2) as workers:
        results = list(workers.map(confirm, ("first-import", "second-import")))

    assert sorted(results) == sorted([preview["run_id"], "same_run_id"])
    assert len(registry.list_runs()) == len(list((root / "runs").glob("*/career.sqlite"))) == 1
    assert source.read_bytes() == before


@pytest.mark.parametrize("interrupt_winner", [False, True])
def test_same_command_is_rechecked_under_lock_after_entering_commit(tmp_path, manual_archive, interrupt_winner):
    _, raw, _ = manual_archive
    root = tmp_path / "same-command"
    registry = make_managed_registry(root)
    first = ManagedPortableArchiveService(registry, root)
    second = ManagedPortableArchiveService(make_managed_registry(root), root)
    preview = first.import_preview(raw)
    options = dict(command_id="shared", expected_preview_fingerprint=preview["preview_fingerprint"],
                   explicit_confirmation=True)
    results = []

    def interleave(stage, current, _total):
        if stage != "committing" or current != 0:
            return
        if interrupt_winner:
            with pytest.raises(_ImportInterrupted):
                second.import_confirm(raw, **options, fault_hook=_interrupt_on("after_journal_before_swap"))
        else:
            results.append(second.import_confirm(raw, **options))

    if interrupt_winner:
        with pytest.raises(PortableArchiveError) as error:
            first.import_confirm(raw, **options, progress=interleave)
        assert error.value.code == "command_id_conflict"
        assert first.journal.get_by_command("shared")["state"] == "committing"
        assert first.recover_startup()["rolled_back"] == ["shared"]
        assert not registry.list_runs()
    else:
        receipt = first.import_confirm(raw, **options, progress=interleave)
        assert results == [receipt]
        assert [run.run_id for run in registry.list_runs()] == [preview["run_id"]]
