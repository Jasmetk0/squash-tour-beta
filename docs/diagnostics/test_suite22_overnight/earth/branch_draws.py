"""Independently replay W3 player development from a completed synthetic FIFA backup.

Use only the read-only seed made by aligned.py, outside timed pytest. Never
open a live database. Compare both owners with the real continuation and
Restore evidence gathered by cold.py in its own fresh interpreter.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sqlite3
from contextlib import closing
from copy import deepcopy
from pathlib import Path

from cold import player_records
from measure import FIFA

from beta_engine.domain.players.lifecycle import PlayerLifecycleWeekState
from beta_engine.domain.players.sporting import (
    ATTRIBUTE_TO_GROUP,
    CANONICAL_PLAYER_ATTRIBUTES,
    CompletedWeekSportingContext,
    PlayerSportingWeekState,
)
from beta_engine.domain.rankings.official import RankingWeek
from beta_engine.infrastructure.db.player_sporting_state import (
    stage_sporting_transition,
)
from scripts.profile_native_week_ab import digest, file_sha, git, require, write

W2 = RankingWeek(season_index=0, week=2)
W3 = RankingWeek(season_index=0, week=3)
TYPES = {
    "player_sporting_week_states": PlayerSportingWeekState,
    "player_lifecycle_week_states": PlayerLifecycleWeekState,
    "completed_week_sporting_contexts": CompletedWeekSportingContext,
}
ARMS = ("a2", "b2")


def get(db, table, owner, week):
    model = TYPES[table]
    rows = db.execute(
        f'SELECT fingerprint, payload_json FROM "{table}" WHERE run_id=? AND branch_id=? AND week_ordinal=?',
        (*owner, week.ordinal),
    )
    ((fingerprint, payload),) = rows
    state = model.model_validate_json(payload)
    require((state.run_id, state.branch_id) == owner, "Wrong owner")
    require(state.fingerprint == fingerprint, "Changed signed state")
    require(
        getattr(state, "week", None) == week
        or getattr(state, "completed_week", None) == week,
        "Wrong week",
    )
    return state


def roll(state, context, player, attribute):
    parts = (
        state.run_id,
        state.branch_id,
        state.fingerprint,
        state.week.ordinal,
        state.effective_development_policy.policy_id,
        context.fingerprint,
        player,
        attribute,
    )
    data = "|".join(map(str, parts)).encode()
    return int.from_bytes(hashlib.blake2b(data, digest_size=8).digest(), "big") % 10000


def verify_value(player, age, policy, name, draw):
    adjusted = age - policy.timing_shift(player.development_timing)
    physical = ATTRIBUTE_TO_GROUP[name] in ("Physical", "Move")
    decline = policy.physical_decline_age if physical else policy.other_decline_age
    direction = 1 if adjusted <= policy.growth_end_age else -int(adjusted >= decline)
    form = (
        player.current_form - player.long_term_form_norm
    ) * policy.form_influence_basis_points
    threshold = max(0, policy.weekly_change_basis_points + form)
    old = player.attribute_value(name)
    new = min(200, max(0, old + (direction if draw < threshold else 0)))
    return {
        "player_sha256": digest(player.player_id),
        "age": age,
        "shifted_age": adjusted,
        "attribute": name,
        "before": old,
        "after": new,
        "draw": draw,
        "threshold": threshold,
    }


def draws(before, context, lifecycle, after):
    changes = []
    vector = []
    ages = {p.player_id: p.age for p in lifecycle.players}
    for a, b in zip(before.players, after.players, strict=True):
        require(a.player_id == b.player_id, "Unexpected player")
        for name in CANONICAL_PLAYER_ATTRIBUTES:
            draw = roll(before, context, a.player_id, name)
            vector.append(draw)
            result = verify_value(
                a, ages[a.player_id], before.effective_development_policy, name, draw
            )
            require(
                result["after"] == b.attribute_value(name), "Weekly attribute mismatch"
            )
            if result["before"] != result["after"]:
                changes.append(result)
    require(len(vector) == 8 * 57, "Wrong attribute coverage")
    return {"count": len(vector), "draws_sha256": digest(vector), "changes": changes}


def project(db, owner, empty_week):
    before = get(db, "player_sporting_week_states", owner, W2)
    lifecycle = get(db, "player_lifecycle_week_states", owner, W2)
    context = empty_week.model_copy(update={"branch_id": owner[1]})
    after = stage_sporting_transition(
        predecessor=before, context=context, lifecycle=lifecycle, target=W3
    )
    return {
        "before_sha256": digest(before.model_dump(mode="json")),
        "after_sha256": digest(after.model_dump(mode="json")),
        "players_before": player_records(before),
        "players_after": player_records(after),
        "ages_sha256": digest([(p.player_id, p.age) for p in lifecycle.players]),
        "ids_sha256": digest(sorted(p.player_id for p in after.players)),
        "context_fingerprint": context.fingerprint,
        "predecessor_fingerprint": before.fingerprint,
        **draws(before, context, lifecycle, after),
    }


def replay(db):
    source, target = db.execute(
        "SELECT run_id,branch_id,forked_from_branch_id FROM run_branches ORDER BY forked_from_branch_id IS NOT NULL"
    )
    require(
        source[-1] is None and target[0] == source[0] and target[-1] == source[1],
        "Unexpected fork",
    )
    context = get(db, "completed_week_sporting_contexts", target[:2], W2)
    require(
        len(context.source_fingerprints) == 1
        and context.terminal_sporting_fingerprint is None,
        "Not an empty week",
    )
    require(
        not any(item.count for item in context.competitive_match_counts),
        "Nonzero match count",
    )
    a = project(db, source[:2], context)
    b = project(db, target[:2], context)
    observed = get(db, "player_sporting_week_states", target[:2], W3)
    require(
        b["after_sha256"] == digest(observed.model_dump(mode="json")),
        "Wrong fork projection",
    )
    for key in ("ids_sha256", "players_before", "ages_sha256"):
        require(a[key] == b[key], f"Different predecessor roster {key}")
    return {
        "calendar_evidence": context.source_fingerprints[0],
        "source": a,
        "target": b,
    }


def private_seed(directory, expected):
    seed = directory / "seed.sqlite"
    require(
        seed.is_absolute() and seed.resolve(strict=True) == seed,
        "Use a canonical input path",
    )
    status = seed.stat()
    require(
        seed.is_file() and status.st_nlink == 1 and not status.st_mode & 0o222,
        "Expected a read-only seed",
    )
    require(not list(directory.glob("seed.sqlite-*")), "Unexpected SQLite sidecar")
    require(file_sha(seed) == expected, "Seed digest mismatch")
    return seed


def inspect(directory, output):
    report = json.loads((directory / "report.json").read_text(encoding="utf-8"))
    pin = git("rev-parse", "HEAD")
    require(
        not git("status", "--porcelain") and report["metadata"]["commit"] == pin,
        "Wrong checkout",
    )
    require(
        report["node"] == FIFA and report["passed"] and report["fixed_ids"],
        "Expected aligned FIFA",
    )
    sha = report["seed_sha256"]
    seed = private_seed(directory, sha)
    with closing(
        sqlite3.connect(seed.as_uri() + "?mode=ro&immutable=1", uri=True)
    ) as db:
        db.execute("PRAGMA query_only=ON")
        facts = replay(db)
    private_seed(directory, sha)
    write(
        output,
        {
            "commit": pin,
            "driver_sha256": file_sha(Path(__file__)),
            "seed_sha256": sha,
            "projections": facts,
        },
    )


def verify(proof, control):
    require(
        proof["commit"] == control["commit"]
        and proof["seed_sha256"] == control["seed_sha256"],
        "Wrong backup",
    )
    require(control["passed"] and control["seed_unchanged"], "Failed continuation")
    stages = control["stages"]
    observed = stages["both_week_3"]
    source, target = (proof["projections"][k] for k in ("source", "target"))
    require(
        source["before_sha256"]
        == stages["read_reopened_positions"]["source_w2_sporting_sha256"],
        "Wrong W2 source",
    )
    require(
        [source["after_sha256"], target["after_sha256"]]
        == observed["branch_sporting_hashes"],
        "Wrong W3 owners",
    )
    require(
        [source["players_after"], target["players_after"]]
        == observed["players_sha256"],
        "Different W3 players",
    )
    require(
        source["ids_sha256"] == target["ids_sha256"] == observed["player_ids_sha256"],
        "IDs differ",
    )


def negative_controls(proof, control):
    rejected = {}
    for key in ("before_sha256", "after_sha256", "players_after", "ids_sha256"):
        changed = deepcopy(proof)
        changed["projections"]["source"][key] = "0" * 64
        try:
            verify(changed, control)
        except ValueError as exc:
            rejected[key] = str(exc)
    require(len(rejected) == 4, "Accepted false owner observations")
    return rejected


def compare(directory, output):
    arms = {}
    for arm in ARMS:
        proof = json.loads(
            (directory / f"draws-{arm}.json").read_text(encoding="utf-8")
        )
        control = json.loads(
            (directory / f"cold-{arm}" / "cold.json").read_text(encoding="utf-8")
        )
        require(proof["driver_sha256"] == file_sha(Path(__file__)), "Wrong observer")
        verify(proof, control)
        arms[arm] = dict(**proof, rejected=negative_controls(proof, control))
    require(
        arms["a2"]["projections"] == arms["b2"]["projections"],
        "Owners differ across checkouts",
    )
    write(output, arms)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation", choices=("inspect", "compare"))
    parser.add_argument("directory", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    {"inspect": inspect, "compare": compare}[args.operation](
        args.directory, args.output
    )
