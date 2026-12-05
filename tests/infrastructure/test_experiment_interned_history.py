"""[EXPERIMENT #1991] Arm Y: content-addressed interning of deep-immutable history.

Pure unit tests (no SQLite). The real-graph behaviour on decoded Saved Runs is
covered by the HTTP/SQLite suites run with the opt-in variables set and by
scripts/experiment_event_provability.py.
"""

import json
import math
import os
import pickle
import subprocess
import sys
from copy import copy, deepcopy

import pytest
from pydantic import BaseModel, ConfigDict

from beta_engine.infrastructure.db import history_intern, immutable_history
from beta_engine.infrastructure.db.frozen_containers import FrozenDict, FrozenList, freeze_model


class Leaf(BaseModel):
    model_config = ConfigDict(frozen=True)
    name: str
    score: float = 0.0


class Record(BaseModel):
    model_config = ConfigDict(frozen=True)
    leaves: list[Leaf]
    table: dict[str, int]
    pair: tuple[int, ...] = ()


class MutableRecord(BaseModel):
    leaves: list[Leaf]


@pytest.fixture(autouse=True)
def _empty_store():
    history_intern.clear()
    yield
    history_intern.clear()


def test_frozen_containers_block_every_mutator_and_keep_value_semantics():
    items, table = FrozenList([1, 2]), FrozenDict({"a": 1})
    for mutate in (lambda: items.append(3), lambda: items.extend([3]), lambda: items.insert(0, 3),
                   lambda: items.remove(1), lambda: items.pop(), lambda: items.clear(), lambda: items.sort(),
                   lambda: items.reverse(), lambda: items.__setitem__(0, 9), lambda: items.__delitem__(0),
                   lambda: items.__iadd__([3]), lambda: items.__imul__(2),
                   lambda: table.__setitem__("b", 2), lambda: table.__delitem__("a"), lambda: table.clear(),
                   lambda: table.pop("a"), lambda: table.popitem(), lambda: table.setdefault("b", 2),
                   lambda: table.update(b=2), lambda: table.__ior__({"b": 2})):
        with pytest.raises(TypeError):
            mutate()
    assert items == [1, 2] and table == {"a": 1}
    assert json.dumps(items) == json.dumps([1, 2]) and json.dumps(table) == json.dumps({"a": 1})
    # Copies are private ordinary containers (the reference decode's shape).
    for original, copied in ((items, copy(items)), (items, deepcopy(items)), (table, copy(table)),
                             (table, deepcopy(table))):
        assert copied == original and type(copied) in (list, dict) and copied is not original
    assert pickle.loads(pickle.dumps(items)) == items and type(pickle.loads(pickle.dumps(table))) is FrozenDict
    # Non-mutating operations still produce ordinary, independent values.
    assert type(items + [3]) is list and items + [3] == [1, 2, 3]


def test_freeze_model_keeps_canonical_bytes_and_makes_graph_provable():
    text = Record(leaves=[Leaf(name="x")], table={"b": 2, "a": 1}, pair=(1,)).model_dump_json()
    plain = Record.model_validate_json(text)
    frozen = freeze_model(Record.model_validate_json(text))
    assert type(frozen.leaves) is FrozenList and type(frozen.table) is FrozenDict
    assert frozen == plain and frozen.model_dump_json() == plain.model_dump_json()
    assert frozen.model_dump(mode="json") == plain.model_dump(mode="json")
    assert not immutable_history._model_immutable(plain)  # frozen=True alone is not deep immutability
    assert immutable_history._model_immutable(frozen)
    with pytest.raises(TypeError):
        frozen.leaves.append(Leaf(name="y"))


def test_intern_returns_one_shared_value_per_exact_text():
    text = Record(leaves=[Leaf(name="x")], table={"a": 1}).model_dump_json()
    first = history_intern.intern_validated(Record, text, Record.model_validate_json)
    second = history_intern.intern_validated(Record, text, Record.model_validate_json)
    other = history_intern.intern_validated(Record, text.replace('"x"', '"z"'), Record.model_validate_json)
    assert first is second and other is not first and other.leaves[0].name == "z"
    assert first == Record.model_validate_json(text)
    assert history_intern.stats()["hits"] >= 1 and history_intern.stats()["entries"] == 2


