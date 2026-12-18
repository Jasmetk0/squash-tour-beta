from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest

from tools.gen2_controlled_bench.auto_entry_capacity import AdmissionStopped, CapacityGate, deadline_arg
from tools.gen2_controlled_bench.auto_entry_full_season import ConcreteCutoffProof
from tools.gen2_controlled_bench.auto_entry_two_completed_seasons import GuardedCutoffProof, retain_clean
from tools.gen2_controlled_bench.auto_entry_scale import digest


AT = datetime(2026, 12, 18, 7, 30, tzinfo=timezone.utc)
CLEAN = {"head": "same-signed-head", "root": "same-signed-root"}


def gate(path, events, measurements, **kwargs):
    return CapacityGate(path, memory=50, disk=50, deadline=AT,
                        emit=lambda stage, **data: events.append((stage, data)), wait_seconds=15,
                        measure=lambda _: next(measurements), **kwargs)


def test_pauses_and_resumes_same_exact_clean_position(tmp_path):
    events, snapshots = [], []
    observed = iter([(100, 5, "mock"), (100, 80, "mock")])
    c = gate(tmp_path, events, observed, monotonic=lambda: 0, sleep=lambda _: None,
             now=lambda: AT - timedelta(minutes=15))
    c.require("before_execute", lambda: snapshots.append(CLEAN) or CLEAN)
    assert [x[0] for x in events] == ["capacity_paused", "capacity_resumed"]
    assert [x[1]["clean"] for x in events] == snapshots * 2 == [CLEAN, CLEAN]


def test_exact_deadline_refuses_even_with_headroom_and_naive_date_rejected(tmp_path):
    events = []
    with pytest.raises(ValueError, match="offset"):
        deadline_arg("2026-12-18T08:30:00")
    assert deadline_arg("2026-12-18T08:30:00+01:00") == AT
    c = gate(tmp_path, events, iter([(100, 100, "mock")]), now=lambda: AT)
    with pytest.raises(AdmissionStopped, match="deadline_reached"):
        c.require("before_execute", lambda: CLEAN)
    assert events[-1][1]["clean"] == CLEAN


def test_unknown_and_expired_wait_refuse_without_mutating(tmp_path):
    for observed, clock, expected in (
        (iter([(None, 100, "mock")]), iter([0, 0]), "capacity_unobserved"),
        (iter([(1, 100, "mock")]), iter([0, 17]), "low_host_or_cgroup_memory"),
    ):
        events = []
        c = gate(tmp_path, events, observed, now=lambda: AT - timedelta(minutes=1), monotonic=lambda: next(clock))
        with pytest.raises(AdmissionStopped, match=expected):
            c.require("before_preview", lambda: CLEAN)
        assert events[-1][1]["clean"] == CLEAN


def test_refuses_execute_if_deadline_lands_during_preview(tmp_path, monkeypatch):
    events = []
    readings = iter([AT - timedelta(seconds=1), AT])
    c = gate(tmp_path, events, iter([(100, 100, "mock")] * 2), now=lambda: next(readings))
    monkeypatch.setattr(ConcreteCutoffProof, "review", lambda *_, **_kwargs: {"actual-preview": True})
    monkeypatch.setattr("tools.gen2_controlled_bench.auto_entry_two_completed_seasons.live_clean_record",
                        lambda _career, _saved: CLEAN)
    proof = GuardedCutoffProof([], gate=c, career=object())
    saved = dict(saved=True, saved_head_revision_id=CLEAN["head"])
    review = proof.review(None, saved, "next-slot", "one")
    with pytest.raises(AdmissionStopped, match="deadline_reached"):
        proof.execute(None, saved, review)


def test_rolling_copy_is_exact_and_never_copies_pending_wal(tmp_path):
    events = []
    db = tmp_path / "career.sqlite"
    db.write_bytes(b"clean-owned-test")
    output = tmp_path / "rolling"
    output.mkdir()
    c = SimpleNamespace(database=db)
    saved = dict(head="head", sqlite_sha256=digest(db), sqlite_bytes=db.stat().st_size)
    emit = lambda stage, **fields: events.append((stage, fields))
    retain_clean(c, saved, output, 0, emit)
    assert digest(output / "latest.sqlite") == saved["sqlite_sha256"]
    db.with_name("career.sqlite-wal").write_bytes(b"pending")
    retain_clean(c, saved, output, 0, emit)
    assert events[-1][1]["reason"] == "wal_not_empty"
    assert (output / "latest.sqlite").read_bytes() == b"clean-owned-test"


def test_stricter_startup_reserve_does_not_become_repeated_active_floor(tmp_path):
    events = []
    observed = iter([(80, 80, "mock"), (100, 100, "mock"), (80, 80, "mock")])
    c = gate(tmp_path, events, observed, monotonic=lambda: 0, sleep=lambda _: None,
             now=lambda: AT - timedelta(minutes=15))
    c.require("before_creation", starting_memory=95, starting_disk=95)
    c.require("before_execute", lambda: CLEAN)
    assert [x[0] for x in events][:2] == ["capacity_paused", "capacity_resumed"]
    assert all(x[1]["required_free_bytes"] == 95 for x in events[:2])


def test_cumulative_clean_wait_stops_after_multiple_healthy_resumes(tmp_path):
    events, samples, naps = [], [], []
    now = [0.0]
    readings = iter([(5, 100, "mock"), (100, 100, "mock")] * 3)

    def nap(seconds):
        naps.append(seconds)
        now[0] += seconds

    c = gate(tmp_path, events, readings, monotonic=lambda: now[0], sleep=nap, total_wait_seconds=12,
             now=lambda: AT - timedelta(minutes=10) + timedelta(seconds=now[0]))
    for index in range(3):
        receipt = {"head": f"saved-{index}", "root": f"root-{index}"}

        def clean(receipt=receipt):
            samples.append(receipt)
            return receipt

        if index < 2:
            c.require("before_execute", clean)
            now[0] += 6  # Time spent on real Preview/Execute/Save doesn't count as a pause.
        else:
            with pytest.raises(AdmissionStopped, match="total_capacity_wait_exhausted"):
                c.require("before_execute", clean)
    assert naps == [5, 5, 2]
    assert [stage for stage, _ in events] == ["capacity_paused", "capacity_resumed"] * 2 + [
        "capacity_paused", "capacity_stopped"]
    assert [row["clean"]["head"] for _, row in events] == ["saved-0"] * 2 + ["saved-1"] * 2 + ["saved-2"] * 2
    assert [row["capacity_wait_total_s"] for _, row in events] == [0, 5, 5, 10, 10, 12]
    assert [row["head"] for row in samples] == ["saved-0"] * 2 + ["saved-1"] * 2 + ["saved-2"]
