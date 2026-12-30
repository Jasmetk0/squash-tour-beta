"""Cross-command terminal digests answer only for equal, freshly hashed content."""
from functools import cached_property
from types import SimpleNamespace

import pytest
from pydantic import BaseModel

from beta_engine.domain import canonical_records
from beta_engine.domain.canonical_records import (
    canonical_bytes,
    dumped_bytes,
    scoped_writer,
)
from beta_engine.domain.players import calendar_continuation_match
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.domain.tournaments import inspection_inputs as inputs
from beta_engine.domain.tournaments import native_canonical_knockout
from beta_engine.experiment_gen2 import content_guard
from beta_engine.experiment_gen2.runtime_l5 import L5Runtime

# Only the forms that need no compiled extension may be critical: critical tests never skip.
FORMS = [pytest.param("text", marks=pytest.mark.pr_critical), "binary"]
pytestmark = pytest.mark.usefixtures("guard")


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


def direct(model):
    """The writer protocol of the compiled model encoder, computed the ordinary way."""
    return canonical_bytes(model.model_dump(mode="json"))


@pytest.fixture(autouse=True)
def encoder():
    def writer(_value):
        return None

    writer.model = direct
    token = scoped_writer.set(writer)
    yield writer
    scoped_writer.reset(token)


@pytest.fixture(params=FORMS)
def guard(request, monkeypatch, schema):
    """Every contract below holds for both forms of the complete current content."""
    if request.param == "text":
        GUARD["match_guard"] = None
    else:
        monkeypatch.setenv(content_guard.FLAG, "verify")
        monkeypatch.setattr(content_guard, "CalendarContinuationMatch",
                            calendar_continuation_match.CalendarContinuationMatch)
        try:
            GUARD["match_guard"] = content_guard.configured_guard()
        except RuntimeError:
            pytest.skip("needs the compiled extension")
    yield GUARD["match_guard"]
    GUARD["match_guard"] = None


GUARD = {"match_guard": None}


def digest(memo, model, *, budget=None):
    with inputs.inspection_inputs(match_guard_budget=budget, terminal_digests=memo, **GUARD):
        value = inputs.tournament_digest(model)
        return value, [inputs.match_digest(r) for r in model.matches]


@pytest.mark.parametrize("verify", [False, True])
def test_equal_content_is_reused_across_scopes_without_retaining_models(verify, monkeypatch):
    memo = inputs.TerminalDigests(verify=verify)
    first = event(row(11), row(9))
    expected = (full(first), [full(r) for r in first.matches])
    assert digest(memo, first) == expected
    encodings = []
    original = inputs._digest_matches
    monkeypatch.setattr(inputs, "_digest_matches",
                        lambda *a, **k: encodings.append(1) or original(*a, **k))
    # A separately decoded but equal value is the same content.
    assert digest(memo, first.model_copy(deep=True)) == expected
    assert (memo.hits, memo.misses, len(encodings)) == (1, 1, int(verify))
    for key, (value, rows, guards) in memo._entries.items():
        assert type(key) is bytes and type(value) is str
        assert all(type(guard) is bytes and len(guard) == 32 for guard in (*rows, *guards))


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
    with inputs.inspection_inputs(terminal_digests=memo, **GUARD):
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
    (key, (_, *rest)), = memo._entries.items()
    memo._entries[key] = ("0" * 64, *rest)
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
    with inputs.inspection_inputs(terminal_digests=memo, **GUARD), pytest.raises(AttributeError):
        inputs.tournament_digest(invalid)
    assert not len(memo)


class Score(BaseModel, frozen=True):
    points: list[float | None]


def test_values_that_json_text_merges_still_miss(monkeypatch, guard):
    # to_json writes None, NaN and infinities inside a model as the same null.
    monkeypatch.setattr(calendar_continuation_match, "CalendarContinuationMatch", Score)
    if guard is not None:
        monkeypatch.setattr(content_guard, "CalendarContinuationMatch", Score)
        GUARD["match_guard"] = content_guard.configured_guard()
    memo = inputs.TerminalDigests()
    values = [None, float("nan"), float("inf"), float("-inf")]
    seen = {digest(memo, Event.model_construct(owner="x", seeds=[], matches=(Score.model_construct(points=[v]),)))[0]
            for v in values}
    assert len(seen) == 4 and memo.hits == 0


