"""[EXPERIMENT · DO NOT MERGE · PR #1991] Copy-cost arms on a fixture HEAD.

deepcopy vs structural_copy (src/.../structural_copy.py) vs pickle round trip,
GC paused as in the production request wrapper; asserts identical graphs.
"""

import sys as _s
from pathlib import Path as _P
_s.path.insert(0, str(_P(__file__).resolve().parents[1] / "src"))
from beta_engine.infrastructure.db.structural_copy import structural_copy  # noqa: E402


def graph_signature(value):
    """Deterministic walk: values, types, field-set contents and the aliasing structure."""
    from enum import Enum

    from pydantic import BaseModel
    out, seen, stack = [], {}, [value]
    while stack:
        item = stack.pop()
        kind = type(item)
        if kind in (str, int, float, bool, type(None), bytes) or isinstance(item, Enum):
            out.append(repr(item))
            continue
        if id(item) in seen:
            out.append(f"@{seen[id(item)]}")
            continue
        seen[id(item)] = len(seen)
        if isinstance(item, BaseModel):
            out.append(f"{kind.__qualname__}{sorted(item.__pydantic_fields_set__)}")
            stack.extend(reversed(list(item.__dict__.values())))
        elif kind in (tuple, list):
            out.append(f"{kind.__name__}{len(item)}")
            stack.extend(reversed(item))
        elif kind is dict:
            out.append(f"dict{sorted(map(repr, item))}")
            stack.extend(item[k] for k in sorted(item, key=repr, reverse=True))
        else:
            out.append(f"{kind.__qualname__}:{item!r}")
    return out


def main(argv=None):
    """Benchmark on the HEAD of a fixture: deepcopy vs structural copy vs pickle."""
    import json
    import os
    import pickle
    import sqlite3
    import sys
    import time
    from copy import deepcopy as plain_deepcopy

    from beta_engine.infrastructure.db import saved_v2_store as st
    from beta_engine.infrastructure.db.calendar_standalone_match_state import decode_prevalidated_calendar_sources

    path = (argv or sys.argv[1:])[0]
    connection = sqlite3.connect(f"file:{path}?mode=ro", uri=True)

    def fetch(run_id, digests):
        return dict(connection.execute(
            "SELECT digest, body FROM saved_revision_nodes WHERE run_id=? AND digest IN "
            "(SELECT value FROM json_each(?))", (run_id, json.dumps(list(digests)))).fetchall())
    stored = connection.execute(
        "SELECT payload_json FROM branch_saved_revisions ORDER BY sequence DESC LIMIT 1").fetchone()[0]
    root, chars = st.parse_envelope(stored, run_id="run")
    text = st.materialize(fetch, run_id="run", root=root, expected_chars=chars)
    value = decode_prevalidated_calendar_sources(json.loads(text), run_id="run", branch_id="branch")
    import gc
    gc.collect()
    gc.disable()  # as the production request wrapper (cyclic_gc.py) does
    from beta_engine.infrastructure.db import immutable_history

    rows = []
    for attempt in range(5):
        t = time.perf_counter(); a = plain_deepcopy(value); deep = time.perf_counter() - t
        t = time.perf_counter(); b = structural_copy(value, {}); structural = time.perf_counter() - t
        t = time.perf_counter(); c = pickle.loads(pickle.dumps(value, protocol=5)); pickled = time.perf_counter() - t
        assert a == value and b == value and c == value
        assert pickle.dumps(a) == pickle.dumps(b), "structural copy graph differs from deepcopy"
        row = {"attempt": attempt, "deepcopy": round(deep, 3), "structural": round(structural, 3),
               "pickle_roundtrip": round(pickled, 3)}
        # Proof-based sharing (arm H; with arm F the history models are frozen).
        # Attempt 0 proves every segment of a freshly decoded value; later attempts reuse the proofs.
        memo = {}
        t = time.perf_counter(); shared = immutable_history.seed_shared_segments(value, memo); seed = time.perf_counter() - t
        t = time.perf_counter(); d = structural_copy(value, memo); seeded = time.perf_counter() - t
        assert d == value and graph_signature(d) == graph_signature(a), "shared copy differs (values or aliasing)"
        row.update({"segments_shared": shared, "seed_proof": round(seed, 3), "seeded_structural": round(seeded, 3),
                    "seed_plus_copy": round(seed + seeded, 3)})
        rows.append(row)
    print(json.dumps({"logical_chars": chars, "frozen_history": os.environ.get("BETA_ENGINE_EXPERIMENT_FROZEN_HISTORY", ""),
                      "rows": rows}, indent=1))


if __name__ == "__main__":
    import sys as _sys
    from pathlib import Path as _Path
    _sys.path.insert(0, str(_Path(__file__).resolve().parents[1] / "src"))
    main()
