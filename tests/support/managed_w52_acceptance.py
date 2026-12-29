"""Exercise the pinned synthetic W52 profiles through actual Managed Admin HTTP.

Extends the diagnostic driver at 6fdb2533d with cold continuation in the
same process that verifies each stopped copy and a private receipt trail.
No existing installation, downloaded archive or historical approval is used.
"""
import argparse
import json
import os
import sqlite3
import subprocess
from collections import Counter, defaultdict
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter

from beta_engine.domain.rankings.calendar_official import CalendarOfficialRankingSnapshot
from beta_engine.domain.run_packages import canonical_hash
from tests.api.test_gen2_managed_split_template import EVENT, PROFILE, _admit
from tests.api.test_gen2_managed_w52 import DIGEST, KEY, _review
from tests.api.test_gen2_ordinary_template_large_campaign import (
    _campaign, _check_ranked_points, _record_active_awards, _verify_awards,
)
from tests.support.gen2_http import invoke
from tests.support.gen2_managed import call, played_evidence, route, serve_managed
from tests.support.ordinary_campaign_stage import _first_draw, preflight
from tools.gen2_auto_saved_receipt import publish_receipt
from tools.gen2_managed_auto_runner import ManagedTour, Policy, position, run, stable_saved_position

# Zero-based target ordinals, each immediately after Save. 8 is the W9 Draw.
CHECKS = {
    "split": (8, 10, 52, 53),
    "atp-first": (8, 10),
    "atp": (8, 10, 52, 55, 57),
    # S2 W10 and W11 straddle the expiry of the first S1 title.
    "atp-full": (8, 10, 52, 55, 57, 61, 62, 104),
}
ATP_MATCHES = {8: 0, 10: 239, 52: 965, 55: 965, 57: 1204, 61: 1204, 62: 1204, 104: 1986}
RANKING_ORDINAL = {8: 4, 55: 51}
EARLY = "synthetic-large-1-1"


class _LongRead:
    """Keep the original loopback openers and redirects. A cold read may take over 120 s."""

    def __init__(self, opener):
        self.opener = opener

    def open(self, request, *, timeout):
        return self.opener.open(request, timeout=max(timeout, 1800))


class _Tour(ManagedTour):
    """Record the actual Saved publication before each season's first large Draw."""

    def __init__(self, base, career, evidence):
        super().__init__(base, career["run_id"], career["branch_id"])
        self.opener = _LongRead(self.opener)
        self.evidence = evidence

    def request(self, operation="", payload=None, *, snapshot=None):
        value, token = super().request(operation, payload, snapshot=snapshot)
        if not operation and value["saved"] and self.evidence is not None:
            try:
                _record_position(self.evidence, value)
            except (AttributeError, KeyError, TypeError, ValueError) as error:
                # The automatic runner converts response errors to a generic stop.
                # Keep the failing acceptance assertion and its Saved week visible.
                raise AssertionError(f"Bad evidence at ordinal {position(value)[0]}") from error
        return value, token


def _record_position(evidence, saved):
    ordinal = position(saved)[0]
    if ordinal in RANKING_ORDINAL.values():
        raw = saved["state"]["rankings"][-1]
        assert raw["week"] == {"season_index": 0, "week": ordinal + 1}
        ranking = CalendarOfficialRankingSnapshot.model_validate_json(json.dumps(raw))
        assert evidence.setdefault(str(ordinal), ranking.fingerprint) == ranking.fingerprint
    if ordinal == 50:
        for row in saved["entry_portfolio"]["edition_lists"]:
            if row["edition_id"] == EARLY:
                count = sum(app["origin"] == "main" for app in row["applications"])
                evidence["main_w51"] = max(evidence.get("main_w51", 0), count)
    draws = evidence.setdefault("frozen", {})
    for row in saved["state"]["editions"]:
        eid = row["edition"]["edition_id"]
        if eid not in draws and row.get("canonical_binding"):
            inputs = row["canonical_binding"]["draw_input"]
            assert inputs["event_id"] == eid
            _check_seats(row["draw"], inputs)
            item, = [item for item in _campaign().editions if item.source.edition_id == eid]
            _check_format(row["draw"], inputs, item.components.format_template)
            draws[eid] = row["draw"]["draw_input_fingerprint"]


