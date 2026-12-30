"""One checked frame per operation, including the full ordered logs.

Never infer equality of a prefix from a later equal state. A terminal seal is a
transport check, not an engine oracle or an authentication mechanism.
"""

import hashlib
import json
import math
from itertools import zip_longest

LIMIT = 32 * 1024 * 1024
MISSING = object()


def encode(obj):
    return json.dumps(
        obj, ensure_ascii=False, allow_nan=False, separators=(",", ":"), sort_keys=True
    ).encode()


def digest(obj):
    return hashlib.sha256(encode(obj)).hexdigest()


def unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate key")
        result[key] = value
    return result


def decode(raw):
    obj = json.loads(raw, object_pairs_hook=unique)
    if encode(obj) + b"\n" != raw:
        raise ValueError("not a canonical frame")
    return obj


class TraceLimit(Exception):
    """Stop before writing an observation larger than the leg's disk budget."""


class Trace:
    def __init__(self, path, case_hash, *, byte_limit=None):
        self.byte_limit = byte_limit
        self.path = path
        self.case_hash = case_hash
        self.sha = hashlib.sha256()
        self.count = 0

    def __enter__(self):
        self.file = self.path.open("xb")
        return self

    def add(self, operation, payload):
        if not isinstance(payload, dict) or not isinstance(operation, str):
            raise TypeError("expected an operation and an object")
        raw = encode([self.count, operation, payload]) + b"\n"
        if len(raw) > LIMIT:
            raise ValueError("frame exceeds v1 resource limit")
        # Reserve enough for the final seal. The supervisor separately checks
        # combined SQLite, journal, timing and trace bytes as the leg runs.
        if (
            self.byte_limit is not None
            and self.file.tell() + len(raw) + 1024 > self.byte_limit
        ):
            raise TraceLimit("trace budget exhausted before writing frame")
        self.file.write(raw)
        self.file.flush()
        self.sha.update(raw)
        self.count += 1

    def __exit__(self, exc, *_):
        with self.file:
            if exc is None:
                self.file.write(
                    encode(["Y1", self.case_hash, self.count, self.sha.hexdigest()])
                    + b"\n"
                )


def _read(file, operations):
    sha = hashlib.sha256()
    for i, op in enumerate(operations):
        raw = file.readline(LIMIT + 1)
        if not raw or len(raw) > LIMIT or not raw.endswith(b"\n"):
            raise ValueError(f"missing or oversized frame {i}")
        # Both streams are covered, even after finding a discrepancy.
        prefix = b"[" + str(i).encode() + b"," + encode(op) + b",{"
        if not raw.startswith(prefix) or not raw.endswith(b"}]\n"):
            raise ValueError(f"wrong checkpoint {i}")
        sha.update(raw)
        yield raw
    footer = decode(file.readline(1024))
    if (
        not isinstance(footer, list)
        or len(footer) != 4
        or footer[0] != "Y1"
        or type(footer[2]) is not int
        or footer[2:] != [len(operations), sha.hexdigest()]
        or file.read(1)
    ):
        raise ValueError("invalid or trailing seal")
    yield footer[1]


def sealed(path, case_hash, operations):
    """Check coverage and seal before considering a leg completed."""
    if not operations:
        return False
    try:
        with path.open("rb") as file:
            frames = _read(file, operations)
            for _ in operations:
                next(frames)
            return next(frames) == case_hash
    except (OSError, ValueError, TypeError, RecursionError, StopIteration):
        return False


# Prefer the observation that explains a changed downstream digest. Every
# field still participates in equality. The search order only selects the
# first explanation when a single command changes several fields at once.
_PRIORITY = (
    "owner",
    "request",
    "match_order",
    "matches",
    "seed",
    "result",
    "rally_log",
    "events",
    "rally_index",
    "rally_seed",
    "ranking",
    "players",
    "state",
)


def _priority(key):
    return (_PRIORITY.index(key) if key in _PRIORITY else len(_PRIORITY), key)


