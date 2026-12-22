"""canonical_hash uses the step's writer, with the same bytes and failures as before."""

import hashlib
import json

import pytest

from beta_engine.domain.canonical_records import scoped_writer
from beta_engine.domain.run_packages import canonical_hash

VALUES = [
    None, True, 0, -1, 2**80, 1.0, -0.0, 1e300, float("inf"), "žluťoučký \u2028 \"x\" \\ \n", [], {},
    {"b": [1, 1.0, True, None], "a": {"ř": (1, 2), "é": []}, "": ""},
]


def plain(value):
    return hashlib.sha256(json.dumps(
        value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()).hexdigest()


@pytest.fixture(params=["absent", "declining", "active"])
def writer(request):
    calls = []

    def encode(value):
        calls.append(value)
        if request.param == "declining":
            return None
        return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()

    token = scoped_writer.set(None if request.param == "absent" else encode)
    yield request.param, calls
    scoped_writer.reset(token)


@pytest.mark.parametrize("value", VALUES, ids=repr)
def test_every_writer_state_gives_the_original_hash(writer, value):
    mode, calls = writer
    assert canonical_hash(value) == plain(value)
    assert len(calls) == (mode != "absent")


def test_unsupported_values_keep_their_error():
    with pytest.raises(TypeError):
        canonical_hash({"value": object()})
    with pytest.raises(UnicodeEncodeError):
        canonical_hash("\ud800")


def test_compiled_writer_agrees_with_the_original_hash():
    native = pytest.importorskip("beta_engine.experiment_gen2._g2_canonical")
    token = scoped_writer.set(native.encode)
    try:
        assert [canonical_hash(value) for value in VALUES] == [plain(value) for value in VALUES]
        with pytest.raises(TypeError):
            canonical_hash({"value": object()})
        with pytest.raises(UnicodeEncodeError):
            canonical_hash("\ud800")
    finally:
        scoped_writer.reset(token)
