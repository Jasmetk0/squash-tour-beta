"""Play a generated ordinary-template season segment through the native L5 commands."""
from contextlib import closing
import json
import sys
from time import perf_counter


def _play_slots(runtime, step):
    from beta_engine.application.calendar_global_slot_service import slot_inspection

    counts, matches = [], []
    while slot := slot_inspection(runtime.state, runtime.cp):
        if not slot.get("remaining"):
            break
        result = step("next-slot", f"w{runtime.state.week.week}-slot-{slot['number']}")
        counts.append(len(result["match_ids"]))
        matches.extend(result["match_ids"])
    assert counts == [4, 2, 2, 2, 1]
    assert len(set(matches)) == 11
    return matches


def _advance(runtime, start, end):
    from beta_engine.experiment_gen2.native_entry_portfolio import pending
    from tools.bench_fax_v03_full_season import _exec_and_save

    timers, matches = {}, []
    closing_weeks = {item.week.week: item.edition_id for item in runtime.native_qmain.editions}
    drawn = set()
    started = perf_counter()

    def step(action, command, **payload):
        before = runtime.head_id
        revision = f"best-n-{command}"
        result = _exec_and_save(runtime, action, command, save_id=revision, timers=timers, **payload)
        assert runtime.head_id == revision
        assert runtime.header["parent_revision_id"] == before
        return result

    for week in range(start, end):
        assert runtime.state.week.week == week
        while due := pending(runtime):
            result = step("resolve-live-entry", due["command_id"], data=due["data"])
            assert result["entry"]["week"] == week - 1
            if due["stage"] == "draw":
                assert result["entry"]["outcome"] == "drawn"
                drawn.add(due["edition_id"])
        if eid := closing_weeks.get(week):
            matches.extend(_play_slots(runtime, step))
            confirmed = step("confirm-result", f"confirm-{eid}", edition_id=eid)
            assert len(confirmed["results"]) == 12
            print(f"W52 ordinary concluded W{week} cumulative_segment_matches={len(matches)} "
                  f"elapsed={perf_counter()-started:.3f}s", file=sys.stderr, flush=True)
        step("transition", f"open-w{week+1}")
    assert runtime.state.week.week == end
    assert len(set(matches)) == len(matches)
    assert len(drawn) == sum(start <= w-1 < end for w in closing_weeks)
    return {**runtime.tour_view(), "matches": matches}


def main(path, run, pointer, start, end, expected_head):
    from beta_engine.experiment_gen2.internal import configure_internal_runtime

    configure_internal_runtime()
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime, L5Store

    with (
        closing(L5Store(path, run_id=run)) as store,
        closing(L5Runtime.open(store, run, pointer)) as runtime,
    ):
        assert runtime.head_id == expected_head
        result = _advance(runtime, int(start), int(end))
    print(json.dumps(result))


if __name__ == "__main__":
    main(*sys.argv[1:])
