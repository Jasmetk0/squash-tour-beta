"""Private verification lifetime, nested content, process and SQLite boundary contracts."""
from contextvars import copy_context
import gc
import sqlite3
from types import SimpleNamespace

import pytest
from pydantic import BaseModel, ConfigDict

from beta_engine.domain.run_packages import canonical_hash
from beta_engine.domain.tournaments.inspection_inputs import (
    inspection_inputs, match_digest, tournament_digest, verified_plan,
)
from beta_engine.experiment_gen2 import edition_inspection as history
from beta_engine.experiment_gen2 import inspection_budget as budget
from beta_engine.experiment_gen2.ledger import G2ConflictError

pytestmark = pytest.mark.pr_critical


class FrozenRow(BaseModel):
    model_config = ConfigDict(frozen=True)
    results: dict[str, list[int]]


class FrozenEvent(BaseModel):
    matches: tuple[FrozenRow, ...]


@pytest.mark.parametrize("extra", [-1, 0, 1])
def test_slot_guard_limit_is_shared_across_editions_and_never_changes_bytes(extra):
    a = FrozenRow(results={"skóre": [11, 6]})
    b = a.model_copy(deep=True)
    with inspection_inputs(match_guard_budget=len(a.model_dump_json().encode()) + extra):
        for row in (a, b):
            event = FrozenEvent(matches=(row,))
            assert tournament_digest(event) == canonical_hash(event.model_dump(mode="json"))
        expected = canonical_hash(a.model_dump(mode="json")) if extra >= 0 else None
        assert match_digest(a) == expected
        assert match_digest(b) is None
        if expected:
            a.results["skóre"].reverse()
            with pytest.raises(ValueError, match="Match changed"):
                match_digest(a)
    assert match_digest(a) is None


@pytest.mark.parametrize("typed", [True, False])
@pytest.mark.parametrize("action", ["next-match", "next-slot", "transition", "season-transition", "confirm-result"])
@pytest.mark.parametrize("interrupted", [False, True])
def test_l5_command_scope_ends_even_on_failure(monkeypatch, typed, action, interrupted):
    from beta_engine.application.calendar_tour_contracts import CalendarTourCommand, CalendarTourCommit
    from beta_engine.experiment_gen2.runtime_l2 import L2Runtime
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime

    # This bare runtime has no compiled writer, which the digest proof mode rightly demands.
    monkeypatch.delenv("SQUASH_GEN2_TERMINAL_DIGEST_REUSE", raising=False)
    # The plans below are bare objects. The switched memo keeps only models, whose content it can prove.
    monkeypatch.delenv("SQUASH_GEN2_DRAW_PLAN_REUSE", raising=False)
    command = CalendarTourCommand(action=action, command_id="probe", expected_saved_head="saved",
                                  expected_checkpoint_fingerprint="a" * 64, operator_label="Admin",
                                  audit_reason="Scope probe")
    request = CalendarTourCommit(command=command, expected_preview_fingerprint="b" * 64,
                                 explicit_confirmation=True)
    rt = object.__new__(L5Runtime)
    rt._slot_encoding = None
    rt.store = object()
    row = FrozenRow(results={"scores": [11, 9]})
    event = FrozenEvent(matches=(row,))
    contexts = []
    result = object()

    def probe(self, value, *, journal=False):
        contexts.append(copy_context())
        first = verified_plan(row, row, lambda _: object())
        second = verified_plan(row, row, lambda _: object())
        assert first is second
        assert tournament_digest(event) == canonical_hash(event.model_dump(mode="json"))
        expected = action in {"transition", "season-transition", "confirm-result"} or value is not command
        assert bool(match_digest(row)) == expected
        if expected:
            assert match_digest(row) == canonical_hash(row.model_dump(mode="json"))
            row.results["scores"].append(1)
            with pytest.raises(ValueError, match="Match changed"):
                match_digest(row)
            row.results["scores"].pop()
        if interrupted:
            raise RuntimeError("interrupted")
        return result

    monkeypatch.setattr(L2Runtime, "preview", probe)
    monkeypatch.setattr(L2Runtime, "execute", probe)
    if interrupted:
        with pytest.raises(RuntimeError, match="interrupted"):
            rt.preview(command)
        with pytest.raises(RuntimeError, match="interrupted"):
            rt.execute(request if typed else request.model_dump(mode="json"), journal=False)
    else:
        assert rt.preview(command) is result
        assert rt.execute(request if typed else request.model_dump(mode="json"), journal=False) is result
    for context in contexts:
        assert context.run(tournament_digest, event) is None
    assert tournament_digest(event) is None


