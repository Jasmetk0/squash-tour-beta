"""A career whose closed Edition lies partly in the archive and partly in the open window."""
import json
import re
from contextlib import closing, contextmanager

import pytest

from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.run_packages import CanonicalPackageDocument
from beta_engine.domain.tournaments.calendar_global_slots import split_editions
from beta_engine.experiment_gen2 import closing_rule, edition_inspection, runtime_l2
from beta_engine.experiment_gen2.closed_seasons import closed_edition
from beta_engine.experiment_gen2.l5store import L5Store
from beta_engine.experiment_gen2.ledger import G2IntegrityError
from beta_engine.experiment_gen2.native_entry_portfolio import CROSS_KIND
from beta_engine.experiment_gen2.runtime_l5 import L5Runtime
from tests.api.test_gen2_native_entry_portfolio import finish_due
from tests.api.test_gen2_native_portfolio_cross_week import cross_document
from tests.support.gen2_http import run_cli
from tests.support.gen2_native import NativeCareer, NativeScenario
from tools.gen2_phase2.sport_compare import compare

A, B = "synthetic-portfolio-a", "synthetic-portfolio-b"
_NAME = re.compile(r"gen2-saved-[0-9a-f]{32}|[0-9a-f]{64}")


def _package(clock):
    """A: Qualification W8, Main W9. B: Qualification W9, Main W10. They share only W9."""
    raw = cross_document(clock).model_dump(mode="json")

    def at(week):
        return {"calendar": clock.to_metadata(), "season_index": 0, "week": week}

    row = raw["entities"][0]
    row.update(entity_kind=CROSS_KIND, entity_schema_version=3)
    row["payload"].update(schema_version=CROSS_KIND, qualification_week=at(8), week=at(9),
                          qualification_slots=[1, 2], main_slots=[1, 2])
    return CanonicalPackageDocument.model_validate(raw)


def _slots(tour, week, *numbers):
    for number in numbers:
        assert tour.view()["next_slot"]["number"] == number
        tour.step("next-slot", f"w{week}-slot-{number}")
        saved = tour.save()
    return saved


def _to_split(career):
    """Play until A is closed and B, which began in the same week, is still open."""
    with career.serve() as tour:
        for week in range(1, 8):
            finish_due(tour, week)
            tour.step("transition", f"open-w{week + 1}")
            tour.save()
        finish_due(tour, 8)
        _slots(tour, 8, 1, 2)
        tour.step("transition", "open-w9")
        tour.save()
        _slots(tour, 9, 1, 2)
        tour.step("confirm-result", "confirm-a", edition_id=A)
        tour.save()
        _slots(tour, 9, 5, 6)
        tour.step("transition", "open-w10")
        return tour.save()


def _to_end(career, **branch):
    with career.serve(**branch) as tour:
        _slots(tour, 10, 1, 2)
        tour.step("confirm-result", "confirm-b", edition_id=B)
        tour.save()
        tour.step("transition", "open-w11")
        return tour.save()


@pytest.fixture(autouse=True)
def engine(monkeypatch):
    for name in ("G2_L5", "G2_INCR", "G2_K27"):
        monkeypatch.setenv(name, "1")
    monkeypatch.setattr(runtime_l2, "INCR", True)  # read on import, which another test may have done
    monkeypatch.delenv(closing_rule.FLAG, raising=False)


@contextmanager
def _opened(career):
    with closing(L5Store(career.database, run_id=career.run)) as store, closing(
            L5Runtime.open(store, career.run, career.source, may_hold_weeks=True)) as rt:
        yield rt


def _content(value):
    return _NAME.sub("#", json.dumps(value, sort_keys=True))


