"""Measure existing Python/C++ serialization on authentic generated W33 Slot payloads."""
import argparse
import hashlib
import importlib.util
import json
import statistics
import time
from contextlib import closing
from pathlib import Path

from beta_engine.experiment_gen2.l5store import L5Store
from beta_engine.experiment_gen2.ledger import u_text

RUN = "run-99a5dd02fb80840d3743a320af03fea6"
BRANCH = "branch-99a5dd02fb80840d3743a320af03fea6"


def file_hash(path):
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


def measure(source, head, extension):
    if (source.name != "synthetic.sqlite" or source.is_symlink() or source.parent.is_symlink()
            or not source.parent.name.startswith(("gen2-native-year-", "generated-1000-resume-"))):
        raise ValueError("Choose only a generated synthetic diagnostic copy")
    source = source.resolve(strict=True)
    spec = importlib.util.spec_from_file_location("_g2_canonical", extension)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    assert (module.WRITER_API, module.PY_MINOR) == (1, 11)
    st = source.stat()
    original = file_hash(source)
    data, digests = [], []
    with closing(L5Store.inspection_reader(str(source), RUN, (st.st_dev, st.st_ino))) as store:
        assert store.authenticated_lineage(RUN, BRANCH)[0][0] == head
        chosen = store.db.execute("SELECT digest FROM l5_blobs ORDER BY length(body) DESC,digest LIMIT 180")
        for (digest,) in chosen.fetchall():
            text = store.get_blob(digest)
            model = json.loads(text)
            if not (isinstance(model, dict) and {"accepted", "authorities", "scheduled"} <= model.keys()
                    and model["accepted"]):
                continue
            native = module.encode(model)
            if native is None:
                continue
            assert native == text.encode() == u_text(model).encode(), digest
            digests.append(digest)
            data.append(model)
            if len(data) == 10:
                break
    assert len(data) >= 6
    legs = []
    for mode in ("python", "cpp", "cpp", "python", "cpp", "python", "python", "cpp"):
        encode = module.encode if mode == "cpp" else lambda value: u_text(value).encode()
        started, cpu = time.perf_counter(), time.process_time()
        for _ in range(3):
            packed = [encode(value) for value in data]
        cpu, elapsed = time.process_time() - cpu, time.perf_counter() - started
        assert [hashlib.sha256(value).hexdigest() for value in packed] == digests
        legs.append(dict(mode=mode, wall_s=elapsed, cpu_s=cpu, output_bytes=sum(map(len, packed)) * 3))
    assert file_hash(source) == original
    return dict(schema="generated-native-year-canonical-codec.v1", source_saved_head=head,
                blobs=len(data), record_sha256=digests, db_sha256=original,
                native_extension_sha256=file_hash(extension),
                cpu_median_s={mode: statistics.median(r["cpu_s"] for r in legs if r["mode"] == mode)
                              for mode in ("python", "cpp")}, legs=legs)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--generated-copy", type=Path, required=True)
    parser.add_argument("--saved-head", required=True)
    parser.add_argument("--locally-built-writer", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(measure(args.generated_copy, args.saved_head, args.locally_built_writer), indent=2))


if __name__ == "__main__":
    main()
