"""Disposable W8 MatchEngine rehearsal. No live Entry, slot, score or awards."""

from dataclasses import dataclass
from itertools import groupby

from sqlalchemy import text

from beta_engine.application.calendar_initial_world import CalendarInitialWorldState
from beta_engine.application.calendar_tour_service import CalendarTourService
from beta_engine.core import DeterministicRng
from beta_engine.domain.calendar.run_week_position import RunWeekPosition
from beta_engine.domain.matches.health import EffectiveMatchHealthSnapshot
from beta_engine.domain.matches.match_engine import MatchEngine
from beta_engine.domain.matches.models import MatchContext, MatchResult
from beta_engine.domain.players.calendar_canonical_match import canonical_participant
from beta_engine.domain.players.calendar_continuation_match import (
    continuation_effects, continuation_projections,
)
from beta_engine.domain.players.calendar_match_state import (
    CalendarMatchEffect, CalendarMatchStatePolicy,
)
from beta_engine.domain.players.calendar_native_competition import terminal_players
from beta_engine.domain.players.calendar_sporting_checkpoint import CalendarSportingCheckpoint
from beta_engine.domain.players.health import PlayerHealthProfile
from beta_engine.domain.players.sporting import PlayerSportingRecord
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.domain.tournaments.canonical_knockout_topology import project_canonical_draw_nodes
from beta_engine.domain.tournaments.knockout_run_schedule import (
    KnockoutRunSchedule, plan_knockout_run_matches,
)
from tests.support.synthetic_squash_entry import (
    SCOPE, _check_players, draw_proposal, saved_schedule,
)
from tests.support.synthetic_squash_packages import RULES, _resolve
from tests.support.synthetic_squash_plan import read_plan
from tests.support.synthetic_squash_updates import EARLY


@dataclass(frozen=True)
class Baseline:
    week: RunWeekPosition
    players: tuple[PlayerSportingRecord, ...]
    fingerprint: str


@dataclass(frozen=True)
class TrialMatch:
    result: MatchResult
    effects: tuple[CalendarMatchEffect, ...]
    baseline: str
    seed: int

    @property
    def fingerprint(self):
        return canonical_hash({
            "result": self.result.model_dump(mode="json"), "seed": self.seed,
            "effects": [e.model_dump(mode="json") for e in self.effects],
            "baseline": self.baseline,
        })


@dataclass(frozen=True)
class Inputs:
    world: CalendarInitialWorldState
    health: dict[str, PlayerHealthProfile]
    root: int
    rules: dict[str, int]


def require_original_roster(owners, field):
    original, *others = owners
    if len(original) != 6 or any(ids != original for ids in others):
        raise ValueError("This rehearsal requires the same six original players")
    if len(field) != 5 or not field <= original:
        raise ValueError("Five entrants must belong to this population")


def _check_sporting_week(ctx, tour):
    clock, _, _, _, checkpoint, saved, _ = ctx
    if not isinstance(saved, CalendarSportingCheckpoint) or checkpoint != saved:
        raise ValueError("The live checkpoint must equal the Saved checkpoint")
    if (saved.week, clock) != (tour.week, tour.week.calendar):
        raise ValueError("Expected the matching Saved sporting week")


def _saved_context(server, head, tour):
    repo = server.app.state.runtime.repository
    with repo._session_factory() as session:
        session.execute(text("BEGIN"))
        ctx, live, signed = CalendarTourService(repo)._context(session, **SCOPE)
        _, revision, world, health, _, saved, _ = ctx
        if (revision.saved_head_revision_id, live, signed) != (head, tour, tour):
            raise ValueError("The reviewed Tour is no longer current")
        _check_sporting_week(ctx, tour)
        if health is None or health.week.ordinal != 0:
            raise ValueError("Expected this fixture's original Saved Health")
    return world, health, saved


def _reviewed_rules(packages):
    calendar = _resolve(packages, EARLY.reference)
    rules = _resolve(packages, RULES.reference, calendar).payload
    return {key: rules[key] for key in ("best_of", "games_to", "win_by")}


def _checked_draw(plan, packages, tour):
    if not plan.field or saved_schedule(packages, tour)["play"] != tour.week:
        raise ValueError("An intact proposal and its exact playing week are required")
    ticket, draw = draw_proposal(plan.ranking, plan.field)
    if draw.model_dump(mode="json") != plan.documents[-1].entities[0].payload["brackets"]:
        raise ValueError("Proposal no longer matches the Saved brackets")
    return ticket, draw


