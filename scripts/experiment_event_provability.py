"""[EXPERIMENT · DO NOT MERGE · PR #1991] Which whole checkpoint events are provably immutable?

Decodes the HEAD Saved checkpoint of a read-only fixture and reports, per event
type, how many events (and how many characters of their JSON) are provably
deeply immutable, plus the first blocking (class, field) of the others.
"""

from __future__ import annotations

import json
import sqlite3
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))


def first_blocker(value, depth=0):
    from enum import Enum

    from pydantic import BaseModel

    from beta_engine.infrastructure.db import immutable_history
    kind = type(value)
    if kind in (str, int, float, bool, type(None), bytes) or isinstance(value, Enum):
        return None
    if not isinstance(value, BaseModel) and immutable_history._immutable(value):
        return None
    if kind in (tuple, frozenset):
        for item in value:
            found = first_blocker(item, depth + 1)
            if found:
                return found
        return None
    if isinstance(value, BaseModel):
        if type(value).model_config.get("frozen") is not True:
            return f"{kind.__name__}:<not frozen>"
        if value.__pydantic_extra__ or getattr(value, "__pydantic_private__", None) is not None:
            return f"{kind.__name__}:<extra/private>"
        for name, item in value.__dict__.items():
            if type(item) in (list, dict, set):
                return f"{kind.__name__}.{name}:{type(item).__name__}"
            found = first_blocker(item, depth + 1)
            if found:
                return found
        return None
    return f"{kind.__name__}:<type>"


def main(path):
    import beta_engine  # noqa: F401  (applies opt-in arms from the environment)
    from beta_engine.infrastructure.db import saved_v2_store as st
    from beta_engine.infrastructure.db.calendar_sporting_checkpoint import parse_checkpoint_json
    from beta_engine.infrastructure.db.history_intern import provably_immutable

    connection = sqlite3.connect(f"file:{path}?mode=ro", uri=True)

    def fetch(run_id, digests):
        return dict(connection.execute(
            "SELECT digest, body FROM saved_revision_nodes WHERE run_id=? AND digest IN "
            "(SELECT value FROM json_each(?))", (run_id, json.dumps(list(digests)))).fetchall())

    stored = connection.execute(
        "SELECT payload_json FROM branch_saved_revisions ORDER BY sequence DESC LIMIT 1").fetchone()[0]
    root, chars = st.parse_envelope(stored, run_id="run")
    payload = json.loads(st.materialize(fetch, run_id="run", root=root, expected_chars=chars))
    body = payload["content"]["calendar_player_sporting_checkpoint"]["state"]
    checkpoint = parse_checkpoint_json(json.dumps(body))
    per_type, chars_ok, chars_all, blockers = Counter(), Counter(), Counter(), Counter()
    for raw, event in zip(body.get("events", []), checkpoint.events):
        name = type(event).__name__
        size = len(json.dumps(raw))
        chars_all[name] += size
        if provably_immutable(event):
            per_type[name + ":provable"] += 1
            chars_ok[name] += size
        else:
            per_type[name + ":blocked"] += 1
            blockers[first_blocker(event)] += 1
    print(json.dumps({"logical_chars": chars, "events": len(checkpoint.events),
                      "per_type": dict(per_type), "chars_provable": dict(chars_ok),
                      "chars_all": dict(chars_all), "blockers": blockers.most_common(20)}, indent=1))


if __name__ == "__main__":
    main(sys.argv[1])
