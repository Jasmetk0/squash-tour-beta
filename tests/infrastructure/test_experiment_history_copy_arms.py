"""[EXPERIMENT #1991] Copy arms keep deepcopy semantics and isolation.

Pure unit tests (no SQLite). The real-graph equivalence on a decoded Saved
Run is covered by scripts/experiment_copy_arms.py and the HTTP suites run
with the opt-in variables set.
"""

import pickle
from copy import deepcopy
from enum import Enum

import pytest
from pydantic import BaseModel, ConfigDict

from beta_engine.domain.matches.models import MatchResult, SetResult
from beta_engine.domain.players.sporting import _SPORTING_ATTRIBUTE_COPY_MEMO_KEY
from beta_engine.infrastructure.db import immutable_history, structural_copy
from beta_engine.infrastructure.db.native_fork_source_projection import _copy_decoded_value


class Colour(str, Enum):
    RED = "red"


class Frozen(BaseModel):
    model_config = ConfigDict(frozen=True)
    name: str
    values: tuple[int, ...] = ()
    colour: Colour = Colour.RED


class FrozenWithMutable(BaseModel):
    model_config = ConfigDict(frozen=True)
    items: list[int]


class Ledger(BaseModel):
    model_config = ConfigDict(frozen=True)
    head: Frozen
    entries: tuple[Frozen | FrozenWithMutable, ...]


class Holder(BaseModel):
    result: MatchResult
    notes: dict[str, list[int]]
    pair: tuple[Frozen, Frozen]


def _result():
    return MatchResult(
        match_id="m", winner_player_id="a", loser_player_id="b", player_a_id="a", player_b_id="b",
        best_of=5, games_to=11, win_by=2,
        sets=[SetResult(set_number=n, winner_player_id="a", loser_player_id="b",
                        winner_games=11, loser_games=n) for n in (1, 2, 3)],
        sets_won={"a": 3, "b": 0}, termination_reason="COMPLETED")


@pytest.fixture
def value():
    shared = Frozen(name="shared", values=(1, 2, 3))
    holder = Holder(result=_result(), notes={"k": [1, 2]}, pair=(shared, shared))
    return {"holder": holder, "again": holder, "tuple": (holder, 7, "x"), "list": [shared]}


def test_structural_copy_equals_deepcopy_graph_and_aliasing(value):
    expected = deepcopy(value)
    actual = structural_copy.structural_copy(value, {})
    assert actual == expected == value
    assert pickle.dumps(actual) == pickle.dumps(expected)  # identical object graph incl. aliasing
    assert actual["again"] is actual["holder"] and actual["tuple"][0] is actual["holder"]
    assert actual["holder"].pair[0] is actual["holder"].pair[1]
    assert actual["holder"] is not value["holder"]
    assert actual["holder"].result.sets is not value["holder"].result.sets
    assert actual["holder"].__pydantic_fields_set__ == value["holder"].__pydantic_fields_set__
    assert actual["holder"].__pydantic_fields_set__ is not value["holder"].__pydantic_fields_set__


def test_structural_copy_isolates_dict_level_mutation(value):
    copied = structural_copy.structural_copy(value, {})
    copied["holder"].result.__dict__["winner_player_id"] = "mutated"
    copied["holder"].result.sets.append(copied["holder"].result.sets[0])
    copied["holder"].notes["k"].append(99)
    copied["holder"].pair[0].__dict__["name"] = "mutated"
    assert value["holder"].result.winner_player_id == "a"
    assert len(value["holder"].result.sets) == 3
    assert value["holder"].notes["k"] == [1, 2]
    assert value["holder"].pair[0].name == "shared"


def test_custom_deepcopy_classes_and_memo_hints_are_delegated(monkeypatch):
    calls = []
    original = Frozen.__deepcopy__

    class Custom(Frozen):
        def __deepcopy__(self, memo=None):
            calls.append(id(self))
            return original(self, memo)

    item = Custom(name="c")
    hinted = (("Forehand", 1),)
    memo = {id(hinted): hinted}
    copied = structural_copy.structural_copy({"c": item, "h": hinted}, memo)
    assert calls == [id(item)] and copied["c"] == item and copied["c"] is not item
    assert copied["h"] is hinted


