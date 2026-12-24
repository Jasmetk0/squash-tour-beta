"""The older ASCII fingerprints and stored texts are the same with and without the compiled writer."""

import hashlib
import json
from types import SimpleNamespace

import pytest
from pydantic import BaseModel

from beta_engine.domain.canonical_records import ascii_hash, ascii_model_hash, scoped_writer
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.experiment_gen2.ledger import u_text
from beta_engine.experiment_gen2.native_encoding import active_writer, configured_writer

# Only the forms that need no compiled extension may be critical: critical tests never skip.
WRITERS = [pytest.param("off", marks=pytest.mark.pr_critical), "native"]

VALUES = (
    {}, [], None, 1, -0.0, 1e-7, 1e22, 5e-324, float("nan"), float("inf"), 2**80, "", "plain", 'quote " \\ /',
    "\x7f", "\x1f\n\t", "Hráč", "😀", "\u2028", {"b": 1, "a": [True, {"č": "x"}]}, {"\x7f": 1}, {1: "a", 2: "b"},
    [{"id": index, "name": f"Player {index}", "rate": index / 7} for index in range(50)],
)


class Row(BaseModel):
    name: str
    values: tuple[float, ...] = ()


@pytest.fixture(params=WRITERS)
def writer(request, monkeypatch):
    if request.param == "off":
        yield None
        return
    monkeypatch.setenv("G2_CPP_CANONICAL", "verify")
    try:
        made = configured_writer(SimpleNamespace(serial_encoding_stats={}))
    except (ImportError, RuntimeError):
        made = None
    if made is None:
        pytest.skip("needs the compiled extension")
    with active_writer(made):
        yield made


def _ascii(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def test_values_and_models_keep_their_hash_and_text(writer):
    for value in VALUES:
        assert ascii_hash(value) == _ascii(value)
        assert u_text(value) == json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    for name in ("Player", "Hráč", "\x7f", "a\"b"):
        row = Row(name=name, values=(0.1, -0.0, 3.0))
        assert ascii_model_hash(row) == _ascii(row.model_dump(mode="json"))


def test_a_lone_surrogate_still_has_a_text_and_an_ascii_hash(writer):
    assert ascii_hash("\ud800") == _ascii("\ud800") and u_text("\ud800") == '"\ud800"'


def test_the_match_anchor_is_the_hash_of_one_object(writer):
    from beta_engine.domain.players.calendar_continuation_match import continuation_anchor

    row, other = Row(name="Hráč", values=(-0.0, 1e-7)), Row(name="other")
    plain = {"run_id": "r", "branch_id": "b", "sequence": 3, "request_fingerprint": "q", "source_saved_head": "h",
             "source_checkpoint_fingerprint": "c", "seed": 2**70, "source_health_fingerprint": None}
    models = {"week": row, "projection_policy": other, "state_policy": row}
    for version, health in (("v1", None), ("v2", other), ("v3", row)):
        value = SimpleNamespace(**plain, **models, input_context=other, canonical_projections=(row, other),
                                effective_health=health, schema_version=f"calendar_continuation_match.{version}")
        body = {**plain, **{name: model.model_dump(mode="json") for name, model in models.items()},
                "schema_version": f"calendar_continuation_match_anchor.{'v1' if version == 'v1' else 'v2'}",
                "context": other.model_dump(mode="json"),
                "canonical_projections": [row.model_dump(mode="json"), other.model_dump(mode="json")],
                "effective_health": health and health.model_dump(mode="json")}
        assert continuation_anchor(value) == canonical_hash(body) == hashlib.sha256(json.dumps(
            body, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()).hexdigest()


def test_the_compiled_writer_is_used(monkeypatch):
    seen = []
    token = scoped_writer.set(lambda value: seen.append(value) or b'"given"')
    try:
        assert ascii_hash("x") == hashlib.sha256(b'"given"').hexdigest() and u_text("x") == '"given"'
    finally:
        scoped_writer.reset(token)
    assert seen == ["x", "x"]
