"""Isolated W52 control with one Q week and two Main weeks per large draw."""
import argparse
import json
from pathlib import Path
import subprocess
import sys

from beta_engine.domain.calendar.prestart_week import entry_position
from beta_engine.domain.tournaments.prestart_template import project_prestart_timing
from tests.api.test_gen2_atp_large_openings import _check_publication, _early, _prior_field
from tests.api.test_gen2_concurrent_template_seats import _roster
from tests.api.test_gen2_ordinary_template_full_fields import FULL128
from tests.api.test_gen2_ordinary_template_package import _play, _source
from tests.api.test_gen2_ordinary_template_two_seasons import HORIZON
from tests.domain.test_ordinary_edition_template import binding
from tests.support import atp_template_seasons as joint
from tests.support.atp_multiweek_saved import extra_checks

SOURCE = "3f3e8d485ffbd1ce327617a872f2634ee052a1cc669cfc5914560c476b1339dc"


def _spread(item, season, week, first_rounds):
    source = _source(HORIZON, FULL128, event=item.source.edition_id, season=season, week=week)
    plan = source.schedule
    tail = tuple(pos.model_copy(update={
        "week": pos.week.model_copy(update={"week": week+2}), "slot": i,
    }) for i, pos in enumerate(plan.main[first_rounds:], 1))
    updated = plan.model_copy(update={"main": plan.main[:first_rounds] + tail})
    source = source.model_copy(update={"schedule": updated})
    bound = item.model_copy(update={"source": source, "binding": binding(item.components, source.witness)})
    notice = item.opening_notice
    if not notice:
        return bound
    timing = project_prestart_timing(
        template=item.components.timing_template, edition=bound.binding.timing_ref,
        schedule_fingerprint=updated.fingerprint, first_play=updated.qualification[0].week,
    )
    prior = notice.prior.model_copy(update={
        "effective": entry_position(HORIZON, -4), "completed_through": entry_position(HORIZON, -5),
    })
    commitment = notice.commitment.model_copy(update={"effective": entry_position(HORIZON, -2)})
    evidence = notice.model_copy(update={
        "timing": timing, "selection_fingerprint": bound.notice_target, "prior": prior, "commitment": commitment,
    })
    return bound.model_copy(update={"opening_notice": evidence})


