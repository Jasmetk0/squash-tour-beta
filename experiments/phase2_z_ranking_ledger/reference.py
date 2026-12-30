"""Independent differential oracle for calendar Official Ranking I1.

No candidate code is imported here. Fixed hashes pin the corpus and the reference,
but equivalence is checked using full objects, in the same step as each call.
"""
from __future__ import annotations

import hashlib
import json
from copy import deepcopy
from dataclasses import asdict, is_dataclass
from pathlib import Path
from reprlib import Repr

from pydantic import BaseModel

from beta_engine.domain.rankings.calendar_official import (
    CalendarOfficialRankingSnapshot as Snapshot,
    calculate_calendar_official_ranking as stock,
)

from . import cases

I1 = "836e2281ea38ac667b2d9be35febacff4c8d0d9d"
MANIFEST = Path(__file__).with_name("fixtures.json")


def canonical(model: BaseModel) -> bytes:
    """Snapshot fingerprint uses escaped ASCII. Bridge proof uses canonical UTF-8."""
    return json.dumps(model.model_dump(mode="json"), sort_keys=True,
                      separators=(",", ":"), ensure_ascii=isinstance(model, Snapshot)).encode()


_repr = Repr()
_repr.maxstring = 180
short = _repr.repr


def _difference(path, expected, actual):
    raise AssertionError(f"{path}: stock {short(expected)}, candidate {short(actual)}")


def _bytes(path, expected, actual):
    if expected != actual:
        offset = next((i for i, (a, b) in enumerate(zip(expected, actual)) if a != b),
                      min(len(expected), len(actual)))
        _difference(f"{path} byte {offset}", expected[offset:offset+20], actual[offset:offset+20])


def _typed(a, b, path):
    # Test the raw model first. JSON can erase distinctions like tuple/list,
    # and Python equality alone accepts True == 1 == 1.0.
    if type(a) is not type(b):
        _difference(path + " type", type(a), type(b))
    if isinstance(a, BaseModel):
        _typed(vars(a), vars(b), path)
    elif isinstance(a, dict):
        if a.keys() != b.keys():
            _difference(path + " keys", list(a), list(b))
        for key in a:
            _typed(a[key], b[key], f"{path}.{key}")
    elif isinstance(a, (list, tuple)):
        if len(a) != len(b):
            _difference(path + " length", len(a), len(b))
        for i, (x, y) in enumerate(zip(a, b)):
            _typed(x, y, f"{path}[{i}]")
    elif is_dataclass(a):
        _typed(asdict(a), asdict(b), path)
    elif a != b:
        _difference(path, a, b)


def _serialized(a, b, path):
    if isinstance(a, BaseModel):
        expected, actual = canonical(a), canonical(b)
        _bytes(path, expected, actual)
        if hasattr(type(a), "fingerprint"):
            _typed(a.fingerprint, b.fingerprint, path + ".fingerprint")
            _typed(hashlib.sha256(expected).hexdigest(), a.fingerprint,
                   path + ".stock_fingerprint")
    elif isinstance(a, (list, tuple)):
        for i, (x, y) in enumerate(zip(a, b)):
            _serialized(x, y, f"{path}[{i}]")
    elif isinstance(a, dict):
        for key in a:
            _serialized(a[key], b[key], f"{path}.{key}")


def compare(expected, actual):
    """Raise with the first differing field/index or byte. Also accepts (ranking, proof)."""
    _typed(expected, actual, "$")
    _serialized(expected, actual, "$")


def _call(fn, kwargs):
    try:
        return True, fn(**kwargs)
    except (ValueError, TypeError) as error:
        # Keep the error class and complete ordered public message, including
        # validation location. Never turn arbitrary harness failures into passes.
        return False, (type(error), str(error))


def _check(fn, kwargs):
    # Isolate I1 so a candidate mutating a referenced input cannot also change
    # the expected output. Give the candidate the actual caller's objects.
    prior = deepcopy(kwargs)
    accepted, expected = _call(stock, prior)
    returned, actual = _call(fn, kwargs)
    _typed(prior, kwargs, "input")
    if returned != accepted:
        _difference("return vs rejection", expected, actual)
    compare(expected, actual)
    return accepted


def check(fn, kwargs):
    """A matching stock rejection is a pass, like an exact snapshot."""
    _check(fn, kwargs)


def _plain(obj):
    if isinstance(obj, BaseModel):
        return vars(obj)
    if is_dataclass(obj):
        return asdict(obj)
    raise TypeError(type(obj))


def _pin(value):
    payload = json.dumps(value, default=_plain, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(payload.encode()).hexdigest()


def manifest():
    rows = {}
    for label, kwargs in cases.named():
        accepted, outcome = _call(stock, kwargs)
        if accepted:
            status, value = "snapshot", outcome.fingerprint
        else:
            error, message = outcome
            status, value = error.__name__, _pin([error.__module__, message])
        rows[label] = [_pin(kwargs), status, value]
    return {"schema": "phase2_z.fixtures.v1", "reference": I1, "synthetic": rows}


def _stream(seeds):
    yield from cases.named()
    for seed in range(seeds):
        yield f"seed-{seed}", cases.fuzz(seed)
    for seed in (0, 1, 5):
        for label, kwargs in cases.rolling(seed):
            yield f"rolling-{seed}-{label}", kwargs


def run(variants, seeds):
    """Verify fixture pins and then pass each stream to one variant instance in order."""
    if type(seeds) is not int or seeds < 0 or not variants:
        raise ValueError("Provide at least one variant and a nonnegative seed count")
    compare(json.loads(MANIFEST.read_text(encoding="utf-8")), manifest())
    stats = {}
    for name, fn in variants.items():
        counts = {"snapshots": 0, "rejections": 0}
        for label, kwargs in _stream(seeds):
            try:
                accepted = _check(fn, kwargs)
            except Exception as exc:
                raise AssertionError(f"{name}/{label}: {exc}") from exc
            counts["snapshots" if accepted else "rejections"] += 1
        stats[name] = counts
    return {"schema": "phase2_z.differential.v1", "reference": I1,
            "seed_count": seeds, "rolling_seeds": [0, 1, 5], "variants": stats}
