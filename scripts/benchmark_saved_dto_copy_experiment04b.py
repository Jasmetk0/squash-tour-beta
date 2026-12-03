"""04B experiment only: accelerate exact scalar field dictionaries during DTO deepcopy.

No production classes or global copy dispatch tables are changed persistently.
A and B decode identical authenticated fixture bytes in fresh processes.
"""
import argparse
from contextlib import nullcontext
import hashlib
import json
from pathlib import Path
import resource
import sys
import time
from unittest.mock import patch

SCALARS = (type(None), bool, int, float, str, bytes)


def scalar_field_copy(original, self, memo, hits=None):
    """Populate only deepcopy's memo for an exact, scalar-only field dict.

    The original model deepcopy still constructs the model, copies field set,
    extra/private data, and honors its ordinary isolation contract. Exact types
    exclude subclass hooks. Memoizing the distinct dict preserves aliasing.
    """
    fields = self.__dict__
    if (memo is not None and type(fields) is dict and id(fields) not in memo
            and all(type(k) is str and type(v) in SCALARS for k, v in fields.items())):
        memo[id(fields)] = fields.copy()
        # Match stdlib deepcopy's keep-alive guarantee for memoized objects.
        memo.setdefault(id(memo), []).append(fields)
        if hits is not None:
            hits[0] += 1
    return original(self, memo)


def check_contract(FrozenInput, BaseModel, deepcopy):
    class Leaf(FrozenInput):
        value: int

    class Nested(FrozenInput):
        value: list[int]

    leaf = Leaf(value=3)
    nested = Nested(value=[1, 2])
    original = FrozenInput.__deepcopy__
    hits = [0]
    graph = (leaf, leaf.__dict__, leaf, nested)
    with patch.object(FrozenInput, "__deepcopy__",
                      lambda self, memo=None: scalar_field_copy(original, self, memo, hits)):
        a, fields, again, b = deepcopy(graph)
        assert a == leaf and a is again and a is not leaf
        assert a.__dict__ is fields and fields is not leaf.__dict__
        assert a.__pydantic_fields_set__ is not leaf.__pydantic_fields_set__
        assert b.value is not nested.value
        a.__dict__["value"] = -1
        b.value.append(3)
        assert leaf.value == 3 and nested.value == [1, 2]
    assert hits == [1], hits
    assert FrozenInput.__deepcopy__ is original
    assert original is BaseModel.__deepcopy__


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--variant", choices=("a", "b"), required=True)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    sys.path[:0] = [str(root / "src"), str(root)]
    from copy import deepcopy
    from pydantic import BaseModel
    from beta_engine.domain.rankings.official import FrozenInput
    from beta_engine.domain.run_revisions import canonical_json
    from beta_engine.infrastructure.db.calendar_standalone_match_state import decode_prevalidated_calendar_sources
    from beta_engine.infrastructure.db.native_fork_source_projection import _copy_decoded_value
    check_contract(FrozenInput, BaseModel, deepcopy)
    raw = args.input.read_bytes()
    payload = json.loads(raw)
    assert canonical_json(payload).encode() == raw
    value = decode_prevalidated_calendar_sources(payload, run_id="run", branch_id="branch")
    assert len(value) == 3 and value[1] is not None and value[2] is not None
    def encoded(parts):
        return canonical_json([part.model_dump(mode="json") if part is not None else None
                               for part in parts]).encode()
    expected = encoded(value)
    # This is the ordinary existing attribute-hint warm-copy path.
    retained, hints = _copy_decoded_value(value)
    original = FrozenInput.__deepcopy__
    hits = [0]
    candidate = lambda self, memo=None: scalar_field_copy(original, self, memo, hits)
    context = lambda: patch.object(FrozenInput, "__deepcopy__", candidate) if args.variant == "b" else nullcontext()
    # Contract check and byte equality, outside timed region.
    with context():
        output, _ = _copy_decoded_value(retained, hints)
        assert encoded(output) == expected
        assert output[1] is not retained[1] and output[1].week is not retained[1].week
        output[1].week.__dict__["week"] = -1
        output[1].__dict__["branch_id"] = "mutated-experiment-copy"
        assert encoded(retained) == expected and encoded(value) == expected
        assert encoded(_copy_decoded_value(retained, hints)[0]) == expected
    del output
    hits[0] = 0
    measurements = []
    with context():
        for _ in range(7):
            w, c = time.perf_counter(), time.process_time()
            output, _ = _copy_decoded_value(retained, hints)
            measurements.append([time.perf_counter()-w, time.process_time()-c])
            assert encoded(output) == expected
            del output
    assert FrozenInput.__deepcopy__ is original
    if args.variant == "b":
        assert hits[0] > 0
    print(json.dumps({"variant": args.variant, "input_sha256": hashlib.sha256(raw).hexdigest(),
          "result_sha256": hashlib.sha256(expected).hexdigest(), "times_wall_cpu_s": measurements,
          "peak_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
          "scalar_dict_fast_paths": hits[0]}, sort_keys=True))


if __name__ == "__main__":
    main()