def test_intern_key_is_the_exact_text_not_an_equal_value():
    compact = '{"leaves":[],"table":{}}'
    spaced = '{"leaves": [], "table": {}}'
    a = history_intern.intern_validated(Record, compact, Record.model_validate_json)
    b = history_intern.intern_validated(Record, spaced, Record.model_validate_json)
    assert a == b and a is not b  # no equivalence is assumed between different bytes


def test_mutable_or_nan_values_are_never_retained_or_half_frozen():
    text = MutableRecord(leaves=[Leaf(name="x")]).model_dump_json()
    first = history_intern.intern_validated(MutableRecord, text, MutableRecord.model_validate_json)
    second = history_intern.intern_validated(MutableRecord, text, MutableRecord.model_validate_json)
    assert first is not second and type(first.leaves) is list  # fresh ordinary value, not shared
    first.leaves.append(Leaf(name="y"))
    assert len(second.leaves) == 1
    def nan_record(_text):
        return Record(leaves=[Leaf(name="n", score=math.nan)], table={})
    one = history_intern.intern_validated(Record, "nan", nan_record)
    two = history_intern.intern_validated(Record, "nan", nan_record)
    assert one is not two and math.isnan(one.leaves[0].score)
    assert history_intern.stats()["entries"] == 0


def test_wrong_validator_result_type_is_not_retained():
    text = Record(leaves=[], table={}).model_dump_json()
    value = history_intern.intern_validated(MutableRecord, text, Record.model_validate_json)
    assert type(value) is Record and history_intern.stats()["entries"] == 0


def test_budget_evicts_least_recently_used(monkeypatch):
    monkeypatch.setenv(history_intern.BUDGET_VARIABLE, "60")
    texts = [Record(leaves=[Leaf(name=str(n))], table={}).model_dump_json() for n in range(3)]
    assert all(len(t) < 60 for t in texts) and sum(map(len, texts[:2])) > 60
    for text in texts:
        history_intern.intern_validated(Record, text, Record.model_validate_json)
    stats = history_intern.stats()
    assert stats["entries"] == 1 and stats["chars"] <= 60 and stats["evicted"] == 2


_Y_PROBE = r"""
import json
from beta_engine.infrastructure.db import calendar_sporting_checkpoint as cp, history_intern, immutable_history
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.domain.matches.models import MatchResult, SetResult
result = MatchResult(
    match_id="m", winner_player_id="a", loser_player_id="b", player_a_id="a", player_b_id="b",
    best_of=5, games_to=11, win_by=2,
    sets=[SetResult(set_number=n, winner_player_id="a", loser_player_id="b",
                    winner_games=11, loser_games=n) for n in (1, 2, 3)],
    sets_won={"a": 3, "b": 0}, termination_reason="COMPLETED")
text = result.model_dump_json()
body = json.loads(text)
first = cp._interned_part(body, MatchResult.model_validate_json)
second = cp._interned_part(body, MatchResult.model_validate_json)
out = {"enabled": history_intern.enabled(), "interned": first is not None}
if first is not None:
    try:
        first.sets.append(first.sets[0]); appended = True
    except TypeError:
        appended = False
    try:
        first.sets[0].winner_games = 0; assigned = True
    except Exception:
        assigned = False
    plain = MatchResult.model_validate_json(json.dumps(body))
    out.update(same=first is second, appended=appended, assigned=assigned,
               equal=first == plain, dump=first.model_dump_json() == plain.model_dump_json(),
               hash=canonical_hash(first.model_dump(mode="json")) == canonical_hash(plain.model_dump(mode="json")),
               provable=immutable_history._immutable(first), sets=len(first.sets))
print(json.dumps(out))
"""

