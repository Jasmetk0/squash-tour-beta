"""Z3. Stream the complete I1 input proof through an optional lab-only encoder."""
from __future__ import annotations

from collections import Counter
import hashlib
import importlib.util
import json
from operator import attrgetter
from pathlib import Path
import sys
import sysconfig
from time import perf_counter_ns as now

from . import batch
from .inputs import Player, Result, Week, stock

_ROOT = Path(__file__).resolve().parent
_FIELDS = {
    Player: ("player_id", "retired", "tie_break_token", "tour_entry_week"),
    Week: ("season_index", "week"),
    Result: ("completed_week", "edition_id", "first_publication_week", "main_points",
             "player_id", "qualification_points", "ranked", "source_fingerprint",
             "terminal_status", "validity_weeks"),
}


class Declined(Exception):
    """No accelerated result. Discard all intermediate bytes."""


def _compatible(m):
    contract = {"ABI": 1, "PY_MINOR": sys.version_info.minor, "CHUNK": 512, "CAPACITY": 1 << 20}
    return callable(getattr(m, "encode", None)) and all(
        type(getattr(m, name, None)) is int and getattr(m, name) == expected
        for name, expected in contract.items()
    )


def _schema():
    for cls, fields in _FIELDS.items():
        decorators = cls.__pydantic_decorators__
        if (tuple(sorted(cls.model_fields)) != fields
                or cls.model_computed_fields or decorators.model_serializers
                or decorators.field_serializers or cls.model_config.get("json_encoders")
                or cls.model_config.get("extra") != "forbid"
                or any(f.exclude is not None or f.serialization_alias is not None
                       or f.exclude_if is not None for f in cls.model_fields.values())):
            return False
    return True


def _load():
    if (sys.platform != "win32" or sys.implementation.name != "cpython"
            or sys.version_info[:2] not in {(3, 11), (3, 12)}
            or sysconfig.get_platform() != "win-amd64" or hasattr(sys, "gettotalrefcount")):
        return None
    local = _ROOT / ".local"
    path = local / ("_zproof" + sysconfig.get_config_var("EXT_SUFFIX"))
    record = local / "build.json"
    try:
        if path.resolve() != path or record.resolve() != record:
            return None
        info = json.loads(record.read_bytes())
        if (type(info) is not dict or info.get("abi") != 1
                or info.get("python") != sys.version.split()[0]
                or info.get("source") != hashlib.sha256((_ROOT / "native.cpp").read_bytes()).hexdigest()
                or info.get("artifact") != hashlib.sha256(path.read_bytes()).hexdigest()):
            return None
        spec = importlib.util.spec_from_file_location("_zproof", path)
        m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(m)
        if _compatible(m):
            return m
    except (ImportError, OSError, ValueError, AttributeError):
        pass
    return None


_start = now()
_backend = _load()
LOAD_NS = now() - _start


def available():
    return _compatible(_backend) and _schema()


def _json(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=True, separators=(",", ":")).encode()


def _array(records, results, metrics):
    key = attrgetter("edition_id", "player_id") if results else attrgetter("player_id")
    cls = Result if results else Player
    if metrics is not None:
        start = now()
    ordered = sorted(records, key=key)
    if metrics is not None:
        metrics["marshal_ns"] += now() - start
    for i in range(0, len(ordered), _backend.CHUNK):
        if i:
            yield b","
        if metrics is not None:
            start = now()
        items = tuple(ordered[i:i + _backend.CHUNK])
        if metrics is not None:
            call = now()
        data = _backend.encode(items, results, cls, Week)
        if metrics is not None:
            end = now()
        if type(data) is not bytes or not 0 < len(data) <= _backend.CAPACITY:
            raise Declined("unsupported record or chunk")
        if metrics is not None:
            consumed = now()
            metrics["marshal_ns"] += call - start
            metrics["native_ns"] += end - call
            metrics["unmarshal_ns"] += consumed - end
            metrics["chunks"] += 1
        yield data


def _pieces(p, metrics=None):
    if not available() or type(p.results) is not tuple or type(p.players) is not tuple:
        raise Declined("unsupported backend, schema or container")
    yield b"{"
    if p.disciplinary_zeros:
        yield b'"disciplinary_zeros":['
        for i, zero in enumerate(sorted(p.disciplinary_zeros, key=attrgetter("zero_id"))):
            if i:
                yield b","
            yield _json(zero.model_dump(mode="json"))
        yield b"],"
    yield b'"players":['
    yield from _array(p.players, False, metrics)
    yield b'],"results":['
    yield from _array(p.results, True, metrics)
    yield b'],"run_calendar":'
    yield _json(p.run_calendar.to_metadata())
    yield b"}"


def _strict(p):
    digest = hashlib.sha256()
    for part in _pieces(p):
        digest.update(part)
    return digest.hexdigest()


def proof_bytes(p):
    """Strict test oracle input for bounded fixtures only. No fallback or reuse."""
    return b"".join(_pieces(p))


def fingerprint(p):
    try:
        return _strict(p)
    except Declined:
        return batch.fingerprint(p)


def calculate(**kwargs):
    if available():
        try:
            return batch.calculate(**kwargs, fingerprint=_strict)
        except Declined:
            pass
    return stock(**kwargs)


def probe(p):
    """Instrumented strict proof. A fallback is not a native measurement."""
    metrics = Counter(marshal_ns=0, native_ns=0, unmarshal_ns=0, chunks=0)
    start = now()
    digest = hashlib.sha256()
    for part in _pieces(p, metrics):
        t = now()
        digest.update(part)
        metrics["hash_ns"] += now() - t
        metrics["proof_bytes"] += len(part)
    result = digest.hexdigest()
    wall = now() - start
    other = wall - sum(x for k, x in metrics.items() if k.endswith("_ns"))
    return dict(metrics, digest=result, wall_ns=wall, other_ns=other, load_ns=LOAD_NS)