def _check_format(draw, inputs, fmt):
    """The binding and the draw can agree with each other but violate the source template."""
    assert len(inputs["direct_main_player_ids"]) == fmt.direct_main_entrants
    # Empty WC fields are omitted on the wire. Retain the original bytes for the digest.
    assert len(inputs.get("wild_card_player_ids", [])) == fmt.main_wild_cards
    q_wild = inputs.get("qualification_wild_card_player_ids", [])
    assert len(set(q_wild)) == len(q_wild) == fmt.qualification_wild_cards
    assert len(inputs["main_seed_player_ids"]) == fmt.main_seeds
    assert len(inputs["qualification_seed_player_ids"]) == fmt.qualification_seeds
    assert len(draw["main"]["slots"]) == fmt.main_entrants + fmt.main_byes
    assert tuple(sum(bool(slot["player_id"]) for slot in section["slots"])
                 for section in draw["qualification_sections"]) == fmt.qualification_sections


def _check_seats(draw, inputs):
    """Compare every concrete seat and seed with the frozen list, including WC and Q placeholders."""
    assert draw["draw_input_fingerprint"] == canonical_hash(inputs)
    main = draw["main"]["slots"]
    sections = draw["qualification_sections"]
    ids = {section["section_id"] for section in sections}
    assert len(ids) == len(sections)
    assert Counter(s["placeholder_id"] for s in main if s.get("placeholder_id")) == Counter(ids)
    q = [s for section in sections for s in section["slots"]]
    direct = inputs["direct_main_player_ids"] + inputs.get("wild_card_player_ids", [])
    qualifying = inputs["qualification_player_ids"]
    assert set(inputs.get("qualification_wild_card_player_ids", [])) <= set(qualifying)
    assert len(set(direct + qualifying)) == len(direct + qualifying)
    for slots, players, seeds in ((main, direct, inputs["main_seed_player_ids"]),
                                  (q, qualifying, inputs["qualification_seed_player_ids"])):
        assert Counter(s["player_id"] for s in slots if s["player_id"]) == Counter(players)
        seeded = [(s["seed_number"], s["player_id"]) for s in slots if s.get("seed_number") is not None]
        assert sorted(seeded) == list(enumerate(seeds, 1))


def _copy_db(source, target):
    if source.is_symlink() or not source.is_file():
        raise ValueError("Expected private managed database")
    target.touch(mode=0o600, exist_ok=False)
    with closing(sqlite3.connect(source.as_uri() + "?mode=ro", uri=True)) as src:
        with closing(sqlite3.connect(target)) as dst:
            src.backup(dst)
            assert dst.execute("PRAGMA quick_check").fetchall() == [("ok",)]


def _copy_stopped(root, dest):
    """Only for the just-created, stopped, single-Run test installation."""
    database, = (root / "runs").glob("*/career.sqlite")
    if database.resolve() != database or root.resolve() != root:
        raise ValueError("Use the disposable test root directly")
    dest.mkdir(mode=0o700, exist_ok=False)
    (dest / "runs").mkdir(mode=0o700)
    copy = dest / database.relative_to(root)
    copy.parent.mkdir(mode=0o700)
    _copy_db(root / "catalogue.sqlite", dest / "catalogue.sqlite")
    _copy_db(database, copy)
    return copy


def _rows(rows):
    return [(row["rank"], row["player_id"], row["points"]) for row in rows]


def _verify_page(page, saved, offset):
    assert page["run_id"] == saved["run_id"] and page["viewer_branch_id"] == saved["branch_id"]
    assert page["revision_id"] == saved["saved_head_revision_id"]
    ranking = saved["state"]["rankings"][-1]
    assert page["ranking_week"] == ranking["week"]
    total = len(ranking["rows"])
    assert page["total_rows"] == total and page["offset"] == offset
    assert page["next_offset"] == (offset + 30 if offset + 30 < total else None)
    assert _rows(page["rows"]) == _rows(ranking["rows"][offset:offset+30])


def _viewer(client, saved):
    path = f"/viewer/gen2/runs/{saved['run_id']}/ranking"
    first = call(client, "GET", path, 200).json()
    _verify_page(first, saved, 0)
    pinned = f"{path}?revision_id={first['revision_id']}"
    size = len(saved["state"]["rankings"][-1]["rows"])
    for offset in range(30, size, 30):
        _verify_page(call(client, "GET", f"{pinned}&offset={offset}", 200).json(), saved, offset)
    return pinned, first


