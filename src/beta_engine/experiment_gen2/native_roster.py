"""Versioned, no-Tour native roster and exhibition values.

The L5 state signs ordered match references, not another copy of a result.
The full record remains a content-addressed L5 blob and is replayed from the
exact authored and engine inputs. The opening/legacy v1 shapes are unchanged.
"""

from typing import Literal

from pydantic import Field, StrictInt, model_validator

from beta_engine.core import DeterministicRng
from beta_engine.domain.matches.match_engine import MatchEngine
from beta_engine.domain.matches.models import (
    MatchContext,
    MatchParticipantContext,
    MatchResult,
)
from beta_engine.domain.players.calendar_engine_player import calendar_engine_player
from beta_engine.domain.players.initial_pool import CustomInitialPoolPlayerCreate
from beta_engine.domain.rankings.official import FrozenInput
from beta_engine.experiment_gen2.ledger import sha, u_text

ROSTER_SCHEMA = "gen2.manual_roster_state.v2"
ROSTER_ACTIONS = frozenset({"add-roster-player", "update-roster-player", "play-exhibition"})
MAX_DRAFT_COMMANDS = 128
MATCH_ID_PATTERN = r"^manual-exhibition-(?:1|[0-9a-f]{32})$"


def _dump(model):
    return model.model_dump(mode="json")


def _digest(obj):
    return sha(u_text(obj))


class RosterMatch(FrozenInput):
    schema_version: Literal["gen2.manual_exhibition.v2"] = "gen2.manual_exhibition.v2"
    match_id: str = Field(pattern=r"^manual-exhibition-[0-9a-f]{32}$")
    command_id: str
    seed: StrictInt
    input_context: MatchContext
    input_anchor: str
    result: MatchResult


class MatchReference(FrozenInput):
    match_id: str = Field(pattern=MATCH_ID_PATTERN)
    digest: str = Field(pattern=r"^[0-9a-f]{64}$")


class ManualRosterState(FrozenInput):
    schema_version: Literal["gen2.manual_roster_state.v2"] = ROSTER_SCHEMA
    players: tuple[CustomInitialPoolPlayerCreate, ...] = ()
    match_refs: tuple[MatchReference, ...] = ()

    @model_validator(mode="after")
    def check_shape(self):
        player_ids = [player.player_id for player in self.players]
        match_ids = [item.match_id for item in self.match_refs]
        if any(not ident or len(ident) > 128 for ident in player_ids) or len(set(player_ids)) != len(player_ids):
            raise ValueError("A manual roster requires distinct, stable player IDs")
        if len(set(match_ids)) != len(match_ids):
            raise ValueError("Manual exhibition IDs must be unique in the roster history")
        return self


def reference(record):
    return MatchReference(match_id=record.match_id, digest=_digest(_dump(record)))


def play_roster_match(origin, saved_head, command_id, intent, signed, project_player):
    # Only the two actual participants enter the neutral standalone projection.
    # An unrelated roster edit cannot silently change their sporting inputs.
    roster = {player.player_id: player for player in signed.players}
    ids = intent.player_a_id, intent.player_b_id
    if len(set(ids)) != 2 or not all(ident in roster for ident in ids):
        raise ValueError("Standalone match requires two distinct owned players in the reviewed Saved roster")
    pair = tuple(roster[ident] for ident in ids)
    players = tuple(calendar_engine_player(project_player(player, pair, intent.seed)) for player in pair)
    match_id = "manual-exhibition-" + _digest({
        "run_id": origin["run_id"], "branch_id": origin["branch_id"], "command_id": command_id,
    })[:32]
    context = MatchContext(
        match_id=match_id, player_a=MatchParticipantContext(player=players[0]),
        player_b=MatchParticipantContext(player=players[1]), best_of=5, games_to=11, win_by=2,
    )
    anchor = _digest({
        "schema_version": "gen2.manual_match_anchor.v2",
        "run_id": origin["run_id"], "branch_id": origin["branch_id"], "saved_head": saved_head,
        "pair": _digest([_dump(player) for player in pair]), "match_context": _dump(context),
        "seed": intent.seed,
    })
    result = MatchEngine(DeterministicRng(intent.seed)).simulate(context, log_anchor_hash=anchor)
    return RosterMatch(match_id=match_id, command_id=command_id, seed=intent.seed,
                       input_context=context, input_anchor=anchor, result=result)


def match_summary(match):
    a, b = match.input_context.player_a.player, match.input_context.player_b.player
    result = match.result
    return {
        "match_id": match.match_id, "player_a_id": a.player_id, "player_b_id": b.player_id,
        "player_a_name": a.name, "player_b_name": b.name, "winner_player_id": result.winner_player_id,
        "sets_won": dict(result.sets_won), "rally_count": len(result.rally_log.events),
    }
