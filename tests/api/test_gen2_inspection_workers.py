"""Exercise process boundaries, malformed payloads and private reuse lifetimes."""

import gc
from contextlib import closing
from types import SimpleNamespace

import pytest

from beta_engine.domain.tournaments.inspection_inputs import verified_plan
from beta_engine.experiment_gen2 import edition_inspection as history
from beta_engine.experiment_gen2 import inspection_workers as workers
from beta_engine.experiment_gen2.l5store import ClosedSeq, L5Store
from beta_engine.experiment_gen2.ledger import G2ConflictError, G2IntegrityError
from beta_engine.experiment_gen2.runtime_l5 import _Sink


class _Input:
    def __init__(self, value):
        self.value = value

    def model_dump_json(self):
        return self.value


@pytest.mark.pr_critical
def test_changed_plan_inputs_and_week_failure_do_not_share_success():
    initial = gc.isenabled()
    binding, draw = _Input("a"), _Input("b")
    calls = []

    def build(value):
        if value.value == "bad":
            raise ValueError("invalid draw")
        calls.append((binding.value, value.value))
        return object()

    with pytest.raises(ValueError, match="invalid draw"), history._closed_week():
        first = verified_plan(binding, draw, build)
        assert verified_plan(_Input("a"), _Input("b"), build) is first
        binding.value = "other"
        assert verified_plan(binding, draw, build) is not first
        draw.value = "bad"
        verified_plan(binding, draw, build)
    assert gc.isenabled() == initial
    with history._closed_week():
        assert verified_plan(_Input("a"), _Input("b"), build) is not first
    assert len(calls) == 3


@pytest.mark.pr_critical
def test_no_worker_rows_survive_duplicate_or_split_week():
    with pytest.raises(G2IntegrityError, match="Duplicated"):
        workers._collect([{"a": 1}, {"a": 1}])
    assert workers._collect([{"a": 1}, None]) is None


def _markers(store):
    sequence = ClosedSeq("cp.events")
    for group in range(3):
        digests = [store.put_blob('{"schema_version":"calendar_native_sporting_week.v1","i":%d}' % i)
                   for i in range(group * 8, group * 8 + 8)]
        sequence.append(store, digests, [], start=sequence.base)
    runtime = SimpleNamespace(run_id="run", branch_id="branch", store=store,
                              closed={"cp.events": sequence}, sink=_Sink(store))
    return runtime, tuple(sequence.element_digests(store))


def test_spawned_readers_authenticate_payloads_and_never_see_drafts(tmp_path, monkeypatch):
    monkeypatch.setattr(workers, "_workers", lambda: 2)
    with closing(L5Store(tmp_path / "synthetic.sqlite", create=True)) as store:
        runtime, events = _markers(store)
        assert workers.parallel_rows(runtime, {}, events) == {}
        assert workers.parallel_rows(runtime, {}, events[1:]) is None
        with pytest.raises(G2IntegrityError, match="segments differ"):
            workers.parallel_rows(runtime, {}, events[::-1])
        runtime.sink.pending["new"] = "draft"
        assert workers.parallel_rows(runtime, {}, events) is None
        runtime.sink.pending.clear()
        with store.db:
            store.db.execute("UPDATE l5_blobs SET body=? WHERE digest=?", (b"damaged", events[10]))
        with pytest.raises(G2IntegrityError, match="inflate"):
            workers.parallel_rows(runtime, {}, events)
        with pytest.raises(G2ConflictError, match="replaced"):
            L5Store.inspection_reader(store.path, store.run_id, (-1, -1))


@pytest.mark.pr_critical
def test_tournament_and_award_hash_exact_original_bytes_and_owner():
    from beta_engine.domain.run_packages import canonical_hash
    from beta_engine.domain.tournaments.inspection_inputs import match_digest, tournament_digest

    class Match:
        def model_dump(self, **kwargs):
            return {"rating": 0.000002, "score": ["hráč", "🟡", "1:2"], "extra": None}

    class Event:
        matches = (Match(), Match())

        def model_dump(self, *, mode, exclude=()):
            data = {"z": [4], "a": True, "matches": [m.model_dump() for m in self.matches]}
            return {k: v for k, v in data.items() if k not in exclude}

    event = Event()
    assert tournament_digest(event) is None
    with history._closed_week():
        assert tournament_digest(event) == canonical_hash(event.model_dump(mode="json"))
        for match in event.matches:
            assert match_digest(match) == canonical_hash(match.model_dump())
        assert match_digest(Match()) is None
    assert match_digest(event.matches[0]) is None


