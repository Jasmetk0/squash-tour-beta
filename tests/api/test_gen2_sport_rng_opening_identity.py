"""Use actual native opening players as the candidate v3 sporting identity.

This covers the generation/preview path only. Signed L5 continuation and old
Saved compatibility are handled by the separate native Fork/legacy tests.
"""

import hashlib
import json
import subprocess
import sys

import pytest


# Frozen from the same exact checkout on Linux 3.11/3.12 and Windows 3.12.
# These witnesses cover the current legacy opening generation + v3 candidate streams.
EXPECTED_WITNESSES = {
    52: {
        "802": (
            "c43d934ec42767973e95a062b05ea0bfe3a027d3ea2edd87f767b64c96041650",
            "cc7a1847b96b1ea755205b02046fe57dfa0f7e0c2d118a01a98b3482625168b3",
        ),
        "803": (
            "56b41fb01473d349f1dc91015f2115acf6e8802cc32875301bcfff8d878cf625",
            "eebfdc769c013481883f4d684fee98239352db4c452b57086798b2e2e409dccf",
        ),
    },
    61: {
        "802": (
            "c7f6c5ef827110cc669aabb3c156ceafa2f24c7c7a7af1a8cfbab3aee27de1a6",
            "6be33e1396fadff017b686106fd41c1b834b581a6e83f1694df46e48012c21e0",
        ),
        "803": (
            "96467a5e21c247fc0ae53f3735dc042b5cf708375540f809e31097407e27ce84",
            "5bfef1fc62c9cf363968bbe70868b5cee9a814beeda8a4851f13ae597fe6651d",
        ),
    },
}


@pytest.mark.smoke
@pytest.mark.parametrize("width, offset", [(52, 1), (61, 37)])
def test_v3_opening_identity_survives_run_rename_and_horizon_extension(width, offset):
    subprocess.run(
        [sys.executable, "-m", "tests.api.test_gen2_sport_rng_opening_identity",
         str(width), str(offset)],
        check=True,
        timeout=120,
    )


def roster(world):
    players = {p.player_id: p for p in world.players}
    assert len(players) == len(world.players) == 24
    assert all(
        p.source_pool_player_id == p.player_id
        and p.source_generation == "initial_pool"
        and not p.manual_override
        for p in players.values()
    )
    return players


def player_value(player):
    # The two explicitly owned bootstrap receipt fields follow the
    # reviewed input fingerprint; every other generated field must match.
    return player.model_dump(mode="json", exclude={"bootstrap_id", "bootstrap_fingerprint"})


def draws(world, width):
    from beta_engine.domain.players.sport_rng_v3 import PlayerRandomV3

    result = {}
    for pid in roster(world):
        stream = PlayerRandomV3(seed=world.bootstrap_seed, player_key=pid)
        result[pid] = (
            stream.opening_draw(), stream.opening_token(), stream.weekly_draw(-1),
            stream.weekly_draw(0), stream.weekly_draw(width), stream.entry_token(0),
            stream.level_digest(), stream.group_digest("Technical"),
            stream.weekly_digest(1),
        )
    return result

# Export an independently encoded, field-complete witness for comparing
# actual job results across OS/interpreter boundaries. The receipt fields
# omitted above are the only exclusions; each row can be compared on its own.
def digest(value):
    return hashlib.sha256(json.dumps(
        value, sort_keys=True, separators=(",", ":"), ensure_ascii=False,
    ).encode("utf-8")).hexdigest()


def witness(players, streams):
    return {
        "roster": digest({pid: player_value(p) for pid, p in players.items()}),
        "streams": digest(streams),
        "players": {pid: digest(player_value(p)) for pid, p in players.items()},
    }


def _check_alternatives(source_pair, alternatives, width):
    source, source_origin = source_pair
    first = roster(source)
    expected_draws = draws(source, width)
    for world, origin in alternatives:
        assert world.run_id != source.run_id
        assert world.branch_id != source.branch_id
        assert origin["revision_id"] != source_origin["revision_id"]
        assert world.bootstrap_fingerprint != source.bootstrap_fingerprint
        assert world.fingerprint != source.fingerprint
        actual = roster(world)
        assert set(actual) == set(first)
        for pid, player in first.items():
            assert player_value(actual[pid]) == player_value(player), pid
        assert draws(world, width) == expected_draws
    return first, expected_draws


def _check(width, offset):
    from beta_engine.experiment_gen2.internal import configure_internal_runtime

    configure_internal_runtime()
    from beta_engine.domain.calendar.run_calendar import RunCalendar
    from beta_engine.domain.players.turn_pro_model import initial_turn_pro_draw
    from beta_engine.experiment_gen2.native_creation import (
        RunCalendarInitialPoolPreviewRequest,
        _prepare,
    )

    generation = RunCalendarInitialPoolPreviewRequest(
        world_package_id="official_fax_world", target_pool_size=24, seed=802,
    )

    def opening(name, seasons, request=generation):
        prepared, origin = _prepare(
            name, RunCalendar(width, offset, 2030, seasons), request, None,
            weekly_rng="logical-week.v2",
        )
        return prepared.world, origin

    source, source_origin = opening("RNG reference", 2)
    renamed, renamed_origin = opening("Renamed RNG reference", 2)
    extended, extended_origin = opening("RNG reference", 5)
    different, different_origin = opening(
        "RNG reference", 2, generation.model_copy(update={"seed": 803}),
    )

    first, expected_draws = _check_alternatives(
        (source, source_origin), ((renamed, renamed_origin), (extended, extended_origin)), width
    )

    # These actual stable keys do not imply that the old opening decision is
    # stable across names: its draw still takes the technical Run identity.
    assert any(
        initial_turn_pro_draw(seed=802, run_id=source.run_id, player_id=pid)
        != initial_turn_pro_draw(seed=802, run_id=renamed.run_id, player_id=pid)
        for pid in first
    )

    # The generation seed, in contrast, is an intentional sporting input.
    assert different_origin["revision_id"] != source_origin["revision_id"]
    other = roster(different)
    shared = set(first) & set(other)
    assert shared
    assert any(first[pid].source_generation_fingerprint
               != other[pid].source_generation_fingerprint for pid in shared)
    changed_draws = draws(different, width)
    assert all(changed_draws[pid] != expected_draws[pid] for pid in shared)

    proof = {
        "width": width, "offset": offset,
        "802": witness(first, expected_draws),
        "803": witness(other, changed_draws),
    }
    print("RNG_OPENING_WITNESS " + json.dumps(
        proof, sort_keys=True, separators=(",", ":"),
    ), flush=True)
    for seed, expected in EXPECTED_WITNESSES[width].items():
        result = proof[seed]
        assert (result["roster"], result["streams"]) == expected, (width, seed)


if __name__ == "__main__":
    _check(*map(int, sys.argv[1:]))
