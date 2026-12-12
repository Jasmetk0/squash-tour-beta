"""Disposable W8 MatchEngine rehearsal. No live Entry, slot, score or awards."""

from dataclasses import dataclass
from itertools import groupby

from sqlalchemy import text

from beta_engine.application.calendar_tour_service import CalendarTourService
from beta_engine.core import DeterministicRng
from beta_engine.domain.matches.health import EffectiveMatchHealthSnapshot
from beta_engine.domain.matches.match_engine import MatchEngine
from beta_engine.domain.matches.models import MatchContext, MatchResult
from beta_engine.domain.players.calendar_canonical_match import canonical_participant
from beta_engine.domain.players.calendar_continuation_match import continuation_effects
from beta_engine.domain.players.calendar_match_state import CalendarMatchEffect, CalendarMatchStatePolicy
from beta_engine.domain.players.calendar_native_competition import native_projections, terminal_players
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.domain.tournaments.canonical_knockout_topology import project_canonical_draw_nodes
from beta_engine.domain.tournaments.knockout_run_schedule import (
    KnockoutRunSchedule, plan_knockout_run_matches,
)
from beta_engine.infrastructure.db.run_prospect_source_state import (
    RunProspectSourceSnapshot, validate_live_run_prospect_source_against_saved,
)
from tests.support.synthetic_squash_entry import SCOPE, _check_players, draw_proposal, saved_schedule
from tests.support.synthetic_squash_packages import RULES, _resolve
from tests.support.synthetic_squash_plan import read_plan
from tests.support.synthetic_squash_updates import EARLY


@dataclass(frozen=True)
class Baseline:
    players: tuple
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
    world: object
    life: object
    prospects: RunProspectSourceSnapshot
    health: dict
    root: int
    rules: dict


def _prospects(session, revision, tour, checkpoint):
    source = validate_live_run_prospect_source_against_saved(
        session, revision.saved_revision.payload, run_id=tour.run_id,
    )
    if source is not None:
        return source.for_week(tour.week.ordinal)
    if checkpoint.schema_version != "calendar_sporting_checkpoint.v13":
        raise ValueError("Missing native prospect source")
    # Same empty source as CalendarTourService for a v13 Run without intake.
    return RunProspectSourceSnapshot("run_prospect_source.v1", tour.run_id, (), canonical_hash([]))


def _saved_context(server, head, tour):
    repo = server.app.state.runtime.repository
    with repo._session_factory() as session:
        session.execute(text("BEGIN"))
        ctx, live, signed = CalendarTourService(repo)._context(session, **SCOPE)
        clock, revision, world, health, checkpoint, saved, _ = ctx
        if revision.saved_head_revision_id != head or live != signed or live != tour:
            raise ValueError("The reviewed Tour is no longer current")
        if saved is None or checkpoint != saved:
            raise ValueError("The live checkpoint must equal the Saved checkpoint")
        if saved.week != tour.week or clock != tour.week.calendar:
            raise ValueError("Expected the matching Saved sporting week")
        prospects = _prospects(session, revision, tour, saved)
    return world, health, saved, prospects


def _reviewed_rules(packages):
    calendar = _resolve(packages, EARLY.reference)
    rules = _resolve(packages, RULES.reference, calendar).payload
    return {key: rules[key] for key in ("best_of", "games_to", "win_by")}


def _week_inputs(server, plan, source):
    head, (packages, tour, life) = source
    if not plan.field or saved_schedule(packages, tour)["play"] != tour.week:
        raise ValueError("An intact proposal and its exact playing week are required")
    _check_players(life, (*plan.field.direct_main_player_ids, *plan.field.qualification_player_ids))
    ticket, draw = draw_proposal(plan.ranking, plan.field)
    if draw.model_dump(mode="json") != plan.documents[-1].entities[0].payload["brackets"]:
        raise ValueError("Proposal no longer matches the Saved brackets")
    world, health, checkpoint, prospects = _saved_context(server, head, tour)
    profiles = {p.player_id: p for p in health.players}
    inputs = Inputs(world, life, prospects, profiles, ticket.draw_seed, _reviewed_rules(packages))
    baseline = Baseline(checkpoint.players, canonical_hash({
        "scope": "synthetic_rehearsal.v1", "head": head, "plan": plan.parent,
        "checkpoint": checkpoint.fingerprint, "health": health.fingerprint,
    }))
    return inputs, baseline, draw


def resolve_pair(sources, winners):
    def resolve(value):
        kind, _, key = value.partition(":")
        if kind == "player" and key:
            return key
        if kind == "winner" and key in winners:
            return winners[key]
        raise ValueError("Unresolved rehearsal participant")

    pair = tuple(resolve(value) for value in sources)
    if len(pair) != 2 or len(set(pair)) != 2:
        raise ValueError("Expected two different players")
    return pair


def _play(inputs, baseline, node, ids):
    a, b = native_projections(baseline, inputs.world, inputs.life, inputs.prospects, ids)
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
    anchor = canonical_hash([baseline.fingerprint, context.model_dump(mode="json"), health.fingerprint, seed])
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
    games = {n.match_id: _play(inputs, baseline, n, ids) for n, ids in zip(nodes, pairs, strict=True)}
    ordered = tuple(games[key] for key in sorted(games))
    players = terminal_players(baseline.players, ordered)
    digest = canonical_hash({
        "prior": baseline.fingerprint, "matches": [g.fingerprint for g in ordered],
        "players": [p.model_dump(mode="json") for p in players],
    })
    return games, Baseline(players, digest)


def rehearse(server, *, reverse):
    plan, source = read_plan(server)
    inputs, baseline, draw = _week_inputs(server, plan, source)
    topology = project_canonical_draw_nodes(draw=draw)
    schedule = KnockoutRunSchedule.on_one_week(
        week=inputs.life.week, qualification=(1,), main=(2, 3),
    )
    rows = plan_knockout_run_matches(draw=draw, schedule=schedule)["matches"]
    nodes = {node.match_id: node for node in topology.plans}
    played = {}
    for _, group in groupby(rows, key=lambda row: row["position"]["slot"]):
        batch = [nodes[row["match_id"]] for row in group]
        games, baseline = _slot(inputs, baseline, batch[::-1] if reverse else batch, played)
        played.update(games)
    return plan, topology, played, baseline
