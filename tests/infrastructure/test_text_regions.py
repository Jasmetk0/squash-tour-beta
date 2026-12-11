"""Piecewise region comparison/hashing equals the one-shot expressions exactly."""

import hashlib
import random

import pytest

from beta_engine.infrastructure.db import text_regions
from beta_engine.infrastructure.db.text_regions import regions_equal, sha256_update_text

TEXTS = ["", "a", "plain ascii " * 300, "é日本🎾x" * 211, "🎾" * 5, '{"a":[1,2,3],"b":"\\u00e9"}' * 50]


@pytest.fixture(params=[1, 2, 3, 7, 64, 1 << 18])
def piece(request, monkeypatch):
    monkeypatch.setattr(text_regions, "PIECE_CHARACTERS", request.param)
    return request.param


@pytest.mark.parametrize("text", TEXTS)
def test_piecewise_digest_is_the_digest_of_the_encoded_slice(piece, text):
    rng = random.Random(len(text) * 31 + piece)
    bounds = {(0, len(text))} | {tuple(sorted((rng.randint(0, len(text)), rng.randint(0, len(text)))))
                                 for _ in range(20)}
    for start, end in bounds:
        digest = hashlib.sha256(b"prefix")
        sha256_update_text(digest, text, start, end)
        assert digest.hexdigest() == hashlib.sha256(b"prefix" + text[start:end].encode("utf-8")).hexdigest()


def test_piecewise_digest_raises_what_the_whole_encoding_raises(piece):
    text = "ok" * 10 + "\ud800" + "tail"
    with pytest.raises(UnicodeEncodeError):
        text.encode("utf-8")
    with pytest.raises(UnicodeEncodeError):
        sha256_update_text(hashlib.sha256(), text, 0, len(text))
    # A range that excludes the lone surrogate encodes like its slice does.
    digest = hashlib.sha256()
    sha256_update_text(digest, text, 0, 20)
    assert digest.hexdigest() == hashlib.sha256(text[:20].encode("utf-8")).hexdigest()


@pytest.mark.pr_critical
@pytest.mark.parametrize("text", TEXTS)
def test_region_equality_is_slice_equality_for_every_aligned_region(piece, text):
    rng = random.Random(len(text) * 17 + piece)
    other = list(text)
    if other:
        # Change one character so that some regions differ (also at the edges).
        index = rng.randrange(len(other))
        other[index] = "Z" if other[index] != "Z" else "Y"
    for candidate in (text, "".join(other), "x" + text, text + "x"):
        _assert_region_equality(rng, text, candidate)


def _assert_region_equality(rng, text, candidate):
    for _ in range(60):
        length = rng.randint(0, len(text))
        start = rng.randint(0, len(text) - length)
        other_start = rng.randint(0, len(candidate) - length)
        expected = text[start:start + length] == candidate[other_start:other_start + length]
        assert regions_equal(text, candidate, (start, other_start), length) == expected


def test_every_single_differing_position_is_detected(piece):
    text = "".join(chr(97 + i % 26) for i in range(700))
    for index in range(len(text)):
        changed = text[:index] + "#" + text[index + 1:]
        assert not regions_equal(text, changed, (0, 0), len(text))
        assert regions_equal(text, changed, (0, 0), index)
        assert regions_equal(text, changed, (index + 1, index + 1), len(text) - index - 1)