@pytest.mark.parametrize("missing", ["writer", "model", "declined"])
def test_without_the_direct_encoder_digests_are_the_same(missing, encoder, monkeypatch):
    monkeypatch.setattr(canonical_records, "_process_writer", None)
    value = event(row(11), row(9))
    expected = (full(value), [full(r) for r in value.matches])
    if missing == "declined":
        encoder.model = lambda _: None
    else:
        scoped_writer.set(None if missing == "writer" else lambda _: None)
    memo = inputs.TerminalDigests()
    assert digest(memo, value) == expected
    assert dumped_bytes(value) == direct(value)
    # Without the encoder the guards are digests of the strict text.
    assert len(memo) == 1
    assert digest(memo, value.model_copy(deep=True)) == expected and memo.hits == 1


@pytest.fixture
def ordinary(monkeypatch):
    """A process without the compiled encoder, like a plain ``internal audit``."""
    monkeypatch.setattr(canonical_records, "_process_writer", None)
    scoped_writer.set(None)


@pytest.mark.parametrize("change", [
    lambda e: e.matches[1].points["Hráč"].reverse(),
    lambda e: e.matches[1].points["Hráč"].__setitem__(0, 0.0),
    lambda e: e.seeds.reverse(),
])
def test_without_the_encoder_a_mutation_never_returns_the_old_digest(change, ordinary):
    memo = inputs.TerminalDigests()
    value = event(row(11), row(9))
    before = digest(memo, value)
    change(value)
    after = digest(memo, value)
    assert after == (full(value), [full(r) for r in value.matches])
    assert after[0] != before[0] and memo.hits == 0
    with inputs.inspection_inputs(terminal_digests=memo, **GUARD):
        inputs.tournament_digest(value)
        value.matches[0].points["Hráč"].append(1.0)
        with pytest.raises(ValueError, match="Match changed"):
            inputs.match_digest(value.matches[0])


def test_without_the_encoder_values_that_json_text_merges_still_miss(monkeypatch, ordinary):
    monkeypatch.setattr(calendar_continuation_match, "CalendarContinuationMatch", Score)
    memo = inputs.TerminalDigests()
    for value in (None, float("nan"), float("inf"), float("-inf")):
        digest(memo, Event.model_construct(owner="x", seeds=[], matches=(Score.model_construct(points=[value]),)))
    assert (memo.hits, memo.misses) == (0, 4)


def test_without_the_encoder_and_without_a_memo_nothing_changes(ordinary, monkeypatch):
    monkeypatch.setattr(inputs, "_text_guard", None)
    value = event(row(11), row(9))
    assert digest(None, value) == (full(value), [full(r) for r in value.matches])


def test_guard_stays_comparable_when_the_encoder_leaves_the_scope():
    value = event(row(11))
    with inputs.inspection_inputs(**GUARD):
        inputs.tournament_digest(value)
        scoped_writer.set(None)
        assert inputs.match_digest(value.matches[0]) == full(value.matches[0])
        value.matches[0].points["Hráč"].append(1.0)
        with pytest.raises(ValueError, match="Match changed"):
            inputs.match_digest(value.matches[0])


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
    with pytest.raises(RuntimeError, match="requires the compiled model encoder"):
        rt._terminal_digests()
    rt._native_writer = SimpleNamespace(model=lambda value: None)
    assert rt._terminal_digests().verify and rt._terminal_digests() is not memo


class Awarded(Event, frozen=True):
    """Counts how often its awards are put together. Like the real one it keeps the first result."""

    @cached_property
    def ranking_awards(self):
        BUILT.append(self.owner)
        return tuple(Row(points={self.owner: [sum(row.points["Hráč"])]}) for row in self.matches)


BUILT = []


@pytest.fixture
def awarded(monkeypatch):
    monkeypatch.setattr(native_canonical_knockout, "NativeCanonicalTournamentResult", Awarded)
    BUILT.clear()

    def read(memo, value):
        with inputs.inspection_inputs(terminal_digests=memo, **GUARD):
            return inputs.terminal_awards(value, inputs.tournament_digest(value))

    return read


def finished(*rows, owner="run/branch"):
    return Awarded(owner=owner, matches=rows, seeds=[])


