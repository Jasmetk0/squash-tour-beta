"""Observe repeated Tour Admin lifetimes on a private copy of a closed lab save.

New app and reader per activation, one interpreter and event loop. On two
branches, alternate the Saved pointers as in a managed switch. No HTTP, forced
collections between activations, cache resets, or changes to the Saved source.
"""

import argparse
import asyncio
import gc
import hashlib
import json
import os
import platform
import shutil
import tempfile
import weakref
from pathlib import Path

from tools import bench_gen2_recovery as recovery
from tools.audit_gen2_fax_saved_pilot import _closed_digest
from tools.compare_gen2_saved import _snapshot
from tools.gen2_benchmark_memory import current_rss_kib, peak_rss_kib
from tools.gen2_perf_lab.fax_window import _settings
from tools.gen2_portable_cold_probe import elapsed, sample


def _memory(refs):
    return {
        "rss_kib": current_rss_kib(),
        "peak_kib": peak_rss_kib(),
        "frozen": gc.get_freeze_count(),
        "live": {
            name: sum(ref() is not None for ref in values)
            for name, values in refs.items()
        },
    }


def _watch(refs, app, rt):
    for name, obj in (
        ("app", app),
        ("runtime", rt),
        ("store", rt.store),
        ("tour", rt.state),
        ("checkpoint", rt.cp),
        ("edition_history", app.state.edition_history),
    ):
        refs.setdefault(name, []).append(weakref.ref(obj))
    refs.setdefault("events", []).extend(weakref.ref(event) for event in rt.cp.events)


async def _activate(path, run_id, branch, expected, refs):
    from beta_engine.api.gen2_admin import create_gen2_admin_app

    start = sample()
    app = create_gen2_admin_app(path, run_id, branch)
    async with app.router.lifespan_context(app):
        rt = app.state.gen2
        opened = sample()
        if (
            rt.pending or rt.recovery or rt.run_id != run_id or rt.pointer_id != branch
            or (rt.head_id, rt.head_root) != expected
        ):
            raise ValueError("Expected the requested clean Saved position")
        endpoint = next(route.endpoint for route in app.routes if route.name == "inspect")
        before = sample()
        view = await endpoint()
        inspected = sample()
        if hasattr(view, "body"):
            view = json.loads(view.body)
        if (
            not view["saved"] or view["branch_id"] != branch
            or view["saved_head_revision_id"] != expected[0]
        ):
            raise ValueError("Unexpected Admin view")
        identity = recovery._identity(rt)
        native = rt._native_writer
        identity["writer"] = (
            None if native is None else {"models": native.models is not None, "verify": native.verify}
        )
        identity["inspection"] = recovery.bench.canonical_hash(view)
        identity["window_events"] = len(rt.cp.events)
        if identity["head"] != list(expected):
            raise ValueError("Saved position changed during inspection")
        _watch(refs, app, rt)
        observed = _memory(refs)
        leaving = sample()
    closed = sample()
    return identity, {
        "branch": branch,
        "open": elapsed(start, opened),
        "inspect": elapsed(before, inspected),
        "close": elapsed(leaving, closed),
        "with_checks": elapsed(start, closed),
        "before_close": observed,
    }


async def _series(path, run_id, heads, count, refs):
    order = sorted(heads)
    identities, results = {}, []
    for index in range(count):
        branch = order[index % len(order)]
        state, row = await _activate(path, run_id, branch, heads[branch], refs)
        if identities.setdefault(branch, state) != state:
            raise ValueError("Repeated Admin view changed")
        row["after_return"] = _memory(refs)
        results.append(row)
    return identities, results


def run(source: Path, count: int):
    if count < 2:
        raise ValueError("Use at least two Admin activations")
    if source.is_symlink():
        raise ValueError("Use a regular closed lab snapshot")
    source = source.resolve(strict=True)
    recovery.bench.configure_benchmark_runtime()
    import fastapi
    import starlette

    if not gc.isenabled():
        raise ValueError("Ordinary cyclic GC is required")
    with _snapshot(source) as (store, digest), tempfile.TemporaryDirectory() as work:
        path = Path(work).resolve() / "admin.sqlite"
        run_id = store.db.execute("SELECT value FROM l5_meta WHERE key='run_id'").fetchone()[0]
        heads = {
            branch: (revision, root)
            for branch, revision, root in store.db.execute(
                "SELECT branch_id, head_revision_id, head_root FROM l5_branches"
            )
        }
        if not 1 <= len(heads) <= 2 or store.db.execute("SELECT 1 FROM l5_drafts LIMIT 1").fetchone():
            raise ValueError("Expected one or two clean Tour branches")
        with source.open("rb") as src, path.open("xb") as dst:
            shutil.copyfileobj(src, dst, length=1024**2)
        if _closed_digest(path) != digest:
            raise ValueError("Private copy differs from the original")
        refs = {}
        start = sample()
        identities, rows = asyncio.run(_series(path, run_id, heads, count, refs))
        series = elapsed(start, sample())
        before = _memory(refs)
        start = sample()
        collected = gc.collect()
        collect = elapsed(start, sample())
        after = _memory(refs)
        # A committed access can change the auxiliary index. Report the exact
        # closed bytes; do not assume the private copy and input are identical.
        output = _closed_digest(path)
        writer = None
        if any(state["writer"] is not None for state in identities.values()):
            from beta_engine.experiment_gen2.native_module import native_module

            with Path(native_module().__file__).open("rb") as binary:
                writer = hashlib.file_digest(binary, "sha256").hexdigest()
    return {
        "schema": "gen2.perf.admin_cycles.v1",
        "source_sha256": digest,
        "output_sha256": output,
        "run_id": run_id,
        "identities": identities,
        "cycles": rows,
        "series": series,
        "before_gc": before,
        "gc": {**collect, "collected": collected},
        "after_gc": after,
        "environment": {
            "python": platform.python_version(),
            "fastapi": fastapi.__version__,
            "starlette": starlette.__version__,
            "settings": _settings(),
            "binary": writer,
            "affinity": sorted(os.sched_getaffinity(0)) if hasattr(os, "sched_getaffinity") else None,
            "hash_seed": os.environ.get("PYTHONHASHSEED"),
        },
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("--count", type=int, default=3)
    args = parser.parse_args()
    print(json.dumps(run(args.source, args.count), sort_keys=True))
