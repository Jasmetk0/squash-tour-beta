"""Exact canonical hashes of successive prefixes of the native week array."""
import hashlib
import json
from typing import Any


def native_week_prefix_hashes(body: dict[str, Any]):
    """Yield the historical SHA-256 for each nonempty native_weeks prefix.

    This is only an encoding optimization, never a proof of source validity.
    The body must be the fresh JSON-mode dump of the native checkpoint.
    """
    weeks = body["native_weeks"]
    if not weeks:
        return
    encode = json.JSONEncoder(sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode
    if len(weeks) == 1:
        yield hashlib.sha256(encode(body).encode()).hexdigest()
        return
    digest = hashlib.sha256(b"{")
    keys = sorted(body)
    position = keys.index("native_weeks")
    for key in keys[:position]:
        digest.update(encode(key).encode() + b":")
        digest.update(encode(body[key]).encode())
        digest.update(b",")
    digest.update(encode("native_weeks").encode() + b":[")
    suffix = [b"]"]
    for key in keys[position + 1:]:
        suffix.append(b"," + encode(key).encode() + b":")
        suffix.append(encode(body[key]).encode())
    suffix.append(b"}")
    for index, week in enumerate(weeks):
        if index:
            digest.update(b",")
        digest.update(encode(week).encode())
        prefix = digest.copy()
        for chunk in suffix:
            prefix.update(chunk)
        yield prefix.hexdigest()
