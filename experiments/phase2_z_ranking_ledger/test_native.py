"""C++ encoder contract. Native-only tests must be reported as skipped without a build."""
import hashlib
import json
from types import SimpleNamespace
from unittest.mock import patch

import pytest

from . import batch, cases, inputs, native, reference

compiled = pytest.mark.skipif(not native.available(), reason="build the Z3 extension first")


def case():
    return dict(cases._input(), results=(cases._award("a", "cup"),))


def encoded(records, is_result=True):
    return native._backend.encode(records, is_result, inputs.Result if is_result else inputs.Player,
                                  inputs.Week)


def expected(raw):
    # Inspect the actual stock object immediately before its JSON/hash boundary.
    import beta_engine.domain.rankings.calendar_official as official
    with patch.object(official, "_hash", wraps=official._hash) as captured:
        inputs.stock(**raw)
        data, = captured.call_args.args
    return json.dumps(data, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode()


@pytest.mark.parametrize("backend", [None, SimpleNamespace(ABI=2), SimpleNamespace(
    ABI=True, PY_MINOR=native.sys.version_info.minor, CHUNK=512, CAPACITY=1 << 20, encode=bytes)])
def test_wrong_abi_or_missing_falls_back(monkeypatch, backend):
    monkeypatch.setattr(native, "_backend", backend)
    assert not native.available()
    reference.check(native.calculate, case())
    with pytest.raises(native.Declined):
        native.probe(batch.prepare(**case()))


@compiled
def test_multiple_chunks_all_bytes():
    raw = inputs.synthetic(n=513, per_season=1025, seasons=2)
    p = batch.prepare(**raw)
    data = expected(raw)
    assert native.proof_bytes(p) == data
    profile = native.probe(p)
    assert profile["proof_bytes"] == len(data)
    assert profile["chunks"] == 7
    assert profile["digest"] == hashlib.sha256(data).hexdigest()


@compiled
def test_unicode_escaping_and_order():
    raw = dict(cases.named())["unicode"]
    chars = "".join(map(chr, range(256))) + "\u2028\u2029\ud7ff\ue000\uffff\U00010000\U0010ffff"
    raw["results"] += (cases._award("🏆", chars),)
    assert native.proof_bytes(batch.prepare(**raw)) == expected(raw)
    reference.check(native.calculate, raw)


@compiled
def test_named_and_seeded():
    for _, raw in cases.named():
        reference.check(native.calculate, raw)
    for seed in range(40):
        reference.check(native.calculate, cases.fuzz(seed))


@compiled
def test_shapes_and_keys():
    row, = case()["results"]
    assert encoded([]) is None
    assert encoded((row,) * 513) is None
    assert encoded((row,), False) is None
    assert encoded((None,)) is None
    assert native._backend.encode((row,), 1, inputs.Result, inputs.Week) is None
    with pytest.raises(TypeError):
        native._backend.encode((row,))
    assert encoded((row.model_copy(update={"unknown": 1}),)) is None
    del vars(row)["validity_weeks"]
    assert encoded((row,)) is None
    vars(row)[1] = None
    assert encoded((row,)) is None


@compiled
def test_unsupported_values_and_byte_cap():
    row, = case()["results"]
    for field, value in (
        ("source_fingerprint", "\ud800"), ("source_fingerprint", "\udfff"),
        ("main_points", 2**63), ("main_points", -1), ("main_points", 1.0),
        ("main_points", True), ("ranked", 1), ("terminal_status", "other"),
        ("completed_week", row.completed_week.model_copy(update={"week": True})),
        ("validity_weeks", 0), ("edition_id", ""), ("main_points", 2**300),
    ):
        assert encoded((row.model_copy(update={field: value}),)) is None
    room = native._backend.CAPACITY - len(encoded((row,))) + len(row.edition_id)
    full = row.model_copy(update={"edition_id": "a" * room})
    assert len(encoded((full,))) == native._backend.CAPACITY
    assert encoded((full, row)) is None
    assert encoded((row.model_copy(update={"edition_id": "a" * (room + 1)}),)) is None


@compiled
def test_decline_discards_partial_hash():
    raw = inputs.synthetic(n=8, per_season=513)
    last = raw["results"][-1]
    raw["results"] = raw["results"][:-1] + (last.model_copy(update={"main_points": 2**63}),)
    p = batch.prepare(**raw)
    with pytest.raises(native.Declined):
        native.proof_bytes(p)
    assert native.fingerprint(p) == batch.fingerprint(p)
    with patch.object(native, "stock", wraps=inputs.stock) as fallback:
        reference.check(native.calculate, raw)
        assert fallback.call_count == 1


@compiled
def test_transient_mutation_and_wide_sum():
    raw = dict(cases.named())["sum-overflow"]
    value = raw["results"][0]
    prior = value.main_points
    p = batch.prepare(**raw)
    a = native.proof_bytes(p)
    assert a == expected(raw)
    for item in (True, 1.0):
        object.__setattr__(value, "main_points", item)
        with pytest.raises(native.Declined):
            native.proof_bytes(p)
    object.__setattr__(value, "main_points", 1)
    assert a != native.proof_bytes(p) == expected(raw)
    object.__setattr__(value, "main_points", prior)
    assert a == native.proof_bytes(p)
    assert native.calculate(**raw).rows[0].points == 2**63


@compiled
def test_wrong_scope_not_encoded():
    raw = dict(cases.named())["zero-branch_id"]
    with patch.object(native, "_strict", side_effect=AssertionError("foreign scope reached proof")):
        reference.check(native.calculate, raw)


@compiled
@pytest.mark.parametrize("error", [MemoryError, KeyboardInterrupt])
def test_abort_is_not_a_snapshot(monkeypatch, error):
    raw = case()
    encode = native._backend.encode

    def abort(rows, is_result, *types):
        if is_result:
            raise error
        return encode(rows, is_result, *types)

    with monkeypatch.context() as m:
        m.setattr(native._backend, "encode", abort)
        with pytest.raises(error):
            native.calculate(**raw)
    reference.check(native.calculate, raw)
