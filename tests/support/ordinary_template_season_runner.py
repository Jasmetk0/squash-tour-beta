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
        result = step("next-slot", f"w{runtime.state.week.ordinal+1}-slot-{slot['number']}")
        counts.append(len(result["match_ids"]))
        matches.extend(result["match_ids"])
    assert counts == [4, 2, 2, 2, 1]
    assert len(set(matches)) == 11
    return matches


def _advance(runtime, start, end):
    from beta_engine.experiment_gen2.native_entry_portfolio import pending
    from tools.bench_fax_v03_full_season import _exec_and_save

    timers, matches = {}, []
    specs = runtime.native_qmain.editions
    closing_weeks = {item.week.ordinal + 1: item.edition_id for item in specs}
    assert len(closing_weeks) == len(specs)  # This fixture has at most one edition in each week.
    play_seasons = {item.edition_id: item.week.season_index for item in specs}
    drawn, prior_season_refs = set(), {}
    started = perf_counter()

    def step(action, command, **payload):
        before = runtime.head_id
        revision = f"best-n-{command}"
        result = _exec_and_save(runtime, action, command, save_id=revision, timers=timers, **payload)
        assert runtime.head_id == revision
        assert runtime.header["parent_revision_id"] == before
        return result

    for week in range(start, end):
        assert runtime.state.week.ordinal + 1 == week
        while due := pending(runtime):
            result = step("resolve-live-entry", due["command_id"], data=due["data"])
            assert result["entry"]["week"] == week - 1
            for eid, fingerprint in result["entry"].get("rankings", {}).items():
                if play_seasons[eid] > runtime.state.week.season_index:
                    recorded = prior_season_refs.setdefault(eid, {})
                    assert recorded.setdefault(week, fingerprint) == fingerprint
            if due["stage"] == "draw":
                assert result["entry"]["outcome"] == "drawn"
                drawn.add(due["edition_id"])
        if eid := closing_weeks.get(week):
            matches.extend(_play_slots(runtime, step))
            confirmed = step("confirm-result", f"confirm-{eid}", edition_id=eid)
            assert len(confirmed["results"]) == 12
            print(f"W52 ordinary concluded W{week} cumulative_segment_matches={len(matches)} "
                  f"elapsed={perf_counter()-started:.3f}s", file=sys.stderr, flush=True)
        action = "season-transition" if runtime.state.week.week == runtime.clock.weeks_per_year else "transition"
        step(action, f"open-w{week+1}")
        if action == "season-transition":
            pos = runtime.state.week
            print(f"W52 official season transition to S{pos.season_index+1}W{pos.week}",
                  file=sys.stderr, flush=True)
    assert runtime.state.week.ordinal + 1 == end
    assert len(set(matches)) == len(matches)
    assert drawn == {item.edition_id for item in specs if start <= item.draw_week.ordinal + 1 < end}
    return {**runtime.tour_view(), "matches": matches, "prior_season_refs": prior_season_refs}


def main(path, run, pointer, start, end, expected_head):
    from beta_engine.experiment_gen2.internal import configure_internal_runtime

    configure_internal_runtime()
    from beta_engine.domain.saved_run_package_component import load_saved_run_package_state
    from beta_engine.experiment_gen2.ordinary_template_package import (
        NativeTemplatePackage, verify_saved_template_selection,
    )
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime, L5Store

    selection = NativeTemplatePackage.model_validate_json(sys.stdin.read())

    def check_selection(runtime):
        saved = load_saved_run_package_state(runtime.payload, run_id=run, branch_id=runtime.branch_id)
        verify_saved_template_selection(selection, saved)

    with (
        closing(L5Store(path, run_id=run)) as store,
        closing(L5Runtime.open(store, run, pointer)) as runtime,
    ):
        assert runtime.head_id == expected_head
        check_selection(runtime)
        result = _advance(runtime, int(start), int(end))
        check_selection(runtime)
    print(json.dumps(result))


if __name__ == "__main__":
    main(*sys.argv[1:])
