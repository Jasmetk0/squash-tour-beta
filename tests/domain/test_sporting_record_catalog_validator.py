"""The C-level ``exact_catalog`` validator keeps the original acceptance contract.

``PlayerSportingRecord.exact_catalog`` runs once per decoded player record (tens
of thousands per Saved checkpoint decode). Its checks were vectorised; these
tests compare it with the original generator-based implementation on valid and
invalid attribute catalogs, including exact-type (bool) and range boundaries.
"""

import pytest
from pydantic import ValidationError

from beta_engine.domain.players.attribute_catalog import CANONICAL_PLAYER_ATTRIBUTES
from beta_engine.domain.players.sporting import PlayerSportingRecord

pytestmark = pytest.mark.pr_critical


def _original_accepts(attributes):
    names = [name for name, _ in attributes]
    if tuple(names) != CANONICAL_PLAYER_ATTRIBUTES:
        return False
    return not any(type(value) is not int or not 0 <= value <= 200 for _, value in attributes)


def _record(attributes):
    return PlayerSportingRecord(
        player_id="p-1", attributes=attributes, potential_ovr=100,
        potential_identity="identity", potential_provenance="provenance",
        development_timing="Standard", current_form=100, long_term_form_norm=100,
        match_sharpness=50, long_term_fatigue=50,
    )


def _catalog(value=100):
    return tuple((name, value) for name in CANONICAL_PLAYER_ATTRIBUTES)


def _mutated(index, value):
    pairs = list(_catalog())
    pairs[index] = (pairs[index][0], value)
    return tuple(pairs)


CASES = {
    "valid": _catalog(),
    "all-zero": _catalog(0),
    "all-200": _catalog(200),
    "first-below-range": _mutated(0, -1),
    "last-above-range": _mutated(-1, 201),
    "middle-above-range": _mutated(30, 1000),
    "one-bool-true": _mutated(5, True),
    "one-bool-false": _mutated(5, False),
    "swapped-order": tuple(reversed(_catalog())),
    "missing-last": _catalog()[:-1],
    "extra-attribute": (*_catalog(), ("extra", 1)),
    "renamed": ((("renamed", 10),) + _catalog()[1:]),
    "empty": (),
}


@pytest.mark.parametrize("name", sorted(CASES))
def test_validator_accepts_exactly_what_the_original_generator_accepted(name):
    attributes = CASES[name]
    if _original_accepts(attributes):
        assert _record(attributes).attributes == attributes
    else:
        with pytest.raises(ValidationError):
            _record(attributes)


@pytest.mark.parametrize("name,message", [
    ("swapped-order", "exactly the canonical 57 attributes"),
    ("renamed", "exactly the canonical 57 attributes"),
    ("empty", "exactly the canonical 57 attributes"),
    ("last-above-range", "integers from 0 through 200"),
    ("first-below-range", "integers from 0 through 200"),
])
def test_rejections_keep_their_original_reason(name, message):
    with pytest.raises(ValidationError, match=message):
        _record(CASES[name])


def test_non_integer_values_are_rejected_before_or_by_the_validator_as_before():
    # The frozen input models are strict: a float or string never reaches the
    # catalog validator; both implementations reject it identically.
    for value in (7.0, "7", None):
        with pytest.raises(ValidationError):
            _record(_mutated(3, value))
