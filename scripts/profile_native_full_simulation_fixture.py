"""Prepare disposable Saved-draw snapshots with the pinned project's real schedule."""

import argparse
import json
import runpy
import sqlite3
from pathlib import Path

from scripts import repro_w16_draw_save as repro
from tests.api import test_calendar_tour_flow as tour

parser = argparse.ArgumentParser()
parser.add_argument("fixture", type=Path)
parser.add_argument("output", type=Path)
parser.add_argument("--harness", type=Path, required=True)
parser.add_argument("--setup-timeout", type=int, default=120)
args = parser.parse_args()
if args.setup_timeout != 120:
    repro.install_request_log(args.setup_timeout, extend_save=True)
checksums = {
    "after-W09.sqlite": "917941ef571783d971cb67fe87c742d123364bde3181b9bbfd55469aa7ad5977",
    "after-W15.sqlite": "3f443dd390dab3a97891f04929cbca2e402efdf444f0e5a66cd4d7584593a304",
}
args.output.mkdir(parents=True, exist_ok=False)
database = args.output / "prepare.sqlite"
repro.copy_input(args.fixture, checksums[args.fixture.name], database)
repro.deterministic_ids(f"full-2006:prepare:{args.fixture.name}")
ns = runpy.run_path(str(args.harness), run_name="full_2006_fixture")
schedule = ns["make_schedule"](5, 60, profile="compatible")
with repro.start(database) as server:
    view = tour.inspect(server)
    week = view["state"]["week"]["week"]
    editions = tuple(e for e in schedule if (e.season, e.week) == (0, week))
    assert editions
    world = server.app.state.runtime.repository.get_initial_world(
        run_id="run", branch_id="branch"
    )
    initial = (
        world.initial_turn_pro.professional_player_ids
        if world.lifecycle_policy.requires_turn_pro
        else [p.player_id for p in world.players]
    )
    active = {p["player_id"] for p in view["players"]}
    eligible = sorted(set(initial) & active)
    base = week * 19 % len(eligible)
    fields = {
        e.edition_id: [
            eligible[(base + e.entrant_offset + n) % len(eligible)]
            for n in range(e.size)
        ]
        for e in editions
    }
    assert len({pid for entrants in fields.values() for pid in entrants}) == sum(
        map(len, fields.values())
    )
    print(
        "COLD_INSPECT",
        week,
        len(active),
        len(view["state"]["editions"]),
        [(e.edition_id, e.size) for e in editions],
        flush=True,
    )
    for event in editions:
        eid = event.edition_id
        for action in ("submit", "approve", "draw"):
            data = {"player_ids": fields[eid]} if action == "submit" else None
            tour.execute(
                server,
                tour.command(
                    view, action, name=f"{eid}:{action}", edition_id=eid, data=data
                ),
            )
            if action != "draw":
                view = tour.inspect(server)
            print("SETUP", eid, action, flush=True)
        tour.save_tour(server)
        view = tour.inspect(server)
        print("SETUP", eid, "save", flush=True)
    assert (
        view["saved"]
        and view["next_slot"]["matches"]
        and not view["next_slot"]["conflicts"]
    )
    meta = {
        "source_sha256": checksums[args.fixture.name],
        "week": week,
        "players": len(view["players"]),
        "all_editions": len(view["state"]["editions"]),
        "editions": {eid: len(players) for eid, players in fields.items()},
        "source_head": view["saved_head_revision_id"],
        **repro.backup(database, args.output / "input.sqlite"),
    }
    with sqlite3.connect(
        (args.output / "input.sqlite").as_uri() + "?mode=ro", uri=True
    ) as db:
        meta["revisions"] = db.execute(
            "select count(*) from branch_saved_revisions"
        ).fetchone()[0]
    (args.output / "input.json").write_text(json.dumps(meta, indent=2) + "\n")
    print("PREPARED", json.dumps(meta), flush=True)
database.unlink()
