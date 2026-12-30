"""Prove request-local reuse without weakening saved portfolio binding."""

from collections import Counter
from types import SimpleNamespace

import pytest

from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.experiment_gen2 import native_entry_portfolio as portfolio
from beta_engine.experiment_gen2.ledger import G2IntegrityError


def _case(monkeypatch, *, commitment=False):
    calendar = RunCalendar(start_year=2030, weeks_per_year=52, season_start_year_week=1, season_count=2)
    specs = tuple(
        portfolio.PortfolioEdition.model_validate_json(portfolio.u_text(entity.payload))
        for entity in portfolio.reviewed_package(calendar).entities
    )
    if commitment:
        specs = tuple(spec.model_copy(update={"availability_policy": portfolio.CONCRETE_AVAILABILITY}) for spec in specs)
    pilot = portfolio.EntryPortfolio(specs)
    actual_fingerprint = pilot.fingerprint
    calls, hashes, stored = Counter(), Counter(), {}
    week = specs[0].week.model_copy(update={"week": 3}) if commitment else specs[0].week

    def lookup(command_id):
        calls[command_id] += 1
        return stored.get(command_id)

    original = portfolio.EntryPortfolio.fingerprint.fget

    def fingerprint(instance):
        hashes["portfolio"] += 1
        return original(instance)

    monkeypatch.delenv("SQUASH_GEN2_HISTORY_ON_DEMAND", raising=False)  # counts every read
    monkeypatch.setattr(portfolio.EntryPortfolio, "fingerprint", property(fingerprint))
    monkeypatch.setattr(portfolio, "_announced", lambda *_: True)
    runtime = SimpleNamespace(
        native_qmain=pilot, signed=SimpleNamespace(week=week, receipts=()), history_receipt=lookup,
        history_receipt_row=lambda command: ("row", lookup(command)),
        iter_history_receipts=lambda ids: (SimpleNamespace(command_id=i, result=row.result)
                                           for i in ids if (row := lookup(i)) is not None))
    return runtime, specs, actual_fingerprint, stored, calls, hashes


def test_public_inspection_reads_each_draw_once_with_exact_public_shape(monkeypatch):
    runtime, specs, fingerprint, stored, calls, hashes = _case(monkeypatch)
    last_week, last_slot = max((spec.dates()["qualification_close"].ordinal, spec.decision_slots_per_week) for spec in specs)
    decision = portfolio.key(last_week, "decide", last_slot)
    a, b = [portfolio.key(spec.draw_week.ordinal, "draw", edition_id=spec.edition_id) for spec in specs]
    rows = [{
        "edition_id": spec.edition_id, "player_id": player, "origin": "main", "application_id": player,
        "priority": 1, "origin_position": [max(0, last_week-1), 1], "status": status,
    } for spec, player, status in (
        (specs[0], "p1", "confirmed"), (specs[0], "p2", "withdrawn"), (specs[1], "p3", "provisional"),
    )]
    stored[decision] = SimpleNamespace(result={"entry": {
        "portfolio": fingerprint, "week": last_week, "ordinal": last_slot,
        "portfolio_result": {
            "schema_version": "entry_portfolio_result.v1", "frozen_fingerprint": "1"*64,
            "preferences_fingerprint": "2"*64, "applications": rows, "changed": [], "attention": [],
        },
    }})
    stored[a] = SimpleNamespace(result={"entry": {"portfolio": fingerprint, "outcome": "drawn"}})
    expected = {
        "saved_slot": [last_week, last_slot],
        "edition_lists": [
            {"edition_id": specs[0].edition_id, "applications": [{"player_id": "p1", "origin": "main", "status": "confirmed"}],
             "draw_outcome": "drawn"},
            {"edition_id": specs[1].edition_id, "applications": [{"player_id": "p3", "origin": "main", "status": "provisional"}],
             "draw_outcome": None},
        ],
    }
    assert canonical_hash(portfolio.public_inspection(runtime)) == canonical_hash(expected)
    assert calls == {decision: 1, a: 1, b: 1}
    assert hashes == {"portfolio": 1}

    # A new read reauthenticates against this request's current receipt.
    # No cached successful branch, hence a corrupt or substituted row fails.
    for corrupt in ({"portfolio": "0"*64, "outcome": "drawn"}, ["not a receipt"]):
        stored[a] = SimpleNamespace(result={"entry": corrupt})
        with pytest.raises(G2IntegrityError, match="lacks exact Saved history"):
            portfolio.public_inspection(runtime)


def test_commitment_attention_reuses_the_checked_current_slot_receipt(monkeypatch):
    runtime, _, fingerprint, stored, calls, hashes = _case(monkeypatch, commitment=True)
    week = runtime.signed.week.ordinal
    first, second = [portfolio.key(week, "decide", slot) for slot in (1, 2)]
    warning = {"player_id": "p1", "reason": "potential_schedule_overlap"}
    stored[first] = SimpleNamespace(result={"entry": {"portfolio": fingerprint, "cutoff_attention": [warning]}})
    assert portfolio.admin_commitment_attention(runtime) == [warning]
    assert calls == {first: 1, second: 1}
    assert hashes == {"portfolio": 1}
    stored[second] = SimpleNamespace(result={"entry": {"portfolio": "a"*64, "cutoff_attention": [warning]}})
    with pytest.raises(G2IntegrityError, match="lacks exact Saved history"):
        portfolio.admin_commitment_attention(runtime)


def test_the_source_of_the_saved_views_covers_everything_they_read(monkeypatch):
    runtime, _, _, _, _, _ = _case(monkeypatch)
    decision = SimpleNamespace(command_id="native-portfolio:decide:3:1")
    slot = SimpleNamespace(command_id="global-match:1")
    base = {"week": runtime.signed.week, "transitions": ("announced",), "receipts": (decision, slot)}

    def source(root="archive", **changed):
        runtime.signed = SimpleNamespace(**{**base, **changed})
        runtime.closed = {"tour.receipts": SimpleNamespace(root=root)}
        return portfolio.saved_source(runtime)

    first = source()
    # Played matches of the same week do not change an Entry list.
    assert source(receipts=(decision, slot, SimpleNamespace(command_id="global-match:2"))) == first
    later = base["week"].model_copy(update={"week": base["week"].week + 1})
    drawn = SimpleNamespace(command_id="native-portfolio:draw:cup")
    for other in (source("restored"), source(week=later), source(transitions=("announced", "more")),
                  source(receipts=(decision, slot, drawn)), source(receipts=(SimpleNamespace(**vars(decision), n=1), slot))):
        assert other != first
