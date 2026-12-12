"""EXPERIMENT — DO NOT MERGE. Lifetime and admission rules of the L5 event memo."""
from types import SimpleNamespace

import pytest

from beta_engine.domain import replay_scope as scope
from beta_engine.domain.rankings.calendar_official import (
    CalendarOfficialRankingSnapshot,
)
from beta_engine.experiment_gen2.checkpoint_ranking import _LIMIT, validate_event


@pytest.mark.pr_critical
@pytest.mark.parametrize("fail", [False, True])
def test_checkpoint_digest_scope_is_bounded_and_restored_even_on_error(fail):
    # Synthetic identities isolate the memo contract. The K-27 tests exercise actual JSON.
    objs = [CalendarOfficialRankingSnapshot.model_construct() for _ in range(_LIMIT + 1)]
    observed = []

    def step(_):
        memo = scope.active_memo()
        observed.append(memo)
        assert not memo["identity"]
        for i, obj in enumerate(objs):
            assert scope.identity_value(obj, "fingerprint", lambda i=i: str(i)) == str(i)
        assert len(memo["identity"]) == _LIMIT
        assert scope.identity_value(objs[0], "fingerprint", lambda: "second") == "0"
        assert scope.identity_value(objs[-1], "fingerprint", lambda: "second") == "second"
        assert scope.identity_value(objs[0], "foreign", lambda: "fresh") == "fresh"
        scope.remember_checked("health", objs)
        assert not scope.already_checked("health", objs)
        for i in range(2):
            assert scope.identity_values("composite", objs, lambda i=i: i) == i
        memo["birth_history"] = "unrelated"
        assert set(memo) == {"identity"}
        if fail:
            raise ValueError("invalid binding")
        return "ok"

    with scope.replay_value_scope():
        outer = scope.active_memo()
        scope.identity_value(objs[0], "fingerprint", lambda: "outer")
        before = dict(outer["identity"])
        adapter = SimpleNamespace(validate_json=step)
        for _ in range(2):
            if fail:
                with pytest.raises(ValueError, match="invalid binding"):
                    validate_event(adapter, "{}")
            else:
                assert validate_event(adapter, "{}") == "ok"
            assert scope.active_memo() is outer and outer["identity"] == before
            assert not observed[-1]["identity"]
        assert observed[0] is not observed[1]
    assert scope.active_memo() is None