@pytest.mark.pr_critical
def test_streamed_event_rejects_mutation_and_does_not_publish_partial_match_hashes():
    from pydantic import BaseModel

    from beta_engine.domain.run_packages import canonical_hash
    from beta_engine.domain.tournaments.inspection_inputs import match_digest, tournament_digest

    class Match(BaseModel, frozen=True):
        scores: list[float]

    class Played(BaseModel):
        after: str
        matches: tuple[Match, ...]
        winner: str

    first = Match(scores=[-0.0, 0.000002])
    event = Played(after="\\", matches=(first,), winner="hráč")
    with history._closed_week():
        for value in (event, event.model_copy(update={"matches": ()})):
            assert tournament_digest(value) == canonical_hash(value.model_dump(mode="json"))
        first.scores.append(11)
        with pytest.raises(ValueError, match="Match changed"):
            match_digest(first)
    with history._closed_week():
        invalid = event.model_copy(update={"matches": (first, object())})
        with pytest.raises(AttributeError):
            tournament_digest(invalid)
        assert match_digest(first) is None


@pytest.mark.pr_critical
@pytest.mark.parametrize("owner", ["run_id", "branch_id"])
def test_fast_slot_hint_never_proves_schema_or_owner(owner, monkeypatch):
    from typing import Literal

    from pydantic import BaseModel

    class Slot(BaseModel):
        schema_version: Literal["calendar_global_slot.v1"] = "calendar_global_slot.v1"
        accepted: list[int]
        run_id: str
        branch_id: str

    monkeypatch.setattr(history, "GlobalSlot", Slot)
    valid = '{"accepted":[1],"branch_id":"b","run_id":"r","schema_version":"calendar_global_slot.v1"}'
    runtime = SimpleNamespace(run_id="r", branch_id="b", sink=SimpleNamespace(pending={}, get_blob=lambda digest: valid))
    assert history._event(runtime, "key") == Slot.model_validate_json(valid)
    setattr(runtime, owner, "foreign")
    with pytest.raises(G2IntegrityError, match="different Run or Branch"):
        history._event(runtime, "key")
    with pytest.raises(ValueError, match="schema_version"):
        history._decode_event('{"accepted":[],"run_id":"r","branch_id":"b"}')
    with pytest.raises(ValueError):
        history._decode_event(valid.replace("slot.v1", "slot.v0"))
    with pytest.raises(ValueError):
        history._decode_event(valid.replace("[1]", "[false,"))
    assert history._decode_event('{"accepted":[],"schema_version":"calendar_native_sporting_week.v1"}') is None


@pytest.mark.pr_critical
def test_portfolio_parts_keep_every_event_and_avoid_marker_only_workers():
    markers = [(i, (str(i),)) for i in range(60)]
    first = (60, ("week", "q", "main"))
    assert workers._portfolio_parts([*markers, first]) is None
    other = [(63, ("w",)), (64, ("w", "match")), (66, ("w", "final"))]
    parts = workers._portfolio_parts([*markers, first, *other])
    assert [start for start, _ in parts] == [0, 63]
    assert parts[0][1] == tuple(str(i) for i in range(60)) + first[1]
    assert parts[1][1] == ("w", "w", "match", "w", "final")


@pytest.mark.pr_critical
def test_incomplete_worker_chain_forces_full_recheck_and_serial_rejection(monkeypatch):
    authority = SimpleNamespace(
        edition=SimpleNamespace(edition_id="e"),
        canonical_binding=SimpleNamespace(schedule=SimpleNamespace(qualification=(1,), main=(2,))),
    )
    package = SimpleNamespace(cross_week=True, edition_id="e")
    projection = history._Projection(SimpleNamespace(native_qmain=package), {"e": "digest"})
    slot = history.GlobalSlot.model_construct(authorities=(authority,))
    monkeypatch.setattr(history, "is_cross_week", lambda value: value is authority)
    monkeypatch.setattr(history, "completed_tournaments", lambda *args, **kwargs: ())
    for private in (True, False):
        weeks = iter(([slot], []))
        monkeypatch.setattr(history, "_week", lambda *args, weeks=weeks, **_: next(weeks))
        if private:
            assert history._scan_cross_week(projection, (), None, private_process=True) is False
        else:
            with pytest.raises(G2IntegrityError, match="complete Qualification"):
                history._scan_cross_week(projection, (), None, private_process=False)