def test_frozen_parent_cannot_hide_mutation_or_revive_copied_context():
    row = FrozenRow(results={"scores": [11, 6]})
    event = FrozenEvent(matches=(row,))
    with history._closed_week():
        tournament_digest(event)
        assert match_digest(row)
        copy = copy_context()
        row.results["scores"][1] = 9
        with pytest.raises(ValueError, match="Match changed"):
            match_digest(row)
    assert copy.run(match_digest, row) is None
    assert copy.run(tournament_digest, event) is None


def test_nested_plan_is_rebuilt_after_mutating_return_value():
    binding = FrozenRow(results={"seeds": [2]})
    draw = FrozenRow(results={"entrants": [3]})
    with history._closed_week():
        plan = verified_plan(binding, draw, lambda value: value.model_copy(deep=True))
        plan.results["entrants"].clear()
        repaired = verified_plan(binding, draw, lambda value: value.model_copy(deep=True))
        assert repaired == draw and repaired is not plan
        draw.results["entrants"].append(7)
        assert verified_plan(binding, draw, lambda value: value.model_copy(deep=True)) == draw


@pytest.mark.parametrize("enabled", [True, False])
def test_gc_policy_is_restored_on_errors(enabled, monkeypatch):
    initial = gc.isenabled()
    monkeypatch.setattr(history.threading, "active_count", lambda: 1)
    try:
        gc.enable() if enabled else gc.disable()
        with history._closed_week():
            assert gc.isenabled() == enabled
        with pytest.raises(RuntimeError, match="stop"), history._closed_week(private_process=True):
            assert not gc.isenabled()
            raise RuntimeError("stop")
        assert gc.isenabled() == enabled
        monkeypatch.setattr(history.threading, "active_count", lambda: 2)
        with history._closed_week(private_process=True):
            assert gc.isenabled() == enabled
    finally:
        gc.enable() if initial else gc.disable()


@pytest.mark.parametrize("bounds", [
    (1, 12000, "4", 1), (2, 12000, "4", 2), (16, 12000, "20", 4),
    (8, 1600, "4", 1), (8, 3200, "4", 2), (8, 12000, "1", 1),
    (8, 12000, "broken", 1), (8, None, "4", 1),
])
def test_memory_cpu_and_explicit_limits_only_reduce_readers(monkeypatch, bounds):
    cpu, mib, requested, expected = bounds
    monkeypatch.setattr(budget, "_cpu_budget", lambda: cpu)
    monkeypatch.setattr(budget, "_available", lambda: mib * 1024**2 if mib else None)
    monkeypatch.setenv("SQUASH_GEN2_MAX_READERS", requested)
    assert budget.reader_limit() == expected


def test_process_quota_takes_precedence_over_host_size(monkeypatch):
    monkeypatch.setattr(budget.os, "cpu_count", lambda: 16)
    monkeypatch.setattr(budget.os, "sched_getaffinity", lambda _: set(range(8)), raising=False)
    monkeypatch.setattr(budget, "_quota", lambda: (150000, 100000))
    assert budget._cpu_budget() == 1


def test_foreign_commit_during_combination_discards_cache(tmp_path, monkeypatch):
    reader = history.EditionInspection()
    path = tmp_path / "source.db"
    db, other = sqlite3.connect(path), sqlite3.connect(path)
    try:
        db.execute("CREATE TABLE probe (id INTEGER)")
        rt = SimpleNamespace(store=SimpleNamespace(db=db),
                             closed={"tour.editions": SimpleNamespace(base=1)})
        reader.source = rt.closed
        monkeypatch.setattr(reader, "_refresh", lambda *_: None)

        def during(*args):
            with other:
                other.execute("INSERT INTO probe VALUES (1)")
            return {}

        monkeypatch.setattr(reader, "_combine", during)
        with pytest.raises(G2ConflictError, match="changed"):
            reader.attach(rt, {})
        assert reader.source is None
    finally:
        other.close()
        db.close()
