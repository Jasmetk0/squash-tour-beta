"""Disposable W8 MatchEngine rehearsal. No live Entry, slot, score or awards."""

from dataclasses import dataclass, replace
from itertools import chain, groupby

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
from beta_engine.domain.tournaments.draw_authority import TournamentDrawAuthority
from beta_engine.domain.tournaments.knockout_run_schedule import (
    KnockoutRunSchedule, plan_knockout_run_matches,
)
from tests.support.synthetic_squash_awards import preview_scoring
from tests.support.synthetic_squash_entry import (
    SCOPE, _check_players, draw_proposal, saved_schedule,
)
from tests.support.synthetic_squash_packages import RULES, _resolve
from tests.support.synthetic_squash_plan import Plan, read_plan
from tests.support.synthetic_squash_updates import EARLY


@dataclass(frozen=True)
class Baseline:
    week: RunWeekPosition
    players: tuple[PlayerSportingRecord, ...]
    fingerprint: str

    @classmethod
    def from_saved(cls, checkpoint, health, head, plan):
        digest = canonical_hash({
            "scope": "synthetic_rehearsal.v1", "head": head, "plan": plan.parent,
            "checkpoint": checkpoint.fingerprint, "health": health.fingerprint,
        })
        return cls(checkpoint.week, checkpoint.players, digest)

    def after_round(self, games):
        ordered = tuple(games[key] for key in sorted(games))
        players = terminal_players(self.players, ordered)
        digest = canonical_hash({
            "prior": self.fingerprint, "matches": [g.fingerprint for g in ordered],
            "players": [p.model_dump(mode="json") for p in players],
        })
        return Baseline(self.week, players, digest)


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
    stream: int = 0

    def match_context(self, baseline, match_id, ids):
        a, b = continuation_projections(baseline, self.world, ids)
        return MatchContext(
            match_id=match_id, player_a=canonical_participant(a),
            player_b=canonical_participant(b), **self.rules,
        )

    def medical_input(self, ids):
        health = EffectiveMatchHealthSnapshot.from_profiles(
            player_a=self.health[ids[0]], player_b=self.health[ids[1]],
        )
        if any(p.numeric_calibration_required for p in health.player_profiles):
            raise ValueError("Unresolved numeric Health effects")
        return health

    def match_seed(self, match_id):
        key = ["synthetic-rehearsal.v1", self.root, match_id]
        if self.stream:
            key.extend(["sensitivity", self.stream])
        return int(canonical_hash(key)[:15], 16)


def require_original_roster(owners, field):
    original, health, sport, life = owners
    if len(original) != 6 or not (original == health == sport == life):
        raise ValueError("This rehearsal requires the same six original players")
    if len(field) != 5 or not field.issubset(original):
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


def _week_inputs(server, plan, source, active_head):
    head, (packages, tour, life) = source
    ticket, draw = _checked_draw(plan, packages, tour)
    entrants = (*plan.field.direct_main_player_ids, *plan.field.qualification_player_ids)
    _check_players(life, entrants)
    world, health, checkpoint = _saved_context(server, active_head, tour)
    owners = tuple(map(_roster, (world, health, checkpoint, life)))
    require_original_roster(owners, set(entrants))
    profiles = {p.player_id: p for p in health.players}
    inputs = Inputs(world, profiles, ticket.draw_seed, _reviewed_rules(packages))
    print("SAMPLE_REHEARSAL_SOURCE", checkpoint.schema_version, "sport", checkpoint.week.week,
          "health", health.week.week, "roster", len(owners[0]), flush=True)
    return inputs, Baseline.from_saved(checkpoint, health, head, plan), draw, checkpoint


def _participant(value, winners):
    kind, _, key = value.partition(":")
    if kind == "player" and key:
        return key
    if kind == "winner" and key in winners:
        return winners[key]
    raise ValueError("Unresolved rehearsal participant")


def resolve_pair(sources, winners):
    top, bottom = sources
    a = _participant(top, winners)
    b = _participant(bottom, winners)
    if a == b:
        raise ValueError("Expected two different players")
    return a, b


def _play(inputs, baseline, node, ids):
    context = inputs.match_context(baseline, node.match_id, ids)
    health = inputs.medical_input(ids)
    seed = inputs.match_seed(node.match_id)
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
    if len(set(chain.from_iterable(pairs))) != 2 * len(pairs):
        raise ValueError("A player cannot appear twice in a slot")
    return pairs


def _slot(inputs, baseline, nodes, played):
    winners = {key: value.result.winner_player_id for key, value in played.items()}
    pairs = slot_pairs([node.participant_sources for node in nodes], winners)
    games = {
        n.match_id: _play(inputs, baseline, n, ids) for n, ids in zip(nodes, pairs, strict=True)
    }
    return games, baseline.after_round(games)


def _batches(draw, topology, week, reverse):
    schedule = KnockoutRunSchedule.on_one_week(
        week=week, qualification=(1,), main=(2, 3),
    )
    rows = plan_knockout_run_matches(draw=draw, schedule=schedule)["matches"]
    nodes = {node.match_id: node for node in topology.plans}
    for _, group in groupby(rows, key=lambda row: row["position"]["slot"]):
        batch = [nodes[row["match_id"]] for row in group]
        yield batch[::-1] if reverse else batch


def rehearse(server, *, reverse):
    reviewed = read_plan(server)
    plan, (head, _) = reviewed
    return plan.ranking, trial_series(server, reviewed, active_head=head, reverse=reverse)


def trial_series(server, reviewed, *, active_head, reverse):
    # A package-only Save can move the head. Never reseed the baseline from that successor.
    plan, source = reviewed
    inputs, baseline, draw, checkpoint = _week_inputs(server, plan, source, active_head)
    fixture = TrialFixture(plan, source[1], checkpoint, draw, baseline)
    return (fixture.play(replace(inputs, stream=i), reverse) for i in range(8))


@dataclass(frozen=True)
class TrialFixture:
    plan: Plan
    saved: tuple
    checkpoint: CalendarSportingCheckpoint
    draw: TournamentDrawAuthority
    opening: Baseline

    def play(self, inputs, reverse):
        topology = project_canonical_draw_nodes(draw=self.draw)
        baseline = self.opening
        played = {}
        for batch in _batches(self.draw, topology, baseline.week, reverse):
            games, baseline = _slot(inputs, baseline, batch, played)
            played.update(games)
        review = preview_scoring(self.saved, self.checkpoint, self.plan, played)
        return self.plan, topology, played, baseline, review
