"""Read-only one-blob-at-a-time attribution of existing XZ preset 3 on generated W24."""

from __future__ import annotations

import argparse
import hashlib
import json
import lzma
import re
import resource
import sqlite3
import subprocess
import time
import zlib
from contextlib import closing
from dataclasses import asdict, dataclass
from pathlib import Path

from beta_engine.experiment_gen2.l5store import XZ_MAGIC, ClosedSeq, Counters, L5Store
from tools.gen2_controlled_bench.cold_saved_inspect import (
    check_source,
    exact_checkpoint,
)

SOURCE_SHA = "ef2e95e7ea3b310c46b670923d438aac4aa9fadd1a77cc9b576a0c1782a0acb2"
SOURCE_BYTES = 21_762_048
RUN = "run-38ef4174c84c9a72a780fe135639f833"
BRANCH = "branch-38ef4174c84c9a72a780fe135639f833"
HEAD = "gen2-saved-b0bd78d22b654e4c92ae17ba7e813da8"
SAVED_ROOT = "c3c41ba3502301203c3cf13ba66c9231a22fdea8bbeef77c893fd39d10bdc8cc"
REVISIONS = 157
LEDGER_TOTAL = 20_251_775
CODEC_BLOB = "b196a94fbf97a72281aec1b43e1ac2f9d4960a83"
CODEC_FILE = "src/beta_engine/experiment_gen2/l5store.py"
CANDIDATE_PRESET = 3
CATEGORIES = {"cp.events": (86, 15_621_398), "tour.receipts": (155, 2_963_300)}
SHA = re.compile(r"[a-f0-9]{64}")


def need(condition, reason):
    if not condition:
        raise ValueError(reason)


def check_checkout():
    import sys

    checkout = Path(__file__).resolve().parents[2]
    codec = checkout / CODEC_FILE
    imported = Path(sys.modules[L5Store.__module__].__file__).resolve()
    need(imported == codec, "Import the exact checkout L5 store, not an installed source")
    blob = subprocess.check_output(["git", "hash-object", CODEC_FILE], cwd=checkout, text=True, timeout=30)
    need(blob.strip() == CODEC_BLOB, "The existing L5 codec source has drifted")


def check_input(path):
    check_source(path, SOURCE_SHA)
    need(path.stat().st_size == SOURCE_BYTES, "Wrong synthetic SQLite size")
    need(exact_checkpoint(path, RUN, BRANCH, HEAD, SAVED_ROOT) == REVISIONS,
         "Wrong synthetic L5 revision count")


def closed_targets(store):
    header = store.read_header(RUN, HEAD, SAVED_ROOT)
    summary = store.get_json(header["summary"])
    need(header["branch_id"] == BRANCH, "Unexpected signed sporting branch")
    groups, lengths = {}, {}
    for family, expected in CATEGORIES.items():
        meta = summary["closed"][family]
        seq = ClosedSeq(family, meta["base"], meta["pages"], meta["tail"])
        seq.load(store)
        digests = sorted(set(seq.element_digests(store)))
        need(all(isinstance(digest, str) and SHA.fullmatch(digest) for digest in digests),
             "Invalid authenticated object digest")
        groups[family] = digests
        sizes = {}
        for digest in digests:
            row = store.db.execute("SELECT length(body) FROM l5_blobs WHERE digest=?", (digest,)).fetchone()
            need(row is not None and type(row[0]) is int and row[0] > 0, "Missing stored closed body")
            sizes[digest] = row[0]
        need((len(digests), sum(sizes.values())) == expected, "Closed-object attribution has drifted")
        lengths.update(sizes)
    total, = store.db.execute("SELECT sum(length(body)) FROM l5_blobs").fetchone()
    need(total == LEDGER_TOTAL, "Wrong physically stored blob total")
    return groups, lengths


@dataclass
class Totals:
    objects: int = 0
    existing_xz_objects: int = 0
    current_stored_bytes: int = 0
    candidate_stored_bytes: int = 0
    logical_uncompressed_bytes: int = 0
    profitable_replacements: int = 0
    stored_zlib_reproduced_byte_exact: int = 0
    current_auth_decode_cpu_ns: int = 0
    candidate_auth_decode_cpu_ns: int = 0
    candidate_auth_decode_verification_cpu_ns: int = 0
    current_zlib_reencode_cpu_ns: int = 0
    candidate_xz_encode_cpu_ns: int = 0

    def add(self, sample):
        for key, value in asdict(sample).items():
            setattr(self, key, getattr(self, key) + value)