@pytest.mark.pr_critical
def test_validated_roster_uses_complete_ordered_value_in_one_week():
    from beta_engine.domain.players.attribute_catalog import CANONICAL_PLAYER_ATTRIBUTES
    from beta_engine.domain.players.sporting import PlayerSportingRecord

    def player(pid, value=80, **kwargs):
        return PlayerSportingRecord(
            player_id=pid, attributes=tuple((a, value) for a in CANONICAL_PLAYER_ATTRIBUTES),
            potential_ovr=110, potential_identity=pid, potential_provenance="generated",
            development_timing="Standard", current_form=75, long_term_form_norm=70,
            match_sharpness=60, long_term_fatigue=10, **kwargs,
        )

    roster = history.ClosedSlotRoster()
    a, b = roster.share((player("a"), player("b")))
    same, changed = roster.share((player("a"), player("b", 81)))
    assert same is a and changed is not b and changed.attributes[0][1] == 81
    first, second = roster.share((player("b", 81), player("a")))
    assert first is not changed and second is not a
    assert roster.share((player("b", 81), player("a", health_state="unsupported")))[1] is not second
    assert history.ClosedSlotRoster().share((player("a"), player("b")))[0] is not a
    with pytest.raises(ValueError):
        player("a", 201)


@pytest.mark.pr_critical
@pytest.mark.parametrize("free, requested, eligible", [(3839, 2, False), (3840, 1, False), (3840, 4, True)])
def test_cross_week_admission_requires_two_complete_reader_budgets(
    tmp_path, monkeypatch, free, requested, eligible,
):
    from beta_engine.experiment_gen2 import inspection_budget as budget
    from beta_engine.experiment_gen2 import native_entry_portfolio

    class Portfolio:
        cross_week = True

    calls = []

    def dispatch(source, parts, limit):
        calls.append((source, parts, limit))
        return {}

    monkeypatch.setattr(native_entry_portfolio, "EntryPortfolio", Portfolio)
    monkeypatch.setattr(budget, "_available", lambda: free * 2**20)
    monkeypatch.setattr(budget, "_cpu_budget", lambda: 4)
    monkeypatch.setenv("SQUASH_GEN2_MAX_READERS", str(requested))
    monkeypatch.setattr(workers, "run_segments", dispatch)
    with closing(L5Store(tmp_path / "synthetic.sqlite", create=True)) as store:
        runtime, events = _markers(store)
        runtime.native_qmain = SimpleNamespace(cross_week=True)
        assert workers.parallel_rows(runtime, {}, events) is None
        runtime.native_qmain = Portfolio()
        result = workers.parallel_rows(runtime, {}, events)
        if eligible:
            assert result == {}
            [(source, parts, limit)] = calls
            assert source.portfolio is runtime.native_qmain
            assert len(parts) == limit == 2
            assert tuple(d for _, group in parts for d in group) == events
        else:
            assert result is None and not calls


@pytest.mark.pr_critical
@pytest.mark.parametrize("readers", [2, 3, 4])
def test_fine_parts_keep_whole_closes_in_order_and_start_with_the_largest(readers):
    sizes = [1] * 40 + [16, 17, 88, 32, 1, 1, 25, 96, 17, 24, 1, 32, 6, 1]
    closes, start = [], 0
    for size in sizes:
        closes.append((start, tuple(range(start, start + size))))
        start += size
    parts = workers._fine_parts(closes, readers)
    loads = [sum(size - 1 for (first, _), size in zip(closes, sizes, strict=True) if first in set(events))
             for _, events in parts]
    assert loads == sorted(loads, reverse=True) and min(loads) > 0 and len(parts) >= readers
    ordered = sorted(parts)
    assert [event for _, events in ordered for event in events] == list(range(start))
    assert all(first == events[0] for first, events in ordered)
    assert {first for first, _ in ordered} <= {first for first, _ in closes}
    # A group of week markers alone would only start a reader for nothing.
    assert all(len(events) > 1 for _, events in parts)


@pytest.mark.pr_critical
@pytest.mark.parametrize("enabled, parent, free, expected", [
    ("1", 1500, 20000, 3), ("1", 200, 20000, 4), ("1", 5200, 20000, 2), ("1", None, 20000, 2),
    ("1", 400, 6600, 3), ("1", 900, 3900, 2), ("0", 900, 20000, 2), (None, 900, 20000, 2),
])
def test_fine_readers_are_opt_in_and_keep_the_tree_below_its_limit(monkeypatch, enabled, parent, free, expected):
    from beta_engine.experiment_gen2 import inspection_budget as budget

    monkeypatch.setattr(budget, "_available", lambda: free * 2**20)
    monkeypatch.setattr(budget, "_cpu_budget", lambda: 4)
    monkeypatch.setattr(budget, "resident_mib", lambda: parent)
    monkeypatch.delenv("SQUASH_GEN2_MAX_READERS", raising=False)
    monkeypatch.delenv(workers.FINE_FLAG, raising=False)
    if enabled is not None:
        monkeypatch.setenv(workers.FINE_FLAG, enabled)
    assert workers._fine_readers() == expected
    if expected > 2:
        assert parent + expected * workers.CHAIN_MIB < workers.TREE_MIB
        monkeypatch.setattr(budget.multiprocessing, "active_children", lambda: ["slot worker"])
        assert workers._fine_readers() == 2


