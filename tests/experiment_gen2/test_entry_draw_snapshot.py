"""One exact decision per proof, including the boundary between two slots."""
from types import SimpleNamespace

import pytest

from beta_engine.application import native_entry_portfolio_slot as slots
from beta_engine.application.native_entry_validation import NativeEntryResolution
from beta_engine.domain.tournaments.entry_portfolio import FrozenEntryPortfolio
from beta_engine.experiment_gen2 import native_entry_portfolio as portfolio
from beta_engine.experiment_gen2.ledger import G2IntegrityError
from tests.domain.tournaments.test_entry_portfolio import frozen, preference


def _life(snapshot):
    return SimpleNamespace(
        week=snapshot.week, run_id=snapshot.run_id, branch_id=snapshot.branch_id,
        fingerprint="1" * 64,
        policy=SimpleNamespace(requires_turn_pro=True, model_dump=lambda **_: {"policy": "v87"}),
        players=(SimpleNamespace(player_id="p", status="active", tie_break_token="nr",
                                 tour_entry_week=snapshot.week),),
    )


def _resolve(snapshot, interested=True, context=slots.USE_FROZEN_FINGERPRINT):
    choices = tuple(preference(e, 0.3, interested=interested) for e in ("a", "b"))
    return slots.resolve_native_portfolio_slot(
        _life(snapshot), snapshot, choices, context=context, policy_id=portfolio.POLICY,
    )


@pytest.mark.parametrize("interested", [False, True])
def test_one_frozen_hash_and_validated_slot_with_exact_context(monkeypatch, interested):
    snapshot = frozen()
    expected = _resolve(snapshot, interested, context=snapshot.fingerprint)
    counts = []
    fingerprint = FrozenEntryPortfolio.fingerprint.fget
    validated = NativeEntryResolution.to_validated_entry_slot

    def counted_hash(value):
        counts.append("hash")
        return fingerprint(value)

    def counted_validate(value):
        counts.append("validate")
        return validated(value)

    monkeypatch.setattr(FrozenEntryPortfolio, "fingerprint", property(counted_hash))
    monkeypatch.setattr(NativeEntryResolution, "to_validated_entry_slot", counted_validate)
    actual = _resolve(snapshot, interested)
    assert actual == expected
    assert counts == ["hash", "validate"]
    assert (actual.batch is None) == (not interested)
    for context in (None, "a" * 64):
        assert _resolve(snapshot, interested, context).resolution.slot.validation_context_fingerprint == context


def test_reject_incomplete_batch_and_future_turn_pro(monkeypatch):
    snapshot = frozen()
    life = _life(snapshot)
    life.players[0].tour_entry_week = snapshot.week.model_copy(update={"week": snapshot.week.week + 1})
    choices = (preference("b", 0.1), preference("a", 0.2))
    with pytest.raises(ValueError, match="not turned pro"):
        slots.resolve_native_portfolio_slot(life, snapshot, choices, context=slots.USE_FROZEN_FINGERPRINT,
                                            policy_id=portfolio.POLICY)
    valid = _resolve(snapshot)
    monkeypatch.setattr(slots, "validate_native_decisions", lambda *a, **k: (valid.resolution, None))
    with pytest.raises(ValueError, match="eligibility"):
        _resolve(snapshot)


def test_close_reuse_requires_exact_origin_and_still_validates_scope_and_payload():
    first = _resolve(frozen(1))
    second = _resolve(frozen(2))
    position = first.resolution.slot.decision_position
    earlier = first.resolution.model_dump(mode="json")
    later = second.resolution.model_dump(mode="json")
    lookups = []

    def history(command):
        lookups.append(command)
        return SimpleNamespace(result={"entry": {"portfolio": "owned", "resolution": earlier}})

    rt = SimpleNamespace(run_id="run", branch_id="branch", signed=SimpleNamespace(receipts=()),
                         history_receipt=history)
    pilot = SimpleNamespace(fingerprint="owned")
    apps = first.portfolio.applications

    def read(close):
        return portfolio._application_evidence(rt, pilot, apps, portfolio_fingerprint="owned", main_close=close)

    reference = read(None)
    assert lookups == [portfolio.key(position[0], "decide", 1)]
    lookups.clear()
    assert read((position, earlier)) == reference
    assert not lookups
    # Another slot in this very week must fetch the original authenticated decision.
    assert read((second.resolution.slot.decision_position, later)) == reference
    assert lookups == [portfolio.key(position[0], "decide", 1)]
    for bad in (later, {**earlier, "validations": []}, None):
        with pytest.raises(G2IntegrityError, match="eligibility"):
            read((position, bad))
    rt.branch_id = "foreign"
    with pytest.raises(G2IntegrityError, match="eligibility"):
        read((position, earlier))
    rt.branch_id = "branch"
    rt.history_receipt = lambda _: SimpleNamespace(result={"entry": {"portfolio": "other", "resolution": earlier}})
    with pytest.raises(G2IntegrityError, match="eligibility") as error:
        read(None)
    assert "exact Saved history" in str(error.value.__cause__)


@pytest.mark.parametrize("foreign", [False, True])
def test_draw_rejects_writes_during_close_lookup(tmp_path, monkeypatch, foreign):
    _exercise_close_lookup(tmp_path, monkeypatch, foreign=foreign)


@pytest.mark.parametrize("damage", ["portfolio", "ranking", "edition"])
def test_draw_rejects_mismatched_saved_close_evidence(tmp_path, monkeypatch, damage):
    _exercise_close_lookup(tmp_path, monkeypatch, damage=damage)


def _exercise_close_lookup(tmp_path, monkeypatch, *, foreign=False, damage=None):
    from contextlib import closing

    from beta_engine.experiment_gen2.l5store import L5Store
    from beta_engine.experiment_gen2.ledger import G2ConflictError

    with (closing(L5Store(tmp_path / "source.db", create=True)) as store,
          closing(L5Store(store.path)) as other):
        rt = SimpleNamespace(store=store, run_id="run", branch_id="branch", pointer_id="branch",
                             head_id="rev", head_root="root", draft_version=0,
                             signed=SimpleNamespace(receipts=()))
        spec = SimpleNamespace(edition_id="a", decision_slots_per_week=2, initial_main_wild_cards=None,
                               source_event=lambda: None, dates=lambda: {"main_close": frozen().week})
        monkeypatch.setattr(portfolio, "_announced", lambda *_: True)
        monkeypatch.setattr(portfolio, "_snapshot", lambda *_: SimpleNamespace(fingerprint="ranking"))
        monkeypatch.setattr(portfolio.legacy, "_eligible", lambda *_: ())

        expected = portfolio.key(frozen().week.ordinal, "decide", 2)
        reads = []

        def history(command):
            reads.append(command)
            if damage is None:
                (other if foreign else store).put_blob("changed")
            owner = "foreign" if damage == "portfolio" else "owned"
            edition = "b" if damage == "edition" else "a"
            ranking = "changed" if damage == "ranking" else "ranking"
            return SimpleNamespace(result={"entry": {"portfolio": owner, "rankings": {edition: ranking}}})

        rt.history_receipt = history
        pilot = SimpleNamespace(editions=(spec,), fingerprint="owned")
        if damage is None:
            error, message = G2ConflictError, "history changed"
        elif damage == "portfolio":
            error, message = G2IntegrityError, "exact Saved history"
        else:
            error, message = G2IntegrityError, "frozen Main close ranking"
        with pytest.raises(error, match=message):
            portfolio._build_field(rt, pilot, spec, None, None, (), "draw", portfolio_fingerprint="owned")
        assert reads == [expected]
