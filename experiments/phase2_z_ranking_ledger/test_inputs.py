import json

import pytest
from pydantic import ValidationError

from . import inputs, reference
from .__main__ import check_engine
from .variants import resolve


def test_clock_and_contract_pin():
    check_engine()
    raw = inputs.synthetic(16, 5, 23)
    earlier, later = inputs.consecutive(raw)
    reference.compare(inputs.unpack(inputs.pack(later)), later)
    tip = resolve("stock")(**earlier)
    assert tip.fingerprint == later["previous"].fingerprint
    for name in ("batch", "heap", "ledger"):
        fn = resolve(name)
        reference.check(fn, earlier)
        reference.check(fn, later)


def test_wrong_type_and_unknown_version():
    body = json.loads(inputs.pack(inputs.synthetic(8, 1, 4)))
    for key, value in (("schema_version", "other"), ("week", {"week": True, "season_index": 0})):
        with pytest.raises(ValidationError):
            inputs.unpack(json.dumps({**body, key: value}))
    with pytest.raises(ValueError):
        resolve("other")
