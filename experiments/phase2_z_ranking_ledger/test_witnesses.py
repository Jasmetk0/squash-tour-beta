"""Counterexamples found during the independent Z4 review."""
import sys

import pytest

from . import cases, inputs, reference
from .variants import resolve


@pytest.mark.parametrize("arm", ["batch", "heap", "ledger", "native"])
def test_damage_does_not_change_public_error_precedence(arm):
    z = cases._zero("a", "z", 2)
    damaged = cases._award("a", "ab").model_copy(update={"edition_id": 1})
    kw = dict(cases._input(), results=(cases._award("a", "aa"), damaged),
              disciplinary_zeros=(z, z))
    with pytest.raises(ValueError, match="Duplicate disciplinary zero identity"):
        inputs.stock(**kw)
    reference.check(resolve(arm), kw)


@pytest.mark.parametrize("summed", [True, False])
def test_unencodable_tip_is_still_a_valid_return_value(summed):
    limit = sys.get_int_max_str_digits()
    if not 640 <= limit <= 10000:
        pytest.skip("bounded Python integer text limit required")
    if summed:
        huge = 9 * 10 ** (limit - 1)
        kw = dict(cases._input(), results=(cases._award("a", "e", huge),
                                           cases._award("a", "f", huge)))
    else:
        kw = dict(cases._input(), players=(),
                  policy=inputs.Policy(policy_id="x", best_n=10 ** limit))
    expected = inputs.stock(**kw)
    ledger = resolve("ledger")
    actual = ledger(**kw)
    # Both canonical emissions fail. Compare the public models before emission.
    reference._typed(expected, actual, "$")
    for value in (expected, actual):
        with pytest.raises(ValueError, match="integer string conversion"):
            _ = value.fingerprint
    assert ledger.reason == "uncacheable-tip" and ledger._window is None