_FLAGS = ("BETA_ENGINE_EXPERIMENT_FROZEN_HISTORY", "BETA_ENGINE_EXPERIMENT_SHARED_HISTORY",
          "BETA_ENGINE_EXPERIMENT_STRUCTURAL_COPY", "BETA_ENGINE_EXPERIMENT_INTERNED_HISTORY")


def _probe(**flags):
    env = {k: v for k, v in os.environ.items() if k not in _FLAGS}
    env.update(flags)
    return json.loads(subprocess.run([sys.executable, "-c", _Y_PROBE], env=env, check=True,
                                     capture_output=True, text=True).stdout)


def test_interned_arm_is_opt_in():
    assert _probe() == {"enabled": False, "interned": False}
    # Without the frozen models nothing is provable: values are returned, never shared.
    only_y = _probe(BETA_ENGINE_EXPERIMENT_INTERNED_HISTORY="1")
    assert only_y["enabled"] and only_y["interned"] and not only_y["same"] and only_y["appended"]


def test_interned_arm_shares_one_deeply_immutable_value_with_identical_bytes():
    result = _probe(BETA_ENGINE_EXPERIMENT_FROZEN_HISTORY="1", BETA_ENGINE_EXPERIMENT_INTERNED_HISTORY="1")
    assert result == {"enabled": True, "interned": True, "same": True, "appended": False, "assigned": False,
                      "equal": True, "dump": True, "hash": True, "provable": True, "sets": 3}


def test_seal_model_is_fail_closed():
    from beta_engine.infrastructure.db.frozen_containers import seal_model

    class Keys(BaseModel):
        model_config = ConfigDict(frozen=True)
        table: dict[int, int]

    sealed = Record(leaves=[Leaf(name="x")], table={"a": 1})
    assert seal_model(sealed) and type(sealed.leaves) is FrozenList
    assert immutable_history._model_immutable(sealed)
    assert not seal_model(Record(leaves=[Leaf(name="n", score=math.nan)], table={}))
    assert not seal_model(MutableRecord(leaves=[]))
    assert not seal_model(Keys(table={1: 2}))
    assert not seal_model(Record.model_construct(leaves=[object()], table={}))


_COPY_ISOLATION_PROBE = r"""
import json
from beta_engine.infrastructure.db import calendar_sporting_checkpoint as cp
from beta_engine.infrastructure.db.native_fork_source_projection import _copy_decoded_value
from beta_engine.domain.matches.models import MatchResult, SetResult
result = MatchResult(
    match_id="m", winner_player_id="a", loser_player_id="b", player_a_id="a", player_b_id="b",
    best_of=5, games_to=11, win_by=2,
    sets=[SetResult(set_number=n, winner_player_id="a", loser_player_id="b",
                    winner_games=11, loser_games=n) for n in (1, 2, 3)],
    sets_won={"a": 3, "b": 0}, termination_reason="COMPLETED")
body = json.loads(result.model_dump_json())
interned = cp._interned_part(body, MatchResult.model_validate_json)
copied, _ = _copy_decoded_value(interned)
# Bypass frozen on the private copy the way an isolation test does.
copied.sets[0].__dict__["winner_games"] = -1
copied.__dict__["match_id"] = "mutated"
copied.sets.append(copied.sets[0])
copied.sets_won["a"] = 99
again = cp._interned_part(body, MatchResult.model_validate_json)
print(json.dumps({"same": again is interned, "intact": again.model_dump(mode="json") == body,
                  "private": copied.sets[0] is not interned.sets[0], "copy_list": type(copied.sets).__name__}))
"""


def test_defensive_copies_of_interned_values_stay_private():
    env = {k: v for k, v in os.environ.items() if k not in _FLAGS}
    env.update({flag: "1" for flag in _FLAGS})
    out = json.loads(subprocess.run([sys.executable, "-c", _COPY_ISOLATION_PROBE], env=env, check=True,
                                    capture_output=True, text=True).stdout)
    assert out == {"same": True, "intact": True, "private": True, "copy_list": "list"}
