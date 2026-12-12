#!/usr/bin/env python
"""EXPERIMENT — DO NOT MERGE. Match-detail storage: A full / B compact lossless / C re-simulation.

For every Global Simulation Slot of HEAD's authenticated checkpoint history:

A  the stored canonical event text (complete MatchEngine records);
B  lossless compressions of the same bytes (zlib-6, zlib-9, lzma-6, zlib with a
   preset dictionary of the previous slot) — decoded and compared byte for byte;
C  a compact event: ``accepted`` reduced to the ordered match ids. Its complete
   form is RECONSTRUCTED by re-running production ``calculate_match`` (the
   MatchEngine with the frozen projections, health and seed the slot stores)
   for each id; the reconstructed canonical event text must equal the stored
   text byte for byte (every rally, timeline entry, stamina entry, statistic,
   effect and result).

C binds an ENGINE MANIFEST: sha256 of the source of every ``beta_engine``
module the reconstruction imports, plus the Python and pydantic versions. A
reader whose manifest differs refuses (fail closed). ``--archive DIR`` writes
the manifest's source bundle (content-addressed) so a later engine can
reconstruct with the archived one (``--reconstruct-with DIR`` runs C in a
child process whose import path starts at the extracted bundle).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import lzma
import os
import platform
import shutil
import subprocess
import sys
import time
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = [ROOT / "src"]  # the CURRENT engine source tree (``--src`` simulates a future engine)
CP_KEY = "calendar_player_sporting_checkpoint"


def _u(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def engine_manifest(src_root):
    """Exact code + runtime identity of the reconstruction closure."""
    import pydantic
    import pydantic_core

    files = {}
    for name, module in sorted(sys.modules.items()):
        path = getattr(module, "__file__", None)
        if not name.startswith("beta_engine") or not path:
            continue
        rel = os.path.relpath(path, src_root)
        if rel.startswith(".."):
            continue
        files[rel] = hashlib.sha256(Path(path).read_bytes()).hexdigest()
    runtime = {"python": platform.python_version(), "implementation": platform.python_implementation(),
               "pydantic": pydantic.VERSION, "pydantic_core": pydantic_core.__version__}
    fingerprint = hashlib.sha256(_u({"files": files, "runtime": runtime}).encode()).hexdigest()
    return {"fingerprint": fingerprint, "files": files, "runtime": runtime}


def head_slot_texts(store_path):
    if str(SRC[0]) not in sys.path:
        sys.path.insert(0, str(SRC[0]))
    from beta_engine.experiment_gen2.l2 import L2Store

    store = L2Store(store_path)
    rid, root = store.branch_head("run", "branch")
    part = store.read_header("run", rid, root)["components"]["content"][CP_KEY]["parts"][0]
    links, _ = store.walk_links("run", part["link"], part["length"], {})
    for index, link in enumerate(links):
        _, _, body = store.verify_entry("run", link, expected_seq=index + 1)
        if json.loads(body)["schema_version"].startswith("calendar_global_slot"):
            yield index, body


def compact_of(text):
    body = json.loads(text)
    body["accepted"] = [m["match_id"] for m in body["accepted"]]
    return _u(body)


def reconstruct(compact_text):
    """Complete canonical event text from the compact one (production MatchEngine)."""
    from beta_engine.domain.tournaments.calendar_global_slots import GlobalSlot, calculate_match

    body = json.loads(compact_text)
    ids = body.pop("accepted")
    slot = GlobalSlot.model_validate_json(_u({**body, "accepted": []}))
    items = {item.match_id: item for item in slot.scheduled}
    accepted = tuple(calculate_match(slot, items[mid]) for mid in ids)
    full = GlobalSlot.model_validate_json(slot.model_copy(update={"accepted": accepted}).model_dump_json())
    return _u(full.model_dump(mode="json"))


def run_c(texts, manifest_expected=None):
    from beta_engine.domain.tournaments.calendar_global_slots import global_replay_projection_scope

    out = {"slots": 0, "matches": 0, "seconds": 0.0, "mismatch": [], "compact_bytes": 0, "compact_zlib_bytes": 0}
    with global_replay_projection_scope():
        for index, text in texts:
            compact = compact_of(text)
            out["compact_bytes"] += len(compact.encode())
            out["compact_zlib_bytes"] += len(zlib.compress(compact.encode(), 9))
            started = time.perf_counter()
            rebuilt = reconstruct(compact)
            out["seconds"] += time.perf_counter() - started
            out["slots"] += 1
            out["matches"] += len(json.loads(text)["accepted"])
            if rebuilt != text:
                out["mismatch"].append(index)
    manifest = engine_manifest(SRC[0])
    out["manifest"] = manifest["fingerprint"]
    out["seconds"] = round(out["seconds"], 3)
    if manifest_expected is not None and manifest["fingerprint"] != manifest_expected:
        out["refused"] = "engine manifest differs"
    return out


def run_ab(texts):
    sizes = {"A_raw": 0, "B_zlib6": 0, "B_zlib9": 0, "B_lzma6": 0, "B_zlib9_dict_prev": 0}
    times = {k: 0.0 for k in sizes}
    previous, matches, lossless = b"", 0, True
    for _, text in texts:
        raw = text.encode()
        matches += len(json.loads(text)["accepted"])
        sizes["A_raw"] += len(raw)
        for key, pack, unpack in (
            ("B_zlib6", lambda b: zlib.compress(b, 6), zlib.decompress),
            ("B_zlib9", lambda b: zlib.compress(b, 9), zlib.decompress),
            ("B_lzma6", lambda b: lzma.compress(b, preset=6), lzma.decompress),
        ):
            packed = pack(raw)
            started = time.perf_counter()
            lossless &= unpack(packed) == raw
            times[key] += time.perf_counter() - started
            sizes[key] += len(packed)
        if previous:
            comp = zlib.compressobj(9, zdict=previous[-32768:])
            packed = comp.compress(raw) + comp.flush()
            started = time.perf_counter()
            dec = zlib.decompressobj(zdict=previous[-32768:])
            lossless &= dec.decompress(packed) + dec.flush() == raw
            times["B_zlib9_dict_prev"] += time.perf_counter() - started
        else:
            packed = zlib.compress(raw, 9)
        sizes["B_zlib9_dict_prev"] += len(packed)
        previous = raw
    return {"bytes": sizes, "per_match_bytes": {k: round(v / max(matches, 1)) for k, v in sizes.items()},
            "decode_seconds": {k: round(v, 3) for k, v in times.items()}, "matches": matches, "lossless": lossless}


def archive(manifest, dest):
    """Content-addressed source bundle of the manifest's files."""
    dest = Path(dest)
    for rel, digest in manifest["files"].items():
        target = dest / "src" / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        data = (SRC[0] / rel).read_bytes()
        if hashlib.sha256(data).hexdigest() != digest:
            raise SystemExit(f"{rel} changed since the manifest")
        target.write_bytes(data)
    (dest / "manifest.json").write_text(json.dumps(manifest, indent=1, sort_keys=True))
    size = sum(p.stat().st_size for p in (dest / "src").rglob("*.py"))
    packed = len(zlib.compress(b"".join((dest / "src" / r).read_bytes() for r in sorted(manifest["files"])), 9))
    return {"files": len(manifest["files"]), "bytes": size, "zlib9_bytes": packed}


