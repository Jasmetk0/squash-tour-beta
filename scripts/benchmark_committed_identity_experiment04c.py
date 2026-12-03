"""04C: reuse exact canonical ASCII text owned by the successful Save handoff.

Experimental helper only. It accepts text ONLY from the Save coordinator's
already checked new row, never a caller-provided digest or arbitrary read.
The fixture test verifies this ownership boundary and the original cache key.
"""
import argparse
import hashlib
import json
from pathlib import Path
import resource
import sys
import time


def committed_text_identity(run_id, branch_id, text):
    if type(text) is not str or not text.isascii():
        raise ValueError("expected exact canonical ASCII Save text")
    return len(text), (run_id, branch_id, hashlib.sha256(text.encode("ascii")).digest())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--variant", choices=("a", "b"), required=True)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    sys.path[:0] = [str(root / "src"), str(root)]
    from beta_engine.domain.run_revisions import canonical_json
    from beta_engine.infrastructure.db.native_fork_source_projection import _value_identity

    raw = args.input.read_bytes()
    text = raw.decode("ascii")
    payload = json.loads(text)
    run_id = payload["run"]["run_id"]
    branch_id = payload["branch"]["branch_id"]
    assert canonical_json(payload) == text
    expected = _value_identity(run_id, branch_id, payload)
    assert committed_text_identity(run_id, branch_id, text) == expected
    # Cover canonical bytes that differ from ensure_ascii=False and Python ==.
    edge = {"text": "běh/漢😀\\n\\u0000", "value": [-0.0, True, 1, None]}
    assert committed_text_identity(run_id, branch_id, canonical_json(edge)) == _value_identity(run_id, branch_id, edge)
    assert committed_text_identity(run_id, branch_id, canonical_json({"x": -0.0})) != committed_text_identity(run_id, branch_id, canonical_json({"x": 0.0}))
    assert committed_text_identity(run_id, branch_id, canonical_json({"x": True})) != committed_text_identity(run_id, branch_id, canonical_json({"x": 1}))
    assert committed_text_identity("different", branch_id, text) != expected
    assert committed_text_identity(run_id, "different", text) != expected

    if args.variant == "a":
        operation = lambda: _value_identity(run_id, branch_id, payload)
    else:
        operation = lambda: committed_text_identity(run_id, branch_id, text)
    measurements = []
    for _ in range(11):
        w, c = time.perf_counter(), time.process_time()
        actual = operation()
        measurements.append([time.perf_counter()-w, time.process_time()-c])
        assert actual == expected
    print(json.dumps({"variant": args.variant, "payload_bytes": len(raw),
        "input_sha256": hashlib.sha256(raw).hexdigest(),
        "result": [expected[0], expected[1][0], expected[1][1], expected[1][2].hex()],
        "times_wall_cpu_s": measurements,
        "peak_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}, sort_keys=True))


if __name__ == "__main__":
    main()
