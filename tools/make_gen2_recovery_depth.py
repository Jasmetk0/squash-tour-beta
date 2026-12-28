"""Generate offline native Saved careers with a repeated, controlled Finals schedule."""

import argparse
import sqlite3
from contextlib import closing
from copy import deepcopy
from pathlib import Path

from tools import bench_fax_v03_full_season as bench


def _document(clock):
    from beta_engine.domain.run_packages import CanonicalPackageDocument
    from tests.experiment_gen2.test_native_finals_reservation import synthetic_document

    raw = synthetic_document(clock, chronological=True).model_dump(mode="json")
    rows = []
    for season in range(clock.season_count):
        for template in raw["entities"]:
            row = deepcopy(template)
            payload = row["payload"]
            row["source_entity_id"] = payload["edition_id"] = (
                f"{payload['edition_id']}-s{season}"
            )
            for field in ("announcement_week", "week", "draw_week", "cutoff_week"):
                if field in payload:
                    payload[field]["season_index"] = season
            if "entry_timing" in payload:
                payload["entry_timing"]["main_open"]["season_index"] = season
            else:
                payload["direct_entry_event_ids"] = [f"synthetic-portfolio-a-s{season}"]
            rows.append(row)
    rows.sort(key=lambda row: row["source_entity_id"])
    return CanonicalPackageDocument.model_validate({**raw, "entities": rows})


def _played_slot(runtime, result):
    from tools.bench_fax_endurance import _count_new_rallies

    walkovers = set(result["impact"].get("walkover_match_ids", ()))
    played = [mid for mid in result["match_ids"] if mid not in walkovers]
    if len(set(played)) != len(played):
        raise ValueError("Repeated match ID in slot")
    if not played:
        return False
    if _count_new_rallies(runtime, set(), set(played)) <= 0:
        raise ValueError("Expected a slot with rallies")
    return True


def generate(directory, players=72, *, last=166, first_slot=False):
    directory.mkdir()
    bench.configure_benchmark_runtime()
    from beta_engine.experiment_gen2 import native_creation
    from beta_engine.experiment_gen2.l5store import L5Store
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime

    clock = bench.RunCalendar(52, 1, 2030, 4)
    db = directory / "source.sqlite"
    generation = bench.RunCalendarInitialPoolPreviewRequest(
        world_package_id="official_fax_world",
        target_pool_size=players,
        seed=802,
    )
    inputs = {
        "name": "Generated recovery depth",
        "clock": clock,
        "edition_package": _document(clock),
        "generation": generation,
    }
    preview = native_creation.create(db, **inputs)
    created = native_creation.create(
        db, **inputs, confirmation=preview["preview_fingerprint"]
    )
    run, branch = created["run_id"], created["branch_id"]
    with (
        closing(L5Store(db, run_id=run)) as store,
        closing(L5Runtime.open(store, run, branch)) as rt,
    ):
        _advance(rt, directory, first_slot, last, bench._exec_and_save)


def _advance(rt, directory, first_slot, last, run_step, *, start=0, seq=0):
    """Continue the same synthetic schedule, including the original command and Save IDs."""
    from beta_engine.application.calendar_global_slot_service import slot_inspection

    clock = rt.clock

    def step(action, command, **kwargs):
        nonlocal seq
        seq += 1
        return run_step(
            rt, action, command, save_id=f"rev-{seq:06d}", timers={}, **kwargs
        )

    # A separate tiny lifetime fixture must stop even if the schedule changes.
    for ordinal in range(start, (min(last, 10) if first_slot else last) + 1):
        week = rt.state.week
        if week.ordinal != ordinal:
            raise ValueError("Incomplete history prefix")
        if first_slot and week.week == 11:
            break
        if week.week == 11:
            if directory is None and ordinal == last:
                return
            print(ordinal, rt.head_id, rt.head_root, flush=True)
            with closing(sqlite3.connect(directory / f"{ordinal}.sqlite")) as dest:
                rt.store.db.backup(dest)
            if ordinal == last:
                break
        while due := bench.native_entry_portfolio.pending(rt):
            result = step("resolve-live-entry", due["command_id"], data=due["data"])
            if due["stage"] == "draw" and result["entry"]["outcome"] != "drawn":
                raise ValueError("Control field failed to draw")
        while (slot := slot_inspection(rt.state, rt.cp)) and slot.get("remaining"):
            result = step("next-slot", f"slot-o{ordinal}-s{slot['number']}-{seq + 1}")
            if first_slot and _played_slot(rt, result):
                with closing(sqlite3.connect(directory / "first-slot.sqlite")) as dest:
                    rt.store.db.backup(dest)
                print(ordinal, rt.head_id, rt.head_root, flush=True)
                return
            del result
        for row in rt.state.editions:
            if (
                row.draw is not None
                and row.edition.week == week
                and not row.result_confirmed
            ):
                step(
                    "confirm-result",
                    f"confirm-{row.edition.edition_id}",
                    edition_id=row.edition.edition_id,
                )
        action = (
            "season-transition"
            if week.week == clock.weeks_per_year
            else "transition"
        )
        step(action, f"{action}-o{ordinal}")
    if first_slot:
        raise ValueError("No played slot before the short fixture limit")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--players", type=int, default=72)
    parser.add_argument("--first-slot", action="store_true", help="Stop at first played slot before W11")
    args = parser.parse_args()
    generate(args.directory, args.players, first_slot=args.first_slot)