def selection():
    original, players = joint.selection()
    first, = _early(_roster(players)[:240], 16).editions
    rows = [_spread(first, 0, 1, 4)]
    for i, item in enumerate(original.editions[1:], 1):
        schedule = item.source.schedule
        week = 1 if i == 4 else schedule.qualification[0].week.week
        rows.append(_spread(item, i // 4, week, 4 if i % 2 == 0 else 3))
    return original.model_copy(update={"package_id": "synthetic-multiweek", "editions": tuple(rows)}), players


def _round_ids(ids):
    assert len(ids) == len(set(ids)) == 112
    return [ids[:64], ids[64:96], ids[96:]]


def _due(view, report, week, groups):
    assert view["saved"] and view["saved_head_revision_id"] == report["saved_head_revision_id"]
    assert view["tour_fingerprint"] == report["tour_fingerprint"]
    now = {"season_index": 0, "week": week}
    assert view["state"]["week"] == dict(now, calendar=HORIZON.to_metadata())
    assert view["state"]["rankings"][-1]["week"] == now
    assert not any(row["points"] for row in view["state"]["rankings"][-1]["rows"])
    binding = report["ordinary_bindings"][joint.FEATURE]
    source, = [e for e in view["state"]["editions"] if e["edition"]["edition_id"] == joint.FEATURE]
    assert source["canonical_binding"] == binding
    # The public edition projection begins on completion. Played slots
    # must be checked against their own signed history before that.
    assert not view["edition_evidence"] and not source["result_confirmed"]
    assert source["played_saved_head"] and source["tournament_fingerprint"] is None
    expected = [mid for group in groups for mid in group]
    amount, remaining = {2: (112, 64), 3: (232, 4)}[week]
    assert len(set(expected)) == len(expected) == amount and report["matches"] == expected
    assert view["next_slot"]["number"] == 1 and view["next_slot"]["remaining"] == remaining
    assert not view["next_slot"]["blockers"] and not view["next_slot"]["conflicts"]
    assert not view["next_slot"]["completed"] and len(view["next_slot"]["matches"]) == remaining


def _refuse(tour, report, week, groups):
    # Both rejections must preserve the Saved head and the available matches.
    before = tour.view()
    _due(before, report, week, groups)
    tour.review("transition", f"skip-main-w{week}", expected=409)
    tour.review("confirm-result", f"premature-w{week}", edition_id=joint.FEATURE, expected=409)
    assert tour.view() == before


def _extend(report, view, matches):
    report["matches"].extend(mid for group in matches for mid in group)
    for k in ("tour_fingerprint", "saved_head_revision_id"):
        report[k] = view[k]


def _first_half(career, request, report, q):
    schedule = request.editions[0].source.schedule
    with career.serve(startup_timeout=600) as tour:
        _refuse(tour, report, 2, q)
        first = _play(tour, schedule.main[:4])
        assert list(map(len, first)) == [64, 32, 16, 8]
        tour.review("confirm-result", "premature-after-round-four", edition_id=joint.FEATURE, expected=409)
        tour.step("transition", "open-w3")
        frozen = tour.save()
    _extend(report, frozen, first)
    _due(frozen, report, 3, q + first)
    joint._record(career.database.parent / "week-3.json", report)
    print("S1 W3 after 232 matches, 4 next matches, no awards", flush=True)
    return first


def _proof(career, report, groups):
    payload = {
        "head": report["saved_head_revision_id"], "edition_id": joint.FEATURE,
        "binding": report["ordinary_bindings"][joint.FEATURE],
        "draw": career.opening["prestart_draws"][joint.FEATURE]["draw"], "groups": groups,
    }
    checked = subprocess.run(
        [sys.executable, "-m", "tests.support.atp_multiweek_saved", "--opening",
         str(career.database), career.run, career.source],
        input=json.dumps(payload), stdout=subprocess.PIPE, text=True, check=True, timeout=3600,
    )
    return json.loads(checked.stdout.splitlines()[-1])


def _finish_opening(career, request, report, q, first):
    item = request.editions[0]
    upcoming = _proof(career, report, q + first)
    with career.serve(startup_timeout=600) as tour:
        expected = [dict(row, edition_id=joint.FEATURE, completed=False) for row in upcoming]
        assert tour.view()["next_slot"]["matches"] == expected
        _refuse(tour, report, 3, q + first)
        last = _play(tour, item.source.schedule.main[4:])
        assert list(map(len, last)) == [4, 2, 1]
        assert set(last[0]) == {row["match_id"] for row in expected}
        tour.step("confirm-result", f"confirm-{joint.FEATURE}", edition_id=joint.FEATURE)
        confirmed = tour.save()
        awards = confirmed["edition_evidence"][joint.FEATURE]["results"]
        assert len(awards) == 240
        assert not any(row["points"] for row in confirmed["state"]["rankings"][-1]["rows"])
        tour.step("transition", "open-w4")
        published = tour.save()
    _extend(report, published, last)
    evidence = published["edition_evidence"][joint.FEATURE]
    assert evidence["results"] == awards
    binding = report["ordinary_bindings"][joint.FEATURE]
    joint.check_ordinary_rounds(item, binding["draw_input"], evidence["matches"])
    rallies = _check_publication(published, binding, q, first + last, week=4)
    joint._record(career.database.parent / "week-4.json", report)
    print("S1 W4 confirmed 239 matches and 240 awards, rallies", rallies, flush=True)


def _stop(career, dest):
    dest.mkdir(mode=0o700, exist_ok=False)
    return joint._backup(career, dest)


def exercise(directory):
    request, players = selection()
    career, report = joint._start(directory, request, players, source=SOURCE, opening_wc=True)
    prior = career.opening["prestart_draws"][joint.FEATURE]
    _prior_field(request.editions[0], prior, _roster(players)[:240], 16)
    q = _round_ids(report["matches"])
    first = _first_half(career, request, report, q)
    career = _stop(career, directory / "after-2")
    _finish_opening(career, request, report, q, first)
    results = []
    for season, (start, end) in enumerate(((4, 53), (53, 105))):
        joint._segment(career, request, report, start, end)
        career = _stop(career, directory / f"after-{end - 1}")
        results.append(joint._inspect(career, request, report, season, results, extra_checks=extra_checks))
    audit = joint._audit(career, results[-1])
    summary = {"historical_edition_credit": 0, "source": SOURCE, "seasons": results, "root_replay": audit}
    joint._record(directory / "summary.json", summary)
    print("Original-root Replay", audit, flush=True)
    return summary


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Enable assertions for the template acceptance")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--private-run", type=Path, required=True, help="New directory for an isolated test career")
    target = parser.parse_args().private_run.resolve()
    if target.is_relative_to(Path(__file__).resolve().parents[2]):
        parser.error("Keep career databases outside the checkout")
    target.mkdir(mode=0o700, exist_ok=False)
    exercise(target)
