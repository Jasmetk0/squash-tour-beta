"""Play a generated ordinary-template season segment through the native L5 commands."""
from collections import defaultdict
from contextlib import closing
from functools import partial
from itertools import chain
import json
import sys
from time import perf_counter
from uuid import uuid4

from tests.support.dense_w52_memory import report_memory


def _play_slots(runtime, step, expected_counts):
    from beta_engine.application.calendar_global_slot_service import slot_inspection

    matches = []
    result = {}
    for number, count in expected_counts:
        slot = slot_inspection(runtime.state, runtime.cp)
        assert slot and slot["remaining"] and slot["number"] == number
        result = step("next-slot", f"w{runtime.state.week.ordinal+1}-slot-{number}")
        assert len(result["match_ids"]) == count
        matches.extend(result["match_ids"])
    remaining = slot_inspection(runtime.state, runtime.cp)
    assert not remaining or not remaining["remaining"]
    assert len(set(matches)) == len(matches)
    return matches, result


def _played_round_counts(capacity, entrants):
    # A physical bracket has one executable match for each pair of
    # actual entrants in Round 1. Later rounds have no original BYEs.
    first = capacity // 2
    return (entrants - first, *(capacity >> n for n in range(2, capacity.bit_length())))


def _ordinary_occupancy(spec):
    schedule, shape = spec.schedule(), spec.shape
    section_counts = _played_round_counts(shape.qualification_section_capacity,
                                          shape.qualification_entrants // shape.qualifier_spots)
    qualification = tuple(count * shape.qualifier_spots for count in section_counts)
    main = _played_round_counts(shape.main_capacity, shape.main_entrants)
    positions = (*schedule.qualification, *schedule.main)
    for pos, count in zip(positions, (*qualification, *main), strict=True):
        yield pos.week.ordinal + 1, pos.slot, count


def _finals_occupancy(spec):
    schedule = spec.slot_schedule
    slots = (*schedule.group_slots, *schedule.knockout_slots)
    for number, count in zip(slots, (4, 4, 4, 2, 1), strict=True):
        yield spec.week.ordinal + 1, number, count


def _joint_slot_counts(specs):
    """Sum occupancy across sites. An edition still owns at most one round in a slot."""
    totals = defaultdict(lambda: defaultdict(int))
    for spec in specs:
        seen = set()
        for week, number, count in _ordinary_occupancy(spec):
            assert (week, number) not in seen
            seen.add((week, number))
            totals[week][number] += count
    return {week: sorted(slots.items()) for week, slots in totals.items()}


def _planned_slot_counts(specs, finals):
    if not finals and any(getattr(spec, "joint_entry", None) for spec in specs):
        return _joint_slot_counts(specs)
    planned = defaultdict(list)
    ordinary = chain.from_iterable(map(_ordinary_occupancy, specs))
    finals_slots = chain.from_iterable(map(_finals_occupancy, finals))
    for week, number, count in chain(ordinary, finals_slots):
        planned[week].append((number, count))
    for slots in planned.values():
        assert len({number for number, _ in slots}) == len(slots)
        slots.sort()
    return planned


class _SegmentEvidence:
    """Collect signed Entry and Finals proofs for one contiguous stretch of the career."""

    def __init__(self, specs, finals):
        assert all(f.cutoff_week == f.week for f in finals)  # This fixture plays Finals in their admission week.
        self.closing_weeks = defaultdict(list)
        for item in (*specs, *finals):
            self.closing_weeks[item.week.ordinal + 1].append(item.edition_id)
        self.populations = {item.edition_id: item.shape.population for item in specs}
        self.seasons = {item.edition_id: item.week.season_index for item in specs}
        self.finals_ids = {item.edition_id for item in finals}
        self.finals_at_cutoff = {item.cutoff_week.ordinal + 1: item.edition_id for item in finals}
        self.finals = {}
        self.bindings = {}
        self.draw_rankings = {}
        self.joint_decisions = defaultdict(list)
        self.prior_refs = {}
        self.prior_main = defaultdict(lambda: defaultdict(set))

    def _prior_decisions(self, applications, season, week):
        for app in applications:
            eid = app["edition_id"]
            if (app["origin"] == "main" and app["status"] != "withdrawn"
                    and app["origin_position"][0] == week - 1 and self.seasons[eid] > season):
                self.prior_main[eid][week].add(app["application_id"])

    def _schedule(self, runtime, entry, started):
        scheduled = {row.edition.edition_id for row in runtime.state.editions}
        assert scheduled == set(self.seasons) | self.finals_ids
        if runtime.native_qmain.chronological_closure:
            assert set(entry["scheduled_edition_ids"]) == scheduled
        print(f"W52 native schedule committed {len(scheduled)} editions "
              f"elapsed={perf_counter()-started:.3f}s", file=sys.stderr, flush=True)

    def _draw(self, runtime, eid, entry):
        assert entry["outcome"] == "drawn"
        self.draw_rankings[eid] = entry["ranking"]
        if self.finals_ids:
            row, = [r for r in runtime.state.editions if r.edition.edition_id == eid]
            self.bindings[eid] = row.canonical_binding.model_dump(mode="json")

    def _prior_references(self, entry, season, week):
        for eid, fingerprint in entry.get("rankings", {}).items():
            if self.seasons[eid] > season:
                recorded = self.prior_refs.setdefault(eid, {})
                assert recorded.setdefault(week, fingerprint) == fingerprint

    def _joint_choices(self, entry):
        for group, reasons in entry.get("joint_entry_review", {}).items():
            assert not entry.get("cutoff_attention") and not reasons.get("unresolved")
            self.joint_decisions[group].append(reasons)

    def record(self, runtime, week, due, entry, started):
        assert entry["week"] == week - 1
        season = runtime.state.week.season_index
        self._prior_references(entry, season, week)
        stage = due["stage"]
        if stage == "decide":
            self._joint_choices(entry)
            self._prior_decisions(entry["portfolio_result"]["applications"], season, week)
        elif stage == "schedule":
            self._schedule(runtime, entry, started)
        elif stage == "draw":
            self._draw(runtime, due["edition_id"], entry)
        elif stage == "finals-admission":
            admission = entry["admission"]
            eid = admission["configuration"]["finals_event_id"]
            self.finals[eid] = {"admission": admission, "admission_fingerprint": entry["admission_fingerprint"]}
        elif stage == "finals-draw":
            proof = self.finals[self.finals_at_cutoff[week]]
            assert proof["admission_fingerprint"] == entry["admission_fingerprint"]
            proof["drawn_head"] = runtime.head_id

    def confirm_week(self, step, week, ids, terminal, total, started):
        closing = self.closing_weeks.get(week, ())
        for eid in closing:
            is_finals = eid in self.finals_ids
            if is_finals:
                proof = self.finals[eid]
                assert len(closing) == 1
                proof["match_ids"] = ids
                proof["awards"] = terminal["completed_editions"][eid]["prepared_awards"]
            confirmed = step("confirm-result", f"confirm-{eid}", edition_id=eid)
            assert len(confirmed["results"]) == (8 if is_finals else self.populations[eid])
            print(f"Native template confirmed W{week} cumulative_segment_matches={total} "
                  f"elapsed={perf_counter()-started:.3f}s", file=sys.stderr, flush=True)

    def summary(self):
        return {
            "joint_decisions": dict(self.joint_decisions),
            "prior_season_refs": self.prior_refs,
            "prior_season_main_applications": {
                eid: {week: len(apps) for week, apps in weeks.items()} for eid, weeks in self.prior_main.items()
            },
            "draw_rankings": self.draw_rankings, "finals": self.finals, "ordinary_bindings": self.bindings,
        }


def _save_step(runtime, timers, action, command, **payload):
    from tools.bench_fax_v03_full_season import _exec_and_save

    before = runtime.head_id
    # Revisions are globally unique across branches and accept HTTP Restore.
    revision = f"template-save-{uuid4().hex}"
    result = _exec_and_save(runtime, action, command, save_id=revision, timers=timers, **payload)
    assert runtime.head_id == revision
    assert runtime.header["parent_revision_id"] == before
    return result


def _draw_receipt(runtime, eid, result):
    row, = [r for r in runtime.state.editions if r.edition.edition_id == eid]
    binding = row.canonical_binding.model_dump(mode="json", include={"draw_input", "source_plan_fingerprint"})
    keys = ("draw", "adopted_source_plan_fingerprint", "initial_wild_card_authority",
            "initial_qualification_wild_card_authority")
    return {"binding": binding, **{key: result[key] for key in keys if key in result}}


def _resolve_due_entries(runtime, step, week, evidence, started, receipts=None):
    from beta_engine.experiment_gen2.native_entry_portfolio import pending

    while due := pending(runtime):
        result = step("resolve-live-entry", due["command_id"], data=due["data"])
        evidence.record(runtime, week, due, result["entry"], started)
        if receipts is not None and due["stage"] == "draw":
            eid = due["edition_id"]
            assert eid not in receipts
            receipts[eid] = _draw_receipt(runtime, eid, result)


def _transition(runtime, step, week):
    rollover = runtime.state.week.week == runtime.clock.weeks_per_year
    step("season-transition" if rollover else "transition", f"open-w{week+1}")
    if rollover:
        pos = runtime.state.week
        print(f"W{runtime.clock.weeks_per_year} official season transition to S{pos.season_index+1}W{pos.week}",
              file=sys.stderr, flush=True)


def _week_metrics(week, matches, elapsed, timers):
    """Two overlapping breakdowns of the same commands, never part of Saved data."""
    phases = {name: round(timers[name + "_s"], 6) for name in ("preview", "execute", "save")}
    actions = {}
    for key in sorted(timers):
        if key.startswith("action:") and key.endswith("_n"):
            actions[key[7:-2]] = {"count": timers[key], "seconds": round(timers[key[:-2] + "_s"], 6)}
    return {"week": week, "matches": matches, "elapsed_s": round(elapsed, 6),
            "phases_s": phases, "actions": actions}


def _advance(runtime, start, end, *, capture_draws=False):
    receipts = {} if capture_draws else None
    specs = runtime.native_qmain.editions
    finals = runtime.native_qmain.all_finals
    planned_slots = _planned_slot_counts(specs, finals)
    evidence = _SegmentEvidence(specs, finals)
    matches = []
    started = perf_counter()
    for week in range(start, end):
        assert runtime.state.week.ordinal + 1 == week
        week_start = perf_counter()
        timers = {}
        step = partial(_save_step, runtime, timers)
        _resolve_due_entries(runtime, step, week, evidence, started, receipts)
        ids, terminal = _play_slots(runtime, step, planned_slots.get(week, ()))
        matches.extend(ids)
        evidence.confirm_week(step, week, ids, terminal, len(matches), started)
        _transition(runtime, step, week)
        if capture_draws:
            metrics = _week_metrics(week, len(ids), perf_counter() - week_start, timers)
            report_memory("worker-after-transition", week + 1)
            print("ATP_WEEK", json.dumps(metrics, sort_keys=True), file=sys.stderr, flush=True)
    assert runtime.state.week.ordinal + 1 == end
    assert len(set(matches)) == len(matches)
    assert set(evidence.draw_rankings) == {
        item.edition_id for item in specs if start <= item.draw_week.ordinal + 1 < end
    }
    report = {**runtime.tour_view(), "matches": matches, **evidence.summary()}
    if capture_draws:
        report["draw_receipts"] = receipts
    return report


def _report_backend(runtime):
    import os
    from beta_engine.experiment_gen2 import performance_profile

    sharing = runtime._field_sets
    mode = type(sharing).__name__ if sharing is not None else "none"
    print("ATP_BACKEND", performance_profile.summary(os.environ), "history", mode,
          "merged", getattr(sharing, "merged", 0), "compacted", getattr(sharing, "compacted", 0),
          file=sys.stderr, flush=True)


def _play_pair(runtime, start, end, check_selection):
    """Reuse an open L5 runtime only inside two consecutive four-week test segments."""
    if start < 1 or end - start != 8 or (start - 1) // 52 != (end - 1) // 52:
        raise ValueError("A pair needs two four-week segments within one season")
    middle = start + 4
    first = _advance(runtime, start, middle, capture_draws=True)
    check_selection(runtime)
    runtime._check_head()
    assert first["saved_head_revision_id"] == runtime.head_id
    assert first["tour_fingerprint"] == runtime.tour_fingerprint
    assert first["checkpoint_fingerprint"] == runtime.cp_fp
    report_memory("worker-retained", middle)
    second = _advance(runtime, middle, end, capture_draws=True)
    return [first, second]


def main(path, run, owner, pointer, start, end, expected_head, mode=None):
    if mode not in (None, "--draw-receipts", "--draw-receipt-pair"):
        raise ValueError("Unknown segment evidence option")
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

    opening = perf_counter()
    with (
        closing(L5Store(path, run_id=run)) as store,
        closing(L5Runtime.open(store, run, owner, pointer=pointer)) as runtime,
    ):
        if mode is not None:
            elapsed = perf_counter() - opening
            report_memory("worker-open", int(start))
            print(f"ATP_OPEN first={start} stop={end} elapsed_s={elapsed:.6f}",
                  file=sys.stderr, flush=True)
        assert (runtime.branch_id, runtime.pointer_id) == (owner, pointer)
        assert runtime.head_id == expected_head
        check_selection(runtime)
        if mode == "--draw-receipt-pair":
            result = _play_pair(runtime, int(start), int(end), check_selection)
        else:
            result = _advance(runtime, int(start), int(end), capture_draws=mode is not None)
        check_selection(runtime)
        if mode is not None:
            _report_backend(runtime)
    print(json.dumps(result))


if __name__ == "__main__":
    main(*sys.argv[1:])
