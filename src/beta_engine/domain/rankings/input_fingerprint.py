"""Bound transient serialization memory for calendar ranking inputs."""
from __future__ import annotations

import hashlib
import json
from itertools import islice


def ranking_input_fingerprint(*, players, results, verified_zeros, run_calendar):
    """Hash precisely the existing canonical JSON, one bounded array batch at a time."""
    digest = hashlib.sha256()
    encode = json.JSONEncoder(sort_keys=True, separators=(",", ":")).encode
    arrays = {
        "players": sorted(players, key=lambda x: x.player_id),
        "results": sorted(results, key=lambda x: (x.edition_id, x.player_id)),
    }
    if verified_zeros:
        arrays["disciplinary_zeros"] = sorted(verified_zeros, key=lambda x: x.zero_id)
    digest.update(b"{")
    for index, key in enumerate(sorted((*arrays, "run_calendar"))):
        if index:
            digest.update(b",")
        digest.update(encode(key).encode())
        digest.update(b":")
        if key == "run_calendar":
            digest.update(encode(run_calendar).encode())
            continue
        digest.update(b"[")
        items = iter(arrays[key])
        first = True
        while batch := list(islice(items, 128)):
            if not first:
                digest.update(b",")
            first = False
            digest.update(encode([x.model_dump(mode="json") for x in batch])[1:-1].encode())
        digest.update(b"]")
    digest.update(b"}")
    return digest.hexdigest()
