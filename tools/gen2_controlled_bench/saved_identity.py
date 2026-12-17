"""Controlled Linux reproduction: authentic Save identity versus sporting inputs.

The only treatment is a reproducible sequence of valid UUID spellings at the
actual Admin Save issuer. No persisted event, receipt, seed or checkpoint is
edited; existing readers and independent anchor-free audit must accept both.
"""
import argparse
import asyncio
import json
from contextlib import contextmanager
from itertools import count
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from uuid import UUID

from tests.api import test_gen2_native_qmain_mixed_campaign as campaign
from tests.api.test_gen2_native_qmain_season_campaign import _advance_to
from tests.support import gen2_native


def _arm(root, offset, *, full):
    from beta_engine.api import gen2_admin
    from beta_engine.domain.run_packages import canonical_hash

    root.mkdir()
    with patch.object(campaign, "NativeScenario", lambda **kw: gen2_native.NativeScenario(**{**kw, "population": 64})):
        career = campaign._create(root)
    app = gen2_admin.create_gen2_admin_app(career.database, career.run, career.source)

    @contextmanager
    def serving():
        ctx = app.router.lifespan_context(app)
        loop.run_until_complete(ctx.__aenter__())
        try:
            yield
        finally:
            loop.run_until_complete(ctx.__aexit__(None, None, None))
            loop.close()

    loop = asyncio.new_event_loop()

    def call(method, route, expected, body=None):
        async def request():
            scope = {
                "type": "http", "asgi": {"version": "3.0"}, "http_version": "1.1",
                "method": method, "path": route, "root_path": "", "query_string": b"",
                "scheme": "http", "server": ("localhost", 80), "client": ("localhost", 1234),
                "headers": [(b"content-type", b"application/json")],
            }
            events = []

            async def receive():
                return {"type": "http.request", "body": b"" if body is None else json.dumps(body).encode()}

            async def send(event):
                events.append(event)

            await app(scope, receive, send)
            content = b"".join(event.get("body", b"") for event in events)
            assert events[0]["status"] == expected, (method, route, content)
            return json.loads(content)

        return loop.run_until_complete(request())

    def full_players(runtime):
        return [r.model_dump(mode="json") for r in runtime.cp.players]

    records = []

    @contextmanager
    def capture_save():
        original = gen2_native.NativeTour.save

        def save(tour, **kwargs):
            view = original(tour, **kwargs)
            runtime = app.state.gen2
            event = runtime.cp.events[-1] if runtime.cp.events else None
            event = getattr(event, "advance", event)
            records.append({
                "week": [runtime.cp.week.season_index, runtime.cp.week.week],
                "saved": runtime.head_id,
                "checkpoint": view["checkpoint_fingerprint"],
                "player_state": canonical_hash(full_players(runtime)),
                "attribute_state": canonical_hash([(p.player_id, p.attributes) for p in runtime.cp.players]),
                "seed": getattr(event, "seed", None),
                "event_owner": getattr(event, "source_saved_head", None),
            })
            return view

        with patch.object(gen2_native.NativeTour, "save", save):
            yield

    ids = count(1)
    # Two distinct runs receive normal v4 UUIDs with distinct payload;
    # A and A-repeat are assigned exactly the same synthetic identity sequence.
    def uuid():
        return UUID(int=(offset << 64) | next(ids), version=4)
    with serving(), patch.object(gen2_native, "call", call), patch.object(
        gen2_admin, "uuid4", uuid,
    ), capture_save():
        tour = gen2_native.NativeTour(career.route(), None)
        runtime = app.state.gen2
        initial = {
            "opening": career.opening,
            "player_ids": [r.player_id for r in runtime.cp.players],
            "player_state": canonical_hash(full_players(runtime)),
            "checkpoint": tour.view()["checkpoint_fingerprint"],
        }
        rounds = {}
        groups = list(zip(campaign.Q_WEEKS, campaign.GROUPS, strict=True))
        for week, pair in groups if full else groups[:1]:
            fields = campaign._approve(tour, week, pair, _advance_to(tour, 0, week - 2))
            played = campaign._play(tour, week, pair, fields)
            rounds.update(played)
        final = _advance_to(tour, 1, 1) if full else tour.view()
        matches = {}
        for edition, mids in rounds.items():
            for mid in mids:
                result = runtime.match_detail(mid)
                matches[edition, mid] = {
                    "rallies": len(result.result.rally_log.events),
                    "seed": result.seed,
                    "participants": [p.player_id for p in result.canonical_projections],
                    "input_context": canonical_hash(result.input_context.model_dump(mode="json")),
                    "health": canonical_hash(result.effective_health.model_dump(mode="json")),
                    "saved": result.source_saved_head,
                    "authenticated_record": canonical_hash(result.model_dump(mode="json")),
                }
    audit = career.audit()
    assert audit["anchor"] == "not-used" and audit["head"] == final["saved_head_revision_id"]
    return initial, records, matches, audit["steps"]


