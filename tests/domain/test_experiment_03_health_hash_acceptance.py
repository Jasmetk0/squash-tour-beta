"""Experiment 03 only: actual production-model health hash acceptance.

No Saved DB or HTTP simulation: existing deterministic native domain fixtures.
No modifications to production code, existing tests, or CI selection.
"""
import gc
import weakref

import pytest

from beta_engine.domain.players.calendar_health import (
    CalendarHealthEditEvidence, CalendarHealthOrigin, CalendarHealthProfile,
    CalendarHealthRecord, CalendarHealthState,
)
from beta_engine.domain.players.calendar_native_health_transition import (
    prepare_native_health_history,
)
from beta_engine.domain.players.calendar_native_sporting_checkpoint import (
    verify_native_sporting_checkpoint,
)
from beta_engine.domain.replay_scope import active_memo, replay_value_scope
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.infrastructure.db.calendar_sporting_checkpoint import parse_checkpoint_json
from scripts.experiment_03_health_history_hash import _KEY, prefix, streaming
from tests.domain.test_calendar_native_health_preparation import history
from tests.domain import test_calendar_native_sporting_checkpoint as sporting_fixture

pytestmark = pytest.mark.pr_critical


def original(states):
    return canonical_hash([h.model_dump(mode="json") for h in states])


def prepare(life, start):
    return prepare_native_health_history(
        saved_health=start, signed_lifecycle=life[:-1], next_lifecycle=life[-1],
    )


def edited(baseline):
    record = CalendarHealthRecord(
        record_id="prior-injury", kind="Injury", condition_key="arm",
        lifecycle="Active", severity=25, affected_domains=("arm",),
        started_before_run=True, provenance="Signed Admin input — příčina 🧪",
    )
    edit = CalendarHealthEditEvidence(
        command_id="prior-edit", request_fingerprint="a"*64,
        before_state_fingerprint=baseline.fingerprint, source_run_id=baseline.run_id,
        source_branch_id=baseline.branch_id, player_id="existing",
        mode="pre_start_input", audit_label="Admin", audit_reason="Recorded fact",
    )
    return CalendarHealthState(
        **{k: getattr(baseline, k) for k in (
            "run_id", "branch_id", "week", "source_initial_world_fingerprint")},
        players=(CalendarHealthProfile(player_id="existing", records=(record,)),),
        origin=CalendarHealthOrigin.from_baseline(baseline), admin_edits=(edit,),
        stage_provenance="admin-pre-start",
    )


@pytest.mark.parametrize("width,offset", [(52,1),(52,35),(61,37),(80,15),(80,80)])
@pytest.mark.parametrize("has_edit", [False, True])
def test_experiment03_stream_matches_real_health_preparation(width, offset, has_edit):
    life, baseline = history(width, offset)
    start = edited(baseline) if has_edit else baseline
    full = prepare(life, (start,))
    assert len(full) == 5 and full[-1].birth_event is not None
    assert len(full[-1].players) == 3
    if has_edit:
        assert full[-1].admin_edits == start.admin_edits
        assert next(p for p in full[-1].players if p.player_id == "existing").records == start.players[0].records
    frozen = tuple(h.model_dump_json() for h in full)
    rebuilt = tuple(type(h).model_validate_json(s) for h, s in zip(full, frozen))
    assert rebuilt == full
    resumed = prepare(life, rebuilt[:3])
    assert resumed == full
    # Compare every prefix, full JSON roundtrip, append, reorder and changed value.
    changed = full[1].model_copy(update={"source_lifecycle_fingerprint": "0"*64})
    forked = full[1].model_copy(update={"branch_id": "foreign"})
    cases = [full[:i] for i in range(len(full)+1)] + [
        rebuilt, resumed, full[::-1], (full[0], changed, *full[2:]),
        (full[0], forked, *full[2:]), full,
    ]
    for seq in cases:
        assert streaming(seq) == original(seq)
    assert streaming((full[0],changed,*full[2:])) != original(full)
    assert streaming((full[0],forked,*full[2:])) != original(full)
    # The helper is not a validation authority. Original preparation still rejects.
    for bad in ((full[0], changed), (full[0], forked)):
        with pytest.raises(ValueError):
            prepare(life, bad)
    assert tuple(h.model_dump_json() for h in full) == frozen


def test_experiment03_prefix_weakrefs_and_scope_are_separate():
    life, baseline = history()
    full = prepare(life, (baseline,))
    edited_full = prepare(life, (edited(baseline),))
    with replay_value_scope():
        for seq in (full[:1], full[:3], full, full, full[:2], edited_full, full):
            assert prefix(seq) == original(seq)
        # Exact weak references, not strong model retention.
        transient = full[-1].model_copy(update={"branch_id":"temporary"})
        pointer = weakref.ref(transient)
        assert prefix((transient,)) == original((transient,))
        del transient
        gc.collect()
        assert pointer() is None
        assert prefix(full) == original(full)
        oversized = full*103  # 515 states, cap=512; hash-only input
        assert prefix(oversized) == original(oversized)
        assert _KEY not in active_memo()
        assert prefix(full) == original(full)
    assert active_memo() is None
    with replay_value_scope():
        assert _KEY not in active_memo()
        rebuilt = tuple(type(h).model_validate_json(h.model_dump_json()) for h in full)
        assert prefix(rebuilt) == original(full)


@pytest.mark.parametrize("width,offset", [(52,35),(61,37)])
def test_experiment03_stream_exact_successor_checkpoint(width, offset, monkeypatch):
    # Existing fixture constructs a real native sporting successor using its
    # complete Health history list. Inject only the hash at its actual append
    # call; the independent production verifier still uses the original hash.
    state_a, context_a = sporting_fixture.prepared(width, offset)
    verify_native_sporting_checkpoint(state_a, **context_a)
    real_append = sporting_fixture.append_native_sporting_week
    history_hashes = []
    real_prepare = sporting_fixture.advance_native_health_week
    seen = []

    def observe_health(*args, **kwargs):
        result = real_prepare(*args, **kwargs)
        if not seen:
            seen.append(kwargs["previous_health"])
        seen.append(result)
        return result

    def append_with_stream(*args, **kwargs):
        h = tuple(seen)
        assert h and original(h) == kwargs["health_history_fingerprint"]
        candidate = streaming(h)
        history_hashes.append(candidate)
        return real_append(*args, **{**kwargs, "health_history_fingerprint": candidate})

    monkeypatch.setattr(sporting_fixture, "advance_native_health_week", observe_health)
    monkeypatch.setattr(sporting_fixture, "append_native_sporting_week", append_with_stream)
    state_b, context_b = sporting_fixture.prepared(width, offset)
    assert history_hashes == [original(context_b["health"])]
    assert state_a.model_dump_json() == state_b.model_dump_json()
    assert state_a.fingerprint == state_b.fingerprint
    verify_native_sporting_checkpoint(state_b, **context_b)
    restored = parse_checkpoint_json(state_b.model_dump_json())
    assert restored == state_b and restored.fingerprint == state_a.fingerprint
    verify_native_sporting_checkpoint(restored, **context_b)
