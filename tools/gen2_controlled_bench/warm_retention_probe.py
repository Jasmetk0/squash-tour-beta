"""Read-only selected-container census on the pinned owned synthetic S2W18."""
import argparse
import asyncio
import gc
import hashlib
import itertools
import json
import os
import shutil
import sys
import time
from pathlib import Path
from tempfile import TemporaryDirectory

from .cold_saved_inspect import check_source, exact_checkpoint, get

RUN = "run-dd18cf34e1e004c245c66d8974c5223f"
BRANCH = "branch-dd18cf34e1e004c245c66d8974c5223f"
HEAD = "gen2-saved-f2cc95caa5a04f48b59956f33d57be0d"
ROOT = "ce025991db034ec98b59b8c2e6865bb0cde0a66cd09cf1d8517d166da4e5bea2"
SHA = "59b25b9a1ad0c119b66e05d92e8624ec72363261afbe94f1de36f63618fe1c61"
REVISIONS = 235
CAP = 4096
MIB = 1024 * 1024


def selected_size(values, member=lambda item: item):
    """Shallow known member sizes, summed with repetitions, never a deep heap total."""
    size = 0
    count = 0
    for item in itertools.islice(values, CAP):
        data = member(item)
        if type(data) in (str, bytes, dict, list, tuple):
            size += sys.getsizeof(data)
        count += 1
    return {"elements_sampled": count, "known_shallow_python_bytes": size}


def container(values, member):
    return {"total_elements": len(values), **selected_size(values.values(), member)}


def proc_fields(path, allow):
    try:
        with path.open() as stream:
            return {line.split(":", 1)[0]: int(line.split()[1]) for line in stream
                    if line.split(":", 1)[0] in allow}
    except (OSError, ValueError, IndexError):
        return {}


def measure(stage, runtime=None, edition=None):
    base = {
        "stage": stage,
        "status_linux_kib": proc_fields(Path("/proc/self/status"), {"VmRSS", "VmHWM", "RssAnon", "RssFile"}),
        "smaps_linux_kib": proc_fields(Path("/proc/self/smaps_rollup"), {"Pss", "Private_Dirty", "Private_Clean"}),
        "host_linux_kib": proc_fields(Path("/proc/meminfo"), {"MemAvailable"}),
        "gc_frozen_count": gc.get_freeze_count(),
    }
    if runtime is None:
        return base
    from beta_engine.experiment_gen2.l2 import HEALTH_KEY, LIFECYCLE_KEY

    from beta_engine.experiment_gen2.runtime_l5 import TOUR_SEQS

    projections = runtime._persist[0] if runtime._persist else {}
    components = runtime.payload["content"]
    return {
        **base,
        "typed_lifecycle_states": len(runtime._saved_life),
        "typed_health_states": len(runtime._saved_health),
        "json_lifecycle_states": selected_size(components[LIFECYCLE_KEY]["states"]),
        "json_health_states": selected_size(components[HEALTH_KEY]["states"]),
        "cp_events": len(runtime.cp.events),
        "cp_hash_chain": len(runtime.cp_hash.chain),
        "saved_same_checkpoint": runtime.saved is runtime.cp,
        "draft_pending": len(runtime.pending),
        "selected_tour_window_counts": {k: len(getattr(runtime.state, k)) for k in TOUR_SEQS},
        "match_memo_encoded": container(projections.get("result_match_json", {}), lambda t: t[1]),
        "digest_memo_encoded": container(runtime._digests, lambda t: t[2]),
        "pending_blobs": container(runtime.sink.pending, lambda text: text),
        "closed_edition_projected_json": container(edition.rows, lambda t: t[0]),
        "closed_ranking_groups": len(runtime._ranking_results),
    }


def emit(value):
    print(json.dumps(value, sort_keys=True), flush=True)


async def observe(copy):
    from beta_engine.api.gen2_admin import create_gen2_admin_app

    app = create_gen2_admin_app(copy, RUN, BRANCH)
    emit(measure("before_lifespan"))
    start = time.monotonic()
    async with app.router.lifespan_context(app):
        rt = app.state.gen2
        cache = app.state.edition_history
        if (rt.run_id, rt.pointer_id, rt.head_id, rt.head_root, bool(rt.pending)) != (RUN, BRANCH, HEAD, ROOT, False):
            raise ValueError("Expected exact clean native boot")
        emit({**measure("lifespan_ready", rt, cache), "seconds": time.monotonic() - start})
        start = time.monotonic()
        status, body = await get(app, f"/admin/runs/{RUN}/branches/{BRANCH}/calendar-tour")
        if status != 200:
            raise ValueError(f"Expected exact normal GET, got {status}")
        value = json.loads(body)
        if (value.get("run_id"), value.get("branch_id"), value.get("saved_head_revision_id"), value.get("saved")) != (
            RUN, BRANCH, HEAD, True
        ):
            raise ValueError("Normal GET differs from clean pinned native boot")
        week = value["state"]["week"]
        if (week["season_index"], week["week"]) != (1, 18) or rt.store.counters.blobs_written:
            raise ValueError("Expected read-only S2 W18")
        body_len = len(body)
        body_sha = hashlib.sha256(body).hexdigest()
        del value, body, week
        emit({**measure("full_get_released", rt, cache), "response_bytes": body_len,
              "response_sha256": body_sha, "verified_tour_fingerprint": rt.tour_fingerprint,
              "verified_checkpoint_fingerprint": rt.cp_fp, "seconds": time.monotonic() - start})
    del rt, cache, app
    emit(measure("lifespan_closed_refs_dropped"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--synthetic", type=Path, required=True)
    parser.add_argument("--tmp-dir", type=Path, required=True)
    args = parser.parse_args()
    from beta_engine.experiment_gen2.internal import configure_internal_runtime

    configure_internal_runtime()
    from beta_engine.experiment_gen2.inspection_budget import _available

    check_source(args.synthetic, SHA)
    source = args.synthetic.resolve(strict=True)
    memory = _available()
    stat = os.statvfs(args.tmp_dir)
    if (memory is None or memory < 4608 * MIB
            or stat.f_frsize * stat.f_bavail < 512 * MIB + source.stat().st_size):
        raise RuntimeError("Insufficient observable resources for one read-only probe")
    with TemporaryDirectory(prefix="owned-w18-census-", dir=args.tmp_dir) as tmp:
        copy = Path(tmp) / "career.sqlite"
        shutil.copyfile(source, copy)
        try:
            check_source(copy, SHA)
            if exact_checkpoint(copy, RUN, BRANCH, HEAD, ROOT) != REVISIONS:
                raise ValueError("Expected the exact pinned revision count")
            asyncio.run(observe(copy))
        finally:
            check_source(source, SHA)
            check_source(copy, SHA)
    emit({"stage": "copies_unchanged", "revisions": REVISIONS})


if __name__ == "__main__":
    main()
