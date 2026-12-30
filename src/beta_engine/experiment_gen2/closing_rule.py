"""Which played events an L5 career closes, and how a tighter rule is read.

``g2.l5.closing.v1`` never splits an Edition between closed and open events.
Cross-week Editions overlap, so one open Edition holds the finished one that
shared a slot with it, that one holds the one before, and so on: up to eleven
weeks in the middle of a season.

``g2.l5.closing.v2`` keeps only what an Edition that is not closed yet needs.
A closed Edition can then have its first slots in the archive and its last
ones in the window. The rule is a part of the Saved summary: it is chosen once,
when a career is created natively (``SQUASH_GEN2_CLOSING=v2``, experimental and
off), never for a migrated career or a FAX setup frame. Every later Save,
Restore, Fork and Replay of that career follows it.
"""

import os

from beta_engine.experiment_gen2 import k27
from beta_engine.experiment_gen2.ledger import G2IntegrityError

FLAG = "SQUASH_GEN2_CLOSING"
V1, V2 = "g2.l5.closing.v1", "g2.l5.closing.v2"
K27_V2 = "g2.l5.closing.k27.v2"
_TIGHT = {V2, K27_V2}
K27_POLICIES = {k27.POLICY, K27_V2}


def chosen():
    """The start of the summary of a new career."""
    mode = os.environ.get(FLAG, "")
    if mode not in {"", "v1", "v2"}:
        raise ValueError(f"{FLAG} must be v1 or v2")
    return {"closing_policy": V2} if mode == "v2" else {}


def is_tight(summary):
    return summary.get("closing_policy") in _TIGHT


def reads_split(rt):
    """Whether a closed Edition of this runtime can lie partly in its window."""
    return is_tight(getattr(rt, "summary", {})) or getattr(rt, "held", None) is not None


def policy_of(summary):
    """The identity which exactly this summary must carry."""
    if "k27" in summary:
        return K27_V2 if is_tight(summary) else k27.POLICY
    return V2 if is_tight(summary) else V1


def check_window(rt, events):
    """Only a closed Edition of a career with the tighter rule may begin before the window."""
    from beta_engine.domain.tournaments.calendar_global_slots import split_editions

    from beta_engine.experiment_gen2 import held_weeks

    split = split_editions(events)
    tight = reads_split(rt)
    if tight:
        split |= split_editions(events, rt.state.editions)  # also one with no slot in the window
    if (split and not tight) or held_weeks.splits_stored_window(rt, events):
        raise G2IntegrityError("The window begins inside an Edition")
    closed = rt.closed["tour.editions"]
    for eid in split:
        if not closed.contains(rt.sink, "ed:" + eid):
            raise G2IntegrityError("The window begins inside an Edition that is not closed")


def _editions(keys):
    return {key.split(":", 2)[1] for key in keys if key.startswith("match:")}


def read_alone(rt, parts):
    """``(start, digests)`` of segments, joined where one Edition lies in several of them."""
    if reads_split(rt):
        parts = chains(parts)
    return [(start, digests) for start, digests, _ in parts]


def chains(parts):
    """Join neighbouring ``(start, digests, keys)`` which share an Edition.

    Under the first rule no close operation shares one with another. The keys
    are hints: a wrong one can only join too much or leave a reader with an incomplete Edition, which it refuses.
    """
    parts = list(parts)
    last = {eid: index for index, part in enumerate(parts) for eid in _editions(part[2])}
    joined, group, until = [], [], -1
    for index, part in enumerate(parts):
        if group and index > until:
            joined.append(group)
            group = []
        group.append(part)
        until = max([until, index, *(last[eid] for eid in _editions(part[2]))])
    if group:
        joined.append(group)
    return [group[0] if len(group) == 1 else
            (group[0][0], tuple(d for part in group for d in part[1]), tuple(k for part in group for k in part[2]))
            for group in joined]
