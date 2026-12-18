"""Bounded local admission for generated jobs; never interrupt a Save."""

from contextlib import closing
from datetime import datetime, timezone
import os
from pathlib import Path
import sys
import time

from beta_engine.experiment_gen2.inspection_budget import _available

MIB = 1024 * 1024


def deadline_arg(value):
    started = datetime.fromisoformat(value)
    if started.utcoffset() is None:
        raise ValueError("Supply a UTC offset, e.g. 2026-12-18T08:30:00+01:00")
    return started.astimezone(timezone.utc)


def sample_capacity(directory):
    if sys.platform != "linux":
        return None, None, "unsupported_platform"
    try:
        stat = os.statvfs(directory)
        disk = stat.f_bavail * stat.f_frsize
    except OSError:
        disk = None
    cgroups = ("/sys/fs/cgroup/memory.max", "/sys/fs/cgroup/memory/memory.limit_in_bytes")
    accounting = "linux_and_visible_cgroup" if any(Path(path).is_file() for path in cgroups) else "linux_host_only"
    return _available(), disk, accounting


def live_clean_record(career, saved):
    if not saved.get("saved") or not saved.get("saved_head_revision_id"):
        raise ValueError("Capacity gate requires an exact clean Saved position")
    with closing(career.sqlite()) as db:
        cursor = db.execute("SELECT head_revision_id, head_root FROM l5_branches WHERE branch_id=?", (career.source,))
        head, root = cursor.fetchone()
        if head != saved["saved_head_revision_id"] or db.execute("SELECT 1 FROM l5_drafts LIMIT 1").fetchone():
            raise ValueError("Capacity gate cannot bind the clean source")
        revisions = db.execute("SELECT COUNT(*) FROM l5_revisions").fetchone()[0]
    season_week = saved["state"]["week"]
    return {"head": head, "root": root, "revisions": revisions,
            "season": season_week["season_index"] + 1, "week": season_week["week"],
            "checkpoint_fingerprint": saved["checkpoint_fingerprint"], "tour_fingerprint": saved["tour_fingerprint"]}


class AdmissionStopped(RuntimeError):
    """New work refused at a clean boundary."""


class CapacityGate:
    def __init__(self, directory, *, memory, disk, deadline, emit, wait_seconds,
                 measure=sample_capacity, monotonic=time.monotonic, sleep=time.sleep, total_wait_seconds=None,
                 now=lambda: datetime.now(timezone.utc)):
        if memory <= 0 or disk <= 0 or wait_seconds < 0 or deadline.utcoffset() is None:
            raise ValueError("Capacity gate requires positive reserves and an offset-aware deadline")
        self.directory, self.memory, self.disk, self.deadline = directory, memory, disk, deadline
        self.wait_seconds, self.measure, self.now = wait_seconds, measure, now
        self.emit, self.monotonic, self.sleep = emit, monotonic, sleep
        if total_wait_seconds is not None and total_wait_seconds < 0:
            raise ValueError("Cumulative pause budget must be nonnegative")
        self.total_wait_seconds = total_wait_seconds
        self.pause_spent = 0.0
        self.announced = False

    def require(self, phase, clean_snapshot=lambda: None, *, starting_memory=None, starting_disk=None):
        required_memory = max(self.memory, starting_memory or self.memory)
        required_disk = max(self.disk, starting_disk or self.disk)
        began = self.monotonic()
        paused = False
        record = None
        while True:
            memory, disk, basis = self.measure(self.directory)
            timestamp = self.now()
            reason = (
                "deadline_reached" if timestamp >= self.deadline else
                "capacity_unobserved" if memory is None or disk is None else
                "low_host_or_cgroup_memory" if memory < required_memory else
                "low_filesystem_space" if disk < required_disk else None
            )
            evidence = {"phase": phase, "reason": reason, "observed_memory_bytes": memory,
                        "observed_free_bytes": disk, "required_memory_bytes": required_memory,
                        "required_free_bytes": required_disk, "accounting": basis,
                        "deadline": self.deadline.isoformat()}
            spent_here = self.monotonic() - began if paused or reason is not None else 0
            if (paused and self.total_wait_seconds is not None
                    and self.pause_spent + spent_here >= self.total_wait_seconds and reason is None):
                reason = evidence["reason"] = "cumulative_pause_budget_exhausted"
            if reason is None:
                if paused:
                    self.pause_spent += spent_here
                    self.emit("capacity_resumed", clean=record, cumulative_pause_s=round(self.pause_spent, 3), **evidence)
                elif not self.announced:
                    self.emit("capacity_admitted", **evidence)
                    self.announced = True
                return
            if not paused:
                record = clean_snapshot()
            remaining = self.wait_seconds - spent_here
            if self.total_wait_seconds is not None:
                cumulative_remaining = self.total_wait_seconds - self.pause_spent - spent_here
                remaining = min(remaining, cumulative_remaining)
                if cumulative_remaining <= 0 and reason not in ("deadline_reached", "capacity_unobserved"):
                    evidence["predicate"] = reason
                    reason = evidence["reason"] = "cumulative_pause_budget_exhausted"
            if reason in ("deadline_reached", "capacity_unobserved") or remaining <= 0:
                if paused:
                    self.pause_spent += spent_here
                self.emit("capacity_stopped", clean=record, cumulative_pause_s=round(self.pause_spent, 3), **evidence)
                raise AdmissionStopped(reason)
            if not paused:
                self.emit("capacity_paused", clean=record, **evidence)
                paused = True
            before_deadline = (self.deadline - timestamp).total_seconds()
            self.sleep(min(5, remaining, before_deadline))