def _roster(owner):
    ids = {p.player_id for p in owner.players}
    if len(ids) != len(owner.players):
        raise ValueError("Duplicate player in original roster")
    return ids


def _week_inputs(server, plan, source):
    head, (packages, tour, life) = source
    ticket, draw = _checked_draw(plan, packages, tour)
    entrants = (*plan.field.direct_main_player_ids, *plan.field.qualification_player_ids)
    _check_players(life, entrants)
    world, health, checkpoint = _saved_context(server, head, tour)
    owners = [_roster(owner) for owner in (world, health, checkpoint, life)]
    require_original_roster(owners, set(entrants))
    profiles = {p.player_id: p for p in health.players}
    inputs = Inputs(world, profiles, ticket.draw_seed, _reviewed_rules(packages))
    print("SAMPLE_REHEARSAL_SOURCE", checkpoint.schema_version, "sport", checkpoint.week.week,
          "health", health.week.week, "roster", len(owners[0]), flush=True)
    baseline = Baseline(checkpoint.week, checkpoint.players, canonical_hash({
        "scope": "synthetic_rehearsal.v1", "head": head, "plan": plan.parent,
        "checkpoint": checkpoint.fingerprint, "health": health.fingerprint,
    }))
    return inputs, baseline, draw


def _participant(value, winners):
    kind, _, key = value.partition(":")
    if kind == "player" and key:
        return key
    if kind == "winner" and key in winners:
        return winners[key]
    raise ValueError("Unresolved rehearsal participant")


def resolve_pair(sources, winners):
    pair = tuple(_participant(value, winners) for value in sources)
    if len(pair) != 2 or len(set(pair)) != 2:
        raise ValueError("Expected two different players")
    return pair


def _play(inputs, baseline, node, ids):
    a, b = continuation_projections(baseline, inputs.world, ids)
    context = MatchContext(
        match_id=node.match_id, player_a=canonical_participant(a),
        player_b=canonical_participant(b), **inputs.rules,
    )
    health = EffectiveMatchHealthSnapshot.from_profiles(
        player_a=inputs.health[ids[0]], player_b=inputs.health[ids[1]],
    )
    if any(p.numeric_calibration_required for p in health.player_profiles):
        raise ValueError("Unresolved numeric Health effects")
    seed = int(canonical_hash(["synthetic-rehearsal.v1", inputs.root, node.match_id])[:15], 16)
    anchor = canonical_hash([
        baseline.fingerprint, context.model_dump(mode="json"), health.fingerprint, seed,
    ])
    result = MatchEngine(DeterministicRng(seed)).simulate(
        context, log_anchor_hash=anchor, effective_match_health=health,
    )
    _, effects = continuation_effects(baseline, context, result, CalendarMatchStatePolicy())
    return TrialMatch(result, effects, baseline.fingerprint, seed)


def slot_pairs(sources, winners):
    pairs = [resolve_pair(pair, winners) for pair in sources]
    if len({pid for pair in pairs for pid in pair}) != 2 * len(pairs):
        raise ValueError("A player cannot appear twice in a slot")
    return pairs


def _slot(inputs, baseline, nodes, played):
    winners = {key: value.result.winner_player_id for key, value in played.items()}
    pairs = slot_pairs([node.participant_sources for node in nodes], winners)
    games = {
        n.match_id: _play(inputs, baseline, n, ids) for n, ids in zip(nodes, pairs, strict=True)
    }
    return games, _next_baseline(baseline, games)


def _next_baseline(baseline, games):
    ordered = tuple(games[key] for key in sorted(games))
    players = terminal_players(baseline.players, ordered)
    digest = canonical_hash({
        "prior": baseline.fingerprint, "matches": [g.fingerprint for g in ordered],
        "players": [p.model_dump(mode="json") for p in players],
    })
    return Baseline(baseline.week, players, digest)


def rehearse(server, *, reverse):
    plan, source = read_plan(server)
    inputs, baseline, draw = _week_inputs(server, plan, source)
    topology = project_canonical_draw_nodes(draw=draw)
    schedule = KnockoutRunSchedule.on_one_week(
        week=baseline.week, qualification=(1,), main=(2, 3),
    )
    rows = plan_knockout_run_matches(draw=draw, schedule=schedule)["matches"]
    nodes = {node.match_id: node for node in topology.plans}
    played = {}
    for _, group in groupby(rows, key=lambda row: row["position"]["slot"]):
        batch = [nodes[row["match_id"]] for row in group]
        games, baseline = _slot(inputs, baseline, batch[::-1] if reverse else batch, played)
        played.update(games)
    return plan, topology, played, baseline