def run(root, *, full, control=False):
    from beta_engine.experiment_gen2.internal import configure_internal_runtime

    configure_internal_runtime()
    a, b = _arm(root / "a", 19, full=full), _arm(root / "b", 23, full=full)
    if control:
        assert _arm(root / "a-repeated", 19, full=full) == a
    assert a[0] == b[0]
    pairs = list(zip(a[1], b[1], strict=True))
    assert a[3] == b[3]
    assert len(a[0]["player_ids"]) == 64
    assert len(a[2]) == len(b[2]) == (36 if full else 12)
    if full:
        assert len(pairs) > 52 and a[3] == 82
    first_cp = next(i for i, (x, y) in enumerate(pairs) if x["checkpoint"] != y["checkpoint"])
    first_player = next(i for i, (x, y) in enumerate(pairs) if x["attribute_state"] != y["attribute_state"])
    assert first_cp < first_player
    assert all(x["seed"] == y["seed"] for x, y in pairs)
    # Compare complete sporting inputs in real matches, but distinguish which
    # draw nodes were played by different qualifiers after earlier sport diverged.
    assert a[2].keys() == b[2].keys()
    same_seed = all(a[2][k]["seed"] == b[2][k]["seed"] for k in a[2])
    different_inputs = sum(a[2][k]["input_context"] != b[2][k]["input_context"] for k in a[2])
    different_participants = sum(a[2][k]["participants"] != b[2][k]["participants"] for k in a[2])
    counts = [sum(row["rallies"] for row in arm[2].values()) for arm in (a, b)]
    changed_rallies = sum(a[2][k]["rallies"] != b[2][k]["rallies"] for k in a[2])
    different_health = sum(a[2][k]["health"] != b[2][k]["health"] for k in a[2])
    same_pair_changed_rallies = sum(
        a[2][k]["participants"] == b[2][k]["participants"]
        and a[2][k]["rallies"] != b[2][k]["rallies"] for k in a[2]
    )
    assert same_seed
    # In the bounded first cohort, newly different weekly attributes need
    # not change any available participant's scores yet. The full-year proof
    # requires different actual match input and a differing rally count.
    if full:
        assert different_inputs > 0 and changed_rallies > 0
    return {
        "same_opening_world": True,
        "same_UUID_stream_repeat_equal": True if control else None,
        "match_count_per_arm": len(a[2]),
        "package": a[0]["opening"]["edition_package"]["source_fingerprint"],
        "initial_population": len(a[0]["player_ids"]),
        "first_checkpoint_difference": pairs[first_cp],
        "first_player_state_difference": pairs[first_player],
        "match_seeds_equal": same_seed,
        "matches_with_different_context": different_inputs,
        "matches_with_different_participants": different_participants,
        "matches_with_different_health": different_health,
        "matches_with_different_rally_counts": changed_rallies,
        "same_participant_matches_with_different_rally_counts": same_pair_changed_rallies,
        "rallies": counts,
        "replay_commands_per_arm": a[3],
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--full-year", action="store_true", help="Play three cohorts and actual S2 W1")
    parser.add_argument("--repeat-control", action="store_true", help="Repeat the first exact Save sequence")
    options = parser.parse_args()
    with TemporaryDirectory(prefix="gen2-saved-identity-") as directory:
        print(json.dumps(run(Path(directory), full=options.full_year, control=options.repeat_control), indent=2))
