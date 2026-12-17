"""Exact policy and stored receipt bounds of the optional Admin inspection."""

from types import SimpleNamespace

import pytest

from beta_engine.experiment_gen2 import (
    native_entry_portfolio,
    native_saved_commitment_review,
)
from beta_engine.experiment_gen2.ledger import G2IntegrityError


def test_ordinary_portfolio_does_not_read_saved_cutoff_history(monkeypatch):
    class StubPortfolio(SimpleNamespace):
        pass

    monkeypatch.setattr(native_entry_portfolio, "EntryPortfolio", StubPortfolio)

    def never_read(*args):
        pytest.fail("Ordinary portfolio inspection opened cutoff history")

    monkeypatch.setattr(native_entry_portfolio, "receipt", never_read)
    # No signed state either: this gate has to run before inspecting the clock
    # or building a current Edition set, not just before returning selectors.
    runtime = SimpleNamespace(
        native_qmain=StubPortfolio(editions=[SimpleNamespace(availability_policy=None)]),
        pending=[], pointer_id="branch", branch_id="branch",
    )
    assert native_saved_commitment_review.inspection_capability(runtime, None, None) is None


def test_optional_cutoff_lookup_reads_once_and_validates_exact_owner(monkeypatch):
    calls = []
    cmd = "native-portfolio:decide:4:2"
    pilot = SimpleNamespace(fingerprint="owned")
    signed = SimpleNamespace(command_id=cmd, result={"entry": {"portfolio": "owned", "stage": "decide"}})

    def lookup(runtime, command):
        calls.append(command)
        return signed

    monkeypatch.setattr(native_entry_portfolio, "receipt", lookup)
    assert native_entry_portfolio._entry(None, pilot, cmd, allow_missing=True) == signed.result["entry"]
    assert calls == [cmd]
    signed.command_id = "other"
    with pytest.raises(G2IntegrityError, match="exact Saved history"):
        native_entry_portfolio._entry(None, pilot, cmd, allow_missing=True)
    signed.command_id = cmd
    signed.result["entry"]["portfolio"] = "foreign"
    with pytest.raises(G2IntegrityError, match="exact Saved history"):
        native_entry_portfolio._entry(None, pilot, cmd, allow_missing=True)
    signed = None
    assert native_entry_portfolio._entry(None, pilot, cmd, allow_missing=True) is None
    with pytest.raises(G2IntegrityError, match="exact Saved history"):
        native_entry_portfolio._entry(None, pilot, cmd)
