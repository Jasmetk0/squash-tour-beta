"""Generate private capsules and independently verify reconstructed careers."""

import argparse
import json
from pathlib import Path

import capsule
import oracle


def verify(source, directory):
    directory.mkdir()
    digest = capsule.validate(source)
    controls = []
    candidates = []
    for mode in ("stock", "token", "base", "columns"):
        path = directory / (mode + ".ulab")
        record = capsule.pack(source, path, mode, verified=digest)
        rebuilt = directory / (mode + ".sqlite")
        capsule.unpack(path, rebuilt, record["sha256"])
        record["exact"] = oracle.compare(source, rebuilt)
        controls.append(record)
        if mode in ("token", "columns"):
            candidates.append(rebuilt)
    proof = oracle.verify_many(source, *candidates)
    return {
        "schema": "u.proof.v1",
        "source_sha256": digest,
        "source_bytes": source.stat().st_size,
        "controls": controls,
        "continuation": dict(zip(("token", "columns"), proof, strict=True)),
    }


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("source", type=Path)
    cli.add_argument("directory", type=Path)
    args = cli.parse_args()
    print(json.dumps(verify(args.source, args.directory), indent=2))