def timed(func):
    start = time.process_time_ns()
    result = func()
    return result, time.process_time_ns() - start


def measure(store, digest, body, reverse):
    text, baseline_ns = timed(lambda: store._inflate(digest, body))
    raw = text.encode("utf-8")
    compressed = len(body)
    sample = Totals(objects=1, current_stored_bytes=compressed, candidate_stored_bytes=compressed,
                    logical_uncompressed_bytes=len(raw), current_auth_decode_cpu_ns=baseline_ns,
                    candidate_auth_decode_cpu_ns=baseline_ns)
    if body[:6] == XZ_MAGIC:
        sample.existing_xz_objects = 1
        return sample

    def baseline():
        # Existing L5 put_blob encoding. Compare directly to the real stored bytes.
        return zlib.compress(raw, 6) == body

    def candidate():
        # Exact L5Store.compact_cold candidate flags; never call its writer.
        return lzma.compress(raw, format=lzma.FORMAT_XZ, check=lzma.CHECK_NONE, preset=CANDIDATE_PRESET)

    if reverse:
        alternative, xz_ns = timed(candidate)
        equal, zlib_ns = timed(baseline)
    else:
        equal, zlib_ns = timed(baseline)
        alternative, xz_ns = timed(candidate)
    decoded, proposed_ns = timed(lambda: store._inflate(digest, alternative))
    need(decoded == text, "XZ must reproduce the exact canonical UTF-8 bytes")
    sample.stored_zlib_reproduced_byte_exact = int(equal)
    sample.current_zlib_reencode_cpu_ns = zlib_ns
    sample.candidate_xz_encode_cpu_ns = xz_ns
    sample.candidate_auth_decode_verification_cpu_ns = proposed_ns
    if len(alternative) < compressed:
        sample.candidate_stored_bytes = len(alternative)
        sample.candidate_auth_decode_cpu_ns = proposed_ns
        sample.profitable_replacements = 1
    return sample


def compare(store, groups, lengths):
    totals = {family: Totals() for family in (*groups, "unique_union")}
    sets = {family: set(digests) for family, digests in groups.items()}
    for index, digest in enumerate(sorted(lengths)):
        body = store._read_blob_body(digest)
        need(len(body) == lengths[digest], "Stored length changed during immutable scan")
        sample = measure(store, digest, body, reverse=index % 2)
        totals["unique_union"].add(sample)
        for family, digests in sets.items():
            if digest in digests:
                totals[family].add(sample)
    return {family: asdict(value) for family, value in totals.items()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--mode", choices=("input-only", "compare"), required=True)
    args = parser.parse_args()
    check_checkout()
    path = args.source.absolute()
    check_input(path)
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro&immutable=1", uri=True)) as db:
        db.execute("PRAGMA query_only=ON")
        store = object.__new__(L5Store)
        store.db, store.counters, store.run_id = db, Counters(), RUN
        store._require_format()
        groups, lengths = closed_targets(store)
        result = {
            "stage": "input-verified", "source_sha256": SOURCE_SHA, "source_bytes": SOURCE_BYTES,
            "saved_head": HEAD, "saved_root": SAVED_ROOT, "revisions": REVISIONS,
            "codec_git_blob": CODEC_BLOB, "candidate": "existing XZ CHECK_NONE preset 3",
            "selection": {family: {"objects": len(digests), "stored_bytes": sum(lengths[d] for d in digests)}
                          for family, digests in groups.items()},
            "unique_objects": len(lengths), "unique_stored_bytes": sum(lengths.values()),
            "unique_digest_roster_sha256": hashlib.sha256("\n".join(sorted(lengths)).encode()).hexdigest(),
        }
        if args.mode == "compare":
            start = time.perf_counter()
            result.update(stage="comparison-complete", measures=compare(store, groups, lengths),
                          comparison_wall_s=round(time.perf_counter() - start, 6),
                          process_peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                          zlib_runtime=zlib.ZLIB_RUNTIME_VERSION)
    check_input(path)
    print(json.dumps({**result, "source_unchanged": True, "sqlite_writes_or_copy": False}, sort_keys=True))


if __name__ == "__main__":
    main()
