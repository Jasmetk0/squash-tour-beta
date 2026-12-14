"""Private verification lifetime, nested content, process and SQLite boundary contracts."""
from contextvars import copy_context
import gc
import sqlite3
from types import SimpleNamespace

import pytest
from pydantic import BaseModel, ConfigDict

from beta_engine.domain.tournaments.inspection_inputs import match_digest, tournament_digest, verified_plan
from beta_engine.experiment_gen2 import edition_inspection as history
from beta_engine.experiment_gen2 import inspection_budget as budget
from beta_engine.experiment_gen2.ledger import G2ConflictError

pytestmark = pytest.mark.pr_critical


class FrozenRow(BaseModel):
    model_config = ConfigDict(frozen=True)
    results: dict[str, list[int]]


class FrozenEvent(BaseModel):
    matches: tuple[FrozenRow, ...]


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
