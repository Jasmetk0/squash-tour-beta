"""Command-local package hashes must not weaken authenticated Entry cutoffs."""
from types import SimpleNamespace as NS

import pytest

from beta_engine.experiment_gen2 import native_commitment_review, native_entry_portfolio as portfolio
from beta_engine.experiment_gen2.ledger import G2IntegrityError


def _setup(monkeypatch, *, foreign=False, wrong_position=False):
    def spec(eid, main, final):
        return NS(
            edition_id=eid, week=NS(ordinal=20), decision_slots_per_week=1,
            dates=lambda: {"main_close": NS(ordinal=main),
                           "final_commitment": NS(ordinal=final)},
            source_event=lambda: object(),
        )

    closing, historical = spec("closing", 10, 12), spec("historical", 8, 9)
    class Pilot:
        editions = (closing, historical)
        fingerprint_calls = 0

        @property
        def fingerprint(self):
            self.fingerprint_calls += 1
            return "exact-owned-portfolio"

    pilot = Pilot()
    proofs = {
        portfolio.key(8, "decide", 1): NS(result={"entry": {
            "portfolio": "foreign" if foreign else "exact-owned-portfolio",
            "main_cutoff": {"historical": {"position": [7 if wrong_position else 8, 1],
                                           "ranking": "ranking-historical", "selected_main": []}},
        }}),
        portfolio.key(9, "decide", 1): NS(result={"entry": {
            "portfolio": "exact-owned-portfolio",
            "final_commitment_fields": {"historical": {
                "position": [9, 1], "ranking": "ranking-historical",
                "selected_main": [], "selected_qualification": [],
            }},
        }}),
    }
    rt = NS(signed=NS(receipts=()), history_receipt=proofs.get)
    observed = []

    def evidence(*args, **kwargs):
        observed.append(kwargs["portfolio_fingerprint"])
        return ()

    monkeypatch.setattr(portfolio, "_snapshot", lambda rt, spec: NS(fingerprint=f"ranking-{spec.edition_id}"))
    monkeypatch.setattr(portfolio.legacy, "_eligible", lambda *args: ())
    monkeypatch.setattr(portfolio, "_application_evidence", evidence)
    monkeypatch.setattr(portfolio, "_ranking_authority", lambda *args: object())
    monkeypatch.setattr(portfolio, "_entry_schedule", lambda *args: object())
    monkeypatch.setattr(portfolio.native_qmain, "entry_capacity", lambda *args: object())
    monkeypatch.setattr(portfolio, "resolve_calendar_entry_field",
                        lambda *args, **kwargs: NS(direct_main_player_ids=("p",)))
    monkeypatch.setattr(native_commitment_review, "review_cutoffs",
                        lambda editions, apps, all_main, all_final, *args, **kwargs: {
                            "main": sorted(all_main), "final": sorted(all_final)})
    life = NS(week=NS(ordinal=10))
    return rt, pilot, life, observed


@pytest.mark.parametrize("already_bound", [False, True])
def test_review_cutoffs_reuses_only_current_package_hash(monkeypatch, already_bound):
    rt, pilot, life, observed = _setup(monkeypatch)
    bound = pilot.fingerprint if already_bound else None
    result = portfolio._review_cutoffs(
        rt, pilot, object(), life, (10, 1), (), object(), "command",
        portfolio_fingerprint=bound)
    assert pilot.fingerprint_calls == 1
    assert observed == ["exact-owned-portfolio"]
    assert result["main_cutoff"]["closing"]["selected_main"] == ["p"]
    assert result["cutoff_attention"] == {"main": ["closing", "historical"], "final": ["historical"]}


@pytest.mark.parametrize("foreign,wrong_position,message", [
    (True, False, "lacks exact Saved history"),
    (False, True, "exact authenticated Entry cutoff"),
])
def test_cached_package_fingerprint_still_rejects_bad_history(monkeypatch, foreign, wrong_position, message):
    rt, pilot, life, _ = _setup(monkeypatch, foreign=foreign, wrong_position=wrong_position)
    with pytest.raises(G2IntegrityError, match=message):
        portfolio._review_cutoffs(
            rt, pilot, object(), life, (10, 1), (), object(), "command",
            portfolio_fingerprint=pilot.fingerprint)
    assert pilot.fingerprint_calls == 1
