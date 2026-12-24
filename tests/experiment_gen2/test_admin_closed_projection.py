"""Private closed-week serialization and collection boundaries."""

import gc
import sys
from concurrent.futures import ThreadPoolExecutor
from contextvars import copy_context

import pytest
from pydantic import BaseModel, field_serializer

from beta_engine.domain.players import calendar_continuation_match
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.domain.tournaments import inspection_inputs as inputs
from beta_engine.experiment_gen2 import edition_inspection as history

pytestmark = pytest.mark.pr_critical


class Played(BaseModel, frozen=True):
    points: dict[str, list[float]]


class Tournament(BaseModel, frozen=True):
    owner: str
    matches: tuple[Played, ...]
    awards: tuple[str, ...]


def played():
    return Played(points={"Hráč": [-0.0, 0.000002, 11]})


def tournament(*matches):
    return Tournament(owner="run/branch", matches=matches, awards=("b", "a"))


def digest(model):
    return canonical_hash(model.model_dump(mode="json"))


@pytest.fixture
def schema(monkeypatch):
    monkeypatch.setattr(
        calendar_continuation_match, "CalendarContinuationMatch", Played
    )


@pytest.mark.parametrize("delta", [-1, 0, 1])
def test_one_week_budget_and_ordered_bytes(schema, delta):
    first, second = played(), played()
    second.points["Hráč"].reverse()
    assert inputs.group_match_digest(first) is None
    with inputs.inspection_inputs(match_guard_budget=10000):
        assert inputs.group_match_digest(first) is None
    with history._closed_week():
        cache = inputs._current()
        cache["group_remaining"] = (
            len(inputs._snapshot(first))
            + len(inputs.canonical_bytes(first.model_dump(mode="json")))
            + delta
        )
        assert inputs.group_match_digest(first) == digest(first)
        assert inputs.group_match_digest(second) == digest(second)
        assert list(cache["group_bytes"]) == ([id(first)] if delta >= 0 else [])
        assert inputs.group_match_digest(object()) is None
        for event in (
            tournament(second, first),
            tournament(first, second),
            tournament(),
            tournament(first, first),
        ):
            assert inputs.group_tournament_digest(event) == digest(event)
        assert not cache["group_bytes"] and inputs.match_digest(first) is None
    assert not cache


def test_nested_mutation_aborts_only_its_own_scope(schema):
    row = played()
    with (
        pytest.raises(ValueError, match="changed during group"),
        history._closed_week(),
    ):
        inputs.group_match_digest(row)
        copy = copy_context()
        row.points["Hráč"][0] = 0.0
        # A distinct object, even with the same earlier content, cannot consume this entry.
        other = tournament(played())
        assert inputs.group_tournament_digest(other) == digest(other)
        with history._closed_week():
            assert inputs.group_tournament_digest(tournament(row)) == digest(
                tournament(row)
            )
        inputs.group_tournament_digest(tournament(row))
    assert copy.run(inputs.group_match_digest, row) is None
    assert copy.run(inputs.group_tournament_digest, tournament(row)) is None
    assert inputs.group_tournament_digest(tournament(row)) is None


def test_existing_award_guard_survives_group_lookup(schema):
    row = played()
    with history._closed_week():
        assert inputs.tournament_digest(tournament(row)) == digest(tournament(row))
        assert inputs.group_match_digest(row) == digest(row)
        row.points.clear()
        with pytest.raises(ValueError, match="changed during tournament"):
            inputs.group_match_digest(row)


def test_unrecognized_serialization_falls_back(schema):
    class Extended(Played):
        additional: int = 0

    class Custom(Tournament):
        @field_serializer("matches")
        def reverse(self, value):
            return value[::-1]

    with history._closed_week():
        row = Extended(points={})
        assert inputs.group_match_digest(row) is None
        assert inputs.group_tournament_digest(tournament(row)) is None
        assert (
            inputs.group_tournament_digest(
                Custom(owner="run", matches=(played(),), awards=())
            )
            is None
        )


def test_collection_policy_restored_after_exception_nested_custom_and_threaded_reads():
    def read():
        with history._closed_week():
            return gc.get_threshold()

    original, enabled = gc.get_threshold(), gc.isenabled()
    default, custom = (700, 10, 10), (1200, 15, 20)
    try:
        gc.enable()
        gc.set_threshold(*custom)
        assert read() == gc.get_threshold() == custom
        gc.set_threshold(*default)
        with ThreadPoolExecutor(max_workers=1) as pool:
            assert pool.submit(read).result() == default
        with pytest.raises(RuntimeError, match="abort"), history._closed_week():
            current = gc.get_threshold()
            assert gc.isenabled()
            if sys.implementation.name == "cpython" and sys.version_info[:2] in (
                (3, 11),
                (3, 12),
            ):
                assert current[0] > default[0] and current[1:] == default[1:]
            else:
                assert current == default
            assert read() == gc.get_threshold() == current
            raise RuntimeError("abort")
        assert gc.get_threshold() == default
        gc.disable()
        assert read() == default and not gc.isenabled()
        gc.enable()
        with history._closed_week():
            gc.set_threshold(*custom)
        assert gc.get_threshold() == custom
    finally:
        gc.set_threshold(*original)
        gc.enable() if enabled else gc.disable()


@pytest.mark.parametrize("group", [True, False])
def test_guard_is_bound_to_the_actual_dump_even_if_nested_values_change(schema, monkeypatch, group):
    row = played()
    event = tournament(row)
    encode = inputs.canonical_bytes
    assert inputs._dump_guard(row, row.model_dump(mode="json")) == inputs._snapshot(row)

    def change_after_dump(data):
        result = encode(data)
        if isinstance(data, dict) and "points" in data:
            row.points["Hráč"][0] = 0.0
        return result

    with history._closed_week(), monkeypatch.context() as patch:
        patch.setattr(inputs, "canonical_bytes", change_after_dump)
        if group:
            inputs.group_match_digest(row)
            with pytest.raises(ValueError, match="changed during group"):
                inputs.group_tournament_digest(event)
        else:
            inputs.tournament_digest(event)
            with pytest.raises(ValueError, match="changed during tournament"):
                inputs.match_digest(row)
