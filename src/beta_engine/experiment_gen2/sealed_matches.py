"""Played matches of a confirmed Edition for a history page, proven by digest alone.

Strict decoding of a match validates every rally, stamina step and timeline
entry again. One finished Edition is up to 170 MB of them, but a page shows
who met, the winner and how many rallies were played.

Confirming an Edition stores the fingerprint of its complete result: the
SHA-256 of canonical bytes with every byte of every match, all strictly
validated then. This opt-in reader hashes the stored text of the matches in
their place in that result and compares it with the confirmed fingerprint
(``edition_results``). Everything else is as strict as before: the frozen
part of each slot, authorities, Draw, feeders, winners, chronology and awards.

What it gives up: a text that was confirmed, and is unchanged since, but does
not satisfy today's match model is shown instead of refused. Reading ends at
the Edition's last match, so damage or a repeated match in a later slot of the
same archive segment goes unnoticed on that page. Replay, Save, decisions and
match details never use it. Off by default; ``verify`` also decodes strictly
and compares.
"""

import hashlib
import json
import os

from pydantic import BaseModel, ConfigDict, PrivateAttr

from beta_engine.domain.calendar.run_week_position import RunWeekPosition
from beta_engine.domain.matches.models import (
    MatchResult,
    MatchTerminationReason,
    SetResult,
)
from beta_engine.domain.players.calendar_continuation_match import (
    CalendarContinuationMatch,
)
from beta_engine.experiment_gen2.history_lookup import split_slot

FLAG = "SQUASH_GEN2_SEALED_MATCHES"
MAX_KNOWN = 20_000
_known = {}  # digest of a slot -> its Editions; a property of the content, so of the digest
_AUTHORITIES = '],"authorities":'


def mode():
    return os.environ.get(FLAG) if os.environ.get(FLAG) in ("1", "verify") else None


class _Shown(BaseModel):
    """Only the members that a page or the feeder rules read. Others are hashed, not decoded."""

    model_config = ConfigDict(strict=True, extra="ignore")


class _Rally(_Shown):
    pass


class _Rallies(_Shown):
    events: list[_Rally]


class _Result(_Shown):
    match_id: str
    winner_player_id: str
    loser_player_id: str
    player_a_id: str
    player_b_id: str
    sets: list[SetResult]
    sets_won: dict[str, int]
    termination_reason: MatchTerminationReason
    rally_log: _Rallies


class _Match(_Shown):
    schema_version: str
    run_id: str
    branch_id: str
    week: RunWeekPosition
    sequence: int
    match_id: str
    source_saved_head: str
    source_checkpoint_fingerprint: str
    seed: int
    result: _Result


def _members(value):
    return {name: getattr(value, name) for name in type(value).model_fields}


class SealedMatch(CalendarContinuationMatch):
    """A match whose content is its stored text. Reading any other member raises."""

    _sealed: bytes = PrivateAttr()

    @property
    def sealed_bytes(self):
        return self._sealed

    @property
    def fingerprint(self):
        return hashlib.sha256(self._sealed).hexdigest()


def seal(text):
    facts = _Match.model_validate_json(text)
    if facts.result.match_id != facts.match_id:
        raise ValueError("Sealed match names two identities")
    result = MatchResult.model_construct(**_members(facts.result))
    match = SealedMatch.model_construct(**{**_members(facts), "result": result})
    match._sealed = text.encode()
    return match


def load_slot(text, fields, roster, decode):
    """The strict frozen slot with its sealed matches that have one of ``fields``."""
    parts = split_slot(text, fields)
    if parts is None:
        return decode(text, roster)
    before, played, after = parts
    slot = decode(before + after, roster)
    # The slot's own rules again, with the matches: order, owner, week and frozen snapshot.
    return slot.model_copy(update={"accepted": tuple(map(seal, played))}).canonical_evidence()


def editions(text):
    """Editions that own a match of this slot text, or None for any other shape."""
    parts = split_slot(text, ())
    if parts is None:
        return None
    authorities, _ = json.JSONDecoder().raw_decode(parts[2], len(_AUTHORITIES))
    try:
        return frozenset(authority["edition"]["edition_id"] for authority in authorities)
    except (KeyError, TypeError):
        return None  # Strict decoding judges it.


def may_concern(digest, ids):
    known = _known.get(digest)
    return known is None or not known.isdisjoint(ids)


def remember(digest, text):
    found = editions(text)
    if found is not None:
        while len(_known) >= MAX_KNOWN:
            _known.pop(next(iter(_known)))
        _known[digest] = found
    return found
