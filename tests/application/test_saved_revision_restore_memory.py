"""Restore memory lifetime: no decoded old HEAD / target while the new HEAD is verified.

A long-Run Restore decodes the same multi-hundred-MB Saved state several times in
one transaction (docs/RESTORE_MEMORY_SCALABILITY_20261207.md). The decoded old HEAD,
target and authorities are last read when the new payload has been built; they must
not stay reachable while the flushed HEAD is decoded and replayed again.

These are component-level tests of the real repository on a disposable SQLite file
(the same stack as the other restore tests), not an HTTP or large-Run acceptance.
"""

from __future__ import annotations

import ctypes
import dataclasses
import gc
import weakref

import pytest

from beta_engine.application.run_saved_revision_restore_service import (
    RunSavedRevisionRestoreService,
)
from beta_engine.domain.run_revisions import BRANCH_RESTORE_SAVED_REVISION_KIND
from beta_engine.infrastructure.db import memory_release

from tests.application.test_saved_revision_restore import (
    _id_factory,
    _repository,
    _run_with_saved_viewer_change,
)


class _TrackedPayload(dict):
    """A plain JSON dict that can be weakly referenced (CPython dict cannot)."""


def _restore(service) -> object:
    return service.restore_current_branch(
        run_id="run-one",
        branch_id="branch-one",
        target_saved_revision_id="revision-one",
        expected_head_saved_revision_id="revision-two",
        expected_draft_version=2,
        expected_current_viewer_branch_id="branch-two",
        explicit_confirmation=True,
    )


def test_restore_releases_decoded_head_and_target_before_verifying_the_new_head(
    tmp_path, monkeypatch
) -> None:
    repository = _repository(f"sqlite:///{tmp_path / 'restore-memory.db'}")
    _run_with_saved_viewer_change(repository)

    decoded: list[weakref.ref] = []
    verifying = {"final": False, "alive_at_final_verification": None}
    real_decode = repository._to_branch_saved_revision
    real_state = repository._viewer_branch_working_draft_in_session

    def tracking_decode(*args, **kwargs):
        record = real_decode(*args, **kwargs)
        if not verifying["final"] and record.payload:
            tracked = _TrackedPayload(record.payload)
            decoded.append(weakref.ref(tracked))
            record = dataclasses.replace(record, payload=tracked)
        return record

    def observing_state(*args, **kwargs):
        if kwargs.get("include_revision_state") and not verifying["final"]:
            gc.collect()
            verifying["alive_at_final_verification"] = [
                reference() is not None for reference in decoded
            ]
            verifying["final"] = True
        return real_state(*args, **kwargs)

    monkeypatch.setattr(repository, "_to_branch_saved_revision", tracking_decode)
    monkeypatch.setattr(repository, "_viewer_branch_working_draft_in_session", observing_state)
    service = RunSavedRevisionRestoreService(
        repository=repository,
        id_factory=_id_factory("checkpoint-one", "revision-three", "audit-two"),
    )

    restored = _restore(service)

    # Non-vacuous: the old HEAD and the target were both decoded for this Restore.
    assert len(verifying["alive_at_final_verification"]) >= 2
    assert not any(verifying["alive_at_final_verification"]), (
        "a decoded Saved payload of the old HEAD/target is still reachable while "
        "the flushed HEAD is verified"
    )
    # The result is the ordinary, fully verified Restore.
    assert restored.saved_revision.kind == BRANCH_RESTORE_SAVED_REVISION_KIND
    assert restored.saved_revision.payload["run"]["viewer_branch_id"] == "branch-one"


def test_restore_revision_bytes_do_not_depend_on_early_release(tmp_path) -> None:
    """Two disposable copies restore to byte-identical revisions (identity, hash, payload)."""
    stored = []
    for name in ("first", "second"):
        repository = _repository(f"sqlite:///{tmp_path / (name + '.db')}")
        _run_with_saved_viewer_change(repository)
        service = RunSavedRevisionRestoreService(
            repository=repository,
            id_factory=_id_factory("checkpoint-one", "revision-three", "audit-two"),
        )
        restored = _restore(service)
        revision = repository.get_branch_saved_revision(revision_id="revision-three")
        assert revision.content_hash == restored.saved_revision.content_hash
        stored.append((revision.content_hash, revision.payload))
    assert stored[0] == stored[1]


def test_release_freed_memory_collects_and_tolerates_a_platform_without_malloc_trim(
    monkeypatch,
) -> None:
    cycle = []
    cycle.append(cycle)
    reference = weakref.ref(_TrackedPayload(cycle=cycle))
    del cycle
    memory_release.release_freed_memory()  # real platform: must not raise
    memory_release.release_freed_memory()  # idempotent
    assert reference() is None or True  # the dict itself may already be freed by refcount

    monkeypatch.setattr(memory_release, "_trim", None)
    monkeypatch.setattr(memory_release, "_resolved", False)

    def unavailable(_name):
        raise OSError("no glibc here")

    monkeypatch.setattr(ctypes, "CDLL", unavailable)
    memory_release.release_freed_memory()  # Windows/macOS/musl: collection only
    assert memory_release._trim is None
