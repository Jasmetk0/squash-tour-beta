"""Independent contract and negative controls for the I1 ranking lab."""

from copy import deepcopy
from decimal import Decimal
from functools import partial

import pytest
from pydantic import ValidationError

from beta_engine.domain.players.calendar_native_ranking_bridge import (
    CalendarNativeRankingAdoptionProof, result_source_fingerprints,
)

from . import batch, cases, reference
from .ledger import Ledger


def _case(label):
    return next(kwargs for name, kwargs in cases.named() if name == label)


def test_pinned_corpus_and_independent_random_stream():
    arms = {"batch": batch.calculate, "heap": partial(batch.calculate, strategy="heap"),
            "rolling": Ledger()}
    summary = reference.run(arms, seeds=12)
    for result in summary["variants"].values():
        assert sum(result.values()) == len(list(cases.named())) + 3 * 14 + 12
        assert result["rejections"] > 20
    for seed in range(6):
        reference.compare(cases.fuzz(seed), cases.fuzz(seed))


@pytest.mark.parametrize(("label", "winner"), [
    ("sum", "b"), ("profile", "a"), ("age", "a"), ("age-padding", "a"),
    ("no-age-on-zero", "b"), ("prior-rank", "a"), ("prior-vs-new", "a"),
    ("token", "b"), ("compound", "a"),
])
def test_evidence_for_distinct_tie_breaks(label, winner):
    assert cases.stock(**_case(label)).rows[0].player_id == winner


@pytest.mark.parametrize("w", [1, 3, 52, 61, 137])
def test_rollover_extension_reorder_and_expired_receipts(w):
    args = _case(f"W{w}-rollover-extension")
    snapshot = cases.stock(**args)
    reference.compare(snapshot, cases.stock(**_case(f"W{w}-reordered")))
    assert snapshot.previous_fingerprint == args["previous"].fingerprint
    assert {r.edition_id for row in snapshot.rows for r in row.counted_results} == {
        "retained", "new"
    }
    old, *rest = args["results"]
    amended = (old.model_copy(update={"main_points": 999}), *rest)
    changed = cases.stock(**dict(args, results=amended))
    reference.compare(snapshot.rows, changed.rows)
    assert changed.input_fingerprint != snapshot.input_fingerprint
    assert result_source_fingerprints(args["results"]) != result_source_fingerprints(amended)


def test_full_proof_comparison_detects_content_change():
    # Synthetic proof object only. Real bridge ownership is exercised by engine runs.
    snapshot = cases.stock(**_case("unicode"))
    proof = CalendarNativeRankingAdoptionProof(
        run_id=snapshot.run_id, branch_id=snapshot.branch_id,
        lifecycle_replay_fingerprint="1" * 64, target_lifecycle_fingerprint="2" * 64,
        previous_ranking_fingerprint="3" * 64, calculated_ranking_fingerprint=snapshot.fingerprint,
        source_result_fingerprints=("4" * 64,), source_zero_fingerprints=(),
        eligible_player_ids=("é",), classified_player_ids=("é",),
        not_entered_player_ids=(), retired_player_ids=())
    pair = (snapshot, proof)
    reference.compare(pair, deepcopy(pair))
    assert b"\\u00e9" in reference.canonical(snapshot)
    assert "é".encode() in reference.canonical(proof)
    with pytest.raises(AssertionError, match="source_result_fingerprints"):
        reference.compare(pair, (snapshot, proof.model_copy(
            update={"source_result_fingerprints": ("5" * 64,)})))


@pytest.mark.parametrize("as_one", [True, 1.0, Decimal(1)])
def test_equivalent_number_with_other_type_cannot_pass(as_one):
    def mutant(**kwargs):
        snapshot = cases.stock(**kwargs)
        first, *rest = snapshot.rows
        bad = first.model_copy(update={"rank": as_one})
        assert first == bad
        return snapshot.model_copy(update={"rows": (bad, *rest)})

    with pytest.raises(AssertionError, match=r"\$\.rows\[0\]\.rank type"):
        reference.check(mutant, _case("sum"))


def test_order_error_and_input_mutation_are_witnessed():
    def reversed_rows(**kwargs):
        snapshot = cases.stock(**kwargs)
        return snapshot.model_copy(update={"rows": snapshot.rows[::-1]})

    def swapped_error(**kwargs):
        raise ValueError("Duplicate ranking tie-break token")

    def rewrite(**kwargs):
        snapshot = cases.stock(**kwargs)
        object.__setattr__(kwargs["results"][0], "main_points", 23)
        return snapshot

    with pytest.raises(AssertionError, match=r"\$\.rows\[0\]\.rank"):
        reference.check(reversed_rows, _case("token"))
    with pytest.raises(AssertionError, match="Duplicate ranking player identity"):
        reference.check(swapped_error, _case("duplicate-identity-first"))
    with pytest.raises(AssertionError, match=r"input\.results\[0\]\.main_points"):
        reference.check(rewrite, _case("sum"))


def test_zero_validity_and_duration_are_invalid_public_models():
    with pytest.raises(ValidationError):
        cases._award("a", "invalid", validity_weeks=0)
    with pytest.raises(ValidationError):
        cases._zero("a", "invalid", 0, duration=0)


@pytest.mark.filterwarnings("ignore:Pydantic serializer warnings")
@pytest.mark.parametrize("changed", [True, 1.0, Decimal(1), 2])
def test_same_object_transient_change_checked_before_return_to_a(changed):
    args = _case("compound")
    result = args["results"][0]
    # Keep the original value numerically identical to injected True/float/Decimal.
    result = result.model_copy(update={"main_points": 1})
    args = dict(args, results=(result, *args["results"][1:]))
    for fn in (Ledger(), batch.calculate):
        reference.check(fn, args)
        next_step = dict(args, previous=deepcopy(cases.stock(**args)), week=cases._week(7))
        try:
            object.__setattr__(result, "main_points", changed)
            reference.check(fn, next_step)
        finally:
            object.__setattr__(result, "main_points", 1)
        reference.check(fn, args)


def test_separate_instances_and_interruption():
    ledger = Ledger()
    args = _case("sum")
    reference.check(ledger, args)
    later = dict(args, previous=cases.stock(**args), week=cases._week(7))

    def cancel(*unused):
        raise KeyboardInterrupt

    ledger.fingerprint = cancel
    with pytest.raises(KeyboardInterrupt):
        reference.check(ledger, later)
    assert ledger._window is None
    ledger.fingerprint = batch.fingerprint
    reference.check(ledger, later)
    reference.check(Ledger(), later)
