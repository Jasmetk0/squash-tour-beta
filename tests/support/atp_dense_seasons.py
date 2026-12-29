"""Play a private synthetic 138-event load test. Never registers an ATP package."""
import argparse
from contextlib import closing
import json
from pathlib import Path
import subprocess
import sys

from beta_engine.domain.run_packages import canonical_hash
from tests.api.test_gen2_ordinary_template_package import _create
from tests.api.test_gen2_rolling_w52_publications import FIRST, _opening
from tests.api.test_saved_revision_history_api import _request
from tests.support.atp_dense_schedule import campaign, preflight
from tests.support.atp_template_seasons import _record
from tests.support.dense_w52_play import _check_choices
from tests.support.gen2_http import invoke
from tests.support.gen2_native import NativeCareer
from tests.support.ordinary_campaign_stage import _backup, _saved_root, _validate_match_ids

SOURCE = "1ee204f9aa730a6d5f363b1848f28f60c922c183bef81a1f4177c8d22f5118c1"
STOPS = (3, 8, 11, 15, 23, 31, 39, 49, 53, 55, 60, 63, 67, 75, 83, 91, 101, 105)
MAPS = ("ordinary_bindings", "finals", "draw_rankings")
PRIOR = ("prior_season_refs", "prior_season_main_applications")


class _DenseCareer(NativeCareer):
    def serve(self, **kwargs):
        return super().serve(startup_timeout=600, **kwargs)


def _require_checkpoint(career, report, plan):
    week = report["week"]
    assert week in STOPS and career.opening["edition_package"]["source_fingerprint"] == SOURCE
    _validate_match_ids(report["matches"], sum(n for w, n in plan.items() if w < week))
    identity = {**report, "opening": career.opening}
    assert _saved_root(career, identity) == report["saved_root"]


def _seal(career, request, report, plan):
    _check_choices(request, report["joint_decisions"], report["week"])
    report["saved_root"] = _saved_root(career, {**report, "opening": career.opening})
    _require_checkpoint(career, report, plan)
    _record(career.database.parent / f"week-{report['week']}.json", report)
    print("Dense Saved", report["week"], len(report["matches"]), "matches",
          len(report["joint_decisions"]), "joint groups", report["head"], flush=True)


def _opened(career, request, plan, view, bindings):
    matches = [row["match_id"] for eid in FIRST for row in view["edition_evidence"][eid]["matches"]]
    report = {
        "head": view["saved_head_revision_id"], "week": 3, "tour_fingerprint": view["tour_fingerprint"],
        "matches": matches, "joint_decisions": {}, **{key: {} for key in (*MAPS, *PRIOR)},
    }
    report["ordinary_bindings"] = dict(zip(FIRST, bindings, strict=True))
    for eid, binding in report["ordinary_bindings"].items():
        assert binding["draw_input"]["event_id"] == eid
    assert len(bindings[0]["main_repair"]["seats"]) == 2 and not bindings[1].get("main_repair")
    _seal(career, request, report, plan)
    return report


def _copy(career, dest):
    dest.mkdir(mode=0o700, exist_ok=False)
    copy = _backup(career, dest)
    with closing(copy.sqlite()) as db:
        assert db.execute("PRAGMA quick_check").fetchall() == [("ok",)]
    return _DenseCareer(copy.database, copy.opening)


def _start(directory, early, request, players, plan):
    original = _create(directory, request, players=players, entry_result="entry_portfolio_result.v2")
    _record(directory / "opening.json", original.opening)
    assert original.opening["edition_package"]["source_fingerprint"] == SOURCE
    career = _copy(original, directory / "first")
    view, bindings = _opening(career, early, request)
    return career, _opened(career, request, plan, view, bindings)


def _merge(report, leg, end, plan):
    start = report["week"]
    assert end in STOPS and end > start
    _validate_match_ids(leg["matches"], sum(n for w, n in plan.items() if start <= w < end))
    assert set(report["matches"]).isdisjoint(leg["matches"])
    for key in MAPS:
        assert report[key].keys().isdisjoint(leg[key])
    for key in PRIOR:
        for eid, by_week in leg[key].items():
            assert report[key].get(eid, {}).keys().isdisjoint(by_week)
    for key in MAPS:
        report[key].update(leg[key])
    for key in PRIOR:
        for eid, by_week in leg[key].items():
            report[key].setdefault(eid, {}).update(by_week)
    for group, reviews in leg["joint_decisions"].items():
        report["joint_decisions"].setdefault(group, []).extend(reviews)
    report["matches"].extend(leg["matches"])
    del report["saved_root"]
    report.update(week=end, head=leg["saved_head_revision_id"], tour_fingerprint=leg["tour_fingerprint"])


def _advance(career, request, plan, report, end):
    _require_checkpoint(career, report, plan)
    start = report["week"]
    assert end in STOPS and end > start
    child = subprocess.run(
        [sys.executable, "-m", "tests.support.ordinary_template_season_runner",
         str(career.database), career.run, career.source, career.source,
         str(start), str(end), report["head"]],
        input=request.model_dump_json(), check=True, stdout=subprocess.PIPE, text=True, timeout=14_400,
    )
    _merge(report, json.loads(child.stdout), end, plan)
    _seal(career, request, report, plan)


def _cold_view(career, report, plan):
    _require_checkpoint(career, report, plan)
    with career.serve() as tour:
        status, view = _request("GET", tour.url, timeout=7200)
        assert status == 200 and view["saved"]
        assert view["saved_head_revision_id"] == report["head"]
        assert view["tour_fingerprint"] == report["tour_fingerprint"]
    _require_checkpoint(career, report, plan)
    return view


def _audit(career, head):
    output = subprocess.run(invoke("audit", career.database, *career.owner()),
                            check=True, stdout=subprocess.PIPE, text=True)
    audit = json.loads(output.stdout)
    assert audit["anchor"] == "not-used" and audit["started_at"] == career.root
    assert audit["head"] == head and audit["steps"] == audit["revisions"] > 104
    return {key: audit[key] for key in ("anchor", "started_at", "head", "steps", "revisions")}


def exercise(directory):
    from tests.support.atp_dense_results import verify

    early, request, players = campaign()
    source, plan = preflight(request)
    assert source == SOURCE
    career, report = _start(directory, early, request, players, plan)
    checks = []
    for end in STOPS[1:]:
        _advance(career, request, plan, report, end)
        if end in (53, 105):
            career = _copy(career, directory / f"after-{end-1}")
            view = _cold_view(career, report, plan)
            result = verify(career, request, view, report, checks)
            checks.append(result)
            _record(career.database.parent / "verified.json", result)
            print("Cold verification", result, flush=True)
            del view
    summary = {"historical_edition_credit": 0, "source": source, "seasons": checks,
               "root_replay": _audit(career, report["head"]), "matches": len(report["matches"]),
               "match_ids_digest": canonical_hash(sorted(report["matches"]))}
    _record(directory / "summary.json", summary)
    print("Verified both synthetic seasons", summary, flush=True)
    return summary


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Enable assertions for the dense checks")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--private-run", type=Path, required=True, help="New directory for an isolated test career")
    target = parser.parse_args().private_run.resolve()
    if target.is_relative_to(Path(__file__).resolve().parents[2]):
        parser.error("Choose a private location outside the checkout")
    target.mkdir(mode=0o700, exist_ok=False)
    exercise(target)