def test_copy_decoded_value_arms_return_equal_isolated_values(value, monkeypatch):
    reference, _ = _copy_decoded_value(value)
    for variable in (structural_copy.ENVIRONMENT_VARIABLE, immutable_history.ENVIRONMENT_VARIABLE):
        monkeypatch.setenv(variable, "1")
    copied, hints = _copy_decoded_value(value, {})
    assert copied == reference and type(hints) is dict
    copied["holder"].__dict__["notes"] = {}
    assert value["holder"].notes == {"k": [1, 2]}


def test_shared_history_only_shares_proven_ledger_segments():
    frozen = Frozen(name="entry", values=(1,))
    mutable = FrozenWithMutable(items=[1])
    ledger = Ledger(head=Frozen(name="head"), entries=(frozen, mutable))
    memo = {_SPORTING_ATTRIBUTE_COPY_MEMO_KEY: {}}
    assert immutable_history.seed_shared_segments(ledger, memo) == 1
    copied = deepcopy(ledger, memo)
    assert copied == ledger
    assert copied.entries[0] is frozen            # proven immutable ledger entry: shared
    assert copied.entries[1] is not mutable       # list inside: never shared
    assert copied.head is not ledger.head          # a direct field: always copied
    assert copied is not ledger                    # the root: always copied
    copied.entries[1].items.append(2)
    assert mutable.items == [1]
    with pytest.raises(Exception):
        copied.entries[0].name = "changed"         # frozen: ordinary mutation rejected


def test_match_results_are_not_provable_and_stay_copied():
    # The measured blocker of the shared-history arm: MatchResult is a mutable
    # model with list/dict fields, so history entries holding it are copied.
    assert not immutable_history._immutable(_result())


def test_trust_diagnostic_arm_is_not_the_safe_default(monkeypatch):
    monkeypatch.setenv(immutable_history.ENVIRONMENT_VARIABLE, "1")
    assert not immutable_history._trust()
    monkeypatch.setenv(immutable_history.ENVIRONMENT_VARIABLE, "trust-diagnostic")
    assert immutable_history._trust()


_FROZEN_ARM_PROBE = r"""
import json
import beta_engine  # applies arm F at package import when the variable is set
from beta_engine.domain import experiment_frozen_history as arm
from beta_engine.domain.matches.stamina import StaminaBarState
from beta_engine.infrastructure.db import immutable_history

bar = StaminaBarState.model_construct(dimension=None, capacity=1.0, current=1.0)
try:
    bar.current = 0.5
    rejected = False
except Exception as error:
    rejected = type(error).__name__ == "ValidationError"
print(json.dumps({"applied": len(arm.APPLIED), "rejected": rejected,
                  "provable": immutable_history._immutable(bar), "current": bar.current}))
"""


@pytest.mark.parametrize("flag", ["", "1"])
def test_frozen_history_arm_is_opt_in_and_rejects_mutation(flag):
    # Separate interpreter: arm F changes class configuration process-wide.
    import json
    import os
    import subprocess
    import sys

    env = {k: v for k, v in os.environ.items()
           if k not in ("BETA_ENGINE_EXPERIMENT_FROZEN_HISTORY", "BETA_ENGINE_EXPERIMENT_INTERNED_HISTORY")}
    if flag:
        env["BETA_ENGINE_EXPERIMENT_FROZEN_HISTORY"] = flag
    result = json.loads(subprocess.run([sys.executable, "-c", _FROZEN_ARM_PROBE], env=env, check=True,
                                       capture_output=True, text=True).stdout)
    if flag:
        assert result == {"applied": 29, "rejected": True, "provable": True, "current": 1.0}
    else:  # default = base A behaviour: nothing frozen, assignment allowed, not provable
        assert result == {"applied": 0, "rejected": False, "provable": False, "current": 0.5}