def reconstruct_with_archive(bundle_dir, store, limit):
    """Variant C in a child process whose import path starts at an archived engine bundle."""
    bundle = Path(bundle_dir) / "src"
    env = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"}
    child = [sys.executable, "-c",
             "import sys,runpy; sys.path.insert(0, %r); sys.argv=%r; runpy.run_path(%r, run_name='__main__')"
             % (str(bundle.resolve()), [__file__, store, "--child", "--limit", str(limit)], __file__)]
    out = subprocess.run(child, env=env, capture_output=True, text=True)
    lines = [line for line in out.stdout.splitlines() if line.startswith("{")]
    return json.loads(lines[-1]) if lines else {"error": out.stderr[-600:]}


def child_main(texts):
    """Archived-engine child: the bundle's own manifest is the expected one."""
    expected = json.loads((Path(sys.path[0]).parent / "manifest.json").read_text())["fingerprint"]
    print(json.dumps(run_c(texts, manifest_expected=expected)))
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("store")
    parser.add_argument("--out")
    parser.add_argument("--limit", type=int, default=0, help="only the first N slots (0 = all)")
    parser.add_argument("--archive")
    parser.add_argument("--reconstruct-with", help="archived engine bundle directory (child process)")
    parser.add_argument("--src", help="engine source tree to use as the current engine")
    parser.add_argument("--expect-manifest", help="fail closed unless the current engine has this manifest")
    parser.add_argument("--child", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.src or args.child:
        SRC[0] = Path(sys.path[0] if args.child else args.src).resolve()
    texts = list(head_slot_texts(args.store))[:args.limit or None]
    if args.child:
        return child_main(texts)
    result = {"store": os.path.basename(args.store), "slots": len(texts), "AB": run_ab(texts),
              "C": run_c(texts, manifest_expected=args.expect_manifest)}
    manifest = engine_manifest(SRC[0])
    result["engine_manifest"] = {"fingerprint": manifest["fingerprint"], "files": len(manifest["files"]),
                                 "runtime": manifest["runtime"]}
    if args.archive:
        shutil.rmtree(args.archive, ignore_errors=True)
        result["archive"] = archive(manifest, args.archive)
    if args.reconstruct_with:
        result["C_archived_engine"] = reconstruct_with_archive(args.reconstruct_with, args.store, args.limit)
    text = json.dumps(result, indent=1, sort_keys=True)
    if args.out:
        Path(args.out).write_text(text)
    print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