@pytest.mark.parametrize("verify", [False, True])
def test_awards_of_equal_content_are_put_together_once(awarded, verify):
    memo = inputs.TerminalDigests(verify=verify)
    value = finished(row(11), row(9))
    first = awarded(memo, value)
    assert awarded(memo, value) == awarded(memo, finished(row(11), row(9))) == first
    assert len(BUILT) == 1 + 2 * verify
    assert first == finished(row(11), row(9)).ranking_awards
    memo.clear()
    BUILT.clear()
    assert awarded(memo, value) == first and len(BUILT) == 1


@pytest.mark.parametrize("encoder_missing", [False, True])
def test_awards_follow_every_change_of_the_edition_and_of_themselves(awarded, encoder_missing):
    if encoder_missing:
        scoped_writer.set(None)
    memo = inputs.TerminalDigests()
    value = finished(row(11), row(9))
    first = awarded(memo, value)
    value.matches[1].points["Hráč"].append(4.0)
    expected = finished(row(11), row(9, 4.0)).ranking_awards
    changed = awarded(memo, value)
    assert changed == expected != first
    changed[0].points["run/branch"][0] = 99.0  # a caller that writes into what it was given
    assert awarded(memo, value) == awarded(memo, finished(row(11), row(9, 4.0))) == expected


def test_awards_changed_on_the_edition_itself_do_not_come_back(awarded):
    memo = inputs.TerminalDigests()
    value, equal = finished(row(11)), finished(row(11))
    value.ranking_awards[0].points["run/branch"][0] = 99.0
    assert awarded(memo, value) == awarded(memo, equal) == finished(row(11)).ranking_awards


def test_wrong_remembered_awards_are_found_by_verification(awarded):
    memo = inputs.TerminalDigests(verify=True)
    value = finished(row(11))
    awarded(memo, value)
    (key, _), = memo._awards.items()
    memo._awards[key] = ((other := row(1)),), (inputs._canonical_guard(other),)
    with pytest.raises(ValueError, match="Remembered awards"):
        awarded(memo, value)


def test_awards_that_cannot_be_put_together_are_refused_every_time(awarded, monkeypatch):
    def refuse(self):
        raise ValueError("not finished")

    broken = cached_property(refuse)
    broken.__set_name__(Awarded, "ranking_awards")
    monkeypatch.setattr(Awarded, "ranking_awards", broken)
    memo = inputs.TerminalDigests()
    for _ in range(2):
        with pytest.raises(ValueError, match="not finished"):
            awarded(memo, finished(row(11)))
    assert not memo._awards


def test_awards_without_a_memo_or_of_another_schema_are_not_kept(awarded):
    class Other(Awarded, frozen=True):
        pass

    memo = inputs.TerminalDigests()
    other = Other(owner="x", matches=(row(1),), seeds=[])
    assert awarded(None, finished(row(1))) and awarded(memo, other) == awarded(memo, other)
    assert len(BUILT) == 2 and not memo._awards


def test_a_replay_keeps_its_own_digests_unless_told_otherwise(monkeypatch):
    rt = object.__new__(L5Runtime)
    rt._replay = True
    monkeypatch.delenv("SQUASH_GEN2_TERMINAL_DIGEST_REUSE", raising=False)
    memo = rt._terminal_digests()
    assert memo is rt._terminal_digests() and not memo.verify
    monkeypatch.setenv("SQUASH_GEN2_TERMINAL_DIGEST_REUSE", "")
    assert memo is rt._terminal_digests()
    monkeypatch.setenv("SQUASH_GEN2_TERMINAL_DIGEST_REUSE", "0")
    assert rt._terminal_digests() is None



@pytest.fixture
def own_guard():
    """A Replay sets no guard of its own scope; a deferred memo refuses one."""
    kept, GUARD["match_guard"] = GUARD["match_guard"], None
    yield
    GUARD["match_guard"] = kept


@pytest.fixture
def calls(monkeypatch):
    seen, original = [], inputs._text_guard
    monkeypatch.setattr(inputs, "_text_guard", lambda r: seen.append(id(r)) or original(r))
    monkeypatch.setattr(inputs, "model_writer", lambda: None)  # the process without the compiled encoder
    return seen


def held(memo):
    return [match for matches, *_ in memo._held.values() for match in matches]