@pytest.fixture(scope="module")
def careers(tmp_path_factory):
    folder = tmp_path_factory.mktemp("closing")
    scenario = NativeScenario(population=48)
    source = folder / "source.json"
    source.write_text(_package(RunCalendar.from_metadata(scenario.calendar)).model_dump_json(), encoding="utf-8")
    result = {}
    for rule in ("v1", "v2"):
        args = ("create", folder / f"{rule}.sqlite", "--edition-package", source, "--name", scenario.name,
                "--world", "official_fax_world", "--players", "48", "--seed", "802",
                "--year", "2030", "--weeks", "52", "--offset", "1", "--seasons", "2")
        with pytest.MonkeyPatch.context() as patch:
            patch.setenv(closing_rule.FLAG, rule)
            preview = run_cli(*args)
            career = NativeCareer(folder / f"{rule}.sqlite", run_cli(*args, "--confirm", preview["preview_fingerprint"]))
        # From here on only the Saved summary decides.
        with pytest.MonkeyPatch.context() as patch:
            patch.delenv(closing_rule.FLAG, raising=False)
            result[rule] = career, _to_split(career)
    return result


def _same_sport(careers, left, right):
    (one, _), (two, _) = careers["v1"], careers["v2"]
    rows = list(compare(one.database, two.database, left["saved_head_revision_id"], right["saved_head_revision_id"]))
    assert [row["sequence"] for row in rows if row["other_differences"]] == []
    assert sum(row["compared_matches"] for row in rows) > 0


def test_the_tighter_rule_splits_a_closed_edition_and_nothing_else(careers):
    _same_sport(careers, careers["v1"][1], careers["v2"][1])
    evidence, starts = {}, {}
    for rule, (career, saved) in careers.items():
        assert len(saved["edition_evidence"][A]["matches"]) == 6
        with _opened(career) as rt:
            assert rt.summary["closing_policy"] == closing_rule.policy_of(rt.summary)
            assert closing_rule.is_tight(rt.summary) == (rule == "v2")
            assert split_editions(rt.cp.events) == ({A} if rule == "v2" else set())
            starts[rule] = rt.cp.events[0].advance.target_week.week
            # The whole Edition through the page of one Edition and through the scan of all of them.
            one = closed_edition(rt, A)
            rows = edition_inspection._project_tail(
                rt, edition_inspection._directory(rt, "tour.editions"), edition_inspection._directory(rt, "cp.events"))
            assert list(rows) == [A] and json.loads(rows[A][0]) == one
            results = [row.model_dump(mode="json") for row in rows[A][1]]
            evidence[rule] = _content([one, results, saved["edition_evidence"][A]])
    assert starts == {"v1": 8, "v2": 9}
    assert evidence["v1"] == evidence["v2"]


def test_a_split_which_the_rule_does_not_allow_is_refused(careers):
    with _opened(careers["v2"][0]) as rt:
        events, summary = rt.cp.events, rt.summary
        closing_rule.check_window(rt, events)
        rt.summary = {key: value for key, value in summary.items() if key != "closing_policy"}
        with pytest.raises(G2IntegrityError, match="inside an Edition$"):
            closing_rule.check_window(rt, events)
        rt.summary = summary
        # B is open and began in W9. A window from W10 would lack its Qualification, even with no slot of B in it.
        week = next(index for index, event in enumerate(events[1:], 1) if split_editions((event,), rt.state.editions))
        with pytest.raises(G2IntegrityError, match="not closed"):
            closing_rule.check_window(rt, events[week:])


@pytest.mark.pr_critical
def test_a_split_career_goes_on_through_restore_fork_and_replay(careers):
    career, split = careers["v2"]
    revision = split["saved_head_revision_id"]
    career.fork(branch="from-split", revision="fork-of-split")
    ends = {rule: _to_end(career) for rule, (career, _) in careers.items()}
    _same_sport(careers, ends["v1"], ends["v2"])
    assert ends["v2"]["edition_evidence"].keys() == {A, B}
    assert career.audit()["head"] == ends["v2"]["saved_head_revision_id"]
    with career.serve(branch="from-split") as tour:
        assert tour.view()["edition_evidence"][A] == split["edition_evidence"][A]
    child = _to_end(career, branch="from-split")
    with career.serve() as tour:
        tour.restore(revision)
        assert tour.view()["edition_evidence"][A] == split["edition_evidence"][A]
    again = _to_end(career)
    for end in (child, again):
        assert _content(end["edition_evidence"]) == _content(ends["v2"]["edition_evidence"])
    assert career.audit()["head"] == again["saved_head_revision_id"]