def _location(payload, path):
    parts = [key.replace("~1", "/").replace("~0", "~") for key in path.split("/")[1:]]
    if (
        len(parts) < 2
        or parts[0] != "matches"
        or not isinstance(payload.get("matches"), dict)
    ):
        return {}
    mid = parts[1]
    result = dict(match=mid)
    receipt = payload.get("receipt")
    if isinstance(receipt, dict) and isinstance(receipt.get("slot"), int):
        result["slot"] = receipt["slot"]
    if parts[2:5] == ["result", "rally_log", "events"] and len(parts) > 5:
        try:
            event = payload["matches"][mid]["result"]["rally_log"]["events"][
                int(parts[5])
            ]
            if isinstance(event, dict):
                for name in ("set_number", "rally_in_set", "rally_index"):
                    if type(event.get(name)) is int:
                        result[name] = event[name]
        except (KeyError, IndexError, TypeError, ValueError):
            pass
    return result


def _difference(a, b, path=""):
    if type(a) is type(b):
        if isinstance(a, dict):
            for key in sorted(a.keys() | b.keys(), key=_priority):
                loc = path + "/" + key.replace("~", "~0").replace("/", "~1")
                if key not in a or key not in b:
                    return loc, a.get(key, MISSING), b.get(key, MISSING)
                if delta := _difference(a[key], b[key], loc):
                    return delta
            return None
        if isinstance(a, list):
            missing = object()
            for i, (left, right) in enumerate(zip_longest(a, b, fillvalue=missing)):
                loc = f"{path}/{i}"
                if left is missing or right is missing:
                    return (
                        loc,
                        MISSING if left is missing else left,
                        MISSING if right is missing else right,
                    )
                if delta := _difference(left, right, loc):
                    return delta
            return None
        if a == b and (
            type(a) is not float or math.copysign(1, a) == math.copysign(1, b)
        ):
            return None
    return path, a, b


def _excerpt(obj):
    if obj is MISSING:
        return {"$absent": True}
    raw = encode(obj)
    if len(raw) <= 1024:
        return obj
    return {
        "bytes": len(raw),
        "sha256": hashlib.sha256(raw).hexdigest(),
        "prefix": raw[:256].decode(errors="replace"),
    }


def compare(a, b, case_hash, operations, *, eager=False):
    """Eager mode also parses every equal pair for independent cost measurement."""
    first = None
    compared = different = volume = 0
    try:
        if not operations:
            raise ValueError("empty plan")
        with a.open("rb") as left, b.open("rb") as right:
            streams = _read(left, operations), _read(right, operations)
            for i, op in enumerate(operations):
                raw_a, raw_b = map(next, streams)
                volume += len(raw_a) + len(raw_b)
                left_frame = decode(raw_a)
                right_frame = decode(raw_b) if eager or raw_a != raw_b else left_frame
                for frame in (left_frame, right_frame):
                    if len(frame) != 3 or not isinstance(frame[2], dict):
                        raise ValueError("invalid payload")
                if raw_a != raw_b:
                    different += 1
                    if first is None:
                        path, expected, actual = _difference(
                            left_frame[2], right_frame[2]
                        )
                        first = dict(
                            index=i,
                            operation=op,
                            path=path,
                            location=_location(left_frame[2], path),
                            missing="expected"
                            if expected is MISSING
                            else "actual"
                            if actual is MISSING
                            else None,
                            expected=_excerpt(expected),
                            actual=_excerpt(actual),
                        )
                compared += 1
            cases = list(map(next, streams))
        if cases != [case_hash, case_hash]:
            return dict(status="UNSUPPORTED", first=None, reason="different inputs")
    except (ValueError, StopIteration, RecursionError, TypeError) as error:
        return dict(
            status="INCONCLUSIVE", first=None, reason=str(error), compared=compared
        )
    except OSError as error:
        return dict(status="INFRA ERROR", first=None, reason=type(error).__name__)
    return dict(
        status="FAIL" if first else "PASS",
        first=first,
        compared=compared,
        differing_frames=different,
        compared_bytes=volume,
    )