@pytest.mark.pr_critical
@pytest.mark.parametrize("parent, helpers, weekly, chains", [
    (1500, 0, 4, True), (4000, 0, 3, True), (4200, 0, 2, False), (3800, 192, 3, True),
    (4000, 768, 2, False), (5500, 0, 1, False), (9000, 0, 1, False), (None, 0, 4, True),
])
def test_a_large_career_and_its_helpers_leave_fewer_readers(
        tmp_path, monkeypatch, parent, helpers, weekly, chains):
    """The two history readers used to start whatever the parent already held."""
    from beta_engine.experiment_gen2 import inspection_budget as budget
    from beta_engine.experiment_gen2 import native_entry_portfolio

    class Portfolio:
        cross_week = True

    class Child:
        """A running match worker or Finals helper with its registered memory."""

    child, calls = Child(), []
    budget.register_helper(child, helpers)
    monkeypatch.setattr(budget.multiprocessing, "active_children", lambda: [child])
    monkeypatch.setattr(budget, "_available", lambda: 20000 * 2**20)
    monkeypatch.setattr(budget, "_cpu_budget", lambda: 4)
    monkeypatch.setattr(budget, "resident_mib", lambda: parent)
    monkeypatch.delenv("SQUASH_GEN2_MAX_READERS", raising=False)
    monkeypatch.delenv(workers.FINE_FLAG, raising=False)
    monkeypatch.setattr(native_entry_portfolio, "EntryPortfolio", Portfolio)
    monkeypatch.setattr(workers, "run_segments", lambda *args: calls.append(args[-1]) or {})
    assert workers._workers() == weekly
    with closing(L5Store(tmp_path / "synthetic.sqlite", create=True)) as store:
        runtime, events = _markers(store)
        runtime.native_qmain = Portfolio()
        rows = workers.parallel_rows(runtime, {}, events)
    assert (rows, calls) == (({}, [2]) if chains else (None, []))


@pytest.mark.pr_critical
@pytest.mark.parametrize("early", [None, {"q": 1}, G2IntegrityError("early")])
def test_the_earliest_part_decides_whichever_reader_ends_first(monkeypatch, early):
    from concurrent.futures import ThreadPoolExecutor

    later = ValueError("Main cannot start before the complete Qualification")
    monkeypatch.setattr(workers, "ProcessPoolExecutor", lambda max_workers, mp_context: ThreadPoolExecutor(1))

    def read(source, part):
        outcome = early if part[0] == 0 else later
        if isinstance(outcome, Exception):
            raise outcome
        return outcome and (1, outcome)

    monkeypatch.setattr(workers, "_worker", read)
    parts = [(5, ("main",) * 9), (0, ("q",))]  # the larger, later part starts first
    if early is None:
        assert workers.run_segments(None, parts, 3) is None
    else:
        with pytest.raises(type(early) if isinstance(early, Exception) else ValueError,
                           match="early" if isinstance(early, Exception) else "Main cannot"):
            workers.run_segments(None, parts, 3)


@pytest.mark.pr_critical
@pytest.mark.parametrize("readers", [2, 3])
def test_more_readers_receive_fine_parts_of_the_same_history(tmp_path, monkeypatch, readers):
    from beta_engine.experiment_gen2 import native_entry_portfolio

    class Portfolio:
        cross_week = True

    calls = []
    monkeypatch.setattr(native_entry_portfolio, "EntryPortfolio", Portfolio)
    monkeypatch.setattr(workers, "reader_limit", lambda **_: 4)
    monkeypatch.setattr(workers, "_fine_readers", lambda: readers)
    monkeypatch.setattr(workers, "run_segments", lambda *args: calls.append(args) or {})
    with closing(L5Store(tmp_path / "synthetic.sqlite", create=True)) as store:
        runtime, events = _markers(store)
        runtime.native_qmain = Portfolio()
        assert workers.parallel_rows(runtime, {}, events) == {}
        [(_, parts, limit)] = calls
        assert limit == readers and len(parts) == (3 if readers == 3 else 2)
        assert tuple(d for _, group in sorted(parts) for d in group) == events


@pytest.mark.pr_critical
def test_the_fine_budget_reads_the_memory_this_process_holds():
    import sys

    from beta_engine.experiment_gen2.inspection_budget import resident_mib

    before = resident_mib()
    if sys.platform not in ("win32", "linux"):
        assert before is None
        return
    ballast = bytearray(256 * 2**20)
    ballast[::4096] = b"x" * len(ballast[::4096])
    assert 10 < before and before + 200 <= resident_mib() <= before + 600
    del ballast
