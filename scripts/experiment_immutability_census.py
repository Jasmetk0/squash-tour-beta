"""[EXPERIMENT · DO NOT MERGE · PR #1991] Which types block a proof of immutable history?

Decodes the HEAD of a read-only fixture exactly as the cold read does and walks
the actual object graph. For every class it reports instances, whether it is a
frozen pydantic model, and the mutable fields actually present (list / dict /
set / non-frozen model). For every ledger segment (element of a model tuple
field) it records the FIRST blocking (class, field) so the types whose freezing
would unlock the most shared history are ranked by blocked segments.
"""

from __future__ import annotations

import json
import sqlite3
import sys
from collections import Counter, defaultdict
from enum import Enum
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from pydantic import BaseModel  # noqa: E402

_SCALARS = (str, int, float, bool, type(None), bytes)


def _blocker(value, seen):
    """First (class, field, kind) that makes ``value`` mutable, or None."""
    kind = type(value)
    if kind in _SCALARS or isinstance(value, Enum):
        return None
    if id(value) in seen:
        return seen[id(value)]
    seen[id(value)] = None
    result = None
    if kind is tuple or kind is frozenset:
        for item in value:
            result = _blocker(item, seen)
            if result:
                break
    elif isinstance(value, BaseModel):
        name = type(value).__name__
        if type(value).model_config.get("frozen") is not True:
            result = (name, "<model not frozen>", "model")
        else:
            for field, item in value.__dict__.items():
                if type(item) in (list, dict, set):
                    result = (name, field, type(item).__name__)
                    break
                inner = _blocker(item, seen)
                if inner:
                    result = inner
                    break
    else:
        result = (kind.__name__, "<container>", kind.__name__)
    seen[id(value)] = result
    return result


def main(path):
    from beta_engine.infrastructure.db import saved_v2_store as st
    from beta_engine.infrastructure.db.calendar_standalone_match_state import decode_prevalidated_calendar_sources

    connection = sqlite3.connect(f"file:{path}?mode=ro", uri=True)

    def fetch(run_id, digests):
        return dict(connection.execute(
            "SELECT digest, body FROM saved_revision_nodes WHERE run_id=? AND digest IN "
            "(SELECT value FROM json_each(?))", (run_id, json.dumps(list(digests)))).fetchall())

    stored = connection.execute(
        "SELECT payload_json FROM branch_saved_revisions ORDER BY sequence DESC LIMIT 1").fetchone()[0]
    root, chars = st.parse_envelope(stored, run_id="run")
    value = decode_prevalidated_calendar_sources(
        json.loads(st.materialize(fetch, run_id="run", root=root, expected_chars=chars)),
        run_id="run", branch_id="branch")

    classes = defaultdict(lambda: {"instances": 0, "frozen": None, "mutable_fields": Counter()})
    objects = Counter()
    stack, visited = [value], set()
    segments, blocked = 0, Counter()
    memo = {}
    while stack:
        item = stack.pop()
        if type(item) in _SCALARS or isinstance(item, Enum) or id(item) in visited:
            continue
        visited.add(id(item))
        objects[type(item).__name__] += 1
        if isinstance(item, BaseModel):
            info = classes[type(item).__module__ + "." + type(item).__name__]
            info["instances"] += 1
            info["frozen"] = type(item).model_config.get("frozen") is True
            for field, field_value in item.__dict__.items():
                if type(field_value) in (list, dict, set):
                    info["mutable_fields"][f"{field}:{type(field_value).__name__}"] += 1
                if type(field_value) is tuple:
                    for element in field_value:
                        if isinstance(element, BaseModel):
                            segments += 1
                            reason = _blocker(element, memo)
                            blocked[reason or ("<shareable>", "", "")] += 1
                stack.append(field_value)
        elif type(item) in (tuple, list, set, frozenset):
            stack.extend(item)
        elif type(item) is dict:
            stack.extend(item.values())
    report = {
        "fixture": str(path), "logical_chars": chars, "objects_total": sum(objects.values()),
        "objects_by_type": objects.most_common(25), "segments": segments,
        "segments_by_first_blocker": [[list(k), v] for k, v in blocked.most_common(30)],
        "non_frozen_or_mutable_classes": {
            name: {"instances": i["instances"], "frozen": i["frozen"],
                   "mutable_fields": dict(i["mutable_fields"].most_common())}
            for name, i in sorted(classes.items(), key=lambda kv: -kv[1]["instances"])
            if not i["frozen"] or i["mutable_fields"]},
    }
    print(json.dumps(report, indent=1))


if __name__ == "__main__":
    main(sys.argv[1])
