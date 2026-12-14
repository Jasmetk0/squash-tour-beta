"""Diagnostic only. Two commitments for one developmental transition, never a Save credential."""

from dataclasses import asdict, dataclass
from types import SimpleNamespace

from beta_engine.domain.players.calendar_lifecycle import advance_calendar_lifecycle
from beta_engine.domain.players.calendar_sporting_week import develop_and_recover
from beta_engine.domain.players.turn_pro_model import (
    decide_turn_pro, turn_pro_candidates_for, turn_pro_draw,
)
from beta_engine.domain.run_packages import canonical_hash as digest

VERSION = "diagnostic.sporting-transition.v2"
STREAM = "diagnostic.seed-address.v2"
TECH = "diagnostic.transition-binding.v1"


@dataclass(frozen=True)
class Owner:
    run: str
    branch: str
    saved_id: str
    saved_root: str
    checkpoint: str


@dataclass(frozen=True)
class Scenario:
    family_seed: int
    command_seed: int
    version: str = VERSION

    def __post_init__(self):
        if self.version != VERSION:
            raise ValueError("Unsupported policy")
        if type(self.family_seed) is not int or type(self.command_seed) is not int:
            raise ValueError("Two explicit integer seeds required")

    def address(self, domain, *coordinates):
        if domain not in {"perception", "continuation", "development", "arrival"}:
            raise ValueError("Unknown random stream")
        return digest([STREAM, domain, self.family_seed, *coordinates])


def owner(side):
    edition, = side.slots[0].authorities
    source = edition.canonical_binding
    return Owner(side.life.run_id, side.life.branch_id, source.saved_revision_id,
                 source.saved_content_hash, side.source)


def model(value):
    return value.model_dump(mode="json")


def player_input(player):
    # The kernel reads potential_ovr, not the technical evidence behind it.
    return player.model_dump(mode="json", exclude={"potential_identity", "potential_provenance"})


def clock(week):
    basis = week.calendar
    return [basis.schema_version, basis.start_year, basis.weeks_per_year,
            basis.season_start_year_week, week.ordinal]


def inputs(side):
    """Operation-specific sport facts. Not a general-purpose hash of all Run data."""
    event = side.advance
    life = side.life
    profiles = {p.player_id: p for p in life.players}
    ids = [row.player_id for row in event.completed_players]
    if ids != sorted(set(ids)) or set(ids) != set(profiles):
        raise ValueError("Identity map must be one-to-one")
    if any("|" in pid for pid in ids):
        raise ValueError("Legacy kernel separator in fixture ID")
    if ids != [pid for pid, _ in event.played_counts]:
        raise ValueError("Mismatched played facts")
    values = []
    for row in event.completed_players:
        p = profiles[row.player_id]
        traits = side.traits.get(row.player_id)
        values.append(dict(
            record=player_input(row), birthday=[p.birth_year, p.birth_year_week],
            age=p.age, status=p.status, entered=getattr(p, "tour_entry_week", None) is not None,
            ambition=traits.ambition if traits else None,
            professionalism=traits.professionalism if traits else None,
            home=side.home.get(row.player_id, False),
        ))
    return dict(
        completed=clock(event.completed_week), target=clock(event.target_week),
        players=digest(values), counts=digest(event.played_counts),
        development=model(event.policy), lifecycle=model(life.policy),
        turn_pro=model(side.turn_model),
    )


def commitment(side, scope, scenario):
    sport = digest([VERSION, STREAM, asdict(scenario), inputs(side)])
    tech = digest([TECH, asdict(scope), side.life.fingerprint, sport])
    return {"version": VERSION, "sport": sport, "audit": tech}


def verify(expected, side, scope, scenario):
    if expected != commitment(side, scope, scenario):
        raise ValueError("Wrong scope, source or input")


def developmental_pair(side, scenario, records=None):
    """Only the isolated kernel sees this address instead of the legacy full checkpoint hash."""
    event = side.advance
    source = scenario.address("development", clock(event.completed_week))
    view = SimpleNamespace(week=event.completed_week, fingerprint=source,
                           players=event.completed_players if records is None else records)
    world = SimpleNamespace(players=side.life.players, lifecycle_policy=side.life.policy)
    return develop_and_recover(
        view, world, completed_week=event.completed_week, seed=scenario.command_seed,
        policy=event.policy, counts=event.played_counts, official=True,
    )


def experiment_ids(scope, scenario, candidate):
    if candidate:
        return scenario.address("perception"), scenario.address("continuation")
    return scope.run, scope.branch


def turn_pro(side, scope, scenario, *, candidate):
    run, branch = experiment_ids(scope, scenario, candidate)
    target = side.advance.target_week
    life = side.life
    # Pure what-if. The model still owns age, eligibility, observation, threshold and decisions.
    # Ephemeral IDs MUST NOT be persisted as the real owner of a Turn Pro event.
    model_scope = SimpleNamespace(
        run_id=run, branch_id=branch, policy=life.policy, week=life.week,
        players=life.players, fingerprint=life.fingerprint,
    )
    plain = advance_calendar_lifecycle(life, target)
    candidates = turn_pro_candidates_for(
        side.turn_model, model_scope, plain, side.advance.completed_players,
        seed=scenario.command_seed, target=target, traits_by_player=side.traits,
        home_opportunity_by_player=side.home,
    )
    decisions = decide_turn_pro(
        predecessor=model_scope, target=target, candidates=candidates,
        policy=side.turn_model, seed=scenario.command_seed,
    )
    draws = [turn_pro_draw(seed=scenario.command_seed, run_id=run, branch_id=branch,
                           player_id=c.player_id, target=target) for c in candidates]
    return {
        "candidates": len(candidates),
        "observations": digest([model(c) for c in candidates]),
        "draws": digest(draws),
        "decisions": len(decisions),
        "entrants": digest([d.player_id for d in decisions]),
    }


def candidate_observation(side, scope, scenario):
    developed, recovered = developmental_pair(side, scenario)
    return {
        "commitment": commitment(side, scope, scenario),
        "outcome": {
            "development": digest([player_input(p) for p in developed]),
            "recovery": digest([player_input(p) for p in recovered]),
            "turn_pro": turn_pro(side, scope, scenario, candidate=True),
        },
    }


def classify(a, b):
    left, right = a["commitment"], b["commitment"]
    if left["version"] != right["version"]:
        return "different-versions"
    if left["sport"] != right["sport"]:
        return "different-sport-input"
    if a["outcome"] != b["outcome"]:
        return "regression"
    return "exact" if left == right else "technical-delta-only"
