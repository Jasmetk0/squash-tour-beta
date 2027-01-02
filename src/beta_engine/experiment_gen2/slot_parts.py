"""The strict validation of one large slot, one match after the other.

A slot of a tournament week holds up to about 80 complete matches. Building all
their models at once needs about 650 MB, although a reader that only wants to
know which matches a valid slot contains keeps nothing of them. Here every match
is validated by its own strict model and dropped, the rest of the slot by the
strict slot model, and the checks of the slot over its matches by its own
validator, which looks only at the five identity fields of a match.

It accepts nothing that the complete validation would refuse. The text is
``{"accepted":[`` + matches + the rest. When each piece between two commas is a
complete JSON value and the text without the pieces is a complete document with
an empty ``accepted``, then the whole text is, by the JSON grammar, exactly this
document with exactly these matches. Where the text was cut does not matter for
that. Only a second member ``accepted`` in the rest could replace the first one,
so a rest that might contain one is left to the complete validation. The parser
also limits the nesting, so a match is read two levels deep, as inside its slot.

``None`` means "not decided here", also for everything invalid: the caller then
validates the complete text, which reports the failure as always.
"""

import re
from functools import cache

from beta_engine.experiment_gen2.ledger import G2IntegrityError

# What ``GlobalSlot.canonical_evidence`` reads of an accepted match. A test compares it with the source.
_IDENTITY = ("match_id", "run_id", "branch_id", "week", "source_checkpoint_fingerprint")


# A canonical text escapes only control characters by number, none of the letters of "accepted".
_SECOND = re.compile(r'"accepted"|\\u00[67]')


@cache
def _nested(match_model):
    from pydantic import TypeAdapter

    return TypeAdapter(tuple[tuple[match_model]])


def _pieces(text, start, end):
    from beta_engine.experiment_gen2.history_lookup import _MATCH_START

    while start < end:
        stop = text.find("}," + _MATCH_START, start, end)
        stop = end if stop < 0 else stop + 1
        yield text[start:stop]
        start = stop + 1


def _identity(text, match_model):
    (match,), = _nested(match_model).validate_json(f"[[{text}]]")
    return match_model.model_construct(**{name: getattr(match, name) for name in _IDENTITY})


def _validated(owner, text, select_model):
    from beta_engine.domain.players.calendar_continuation_match import (
        CalendarContinuationMatch,
    )
    from beta_engine.domain.tournaments.calendar_global_slots import GlobalSlot
    from beta_engine.experiment_gen2 import history_lookup as lookup

    start = len(lookup._ACCEPTED)
    end = text.find(lookup._ACCEPTED_END)
    if end < 0 or not text.startswith(lookup._ACCEPTED + lookup._MATCH_START):
        return None
    rest = text[end:]
    if _SECOND.search(rest):
        return None
    slot = lookup.decode_event(lookup._ACCEPTED + rest, select_model)
    if type(slot) is not GlobalSlot or slot.accepted:
        return None
    lookup.owned(owner, slot)
    accepted = tuple(_identity(piece, CalendarContinuationMatch) for piece in _pieces(text, start, end))
    slot.model_copy(update={"accepted": accepted}).canonical_evidence()
    return tuple(match.match_id for match in accepted)


def match_ids(owner, text, select_model):
    """The match IDs of a valid slot of this Run and Branch, None if this is not the way to find out."""
    from beta_engine.experiment_gen2.history_lookup import _own_memos

    try:
        with _own_memos():
            return _validated(owner, text, select_model)
    except (ValueError, TypeError, KeyError, AttributeError, StopIteration, G2IntegrityError):
        return None
