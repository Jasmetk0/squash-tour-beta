"""Small independent Compact counterexamples. Run with PYTHONPATH=src:. on each tree."""

import json
from contextlib import closing
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory

from beta_engine.experiment_gen2.internal import configure_internal_runtime

configure_internal_runtime()

from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.experiment_gen2 import native_creation, portable
from tests.support.gen2_legacy_rng import L5Runtime, L5Store, audit, step


def advance(rt, tag):
    step(rt, "transition", tag)
    rt.save("rev-" + tag)


def create(path):
    inputs = {
        "name": "Compact control", "clock": RunCalendar(52, 1, 2030, 2),
        "generation": native_creation.RunCalendarInitialPoolPreviewRequest(
            world_package_id="official_fax_world", target_pool_size=24, seed=3136,
        ),
    }
    preview = native_creation.create(path, **inputs)
    owner = native_creation.create(path, confirmation=preview["preview_fingerprint"], **inputs)
    return owner["run_id"], owner["branch_id"], owner["revision_id"]


def build(path, scenario):
    run, base, rid = create(path)
    pointer = "fork" if "fork" in scenario else base
    with closing(L5Store(path, run_id=run)) as store:
        with closing(L5Runtime.open(store, run, base)) as rt:
            assert rt.world.weekly_rng == "logical-week.v2" and rt.source is None
            if scenario != "unplayed" and scenario != "early-fork":
                advance(rt, "first")
            if pointer != base:
                rt.fork(pointer, "point")
            if scenario == "restore":
                rt.restore(rid, "restore-opening")
        with closing(L5Runtime.open(store, run, base, pointer=pointer)) as rt:
            if scenario in ("early-fork", "restore"):
                advance(rt, "second")
            fingerprints = rt.cp_fp, rt.tour_fingerprint
    count = {"unplayed": 0, "restore": 2}.get(scenario, 1)
    audit(path, run, pointer, count)
    return run, base, pointer, fingerprints


def probe(folder, scenario):
    source, target = folder / "test.sqlite", folder / "import.sqlite"
    run, base, pointer, expected = build(source, scenario)
    before = sha256(source.read_bytes()).digest()
    stage = "preview"
    try:
        proposal = portable.preview_compact_snapshot(source, branch_id=pointer)
        stage = "export"
        _, raw = portable.export_compact_snapshot(
            source, branch_id=pointer, expected_branch_heads=proposal["expected_branch_heads"],
            expected_archive_digest=proposal["archive_digest"],
        )
        stage = "validation"
        portable.validate_archive_file(raw)
        stage = "import"
        portable.import_standalone_archive(raw, target, expected_archive_digest=proposal["archive_digest"])
        stage = "open"
        audit(target, run, pointer, 0)
        with (closing(L5Store(target, run_id=run)) as store,
              closing(L5Runtime.open(store, run, base, pointer=pointer)) as rt):
            assert (rt.cp_fp, rt.tour_fingerprint) == expected
            stage = "continue"
            advance(rt, "after-compact")
        stage = "reopen"
        with (closing(L5Store(target, run_id=run)) as store,
              closing(L5Runtime.open(store, run, base, pointer=pointer)) as rt):
            assert rt.head_id == "rev-after-compact"
        stage = "replay"
        audit(target, run, pointer, 1)
    except (ValueError, RuntimeError) as error:
        return {"case": scenario, "stage": stage, "error": str(error), "code": getattr(error, "code", None)}
    finally:
        assert sha256(source.read_bytes()).digest() == before
    return {"case": scenario, "stage": "pass"}


def main():
    failed = False
    for scenario in ("ordinary", "late-fork", "early-fork", "restore", "unplayed"):
        with TemporaryDirectory() as temp:
            result = probe(Path(temp), scenario)
            print(json.dumps(result), flush=True)
            failed |= result["stage"] != "pass" and not (
                result["stage"] in ("preview", "export")
                and result.get("code") == "compact_snapshot_requires_saved_ancestry"
                and scenario in ("early-fork", "restore", "unplayed")
            )
    return int(failed)


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions required")
    raise SystemExit(main())