def test_a_deferred_memo_compares_the_same_matches_once_more_at_the_end(calls):
    memo = inputs.TerminalDigests(deferred=True)
    value = event(row(11), row(9))
    with inputs.inspection_inputs(terminal_digests=memo):
        expected = inputs.tournament_digest(value)
    assert expected == full(value) and len(calls) == 2
    for _ in range(5):
        with inputs.inspection_inputs(terminal_digests=memo):
            assert inputs.tournament_digest(value) == expected
        memo.release_unused()
    assert (memo.hits, len(calls)) == (5, 2)
    memo.release_unused()  # a week without this Edition
    assert len(calls) == 4 and not memo._held
    memo.settle()
    assert len(calls) == 4
    # Used again later, it is compared at once, because it is no longer held.
    with inputs.inspection_inputs(terminal_digests=memo):
        assert inputs.tournament_digest(value) == expected
    assert len(calls) == 6


@pytest.mark.parametrize("end", ["settle", "release_unused", "clear"])
def test_a_match_changed_while_it_is_held_never_ends_well(end, own_guard):
    memo = inputs.TerminalDigests(deferred=True)
    value = event(row(11), row(9))
    digest(memo, value)
    memo.release_unused()
    value.matches[1].points["Hráč"].append(1.0)
    with pytest.raises(ValueError, match="Match changed after its Edition"):
        getattr(memo, end)()
    with pytest.raises(ValueError, match="Match changed after its Edition"):
        memo.settle()  # still not well for a caller that went on


@pytest.mark.parametrize("end", ["settle", "release_unused", "clear"])
def test_unchanged_held_matches_end_well(end, own_guard):
    memo = inputs.TerminalDigests(deferred=True)
    digest(memo, event(row(11), row(9)))
    memo.release_unused()
    getattr(memo, end)()
    assert not held(memo)


def test_a_held_edition_is_checked_before_it_is_evicted(own_guard):
    memo = inputs.TerminalDigests(limit=1, deferred=True)
    value = event(row(11))
    digest(memo, value)
    value.matches[0].points["Hráč"].append(1.0)
    with pytest.raises(ValueError, match="Match changed after its Edition"):
        digest(memo, event(row(9), owner="next"))


def test_other_objects_are_compared_at_once_even_when_deferred(own_guard):
    memo = inputs.TerminalDigests(deferred=True)
    value = event(row(11), row(9))
    before = digest(memo, value)
    for index in range(2):
        changed = event(value.matches[0], row(9)) if index else event(row(11), value.matches[1])
        assert digest(memo, changed) == before
        changed.matches[index].points["Hráč"].append(1.0)
        other = event(*(m.model_copy(deep=True) for m in changed.matches))
        changed.matches[index].points["Hráč"].pop()
        assert digest(memo, other) == (full(other), [full(r) for r in other.matches]) != before
    memo.settle()


def test_equal_objects_replace_the_held_ones_only_after_both_were_compared(calls):
    memo = inputs.TerminalDigests(deferred=True)
    value = event(row(11))
    copy = value.model_copy(deep=True)
    for current in (value, copy):
        with inputs.inspection_inputs(terminal_digests=memo):
            inputs.tournament_digest(current)
    # Digested, the copy compared at once, the first one released.
    assert calls == [id(value.matches[0]), id(copy.matches[0]), id(value.matches[0])]
    assert held(memo)[0] is copy.matches[0]
    copy.matches[0].points["Hráč"].append(1.0)
    with inputs.inspection_inputs(terminal_digests=memo), pytest.raises(ValueError, match="after its Edition"):
        inputs.tournament_digest(value)


def test_a_different_guard_never_takes_over_held_matches():
    memo, matches = inputs.TerminalDigests(deferred=True), (row(11),)
    first, second = (lambda r: b"1"), (lambda r: b"2")
    memo.remember(b"key", "digest", (b"row",), (b"1",), matches, first)
    assert memo.find(b"key", matches, first) and memo.find(b"key", matches, second) is None


def test_a_deferred_memo_refuses_what_it_cannot_settle():
    with pytest.raises(ValueError, match="at once"):
        inputs.TerminalDigests(verify=True, deferred=True)
    memo = inputs.TerminalDigests(deferred=True)
    with inputs.inspection_inputs(terminal_digests=memo, match_guard=lambda r: b"1"), \
            pytest.raises(ValueError, match="guard of this scope"):
        inputs.tournament_digest(event(row(11)))
