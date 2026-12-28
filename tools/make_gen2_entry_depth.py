"""Generate disposable 72-player control windows for bench_gen2_entry_draw."""
import argparse
import sqlite3
from contextlib import closing
from copy import deepcopy
from pathlib import Path

from tools import bench_fax_v03_full_season as bench


def _document(clock):
    from beta_engine.domain.run_packages import CanonicalPackageDocument

    def at(week):
        return {"calendar": clock.to_metadata(), "season_index": 0, "week": week}

    raw = bench.native_entry_portfolio.reviewed_package(clock).model_dump(mode="json")
    rows = []
    for index in range(11):
        row = deepcopy(raw["entities"][0])
        week = 3 + 4 * index
        eid = f"synthetic-depth-{index:02}"
        row["source_entity_id"] = eid
        row["payload"].update(edition_id=eid, name=f"Depth {index}", entry_timing={"main_open": at(week)},
                              draw_week=at(week + 4), week=at(week + 6))
        row["payload"]["tuning"].update(baseline_bias=20, main_quality_target=0., qualification_quality_target=0.)
        rows.append(row)
    return CanonicalPackageDocument.model_validate({**raw, "entities": rows})


def generate(directory, *, through=42, entry_result_format=None):
    if through not in (6, 10, 22, 42):
        raise ValueError("Unknown control depth")
    directory.mkdir()
    bench.configure_benchmark_runtime()
    from beta_engine.application.calendar_global_slot_service import slot_inspection
    from beta_engine.experiment_gen2 import native_creation
    from beta_engine.experiment_gen2.l5store import L5Store
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime

    clock = bench.RunCalendar.fax_default(start_year=2030, season_count=2)
    db = directory / "source.sqlite"
    generation = bench.RunCalendarInitialPoolPreviewRequest(
        world_package_id="official_fax_world", target_pool_size=72, seed=2030001,
    )
    inputs = {"name": "Generated history depth", "clock": clock, "edition_package": _document(clock), "generation": generation}
    if entry_result_format is not None:
        inputs["entry_result_format"] = entry_result_format
    preview = native_creation.create(db, **inputs)
    created = native_creation.create(db, **inputs, confirmation=preview["preview_fingerprint"])
    run, branch = created["run_id"], created["branch_id"]
    with closing(L5Store(db, run_id=run)) as store, closing(L5Runtime.open(store, run, branch)) as rt:
        seq = 0

        def step(action, command, **kwargs):
            nonlocal seq
            seq += 1
            return bench._exec_and_save(rt, action, command, save_id=f"rev-{seq:06d}", timers={}, **kwargs)

        for ordinal in range(through + 1):
            week = rt.state.week
            if week.ordinal != ordinal:
                raise ValueError("Incomplete history prefix")
            if ordinal in (6, 22, 42) or (through == 10 and ordinal in (7, 10)):
                with closing(sqlite3.connect(directory / f"{ordinal}.sqlite")) as dest:
                    store.db.backup(dest)
                if ordinal == through:
                    break
            while due := bench.native_entry_portfolio.pending(rt):
                result = step("resolve-live-entry", due["command_id"], data=due["data"])
                if due["stage"] == "draw" and result["entry"]["outcome"] != "drawn":
                    raise ValueError("Control field failed to draw")
            while (slot := slot_inspection(rt.state, rt.cp)) and slot.get("remaining"):
                step("next-slot", f"slot-o{ordinal}-s{slot['number']}-{seq+1}")
            for row in rt.state.editions:
                if row.draw is not None and row.edition.week == week and not row.result_confirmed:
                    step("confirm-result", f"confirm-{row.edition.edition_id}", edition_id=row.edition.edition_id)
            step("transition", f"transition-o{ordinal}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--through", type=int, choices=(6, 10, 22, 42), default=42)
    parser.add_argument("--experimental-entry-result", choices=("entry_portfolio_result.v2",))
    args = parser.parse_args()
    generate(args.directory, through=args.through, entry_result_format=args.experimental_entry_result)
