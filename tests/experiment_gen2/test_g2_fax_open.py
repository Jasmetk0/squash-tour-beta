"""Cold FAX opt-in safety. Integrity cases with real persisted slots are in the diagnostics driver."""

import gc
import threading
from concurrent.futures import ThreadPoolExecutor

import pytest


@pytest.mark.pr_critical
def test_collection_policy_restored_on_success_error_and_nested_use(monkeypatch):
    from beta_engine.experiment_gen2.fax_open import batch_collections

    monkeypatch.delenv("G2_SCOPE", raising=False)
    monkeypatch.delenv("G2_GC_FREEZE", raising=False)
    before = gc.isenabled(), gc.get_threshold()
    with batch_collections():
        if threading.active_count() == 1:
            assert not gc.isenabled()
        active = gc.isenabled()
        with batch_collections():
            assert gc.isenabled() == active
        assert gc.isenabled() == active
    assert (gc.isenabled(), gc.get_threshold()) == before
    with pytest.raises(ValueError, match="invalid"), batch_collections():
        raise ValueError("invalid input")
    assert (gc.isenabled(), gc.get_threshold()) == before
    try:
        gc.disable()
        with batch_collections():
            assert not gc.isenabled()
        assert not gc.isenabled()
    finally:
        if before[0]:
            gc.enable()


@pytest.mark.pr_critical
def test_collection_policy_untouched_in_threads_and_without_existing_full_gc(monkeypatch):
    from beta_engine.experiment_gen2.fax_open import batch_collections

    before = gc.isenabled()

    def probe():
        with batch_collections():
            return gc.isenabled()

    with ThreadPoolExecutor(1) as pool:
        assert pool.submit(probe).result() == before
        assert probe() == before
    monkeypatch.setenv("G2_GC_FREEZE", "0")
    assert probe() == before
    monkeypatch.setenv("G2_GC_FREEZE", "1")
    monkeypatch.setenv("G2_SCOPE", "fresh")
    assert probe() == before


@pytest.mark.pr_critical
@pytest.mark.parametrize(
    "text",
    [
        "{}",
        "[]",
        '{"schema_version":"calendar_global_slot.v99"}',
        '{"schema_version":"calendar_global_slot.v4","accepted":[]}',
    ],
)
def test_tag_does_not_authorize_an_invalid_event(text):
    from pydantic import ValidationError

    from beta_engine.experiment_gen2.fax_open import read_event

    with pytest.raises(ValidationError):
        read_event(text)


@pytest.mark.pr_critical
def test_lightweight_replayer_keeps_the_legacy_heap_policy(monkeypatch):
    from beta_engine.experiment_gen2.audit_l4 import _Replayer

    monkeypatch.setenv("G2_GC_FREEZE", "0")
    replayer = _Replayer(None, None)
    assert replayer._manage_heap
    replayer.close()
