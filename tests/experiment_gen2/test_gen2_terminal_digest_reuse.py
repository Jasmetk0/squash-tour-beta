"""Cross-command terminal digests answer only for equal, freshly hashed content."""
from types import SimpleNamespace

import pytest
from pydantic import BaseModel

from beta_engine.domain.players import calendar_continuation_match
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.domain.tournaments import inspection_inputs as inputs
from beta_engine.domain.tournaments import native_canonical_knockout
from beta_engine.experiment_gen2.runtime_l5 import L5Runtime

pytestmark = pytest.mark.pr_critical


class Row(BaseModel, frozen=True):
    points: dict[str, list[float]]


class Event(BaseModel, frozen=True):
    owner: str
    matches: tuple[Row, ...]
    seeds: list[int]


def row(*points):
    return Row(points={"Hráč": [-0.0, 0.000002, *points]})


def event(*rows, owner="run/branch"):
    return Event(owner=owner, matches=rows, seeds=[2, 1])


def full(model):
    return canonical_hash(model.model_dump(mode="json"))


@pytest.fixture(autouse=True)
def schema(monkeypatch):
    monkeypatch.setattr(calendar_continuation_match, "CalendarContinuationMatch", Row)
    monkeypatch.setattr(native_canonical_knockout, "NativeCanonicalTournamentResult", Event)


def digest(memo, model, *, budget=None):
    with inputs.inspection_inputs(match_guard_budget=budget, terminal_digests=memo):
        value = inputs.tournament_digest(model)
        return value, [inputs.match_digest(r) for r in model.matches]


@pytest.mark.parametrize("verify", [False, True])
def test_equal_content_is_reused_across_scopes_without_retaining_models(verify, monkeypatch):
    memo = inputs.TerminalDigests(verify=verify)
    first = event(row(11), row(9))
    expected = (full(first), [full(r) for r in first.matches])
    assert digest(memo, first) == expected
    encodings = []
    original = inputs._hash_matches
    monkeypatch.setattr(inputs, "_hash_matches",
                        lambda *a, **k: encodings.append(1) or original(*a, **k))
    # A separately decoded but equal value is the same content.
    assert digest(memo, first.model_copy(deep=True)) == expected
    assert (memo.hits, memo.misses, len(encodings)) == (1, 1, int(verify))
    for key, (value, rows) in memo._entries.items():
        assert type(key) is bytes and type(value) is str
        assert all(type(guard) is bytes and type(d) is str for guard, d in rows)


@pytest.mark.parametrize("change", [
    lambda e: e.matches[1].points["Hráč"].reverse(),
    lambda e: e.matches[0].points.update({"b": [1.0]}),
    lambda e: e.matches[1].points["Hráč"].__setitem__(0, 0.0),
    lambda e: e.seeds.reverse(),
])
def test_nested_mutation_between_commands_never_returns_the_old_digest(change):
    memo = inputs.TerminalDigests()
    value = event(row(11), row(9))
    before = digest(memo, value)
    change(value)
    after = digest(memo, value)
    assert after == (full(value), [full(r) for r in value.matches])
    assert after[0] != before[0] and memo.hits == 0


def test_reordered_removed_added_or_foreign_matches_miss():
    memo = inputs.TerminalDigests()
    a, b = row(11), row(9)
    digest(memo, event(a, b))
    for other in (event(b, a), event(a), event(), event(a, b, a), event(a, a), event(a, b, owner="other")):
        assert digest(memo, other) == (full(other), [full(r) for r in other.matches])
    assert memo.hits == 0


def test_mutation_inside_a_reusing_scope_is_rejected():
    memo = inputs.TerminalDigests()
    value = event(row(11), row(9))
    digest(memo, value)
    with inputs.inspection_inputs(terminal_digests=memo):
        inputs.tournament_digest(value)
        value.matches[0].points["Hráč"].append(1.0)
        with pytest.raises(ValueError, match="Match changed"):
            inputs.match_digest(value.matches[0])
        assert inputs.match_digest(value.matches[1]) == full(value.matches[1])
    assert inputs.match_digest(value.matches[1]) is None


@pytest.mark.parametrize("warm", [False, True])
def test_guard_budget_limits_match_digests_only(warm):
    memo = inputs.TerminalDigests()
    value = event(row(11), row(9), row(7))
    if warm:
        digest(memo, value)
    total, matches = digest(memo, value, budget=2 * 32)
    assert total == full(value)
    assert matches == [full(value.matches[0]), full(value.matches[1]), None]


def test_verification_detects_a_wrong_remembered_digest():
    memo = inputs.TerminalDigests(verify=True)
    value = event(row(11))
    digest(memo, value)
    (key, (_, rows)), = memo._entries.items()
    memo._entries[key] = ("0" * 64, rows)
    with pytest.raises(ValueError, match="Remembered terminal digest"):
        digest(memo, value)


def test_retention_is_bounded_and_failed_encoding_is_not_remembered():
    memo = inputs.TerminalDigests(limit=2)
    values = [event(row(i), owner=str(i)) for i in range(4)]
    for value in values:
        digest(memo, value)
    assert len(memo) == 2
    digest(memo, values[-1])
    digest(memo, values[0])
    assert (memo.hits, len(memo)) == (1, 2)
    memo.clear()
    invalid = event(row(1)).model_copy(update={"matches": (row(1), object())})
    with inputs.inspection_inputs(terminal_digests=memo), pytest.raises(AttributeError):
        inputs.tournament_digest(invalid)
    assert not len(memo)


def test_other_schemas_keep_the_original_path():
    class Subclass(Event, frozen=True):
        pass

    memo = inputs.TerminalDigests()
    value = Subclass(owner="x", matches=(row(1),), seeds=[])
    assert digest(memo, value) == (full(value), [full(value.matches[0])])
    assert not len(memo) and memo.misses == 0


def test_runtime_flag_is_opt_in_and_head_reload_starts_a_new_epoch(monkeypatch):
    rt = object.__new__(L5Runtime)
    monkeypatch.delenv("SQUASH_GEN2_TERMINAL_DIGEST_REUSE", raising=False)
    assert rt._terminal_digests() is None
    monkeypatch.setenv("SQUASH_GEN2_TERMINAL_DIGEST_REUSE", "0")
    assert rt._terminal_digests() is None
    monkeypatch.setenv("SQUASH_GEN2_TERMINAL_DIGEST_REUSE", "1")
    memo = rt._terminal_digests()
    assert memo is rt._terminal_digests() and not memo.verify
    digest(memo, event(row(1)))
    rt._persist = None

    def absent(*_):
        assert not len(memo)
        raise RuntimeError("failed head lookup")

    rt.store = SimpleNamespace(branch_head=absent)
    rt.run_id = rt.pointer_id = "x"
    with pytest.raises(RuntimeError, match="failed head lookup"):
        rt._load_head(semantic=True)
    monkeypatch.setenv("SQUASH_GEN2_TERMINAL_DIGEST_REUSE", "verify")
    assert rt._terminal_digests().verify and rt._terminal_digests() is not memo
