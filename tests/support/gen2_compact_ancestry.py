"""Small native SQLite histories for the Portable Compact ancestry boundary."""

from contextlib import closing, contextmanager
from hashlib import sha256

import pytest

from beta_engine.core.numerics_v3 import VERSION as MATH
from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.players.sport_rng_v3 import VERSION
from beta_engine.experiment_gen2 import native_creation, portable
from tests.support.gen2_legacy_rng import L5Runtime, L5Store, audit, step


@contextmanager
def opened(path, run, base, pointer):
    with (
        closing(L5Store(path, run_id=run)) as store,
        closing(L5Runtime.open(store, run, base, pointer=pointer)) as rt,
    ):
        yield rt


def advance(rt, tag):
    step(rt, "transition", tag)
    rt.save("rev-" + tag)


def build(path, scenario, *, cohorts=False):
    """The five A cases plus a closed receipt and Restore to a played target."""
    inputs = {
        "name": "Compact control",
        "clock": RunCalendar(52, 1, 2030, 2),
        "generation": native_creation.RunCalendarInitialPoolPreviewRequest(
            world_package_id="official_fax_world", target_pool_size=24, seed=3136,
        ),
    }
    if cohorts:
        inputs.update(weekly_rng=VERSION, cohort_target=200, numerics=MATH)
    preview = native_creation.create(path, **inputs)
    owner = native_creation.create(path, confirmation=preview["preview_fingerprint"], **inputs)
    run, base = owner["run_id"], owner["branch_id"]
    pointer = "fork" if "fork" in scenario else base
    with opened(path, run, base, base) as rt:
        assert rt.world.weekly_rng == (VERSION if cohorts else "logical-week.v2")
        assert (rt.source is not None) == cohorts
        if scenario in ("ordinary", "late-fork", "restore", "restore-played"):
            advance(rt, "first")
        if pointer != base:
            rt.fork(pointer, "point")
        if scenario == "restore":
            rt.restore(owner["revision_id"], "restore-opening")
        if scenario == "restore-played":
            advance(rt, "second")
            rt.restore("rev-first", "restore-played")
    with opened(path, run, base, pointer) as rt:
        if scenario in ("early-fork", "restore", "closed-fork"):
            advance(rt, "second")
        if scenario == "closed-fork":
            advance(rt, "third")
            assert rt.windows["tour.receipts"].base == 1
        else:
            assert rt.windows["tour.receipts"].base == 0
    steps = {"unplayed": 0, "restore": 2, "restore-played": 2, "closed-fork": 2}.get(scenario, 1)
    return run, base, pointer, steps


def reject_compact(path, pointer):
    before = sha256(path.read_bytes()).digest()
    destination = path.parent / "refused.sqg2"
    for operation in (portable.preview_compact_snapshot, portable.export_compact_snapshot):
        options = {} if operation is portable.preview_compact_snapshot else {
            "destination": destination, "expected_branch_heads": {}, "expected_archive_digest": "0" * 64,
        }
        with pytest.raises(portable.PortableArchiveError, match="Full or Custom") as exc:
            operation(path, branch_id=pointer, **options)
        assert exc.value.code == "compact_snapshot_requires_saved_ancestry"
        assert not destination.exists()
        assert sha256(path.read_bytes()).digest() == before


def archive(path, pointer, mode):
    preview, export, options = {
        "compact": (portable.preview_compact_snapshot, portable.export_compact_snapshot, {"branch_id": pointer}),
        "full": (portable.preview_full_export, portable.export_full_archive, {}),
        "custom": (portable.preview_custom_export, portable.export_custom_archive, {"selected_branch_ids": [pointer]}),
    }[mode]
    proposal = preview(path, **options)
    receipt, raw = export(
        path, **options, expected_branch_heads=proposal["expected_branch_heads"],
        expected_archive_digest=proposal["archive_digest"],
    )
    assert receipt == proposal
    assert sha256(raw).hexdigest() == receipt["archive_digest"]
    assert portable.validate_archive_file(raw)["archive_digest"] == receipt["archive_digest"]
    return raw


def transfer(path, target, info, mode):
    run, base, pointer, steps = info
    before = sha256(path.read_bytes()).digest()
    original = audit(path, run, pointer, steps)["revisions"]
    raw = archive(path, pointer, mode)
    portable.import_standalone_archive(raw, target, expected_archive_digest=sha256(raw).hexdigest())
    retained = 0 if mode == "compact" else steps
    revisions = audit(target, run, pointer, retained)["revisions"]
    head = next(reversed(revisions))
    if mode == "compact":
        assert len(revisions) == 1 and revisions[head]["parent"] is None and head.startswith("compact-base-")
    else:
        assert revisions == original
    with opened(target, run, base, pointer) as rt:
        expected = original[next(reversed(original))]
        assert (rt.cp_fp, rt.tour_fingerprint) == (expected["checkpoint"], expected["tour"])
        advance(rt, "after-import")
    with opened(target, run, base, pointer) as rt:
        assert rt.head_id == "rev-after-import"
        result = rt.head_root
        rt.restore(head, "restored")
        assert (rt.cp_fp, rt.tour_fingerprint) == (expected["checkpoint"], expected["tour"])
        rt.fork("again", "fork-again")
    with opened(target, run, base, "again") as rt:
        advance(rt, "after-fork")
    audit(target, run, pointer, retained + 1)
    audit(target, run, "again", retained + 2)
    assert sha256(path.read_bytes()).digest() == before
    return result