def _draw(view, target, split, evidence):
    if target not in (8, 55):
        return
    eid = EVENT if split else f"synthetic-large-{target // 52}-1"
    row, = [e for e in view["state"]["editions"] if e["edition"]["edition_id"] == eid]
    inputs = row["canonical_binding"]["draw_input"]
    assert inputs["event_id"] == eid
    if not split:
        if target == 55:
            assert evidence["main_w51"] > 0
        _check_seats(row["draw"], inputs)
        pinned = _first_draw(view, eid, evidence[str(RANKING_ORDINAL[target])])
        assert evidence["frozen"][eid] == pinned
        return pinned
    return canonical_hash(inputs)


def _check_publication(saved, target, earned):
    """The ten-event profile cannot hit Best 15, so every still-valid result must count."""
    ranking = saved["state"]["rankings"][-1]
    assert ranking["week"] == {"season_index": target // 52, "week": target % 52 + 1}
    retired = {row["player_id"] for row in saved["players"] if row["status"] == "retired"}
    positive = {row["player_id"] for row in ranking["rows"] if row["points"] > 0}
    assert positive == earned.keys() - retired
    _check_ranked_points(ranking, earned)
    if target in (61, 62):
        counted = {r["edition_id"] for row in ranking["rows"] for r in row["counted_results"]}
        assert ("synthetic-large-0-1" in counted) == (target == 61)
        assert "synthetic-large-1-1" in counted


def _completed(client, career, saved, target, split):
    url = route(career, "calendar-tour")
    if split:
        ids = [] if target < 10 else [EVENT]
        expected = 0 if target < 10 else 11
        fixtures = {}
    else:
        fixtures = {item.source.edition_id: item for item in _campaign().editions
                    if item.source.schedule.main[-1].week.ordinal < target}
        ids, expected = list(fixtures), ATP_MATCHES[target]
    matches = set()
    earned = defaultdict(dict)
    rallies = 0
    for eid in ids:
        evidence = played_evidence(client, url, saved, eid)
        if split:
            assert len(evidence["results"]) == 12
        else:
            item = fixtures[eid]
            awards = _verify_awards(item, evidence)
            _record_active_awards(earned, awards, eid, item.source.schedule.main[-1].week.ordinal, target)
        for match in evidence["matches"]:
            assert match["match_id"] not in matches and match["rally_count"] > 0
            matches.add(match["match_id"])
            rallies += match["rally_count"]
    assert len(matches) == expected
    if not split:
        _check_publication(saved, target, earned)
    return len(matches), rallies


def _leg(base, career, current, target, evidence, receipts):
    start = position(current)[0]
    assert start < target
    policy = Policy(current["saved_head_revision_id"], target, 1000, 231,
                    execute_reviewed=True, confirm_results=True,
                    expected_position=stable_saved_position(current), expected_receipt_ordinal=start)

    def checkpoint(value):
        if os.name == "posix":
            publish_receipt(receipts, value)
        if value["steps"] and value["steps"][-1]["action"].endswith("transition"):
            print("Saved ordinal", value["ordinal"], "head", value["saved_head"], flush=True)

    report = run(_Tour(base, career, evidence), policy, checkpoint=checkpoint)
    assert report["reason"] == "target_reached", (report["reason"], report["ordinal"], report.get("detail_code"))
    assert report["ordinal"] == target
    actions = [step["action"] for step in report["steps"]]
    assert actions.count("season-transition") == target // 52 - start // 52
    assert actions.count("transition") + actions.count("season-transition") == target - start
    return report


def _tour(client, career):
    view = call(client, "GET", route(career, "calendar-tour"), 200).json()
    assert view["saved"] and view["run_id"] == career["run_id"] and view["branch_id"] == career["branch_id"]
    return view


def _hidden_future(client, saved):
    path = f"/viewer/gen2/runs/{saved['run_id']}/entry-history?edition_id="
    future = "synthetic-large-1-4"
    hidden = call(client, "GET", path + future, 200).json()
    unknown = call(client, "GET", path + "unknown-edition", 200).json()
    assert hidden == {**unknown, "edition_id": future} and hidden["rows"] == []


def _check_reopened(client, career, saved, report, evidence, previous):
    ordinal = report["ordinal"]
    assert stable_saved_position(saved) == report["saved_position"]
    assert saved["saved_head_revision_id"] == report["saved_head"] and position(saved)[0] == ordinal
    split = evidence is None
    draw = _draw(saved, ordinal, split, evidence)
    count, rallies = _completed(client, career, saved, ordinal, split)
    if previous:
        path, first = previous
        assert call(client, "GET", path, 200).json() == first
    publication = _viewer(client, saved)
    if not split and ordinal <= 57:
        _hidden_future(client, saved)
    assert stable_saved_position(_tour(client, career)) == report["saved_position"]
    ranking = saved["state"]["rankings"][-1]
    outcome = {
        "ordinal": ordinal, "matches": count, "rallies": rallies, "actions": dict(Counter(
            step["action"] for step in report["steps"])),
        "head": report["saved_head"], "tour": saved["tour_fingerprint"], "draw": draw,
        "position": report["saved_position"], "ranking_rows": len(ranking["rows"]),
        "ranking_digest": canonical_hash(ranking), "ranking_week": ranking["week"],
        "standing_digest": canonical_hash(_rows(ranking["rows"])),
    }
    print("Verified", json.dumps(outcome, sort_keys=True), flush=True)
    return publication, outcome


def _audit(database, career, original, report, count):
    result = subprocess.run(
        invoke("audit", database, "--run", career["run_id"], "--branch", career["branch_id"]),
        check=True, capture_output=True, text=True, timeout=14400,
    )
    audit = json.loads(result.stdout)
    assert audit["anchor"] == "not-used" and audit["started_at"] == original
    assert audit["head"] == report["saved_head"] and audit["steps"] == count
    # L5 reports the revisions replayed after the creation root.
    assert audit["revisions"] == count
    return {key: audit[key] for key in ("anchor", "started_at", "head", "steps", "revisions")}


def _record(directory, name, value):
    with (directory / name).open("x", encoding="utf-8") as file:
        json.dump(value, file, sort_keys=True, indent=2)
        file.write("\n")


def exercise(directory, profile):
    started = perf_counter()
    root = directory / "managed"
    receipts = directory / "receipts"
    receipts.mkdir(mode=0o700, exist_ok=False)
    split = profile == "split"
    if not split:
        assert preflight(_campaign())["source"] == DIGEST
    evidence = None if split else {}
    previous = report = None
    checkpoints = []
    steps = 0
    for target in (*CHECKS[profile], None):
        with serve_managed(root) as (client, base, _):
            client.opener = _LongRead(client.opener)
            if report is None:
                career = _admit(client) if split else _review(client)
                assert career["profile_id"] == (PROFILE if split else KEY)
            current = _tour(client, career)
            if report is None:
                assert position(current)[0] == 0
                original = current["saved_head_revision_id"]
            else:
                previous, outcome = _check_reopened(client, career, current, report, evidence, previous)
                checkpoints.append(outcome)
                _record(directory, f"verified-{outcome['ordinal']}.json", outcome)
            if target is None:
                break
            report = _leg(base, career, current, target, evidence, receipts)
            steps += len(report["steps"])
            assert stable_saved_position(_tour(client, career)) == report["saved_position"]
            _record(directory, f"leg-{target}.json", report)
        dest = directory / f"after-{target}"
        database = _copy_stopped(root, dest)
        root = dest
    audit = _audit(database, career, original, report, steps)
    if profile == "atp-full":
        assert set(evidence["frozen"]) == {item.source.edition_id for item in _campaign().editions}
    summary = {
        "schema_version": "synthetic_managed_w52_run.v1", "historical_edition_credit": 0,
        "profile": career["profile_id"], "checks": checkpoints, "root_replay": audit,
        "pre_draw_publications": evidence,
    }
    _record(directory, "summary.json", summary)
    print("Managed root Replay", profile, json.dumps(audit), "seconds", round(perf_counter()-started, 2), flush=True)
    return summary


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Enable assertions for the managed acceptance")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("profile", choices=CHECKS)
    parser.add_argument("--private-run", type=Path, help="Retain the test installation in a new private directory")
    args = parser.parse_args()
    if args.private_run:
        directory = args.private_run.resolve()
        if directory.is_relative_to(Path(__file__).resolve().parents[2]):
            parser.error("Keep career databases outside the checkout")
        directory.mkdir(mode=0o700, exist_ok=False)
        exercise(directory, args.profile)
    else:
        with TemporaryDirectory(prefix="managed-w52-check-") as directory:
            exercise(Path(directory).resolve(), args.profile)
