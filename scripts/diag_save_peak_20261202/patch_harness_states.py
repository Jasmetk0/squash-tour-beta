"""Same inline harness edits as diag 5419753 run_w09_save_release_ab.sh."""
import sys
from pathlib import Path
p=Path(sys.argv[1])
s=p.read_text()
old="request.urlopen(http_request, timeout=7200)"
assert s.count(old)==1
import os as _os
# Normal 120 s transport bound. A diagnostic case may raise ONLY the transport
# timeout (HTTP_TIMEOUT_S); every request over 120 s is still recorded
# (over_120s) and reported as a performance violation, never waived.
s=s.replace(old,"request.urlopen(http_request, timeout=%d)" % int(_os.environ.get("HTTP_TIMEOUT_S", "120")))
old='            repeat = tour.inspect("repeat-unchanged")\n            assert normalized_view_digest(first) == normalized_view_digest(repeat)'
assert s.count(old)==1
s=s.replace(old,'''            for i in range(1):
                repeat = tour.inspect("repeat-unchanged-" + str(i+1))
                assert normalized_view_digest(first) == normalized_view_digest(repeat)''')
old='[sys.executable, __file__, "--root", str(args.root), "--restart-child"'
assert s.count(old)==1
s=s.replace(old,'[sys.executable, str(Path(__file__).with_name("profile_memory_lifetime.py")), "--root", str(args.root), "--restart-child"')
old="for i in range(3):\n                repeated = tour.inspect"
assert s.count(old)==1
s=s.replace(old, "for i in range(1):\n                repeated = tour.inspect")

SPORTING_PREPARATION = """            if True:
                # Preparation (not probed): the pinned play_week field stage for
                # this week's Editions, each followed by its explicit Save, so the
                # next global slot is playable. Then the measured change plays it.
                probe = __import__("save_phase_probe")
                probe.arm(False)
                from beta_engine.api.deps import build_runtime
                world = build_runtime(database_url=f"sqlite:///{database}").repository.get_initial_world(
                    run_id=args.run_id, branch_id=args.branch_id)
                if world.lifecycle_policy.requires_turn_pro:
                    pros = tuple(sorted(world.initial_turn_pro.professional_player_ids))
                else:
                    pros = tuple(sorted(p.player_id for p in world.players))
                del world
                prep = Flow(tour, "minimal")
                prep.view = first
                season, week_number = week["season_index"], week["week"]
                events = [e for e in schedule if e.week == week_number]
                client.stage = "prepare-draws"
                view = prep.current()
                active = {p["player_id"] for p in view["players"]}
                eligible = [pid for pid in pros if pid in active]
                base = (season * 127 + week_number * 19) % len(eligible)
                for e in events:
                    entrants = [eligible[(base + e.entrant_offset + n) % len(eligible)] for n in range(e.size)]
                    prep.run("submit", name=e.edition_id + ":submit", edition_id=e.edition_id,
                             data={"player_ids": entrants})
                    for action in ("approve", "draw"):
                        prep.run(action, name=e.edition_id + ":" + action, edition_id=e.edition_id)
                    prep.save()
                first = prep.current()
                assert first["saved"] and first.get("next_slot") is not None, "no playable global slot"
                client.stage = "draft-change"
                probe.arm(True)
                cmd = command(first, "next-slot", name="states-next-slot")
"""
import os
if os.environ.get("SAVE_SCENARIO") == "sporting":
    # Diagnostic variant: the Working Draft change plays the next real global
    # slot (MatchEngine) or, without one, performs the Week Transition, so the
    # explicit Save stores a CHANGED sporting checkpoint.
    old = '            if plan is not None:\n                flow = Flow(tour, "minimal")'
    assert s.count(old) == 1
    s = s.replace(old, SPORTING_PREPARATION + '            elif plan is not None and False:\n                flow = Flow(tour, "minimal")')
    old = '            result["states"] = {"command": cmd["action"], "edition_id": plan.edition_id if plan else None}'
    assert s.count(old) == 1
    s = s.replace(old, '            result["states"] = {"command": cmd["action"], "edition_id": None, "next_slot": first.get("next_slot"), "checkpoint_before": first.get("checkpoint_fingerprint"), "checkpoint_after": saved.get("checkpoint_fingerprint")}')
compile(s,str(p),"exec")
p.write_text(s)
