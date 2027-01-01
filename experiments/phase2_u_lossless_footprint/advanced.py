"""Follow-up to the window probe. Keep the original three-way evidence separate."""

import json
import os
import sys
from contextlib import closing
from pathlib import Path

import capsule as c
import oracle
import variants


def prove(source, directory):
    directory.mkdir()
    sha = c.validate(source)
    mode = "wide"
    pack = directory / "wide.ulab"
    rebuilt = directory / "wide.sqlite"
    control = c.pack(source, pack, mode, verified=sha)
    c.unpack(pack, rebuilt, control["sha256"])
    exact = oracle.compare(source, rebuilt)
    c.check(exact["repacked"] == 0, "envelope mismatch")
    # Prove frame identity to the Python reference, including fallback decisions.
    os.environ.pop("U_NATIVE", None)
    os.environ.pop("U_ENCODER", None)
    with closing(c.connect(source)) as db, closing(c.connect(pack)) as test:
        for key in c.keys(db, "l5_blobs"):
            original = c.body(db, "l5_blobs", key)
            raw = c.account.decode(key, original)
            expected = original
            if len(raw) >= 256:
                frame = b"U" + variants.encode(mode, raw)
                if len(frame) < len(original) and c.zlib.compress(raw, 6) == original:
                    expected = frame
            c.check(
                c.body(test, "u_bodies", key) == expected
                and c.read(test, key, mode) == raw,
                "portable parity",
            )
    return {
        "schema": "u.advanced.v1",
        "source_sha256": sha,
        "controls": [control],
        "exact": exact,
        "continuation": oracle.verify(source, rebuilt),
    }


if __name__ == "__main__":
    print(json.dumps(prove(Path(sys.argv[1]), Path(sys.argv[2])), indent=2))
